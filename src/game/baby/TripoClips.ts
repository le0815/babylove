import { idlePools, idleBlend } from '../../config/idlePools';
import { nextIdleClip } from '../../core/idlePool';
import {
  AnimationClip,
  AnimationMixer,
  AnimationUtils,
  LoopOnce,
  type AnimationAction,
  type Object3D,
} from 'three';
import { CHARACTER } from '../../config/character';

export type TripoGesture = 'wave_arms' | 'grasp' | 'grasp_L' | 'grasp_R';
const fade = CHARACTER.tripo.crossfadeMs / 1000;
const armTrack = /^[LR]_(Clavicle|Upperarm|Forearm|Hand)\.quaternion$/;
const digitTrack = /^[LR]_(Thumb|Index|Mid|Ring|Pinky)[123]\.quaternion$/;

// The export bakes the entire skeleton into each take. Use only the authored
// arm/digit deltas so an open-hand or standing reference never replaces the seat.
export class TripoClips {
  private readonly mixer: AnimationMixer;
  private idle?: AnimationAction;
  private base?: AnimationClip;
  private idleLocked = false;
  private blend?: {
    from: [AnimationAction, number][];
    elapsed: number;
    duration: number;
  };
  private pool: readonly string[] = [];
  private baseLoops = 1;
  private readonly overlays = new Map<TripoGesture, AnimationAction>();
  private readonly fingers: Object3D[];
  private active?: AnimationAction;
  private startedAt?: number;
  readonly hasIdle: boolean;
  constructor(
    root: Object3D,
    private readonly clips: Map<string, AnimationClip>,
    private readonly rng = Math.random,
  ) {
    this.mixer = new AnimationMixer(root);
    this.mixer.addEventListener('loop', ({ action }) => {
      if (this.idleLocked || action !== this.idle || this.pool.length < 2)
        return;
      const current = action.getClip().name;
      const name = nextIdleClip(this.pool, current, this.baseLoops, this.rng);
      this.baseLoops = name === this.pool[0] ? this.baseLoops + 1 : 0;
      if (name !== current)
        this.transition(this.clips.get(name)!, idleBlend.fadeSeconds);
    });
    this.fingers = ['L', 'R'].map((s) =>
      root.getObjectByName('player_finger_' + s)!,
    );
    const idle = clips.get('idle_bounce');
    this.base = idle;
    this.hasIdle = !!idle;
    if (idle) this.idle = this.mixer.clipAction(idle);
    for (const key of ['wave_arms', 'grasp', 'grasp_L', 'grasp_R'] as const) {
      const wave = key === 'wave_arms';
      const src = clips.get(wave ? key : 'grasp');
      if (!src) continue;
      const tracks = src.tracks
        .filter(
          ({ name }) =>
            (armTrack.test(name) || (!wave && digitTrack.test(name))) &&
            ((key !== 'grasp_L' && key !== 'grasp_R') ||
              name[0] === key.at(-1)),
        )
        .map((track) => track.clone());
      const overlay = new AnimationClip(key, src.duration, tracks);
      AnimationUtils.makeClipAdditive(overlay, 0, src);
      this.overlays.set(
        key,
        this.mixer.clipAction(overlay).setLoop(LoopOnce, 1),
      );
    }
  }
  get idleClip() {
    return this.idle?.isRunning() ? this.idle.getClip().name : null;
  }
  get clipTime() {
    return this.idle?.isRunning() ? this.idle.time : null;
  }
  playIdle(name: string | null) {
    if (name === null) {
      if (!this.idleLocked) return;
      this.idleLocked = false;
      this.baseLoops = this.idleClip === this.pool[0] ? 1 : 0;
      if (this.idleClip && this.pool.includes(this.idleClip)) return;
      if (this.base) this.replaceIdle(this.base);
      else {
        this.idle?.stop();
        this.idle = undefined;
      }
      return;
    }
    const clip = this.clips.get(name);
    if (!clip) return;
    this.idleLocked = true;
    this.replaceIdle(clip);
  }
  setBase(clip: AnimationClip) {
    this.stop();
    this.selectPool(clip);
    this.startIdle(this.idleLocked && this.idle ? this.idle.getClip() : clip);
  }
  private replaceIdle(clip: AnimationClip) {
    for (const [action] of this.blend?.from ?? []) action.stop();
    this.blend = undefined;
    this.idle?.stop();
    this.startIdle(clip);
  }
  private startIdle(clip: AnimationClip) {
    this.idle = this.mixer
      .clipAction(clip)
      .reset()
      .setEffectiveWeight(1)
      .play();
    this.mixer.update(0);
  }
  blendBase(clip: AnimationClip, duration: number) {
    this.selectPool(clip);
    if (!this.idleLocked) this.transition(clip, duration);
  }
  private selectPool(clip: AnimationClip) {
    this.base = clip;
    this.pool = (idlePools[clip.name] ?? []).filter((name) =>
      this.clips.has(name),
    );
    this.baseLoops = 1;
  }
  private transition(clip: AnimationClip, duration: number) {
    const to = this.mixer.clipAction(clip);
    if (!this.idle || this.idle === to) return;
    const outgoing = new Set([
      ...(this.blend?.from.map(([action]) => action) ?? []),
      this.idle,
    ]);
    outgoing.delete(to);
    if (!to.isRunning()) to.reset().setEffectiveWeight(0).play();
    this.blend = {
      from: Array.from(outgoing, (action) => [
        action,
        action.getEffectiveWeight(),
      ]),
      elapsed: 0,
      duration,
    };
    this.idle = to;
  }
  stop() {
    this.blend = undefined;
    this.mixer.stopAllAction();
    this.active = undefined;
    this.startedAt = undefined;
    this.fingers.forEach((prop) => (prop.visible = false));
  }
  update(delta: number, now: number, key?: TripoGesture, start?: number) {
    if (this.blend && this.idle) {
      const blend = this.blend;
      blend.elapsed += delta;
      const remaining = Math.max(0, 1 - blend.elapsed / blend.duration);
      let weight = 1;
      for (const [from, initial] of blend.from) {
        from.setEffectiveWeight(initial * remaining);
        weight -= initial * remaining;
        if (!remaining) from.stop();
      }
      this.idle.setEffectiveWeight(weight);
      if (!remaining) this.blend = undefined;
    }
    this.idle?.play();
    const next = key && this.overlays.get(key);
    if (next !== this.active || (next && start !== this.startedAt)) {
      if (this.active)
        this.active
          .setEffectiveWeight(this.active.getEffectiveWeight())
          .fadeOut(fade);
      if (next) {
        next.reset().setEffectiveWeight(1).fadeIn(fade).play();
        next.clampWhenFinished = true;
      }
      this.active = next;
      this.startedAt = start;
    }
    if (next && start !== undefined)
      next.time = Math.max(0, (now - start) / 1000 - delta);
    this.mixer.update(delta);
    this.fingers.forEach(
      (prop, i) =>
        (prop.visible = !!next && key === (i === 0 ? 'grasp_L' : 'grasp_R')),
    );
  }
  seek(
    baseTime: number,
    key: TripoGesture | undefined,
    time: number,
    weight: number,
  ) {
    if (this.idle) {
      this.idle.play();
      this.idle.time = baseTime % this.idle.getClip().duration;
    }
    for (const [name, action] of this.overlays) {
      if (name !== key) {
        action.stop();
        continue;
      }
      action.play().setEffectiveWeight(weight);
      action.time = time;
    }
    this.mixer.update(0);
    const applied = !!key && this.overlays.has(key);
    this.fingers.forEach((prop) => (prop.visible = applied && key === 'grasp'));
    return applied;
  }
}
