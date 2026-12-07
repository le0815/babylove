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
import { reactionClips } from '../../config/reactionClips';

export type TripoGesture = 'wave_arms' | 'grasp' | 'grasp_L' | 'grasp_R';
// Held exports were already made relative to their frozen base. An empty
// reference sets additive blending without subtracting their posed first frame.
const identityReference = new AnimationClip('identity', 0, []);

type Overlay = {
  name: string;
  startedAt: number;
  endsAt: number;
  loop?: boolean;
};
const armTrack = /^[LR]_(Clavicle|Upperarm|Forearm|Hand)\.quaternion$/;
const digitTrack = /^[LR]_(Thumb|Index|Mid|Ring|Pinky)[123]\.quaternion$/;

export class TripoClips {
  private readonly mixer: AnimationMixer;
  private idle?: AnimationAction;
  private bottleBase?: AnimationAction;
  private base?: AnimationClip;
  private idleLocked = false;
  private blend?: {
    from: [AnimationAction, number][];
    elapsed: number;
    duration: number;
  };
  private pool: readonly string[] = [];
  private baseLoops = 1;
  private readonly overlays = new Map<string, AnimationClip>();
  private readonly fingers: Object3D[];
  private active?: {
    spec: Overlay;
    action: AnimationAction;
    fadeMs: number;
    weight: number;
  };
  private readonly outgoing = new Map<
    AnimationAction,
    { until: number; duration: number; weight: number }
  >();
  private readonly replays = new Set<AnimationAction>();
  readonly hasIdle: boolean;
  constructor(
    root: Object3D,
    private readonly clips: Map<string, AnimationClip>,
    private readonly rng = Math.random,
  ) {
    this.mixer = new AnimationMixer(root);
    this.mixer.addEventListener('loop', ({ action }) => {
      if (
        this.idleLocked ||
        this.bottleBase?.isScheduled() ||
        action !== this.idle ||
        this.pool.length < 2
      )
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
    // Older gesture takes use only arm/digit deltas from their reference pose.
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
      this.overlays.set(key, overlay);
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
    this.outgoing.clear();
    for (const action of this.replays) this.mixer.uncacheClip(action.getClip());
    this.replays.clear();
    this.fingers.forEach((prop) => (prop.visible = false));
  }
  update(delta: number, now: number, overlay?: Overlay) {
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
    if (
      overlay?.name !== this.active?.spec.name ||
      overlay?.startedAt !== this.active?.spec.startedAt
    ) {
      if (this.active) {
        const { action, fadeMs } = this.active;
        this.outgoing.set(action, {
          until: now + fadeMs,
          duration: fadeMs,
          weight: action.getEffectiveWeight(),
        });
      }
      this.active = undefined;
      if (overlay) {
        const { name, loop } = overlay;
        let clip = this.overlays.get(name);
        const source = name.startsWith('react_')
          ? this.clips.get(name)
          : undefined;
        if (!clip && source) {
          clip = source.clone();
          AnimationUtils.makeClipAdditive(
            clip,
            0,
            loop ? identityReference : clip,
          );
          this.overlays.set(name, clip);
        }
        if (clip) {
          let action = this.mixer.clipAction(clip);
          // A new tap can restart the same clip before its old instance fades.
          if (this.outgoing.has(action)) {
            action = this.mixer.clipAction(clip.clone());
            this.replays.add(action);
          }
          action.reset().setLoop(LoopOnce, 1).play();
          this.active = {
            spec: overlay,
            action,
            fadeMs: loop ? reactionClips.fadeMs : CHARACTER.tripo.crossfadeMs,
            weight: reactionClips.weight[name] ?? 1,
          };
        }
      }
    }
    for (const [action, { until, duration, weight }] of this.outgoing) {
      if (now >= until || weight === 0) {
        action.stop();
        if (this.replays.delete(action))
          this.mixer.uncacheClip(action.getClip());
        this.outgoing.delete(action);
      } else {
        action.setEffectiveWeight((weight * (until - now)) / duration);
      }
    }
    if (overlay && this.active) {
      const { name, startedAt, endsAt, loop } = overlay;
      const { action, fadeMs, weight } = this.active;
      const elapsed = Math.max(0, now - startedAt);
      const duration = action.getClip().duration;
      const seconds = elapsed / 1000;
      action.paused = true;
      action.time = loop
        ? seconds % duration
        : Math.min(
            duration,
            name.startsWith('react_')
              ? (duration * elapsed) / (endsAt - startedAt)
              : seconds,
          );
      action.setEffectiveWeight(
        weight *
          Math.max(0, Math.min(1, elapsed / fadeMs, (endsAt - now) / fadeMs)),
      );
    }
    this.updateMixer(delta);
    this.fingers.forEach(
      (prop, i) =>
        (prop.visible =
          !!this.active && overlay?.name === (i === 0 ? 'grasp_L' : 'grasp_R')),
    );
  }
  private updateMixer(delta: number) {
    let bottleWeight = 0;
    if (this.active?.spec.name === 'react_bottle')
      bottleWeight = this.active.action.getEffectiveWeight();
    for (const action of this.outgoing.keys())
      if (action.getClip().name === 'react_bottle')
        bottleWeight += action.getEffectiveWeight();

    // The palms and mouth meet at the authored highchair reference. Keep the
    // running idle underneath and blend out its motion while the bottle is held.
    if (bottleWeight > 0 && !this.bottleBase) {
      const base = this.clips.get('highchair_idle');
      if (base) this.bottleBase = this.mixer.clipAction(base.clone());
    }
    if (!this.bottleBase || !this.idle || bottleWeight <= 0) {
      if (this.bottleBase?.isScheduled()) this.bottleBase.stop();
      this.mixer.update(delta);
      return;
    }
    bottleWeight = Math.min(1, bottleWeight);
    this.bottleBase.paused = true;
    this.bottleBase.setEffectiveWeight(bottleWeight).play();
    const idleWeight = this.idle.getEffectiveWeight();
    const remaining = 1 - bottleWeight;
    this.idle.setEffectiveWeight(idleWeight * remaining);
    for (const [action] of this.blend?.from ?? [])
      action.setEffectiveWeight(action.getEffectiveWeight() * remaining);
    this.mixer.update(delta);
    // Restore nominal weights for the next base transition.
    this.idle.setEffectiveWeight(idleWeight);
    if (this.blend) {
      const weight = Math.max(0, 1 - this.blend.elapsed / this.blend.duration);
      for (const [action, initial] of this.blend.from)
        action.setEffectiveWeight(initial * weight);
    }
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
    for (const [name, clip] of this.overlays) {
      const action = this.mixer.clipAction(clip).setLoop(LoopOnce, 1);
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
