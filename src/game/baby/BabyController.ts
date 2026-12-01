import {
  AnimationMixer,
  Bone,
  LoopOnce,
  MathUtils,
  Mesh,
  Quaternion,
  Vector3,
  type AnimationAction,
  type AnimationClip,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { RENDER } from '../../config/render';
import {
  nextBlinkAt,
  sampleBlink,
  sampleReaction,
  startReaction,
} from '../../core/animState';

type Expression = Readonly<Record<string, number>>;
const faces = {
  idle: { smile: 0.22 },
  laugh: { smile_open: 0.9, eyes_happy: 0.8 },
  giggle: { smile_open: 0.65, eyes_happy: 0.75 },
  kick: { smile_open: 0.65 },
  cry: { cry: 1, brows_sad: 0.85 },
  pet: { eyes_closed: 1, smile: 0.65 },
  yawn: { mouth_open: 0.95, eyes_closed: 0.9 },
  refuse: { pout: 0.8, brows_sad: 0.3 },
  pose_bassinet: { eyes_closed: 1 },
  sleep: { eyes_closed: 1 },
  sleep_stir: { eyes_closed: 1 },
} satisfies Record<string, Expression>;

type AwakeReaction =
  | 'laugh'
  | 'giggle'
  | 'cry'
  | 'kick'
  | 'wave_arms'
  | 'look_around'
  | 'yawn'
  | 'refuse';
export type BabyReaction = AwakeReaction | 'pet' | 'sleep_stir';
type Side = 'L' | 'R';

const { blendMs, reactions } = RENDER.babyAnimation;
const reopenMs = 750;
const stirMs = 900;
const right = new Vector3(1, 0, 0);
const up = new Vector3(0, 1, 0);

function mirrorPet(clip: AnimationClip) {
  const mirrored = clip.clone();
  mirrored.name = 'pet_right';
  for (const track of mirrored.tracks) {
    // These centerline bones share the rig's left/right reflection plane.
    if (!/^(head|neck|chest)\.quaternion$/.test(track.name)) continue;
    for (let i = 0; i < track.values.length; i += 4) {
      track.values[i + 1] *= -1;
      track.values[i + 2] *= -1;
    }
  }
  return mirrored;
}

export class BabyController {
  private readonly mixer: AnimationMixer;
  private readonly actions = new Map<string, AnimationAction>();
  private action?: AnimationAction;
  private readonly head: Bone;
  private readonly eyes: Bone[];
  private readonly layers: {
    bone: Bone;
    rotation: Quaternion;
    scale: Vector3;
  }[];
  private readonly weights: number[];
  private readonly indices: Record<string, number>;
  private readonly direction = new Vector3();
  private readonly inverseRotation = new Quaternion();
  private readonly pitchRotation = new Quaternion();
  private readonly desiredGaze = new Quaternion();
  private readonly headGaze = new Quaternion();
  private readonly eyeGaze = [new Quaternion(), new Quaternion()];
  private blinkAt: number;
  private activity: {
    key: BabyReaction;
    start: number;
    end: number;
    side?: Side;
  } | null = null;
  private cheek: { side: Side; start: number } | null = null;
  private fallback: ReturnType<typeof startReaction> = null;
  private asleep = false;

  constructor(
    asset: GLTF,
    now: number,
    private readonly rng = Math.random,
  ) {
    const bone = (name: string) => {
      const node = asset.scene.getObjectByName(name);
      if (!(node instanceof Bone))
        throw new Error(`Baby requires bone ${name}`);
      return node;
    };
    const face = asset.scene.getObjectByName('char_baby_boy_newborn_body');
    if (
      !(face instanceof Mesh) ||
      !face.morphTargetInfluences ||
      !face.morphTargetDictionary
    )
      throw new Error('Baby requires face morphs');

    this.head = bone('head');
    this.eyes = [bone('eye_L'), bone('eye_R')];
    this.layers = [this.head, ...this.eyes].map((bone) => ({
      bone,
      rotation: bone.quaternion.clone(),
      scale: bone.scale.clone(),
    }));
    this.weights = face.morphTargetInfluences;
    this.indices = face.morphTargetDictionary;
    this.blinkAt = nextBlinkAt(now, rng);
    this.mixer = new AnimationMixer(asset.scene);
    for (const clip of asset.animations) {
      this.actions.set(clip.name, this.mixer.clipAction(clip));
      if (clip.name === 'pet')
        this.actions.set('pet_right', this.mixer.clipAction(mirrorPet(clip)));
    }
    this.setAsleep(false, now);
  }

  get reaction(): BabyReaction | null {
    return this.activity?.key ?? null;
  }

  private play(name: string, fadeMs: number = blendMs, once = false) {
    const next = this.actions.get(name);
    if (!next) return;
    if (this.action !== next) {
      if (fadeMs) this.action?.fadeOut(fadeMs / 1000);
      else this.action?.stop();
    }
    next.reset().setEffectiveWeight(1);
    if (once) {
      next.setLoop(LoopOnce, 1);
      next.clampWhenFinished = true;
    }
    if (fadeMs && this.action !== next) next.fadeIn(fadeMs / 1000);
    next.play();
    this.action = next;
  }

  private playBase(fadeMs: number) {
    const pose = this.asleep ? 'pose_bassinet' : 'pose_bouncer';
    const loop = this.asleep ? 'sleep' : 'idle';
    this.play(this.actions.has(loop) ? loop : pose, fadeMs);
  }

  setAsleep(asleep: boolean, now: number) {
    this.asleep = asleep;
    this.activity = this.cheek = this.fallback = null;
    this.mixer.stopAllAction();
    this.action = undefined;
    this.headGaze.identity();
    for (const gaze of this.eyeGaze) gaze.identity();
    this.blinkAt = nextBlinkAt(now, this.rng);
    this.playBase(0);
    this.update(0, now);
  }

  react(key: AwakeReaction, now: number) {
    if (this.asleep || (this.activeCry(now) && key !== 'cry')) return;
    const clip = this.actions.get(key)?.getClip();
    const fallback = key === 'laugh' || key === 'giggle' || key === 'cry';
    this.fallback =
      !clip && fallback ? startReaction(this.fallback, key, now) : null;
    const duration = clip
      ? clip.duration * 1000
      : fallback
        ? reactions[key].durationMs
        : 1200;
    this.activity = { key, start: now, end: now + duration };
    if (clip) this.play(key, blendMs, true);
    else this.playBase(blendMs);
  }

  pet(side: Side, now: number) {
    if (this.asleep || this.activeCry(now)) return;
    if (this.activity?.key === 'pet' && this.activity.end === Infinity) return;
    this.activity = { key: 'pet', start: now, end: Infinity, side };
    this.fallback = null;
    const clip = side === 'R' ? 'pet_right' : 'pet';
    if (this.actions.has(clip)) this.play(clip);
    else this.playBase(blendMs);
  }

  releasePet(now: number) {
    if (this.activity?.key === 'pet' && this.activity.end === Infinity)
      this.activity.end = now + reopenMs;
  }

  tapCheek(side: Side, now: number) {
    this.cheek = { side, start: now };
  }

  stir(now: number) {
    if (!this.asleep) return;
    const clip = this.actions.get('sleep_stir')?.getClip();
    this.activity = {
      key: 'sleep_stir',
      start: now,
      end: now + (clip ? clip.duration * 1000 : stirMs),
    };
    if (clip) this.play('sleep_stir', blendMs, true);
  }

  private activeCry(now: number) {
    return this.activity?.key === 'cry' && now < this.activity.end;
  }

  private aim(
    bone: Bone,
    target: Vector3,
    rotation: Quaternion,
    fraction: number,
  ) {
    bone.getWorldPosition(this.direction);
    bone.getWorldQuaternion(this.inverseRotation).invert();
    this.direction
      .subVectors(target, this.direction)
      .applyQuaternion(this.inverseRotation);
    const { x, y, z } = this.direction;
    const yaw = MathUtils.clamp(Math.atan2(x, z), -0.61, 0.61) * fraction;
    const pitch =
      -MathUtils.clamp(Math.atan2(y, Math.hypot(x, z)), -0.35, 0.35) * fraction;
    rotation.setFromAxisAngle(up, yaw);
    this.pitchRotation.setFromAxisAngle(right, pitch);
    rotation.multiply(this.pitchRotation);
  }

  private updateGaze(target: Vector3 | undefined, dt: number, closed: boolean) {
    const blend = 1 - Math.exp(-dt / 0.075);
    const aimAt = target && !this.asleep && !closed ? target : undefined;
    for (const [index, bone] of [this.head, ...this.eyes].entries()) {
      const gaze = index === 0 ? this.headGaze : this.eyeGaze[index - 1];
      if (aimAt) {
        // Eye bone rest axes differ from the face's axes. Aim in the head frame,
        // then convert the offset into each eye's animated local frame.
        this.aim(this.head, aimAt, this.desiredGaze, index === 0 ? 0.65 : 0.8);
        if (index !== 0) {
          this.inverseRotation.copy(bone.quaternion).invert();
          this.desiredGaze
            .premultiply(this.inverseRotation)
            .multiply(bone.quaternion);
        }
      } else this.desiredGaze.identity();
      gaze.slerp(this.desiredGaze, blend);
      bone.quaternion.multiply(gaze);
    }
  }

  update(deltaMs: number, now: number, gazeTarget?: Vector3) {
    const dt = deltaMs / 1000;
    if (this.activity && now >= this.activity.end) {
      if (this.activity.key !== 'sleep_stir' || this.actions.has('sleep_stir'))
        this.playBase(blendMs);
      this.activity = this.fallback = null;
    }

    // Restore the previous mixer pose before sampling, then apply the runtime layers.
    for (const { bone, rotation, scale } of this.layers) {
      bone.quaternion.copy(rotation);
      bone.scale.copy(scale);
    }
    this.mixer.update(dt);
    for (const { bone, rotation, scale } of this.layers) {
      rotation.copy(bone.quaternion);
      scale.copy(bone.scale);
    }

    const activity = this.activity;
    const key = activity?.key ?? (this.asleep ? 'sleep' : 'idle');
    const expression: Expression =
      key in faces ? faces[key as keyof typeof faces] : faces.idle;
    let amount = activity
      ? MathUtils.smoothstep(now - activity.start, 0, blendMs)
      : 1;
    if (activity && key !== 'sleep_stir')
      amount *= MathUtils.smoothstep(
        activity.end - now,
        0,
        key === 'pet' ? reopenMs : blendMs,
      );
    if (this.asleep) amount = 1;
    const blink = sampleBlink(this.blinkAt, now, this.rng);
    this.blinkAt = blink.startedAt;

    const cheek = this.cheek;
    const cheekAge = cheek ? Math.max(0, now - cheek.start) : Infinity;
    const press = cheekAge < 240 ? Math.sin((Math.PI * cheekAge) / 240) : 0;
    if (cheekAge >= 240) this.cheek = null;

    const fallback = sampleReaction(this.fallback, now).pose;
    this.head.rotateX(fallback.angle);
    if (key === 'pet' && activity && !this.actions.has('pet'))
      this.head.rotateZ((activity.side === 'R' ? 1 : -1) * amount * 0.12);
    if (key === 'sleep_stir' && activity && !this.actions.has(key)) {
      const progress = MathUtils.clamp((now - activity.start) / stirMs, 0, 1);
      this.head.rotateX(
        0.11 * Math.sin(2 * Math.PI * progress) * Math.sin(Math.PI * progress),
      );
    }
    if (press)
      this.head.scale.multiplyScalar(
        1 - 0.04 * Math.sin(cheekAge / 22) * press,
      );

    const closed = (expression.eyes_closed ?? 0) * amount;
    this.updateGaze(
      gazeTarget,
      dt,
      closed > 0.4 || key === 'pet' || key === 'look_around',
    );
    const morphBlend =
      this.asleep || deltaMs === 0 ? 1 : 1 - Math.exp(-dt / 0.045);
    for (const [name, index] of Object.entries(this.indices)) {
      const neutral = name === 'smile' && !this.asleep ? faces.idle.smile : 0;
      let weight = MathUtils.lerp(neutral, expression[name] ?? 0, amount);
      if (name === 'blink') weight = key === 'idle' ? blink.weight : 0;
      if (cheek && name === `cheek_squish_${cheek.side}`) weight = press;
      this.weights[index] = MathUtils.lerp(
        this.weights[index],
        weight,
        morphBlend,
      );
    }
  }
}
