import { readFile } from 'node:fs/promises';
import {
  AnimationClip,
  AnimationMixer,
  AnimationUtils,
  Bone,
  MathUtils,
  Quaternion,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { expect, test, vi } from 'vitest';
import { tripoContract } from '../../src/config/assets';
import { bassinetClips, blenderMotionLimits } from '../../src/config/clipSets';
import { idlePools } from '../../src/config/idlePools';
import {
  reactionClips,
  type ReactionPose,
} from '../../src/config/reactionClips';
import { changingView, screens } from '../../src/config/screens';
import type { Reaction } from '../../src/core/animState';
import { resolveReactionClip } from '../../src/core/reactionClip';

const fps = 60;
const arm = /^[LR]_(Clavicle|Upperarm|Forearm|Hand)$/;
const digit = /^[LR]_(Thumb|Index|Mid|Ring|Pinky)[123]$/;
const idles = new Set([...Object.values(idlePools).flat(), 'idle_bounce']);
const identity = new AnimationClip('identity', 0, []);

function reactionBase(name: string) {
  if (name === 'react_wake') return bassinetClips.asleep;
  if (name.endsWith('_sleep')) return bassinetClips.awake;
  if (name.endsWith('_lie') || /^react_kick(?:_[LR])?$/.test(name))
    return changingView.clip;
  if (name.endsWith('_seat') || name === 'react_bottle')
    return screens.kitchen.clip;
  if (name.endsWith('_tub')) return screens.bathroom.clip;
  return screens.home.clip;
}

test('configured Blender clips meet motion limits at 60 Hz', async () => {
  vi.stubGlobal('self', globalThis);
  vi.stubGlobal('createImageBitmap', async () => ({ width: 1, height: 1 }));
  try {
    const bytes = await readFile(
      new URL(
        '../../public/assets/3d/' + tripoContract.key + '.glb',
        import.meta.url,
      ),
    );
    const { scene, animations } = await new GLTFLoader()
      .setMeshoptDecoder(MeshoptDecoder)
      .parseAsync(Uint8Array.from(bytes).buffer, '');
    const clips = new Map(animations.map((clip) => [clip.name, clip]));
    const configured = new Map<string, boolean>(
      [...tripoContract.clips, ...Object.values(bassinetClips)].map((name) => [
        name,
        idles.has(name),
      ]),
    );
    for (const key of Object.keys(reactionClips.keys) as Reaction[]) {
      for (const pose of Object.keys(
        reactionClips.suffixes,
      ) as ReactionPose[]) {
        for (const zone of [undefined, 'foot_L', 'foot_R'] as const) {
          const pick = resolveReactionClip(key, pose, clips, true, zone);
          if (pick) configured.set(pick.name, pick.loop);
        }
      }
    }

    const bones: Bone[] = [];
    scene.traverse((node) => {
      if (node instanceof Bone) bones.push(node);
    });
    expect(bones.filter(({ name }) => arm.test(name))).toHaveLength(8);
    expect(bones.some(({ name }) => name === 'Head')).toBe(true);
    const previous = bones.map(() => new Quaternion());
    const start = bones.map(() => new Quaternion());
    const current = new Quaternion();
    const mixer = new AnimationMixer(scene);
    const failures: string[] = [];
    for (const [name, loop] of configured) {
      const source = clips.get(name);
      if (!source) {
        failures.push(name + ': missing');
        continue;
      }
      const gesture = name === 'grasp' || name === 'wave_arms';
      const additive = gesture || name.startsWith('react_');
      const clip = additive ? source.clone() : source;
      const base = additive ? clips.get(reactionBase(name))! : undefined;
      if (gesture) {
        clip.tracks = clip.tracks.filter(({ name: track }) => {
          const bone = track.replace(/\.quaternion$/, '');
          return arm.test(bone) || (name === 'grasp' && digit.test(bone));
        });
      }
      // Held exports already store deltas, just as in TripoClips.
      if (additive)
        AnimationUtils.makeClipAdditive(clip, 0, loop ? identity : source);
      const action = mixer.clipAction(clip).play();
      const baseAction = base && mixer.clipAction(base).play();
      action.paused = true;
      if (baseAction) baseAction.paused = true;
      const isIdle = idles.has(name);
      const peaks = bones.map(() => 0);
      let lastTime = 0;
      for (let frame = 0; frame / fps <= clip.duration; frame++) {
        const time = frame / fps;
        action.time = time;
        if (baseAction && base) baseAction.time = time % base.duration;
        mixer.update(0);
        for (const [i, bone] of bones.entries()) {
          current.copy(bone.quaternion).normalize();
          if (frame > 0)
            peaks[i] = Math.max(
              peaks[i],
              MathUtils.radToDeg(previous[i].angleTo(current)) /
                (time - lastTime),
            );
          else start[i].copy(current);
          previous[i].copy(current);
        }
        lastTime = time;
      }
      // Measure the final fractional step, then isolate the overlay's seam at a fixed idle phase.
      action.time = clip.duration;
      if (baseAction && base) baseAction.time = clip.duration % base.duration;
      mixer.update(0);
      for (const [i, bone] of bones.entries()) {
        current.copy(bone.quaternion).normalize();
        const remaining = clip.duration - lastTime;
        if (remaining > 1e-5)
          peaks[i] = Math.max(
            peaks[i],
            MathUtils.radToDeg(previous[i].angleTo(current)) / remaining,
          );
        // The idle speed budget covers the body joints. Check digit seams too.
        const limit =
          isIdle && !digit.test(bone.name)
            ? blenderMotionLimits.idleDegPerSec
            : arm.test(bone.name)
              ? blenderMotionLimits.armDegPerSec
              : bone.name === 'Head'
                ? blenderMotionLimits.headDegPerSec
                : Infinity;
        if (peaks[i] > limit)
          failures.push(
            `${name} ${bone.name}: ${peaks[i].toFixed(2)}°/s > ${limit}°/s`,
          );
      }
      if (loop) {
        if (baseAction) baseAction.time = 0;
        mixer.update(0);
        for (const [i, bone] of bones.entries()) {
          const seam = MathUtils.radToDeg(
            start[i].angleTo(current.copy(bone.quaternion).normalize()),
          );
          if (seam > blenderMotionLimits.loopSeamDeg)
            failures.push(`${name} ${bone.name}: seam ${seam.toFixed(2)}°`);
        }
      }
      mixer.stopAllAction();
      mixer.uncacheClip(clip);
    }
    expect(failures).toEqual([]);
  } finally {
    vi.unstubAllGlobals();
  }
}, 20_000);
