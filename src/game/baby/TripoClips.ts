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
import { bassinetArmKeyRanges, clipFades } from '../../config/clipSets';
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
  fullBody?: boolean;
};
const armTrack = /^[LR]_(Clavicle|Upperarm|Forearm|Hand)\.quaternion$/;
const digitTrack = /^[LR]_(Thumb|Index|Mid|Ring|Pinky)[123]\.quaternion$/;

export function prepareBassinetClip(source: AnimationClip) {
  const range = bassinetArmKeyRanges[source.name];
  if (!range) return source;
  const clip = source.clone();
  const [first, last] = range;
  for (const track of clip.tracks) {
    if (!/^L_(Upperarm|Forearm|Hand)\.quaternion$/.test(track.name)) continue;
    const { times } = track;
    const size = track.getValueSize();
    const keep = (time: number) => {
      const frame = Math.round(time * CHARACTER.tripo.fps);
      return (
        time === times[0] ||
        time === times[times.length - 1] ||
        frame < first ||
        frame > last
      );
    };
    // Let the quaternion interpolant bridge the baked flip between intact keys.
    track.times = times.filter(keep);
    track.values = track.values.filter((_, index) =>
      keep(times[Math.floor(index / size)]),
    );
  }
  return clip;
}

export class TripoClips {
  private readonly mixer: AnimationMixer;
  private idle?: AnimationAction;
  private bottleBase?: AnimationAction;
  private base?: AnimationClip;
  private idleLocked = false;
  private transitionStartedAt?: number;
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
  };
  private readonly outgoing = new Map<
    AnimationAction,
    { until: number; duration: number; weight: number; spec: Overlay }
  >();
  private readonly replays = new Set<AnimationAction>();
  readonly hasIdle: boolean;
  constructor(
    root: Object3D,
    private readonly clips: Map<string, AnimationClip>,
    private readonly rng = Math.random,
    private readonly externalClip?: (name: string) => AnimationClip | undefined,
  ) {
    this.mixer = new AnimationMixer(root);
    this.mixer.addEventListener('loop', ({ action }) => {
      if (
        this.idleLocked ||
        this.transitionStartedAt !== undefined ||
        (this.active?.spec.fullBody &&
          this.active.action.getEffectiveWeight() > 0) ||
        this.bottleBase?.isScheduled() ||
        action !== this.idle ||
        this.pool.length < 2
      )
        return;
      const current = action.getClip().name;
      const name = nextIdleClip(this.pool, current, this.baseLoops, this.rng);
      this.baseLoops = name === this.pool[0] ? this.baseLoops + 1 : 0;
      if (name !== current)
        this.transition(this.findClip(name)!, idleBlend.fadeSeconds);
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
    return this.idle?.isScheduled() ? this.idle.getClip().name : null;
  }
  get clipTime() {
    return this.idle?.isScheduled() ? this.idle.time : null;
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
    const clip = this.findClip(name);
    if (!clip) return;
    this.idleLocked = true;
    this.replaceIdle(clip);
  }
  setBase(clip: AnimationClip, pool?: readonly string[]) {
    this.stop();
    this.selectPool(clip, pool);
    this.startIdle(this.idleLocked && this.idle ? this.idle.getClip() : clip);
  }
  private replaceIdle(clip: AnimationClip) {
    this.transitionStartedAt = undefined;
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
  playTransition(
    clip: AnimationClip,
    target: AnimationClip,
    now: number,
    pool?: readonly string[],
  ) {
    this.selectPool(target, pool);
    if (this.idleLocked) return;
    this.transition(clip, clipFades.bassinetSeconds);
    const action = this.idle!;
    action.setLoop(LoopOnce, 1);
    action.paused = true;
    action.time = 0;
    this.transitionStartedAt = now;
    if (this.active)
      this.active.fadeMs = Math.min(
        this.active.fadeMs,
        clipFades.bassinetSeconds * 1000,
      );
  }
  private findClip(name: string) {
    return this.clips.get(name) ?? this.externalClip?.(name);
  }
  private selectPool(clip: AnimationClip, pool = idlePools[clip.name] ?? []) {
    this.base = clip;
    this.pool = pool.filter((name) => this.findClip(name));
    this.baseLoops = 1;
  }
  private transition(clip: AnimationClip, duration: number) {
    if (!this.idle || !this.idle.isScheduled()) {
      this.startIdle(clip);
      return;
    }
    const to = this.mixer.clipAction(clip);
    if (this.idle === to) return;
    const outgoing = new Set([
      ...(this.blend?.from.map(([action]) => action) ?? []),
      this.idle,
    ]);
    outgoing.delete(to);
    if (!to.isScheduled()) to.reset().setEffectiveWeight(0).play();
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
    this.transitionStartedAt = undefined;
    this.blend = undefined;
    this.mixer.stopAllAction();
    this.active = undefined;
    this.outgoing.clear();
    for (const action of this.replays) this.mixer.uncacheClip(action.getClip());
    this.replays.clear();
    this.fingers.forEach((prop) => (prop.visible = false));
  }
  update(delta: number, now: number, overlay?: Overlay) {
    if (this.transitionStartedAt !== undefined && this.idle) {
      const elapsed = Math.max(0, (now - this.transitionStartedAt) / 1000);
      const duration = this.idle.getClip().duration;
      this.idle.time = Math.min(elapsed, duration);
      if (elapsed >= duration) {
        this.replaceIdle(this.base!);
        // The terminal pose matches the next idle at frame zero.
        delta = Math.min(delta, elapsed - duration);
      } else {
        overlay = undefined;
      }
    }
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
        const { action, fadeMs, spec } = this.active;
        this.outgoing.set(action, {
          until: now + fadeMs,
          duration: fadeMs,
          weight: action.getEffectiveWeight(),
          spec,
        });
      }
      this.active = undefined;
      if (overlay) {
        const { name, loop, fullBody } = overlay;
        let clip = fullBody
          ? this.externalClip?.(name)
          : this.overlays.get(name);
        const source =
          !fullBody && name.startsWith('react_')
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
            fadeMs: fullBody
              ? clipFades.fullBodyReactionMs
              : loop
                ? reactionClips.fadeMs
                : CHARACTER.tripo.crossfadeMs,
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
      const { name, startedAt, endsAt, loop, fullBody } = overlay;
      const { action, fadeMs } = this.active;
      const elapsed = Math.max(0, now - startedAt);
      const duration = action.getClip().duration;
      const end = fullBody
        ? Math.min(endsAt, startedAt + duration * 1000)
        : endsAt;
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
        Math.max(0, Math.min(1, elapsed / fadeMs, (end - now) / fadeMs)),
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
    const fullBody: AnimationAction[] = [];
    const collect = (action: AnimationAction, spec: Overlay) => {
      if (spec.fullBody) fullBody.push(action);
      else if (spec.name === 'react_bottle')
        bottleWeight += action.getEffectiveWeight();
    };
    if (this.active) collect(this.active.action, this.active.spec);
    for (const [action, { spec }] of this.outgoing) collect(action, spec);

    // The palms and mouth meet at the authored highchair reference. Keep the
    // running idle underneath and blend out its motion while the bottle is held.
    if (bottleWeight > 0 && !this.bottleBase) {
      const base = this.clips.get('highchair_idle');
      if (base) this.bottleBase = this.mixer.clipAction(base.clone());
    }
    if (this.bottleBase && bottleWeight > 0) {
      this.bottleBase.paused = true;
      this.bottleBase.setEffectiveWeight(Math.min(1, bottleWeight)).play();
      fullBody.push(this.bottleBase);
    } else {
      if (this.bottleBase?.isScheduled()) this.bottleBase.stop();
    }
    const weight = fullBody.reduce(
      (total, action) => total + action.getEffectiveWeight(),
      0,
    );
    if (!this.idle || weight === 0) {
      this.mixer.update(delta);
      return;
    }
    const base = [
      this.idle,
      ...(this.blend?.from.map(([action]) => action) ?? []),
    ];
    const weights = base.map((action) => action.getEffectiveWeight());
    base.forEach((action, i) =>
      action.setEffectiveWeight(weights[i] * Math.max(0, 1 - weight)),
    );
    const overrides = fullBody.map((action) => action.getEffectiveWeight());
    if (weight > 1)
      fullBody.forEach((action, i) =>
        action.setEffectiveWeight(overrides[i] / weight),
      );
    this.mixer.update(delta);
    // Restore nominal weights for the next base transition.
    base.forEach((action, i) => action.setEffectiveWeight(weights[i]));
    if (weight > 1)
      fullBody.forEach((action, i) => action.setEffectiveWeight(overrides[i]));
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
