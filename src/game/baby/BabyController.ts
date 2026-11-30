import {
  AnimationClip,
  AnimationMixer,
  Bone,
  Euler,
  LoopOnce,
  LoopRepeat,
  Matrix4,
  Mesh,
  Quaternion,
  Vector3,
  type AnimationAction,
  type Object3D,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { CHARACTER } from '../../config/character';
import { derive, type BabyState } from '../../core/babyState';
import {
  activeReaction,
  chooseIdle,
  isLoop,
  nextBlinkAt,
  nextIdleAt,
  sampleBlink,
  sampleReaction,
  startReaction,
  type AnimationLayer,
  type AnimState,
  type Reaction,
  type Zone,
} from '../../core/animState';
import { smoothLook, targetLook } from '../../core/lookAt';
import { stepSpring, volumeScale } from '../../core/spring';
import { createCharacterEvents, type ReactionPath } from './characterEvents';

const { blendMs, breath, fallback, grasp, look, reactions, spring, stroke } =
  CHARACTER;
const secondsPerMs = 0.001;
const sides = ['L', 'R'] as const;
type Contact = { zone: Zone; point: Vector3 | null };
type BonePose = { bone: Bone; rotation: Quaternion; scale: Vector3 };

export class BabyController {
  readonly events = createCharacterEvents();
  private readonly mixer: AnimationMixer;
  private readonly clips: Map<string, AnimationClip>;
  private readonly bones = new Map<string, BonePose>();
  private readonly morphTargets = new Map<
    string,
    { weights: number[]; index: number }[]
  >();
  private readonly previousMorphs = new Set<string>();
  private readonly morphs = new Map<string, number>();
  private readonly head: Bone;
  private readonly basis = new Quaternion();
  private readonly eyeBases = new Map<string, Quaternion>();
  private readonly worldRotation = new Quaternion();
  private readonly offset = new Quaternion();
  private readonly euler = new Euler(0, 0, 0, 'YXZ');
  private readonly localPoint = new Vector3();
  private readonly fading = new Map<AnimationAction, number>();
  private action: AnimationAction | null = null;
  private clipState: AnimState | null = null;
  private idleAt: number;
  private blinkAt: number;
  private secondBlink = false;
  private state: AnimState | null = null;
  private squash = { value: 0, velocity: 0 };
  private jiggle = { value: 0, velocity: 0 };
  private hair = { value: 0, velocity: 0 };
  private tilt = { value: 0, velocity: 0 };
  private tiltTarget = 0;
  private gaze = { yaw: 0, pitch: 0 };

  constructor(
    asset: GLTF,
    now: number,
    private readonly rng = Math.random,
    pose = 'pose_bassinet',
  ) {
    this.clips = new Map(asset.animations.map((clip) => [clip.name, clip]));
    asset.scene.traverse((node) => {
      if (node instanceof Bone)
        this.bones.set(node.name, {
          bone: node,
          rotation: node.quaternion.clone(),
          scale: node.scale.clone(),
        });
      if (node instanceof Mesh && node.morphTargetInfluences) {
        for (const [name, index] of Object.entries(
          node.morphTargetDictionary ?? {},
        )) {
          const targets = this.morphTargets.get(name) ?? [];
          targets.push({ weights: node.morphTargetInfluences, index });
          this.morphTargets.set(name, targets);
        }
      }
    });
    const head = this.bones.get('head')?.bone;
    if (!head) throw new Error('Baby requires a head bone');
    this.head = head;
    this.configureGaze(asset.scene);
    const poseClip = this.clips.get(pose);
    if (poseClip) {
      const poseMixer = new AnimationMixer(asset.scene);
      poseMixer.clipAction(poseClip).play();
      poseMixer.update(0);
    }

    for (const { bone, rotation, scale } of this.bones.values()) {
      rotation.copy(bone.quaternion);
      scale.copy(bone.scale);
    }
    this.mixer = new AnimationMixer(asset.scene);
    this.blinkAt = nextBlinkAt(now, rng);
    this.idleAt = nextIdleAt(now, rng);
  }

  get reaction(): Reaction | null {
    return this.state?.key ?? null;
  }

  get reactionPath(): ReactionPath | null {
    return this.state
      ? this.clips.has(this.state.key)
        ? 'clip'
        : 'procedural'
      : null;
  }

  react(
    key: Reaction,
    now: number,
    contact?: Contact,
    priority?: number,
  ): boolean {
    const next = startReaction(this.state, key, now, contact?.zone, priority);
    if (next === this.state) return false;
    this.state = next;
    const point = contact?.point;
    const path = this.reactionPath;
    if (!path) return false;
    this.events.emit('reactionStarted', {
      key,
      path,
      zone: contact?.zone ?? null,
      point: point ? [point.x, point.y, point.z] : null,
      time: now,
    });
    if (
      contact &&
      (key === 'laugh' || key === 'giggle' || key === 'kick') &&
      CHARACTER.hapticMs > 0
    )
      globalThis.navigator?.vibrate?.(CHARACTER.hapticMs);
    return true;
  }

  stroke(now: number, contact: Contact, directionX: number): boolean {
    const continuing = activeReaction(this.state, now)?.key === 'pet';
    if (!continuing && !this.react('pet', now, contact)) return false;
    if (directionX) this.tiltTarget = -Math.sign(directionX) * stroke.tilt;
    if (continuing && this.state)
      this.state.endsAt = Math.max(this.state.endsAt, now + stroke.lingerMs);
    return true;
  }

  headPoint(out: Vector3): Vector3 {
    return this.head.localToWorld(out.applyQuaternion(this.basis));
  }

  gazeOrigin(out: Vector3): Vector3 {
    return this.headPoint(out.set(0, look.headCenter, 0));
  }

  update(
    deltaMs: number,
    now: number,
    stats: BabyState,
    gazePoint: Vector3,
    followingFinger: boolean,
  ): void {
    this.state = activeReaction(this.state, now);
    const needs = derive(stats);
    const need = stats.asleep
      ? 'sleep'
      : needs.sick
        ? 'sick'
        : needs.hungry
          ? 'hungry'
          : null;
    if (
      this.state?.priority === reactions.sleep.priority &&
      this.state.key !== need
    )
      this.state = null;
    if (need && (!this.state || this.state.priority < reactions[need].priority))
      this.react(need, now);
    if (!this.state && now >= this.idleAt) {
      const key = chooseIdle(stats.energy, this.rng);
      this.react(key, now, undefined, reactions.look_around.priority);
      this.idleAt = nextIdleAt(now, this.rng);
    }

    // Restore the mixer pose before advancing. Additive offsets must never
    // accumulate on bones that have no authored animation tracks.
    for (const { bone, rotation, scale } of this.bones.values()) {
      bone.quaternion.copy(rotation);
      bone.scale.copy(scale);
    }
    this.updateClip(deltaMs);
    for (const { bone, rotation, scale } of this.bones.values()) {
      rotation.copy(bone.quaternion);
      scale.copy(bone.scale);
    }

    const layers = sampleReaction(this.state, now);
    const seconds = deltaMs * secondsPerMs;
    const elapsed = now - (this.state?.startedAt ?? now);
    const impulse =
      this.state && elapsed < spring.anticipationMs
        ? -reactions[this.state.key].squash
        : 0;
    this.squash = stepSpring(this.squash, impulse, seconds, spring);
    this.jiggle = stepSpring(
      this.jiggle,
      this.squash.value * spring.headRecoil,
      seconds,
      spring,
    );
    this.hair = stepSpring(
      this.hair,
      this.jiggle.value * spring.hairRecoil,
      seconds,
      spring,
    );
    this.tilt = stepSpring(
      this.tilt,
      this.reaction === 'pet' ? this.tiltTarget : 0,
      seconds,
      spring,
    );

    const period = stats.asleep ? breath.sleepPeriodMs : breath.periodMs;
    const breathing = breath.depth * Math.sin((2 * Math.PI * now) / period);
    this.scale('head', this.squash.value * spring.headShare);
    const torso = this.bones.has('chest') ? 'chest' : 'spine';
    this.scale(torso, this.squash.value * spring.chestShare - breathing);
    this.bones.get(torso)?.bone.rotateX(this.jiggle.value * spring.chestRecoil);
    this.bones.get('hair_tuft')?.bone.rotateX(this.hair.value);

    this.applyGaze(gazePoint, deltaMs, followingFinger, layers);
    this.rotateInBasis(
      this.head,
      this.basis,
      this.jiggle.value,
      0,
      this.tilt.value,
    );
    this.morphs.clear();
    for (const layer of layers) this.applyLayer(layer);

    const blink = sampleBlink(this.blinkAt, now, this.rng, this.secondBlink);
    this.blinkAt = blink.startedAt;
    this.secondBlink = blink.second;
    const splitBlink =
      this.morphTargets.has('blink_L') && this.morphTargets.has('blink_R');
    const closure = Math.max(this.morphs.get('blink') ?? 0, blink.weight);
    if (splitBlink) this.morphs.delete('blink');
    for (const name of splitBlink ? ['blink_L', 'blink_R'] : ['blink']) {
      if (this.morphTargets.has(name)) this.morphs.set(name, closure);
    }
    this.applyMorphs();
  }

  private applyMorphs() {
    for (const name of this.previousMorphs) {
      for (const { weights, index } of this.morphTargets.get(name) ?? [])
        weights[index] = 0;
    }
    this.previousMorphs.clear();
    const active = [...this.morphs].filter(([, weight]) => weight > 0);
    if (active.length > CHARACTER.maxActiveMorphs)
      active.sort((a, b) => b[1] - a[1]);
    for (const [name, weight] of active.slice(0, CHARACTER.maxActiveMorphs)) {
      for (const target of this.morphTargets.get(name) ?? []) {
        target.weights[target.index] = Math.min(1, weight);
        this.previousMorphs.add(name);
      }
    }
  }

  private updateClip(deltaMs: number) {
    this.mixer.update(deltaMs * secondsPerMs);
    for (const [action, end] of this.fading) {
      if (this.mixer.time < end) continue;
      this.fading.delete(action);
      this.mixer.uncacheAction(action.getClip());
    }

    const clip =
      this.clips.get(this.state?.key ?? '') ?? this.clips.get('idle');
    const previous = this.action;
    const restarting =
      clip && this.state !== this.clipState && clip.name === this.state?.key;
    this.clipState = this.state;
    if (previous?.getClip().name === clip?.name && !restarting) return;

    const duration = blendMs * secondsPerMs;
    const action = clip
      ? this.mixer.clipAction(
          new AnimationClip(
            clip.name,
            clip.duration,
            clip.tracks,
            clip.blendMode,
          ),
        )
      : null;
    if (action && clip) {
      const repeat =
        clip.name === 'idle' || (this.state !== null && isLoop(this.state.key));
      action.setLoop(repeat ? LoopRepeat : LoopOnce, repeat ? Infinity : 1);
      if (!repeat && this.state)
        action.setDuration(reactions[this.state.key].durationMs * secondsPerMs);
      action.clampWhenFinished = true;
      action.play();
    }

    if (
      previous &&
      action &&
      this.fading.size === 0 &&
      previous.getEffectiveWeight() >= 1
    ) {
      previous.crossFadeTo(action, duration, false);
      this.fading.set(previous, this.mixer.time + duration);
    } else {
      // Preserve the current weights if a touch interrupts an unfinished fade.
      // Giving every outgoing action the same release keeps the mix continuous.
      if (previous) this.fading.set(previous, 0);
      for (const outgoing of this.fading.keys()) {
        outgoing
          .setEffectiveWeight(outgoing.getEffectiveWeight())
          .fadeOut(duration);
        this.fading.set(outgoing, this.mixer.time + duration);
      }
      if (action && (this.fading.size || clip?.name !== 'idle'))
        action.fadeIn(duration);
    }
    this.action = action;
    this.mixer.update(0);
  }

  private configureGaze(root: Object3D) {
    // The newborn lies face up in model space. Convert crown and face axes
    // into each bone's bind space so gaze is independent of Blender bone roll.
    const rootRotation = root.getWorldQuaternion(new Quaternion());
    const inverseHead = this.head.getWorldQuaternion(new Quaternion()).invert();
    const headFrame = inverseHead.multiply(rootRotation);
    const right = new Vector3(1, 0, 0).applyQuaternion(headFrame);
    const up = new Vector3(0, 0, -1).applyQuaternion(headFrame);
    const forward = new Vector3(0, 1, 0).applyQuaternion(headFrame);
    this.basis.setFromRotationMatrix(
      new Matrix4().makeBasis(right, up, forward),
    );
    for (const side of sides) {
      const eye = this.bones.get('eye_' + side)?.bone;
      if (eye)
        this.eyeBases.set(
          eye.name,
          eye
            .getWorldQuaternion(new Quaternion())
            .invert()
            .multiply(this.head.getWorldQuaternion(new Quaternion()))
            .multiply(this.basis),
        );
    }
  }

  private applyGaze(
    point: Vector3,
    deltaMs: number,
    finger: boolean,
    layers: AnimationLayer[],
  ) {
    this.head
      .getWorldQuaternion(this.worldRotation)
      .multiply(this.basis)
      .invert();
    this.gazeOrigin(this.localPoint);
    this.localPoint.sub(point).negate().applyQuaternion(this.worldRotation);
    const { x, y, z } = this.localPoint;
    const glance = finger
      ? 0
      : (layers.find(({ key }) => key === 'look_around')?.motion ?? 0);
    const desired = targetLook([
      x + glance * look.glanceYaw * Math.abs(z),
      y + glance * look.glancePitch * Math.abs(z),
      z,
    ]);
    this.gaze = smoothLook(this.gaze, desired, deltaMs);
    const share = this.eyeBases.size ? look.headShare : 1;
    this.rotateInBasis(
      this.head,
      this.basis,
      -this.gaze.pitch * share,
      this.gaze.yaw * share,
    );
    for (const [name, basis] of this.eyeBases) {
      const eye = this.bones.get(name)?.bone;
      if (eye)
        this.rotateInBasis(
          eye,
          basis,
          -this.gaze.pitch * (1 - share),
          this.gaze.yaw * (1 - share),
        );
    }
  }

  private rotateInBasis(
    bone: Bone,
    basis: Quaternion,
    pitch: number,
    yaw: number,
    roll = 0,
  ) {
    this.euler.set(pitch, yaw, roll);
    this.offset.setFromEuler(this.euler).premultiply(basis);
    // Quaternion inversion for a unit quaternion is conjugation.
    basis.conjugate();
    bone.quaternion.multiply(this.offset.multiply(basis));
    basis.conjugate();
  }

  private scale(name: string, stretch: number) {
    const scale = this.bones.get(name)?.bone.scale;
    if (!scale) return;
    const [x, y, z] = volumeScale(stretch);
    scale.set(scale.x * x, scale.y * y, scale.z * z);
  }

  private morph(
    name: string,
    weight: number,
    alternative = name,
    fallbackWeight = weight,
  ) {
    const present = this.morphTargets.has(name);
    const key = present ? name : alternative;
    const value = present ? weight : fallbackWeight;
    if (value > 0 && this.morphTargets.has(key))
      this.morphs.set(key, (this.morphs.get(key) ?? 0) + value);
  }

  private applyLayer({ key, zone, strength, motion }: AnimationLayer) {
    const clip = this.clips.has(key);
    const move = clip ? 0 : motion;
    const angle = clip ? 0 : reactions[key].angle * strength;
    const side = zone?.endsWith('_L') ? 'L' : 'R';
    const sign = side === 'L' ? 1 : -1;
    const pitch = (value: number) =>
      this.rotateInBasis(this.head, this.basis, value, 0);
    const yaw = (value: number) =>
      this.rotateInBasis(this.head, this.basis, 0, value);
    const bend = (name: string, value: number) =>
      this.bones.get(name)?.bone.rotateX(value);
    switch (key) {
      case 'laugh':
      case 'giggle':
        this.morph('smile_open', strength, 'smile');
        this.morph(
          'eyes_happy',
          strength,
          'blink',
          strength * fallback.happyBlink,
        );
        pitch(move);
        if (key === 'giggle' && (zone === 'chest' || zone === 'belly')) {
          bend('spine', angle + move);
          for (const leg of sides) bend('thigh_' + leg, -angle - move);
        }
        if (zone === 'cheek_L' || zone === 'cheek_R') {
          const squish = Math.min(
            1,
            Math.max(0, -this.squash.value * spring.cheekGain),
          );
          this.morph(
            'cheek_squish_' + side,
            Math.max(strength * strength, squish),
          );
          this.rotateInBasis(
            this.head,
            this.basis,
            0,
            0,
            sign * spring.cheekRoll * Math.max(strength, squish),
          );
        }
        break;
      case 'grasp': {
        this.morph('smile', strength);
        const finger = 'finger_' + side;
        bend(
          'hand_' + side,
          angle * (this.bones.has(finger) ? grasp.wristShare : 1),
        );
        bend(finger, angle);
        bend('thumb_' + side, angle * grasp.thumbShare);
        break;
      }
      case 'kick':
        this.morph('smile', strength);
        for (const leg of zone ? [side] : sides) {
          bend('thigh_' + leg, -angle + move);
          bend('shin_' + leg, angle - move);
        }
        break;
      case 'wave_arms':
        this.morph('smile', strength);
        for (const arm of sides) {
          bend('upperarm_' + arm, arm === 'L' ? move : -move);
          bend('forearm_' + arm, angle);
        }
        break;
      case 'refuse':
        this.morph('pout', strength, 'cry', strength * fallback.poutCry);
        yaw(move);
        break;
      case 'cry':
        this.morph('cry', strength);
        this.morph('brows_sad', strength);
        bend('chest', move);
        pitch(move);
        break;
      case 'pet':
        if (this.morphTargets.has('eyes_happy'))
          this.morph('eyes_happy', strength);
        else this.morph('eyes_closed', strength, 'blink');
        this.morph('smile', strength);
        pitch(move);
        break;
      case 'soothe':
        this.morph(
          'eyes_sleepy',
          strength,
          'blink',
          strength * fallback.sleepyBlink,
        );
        yaw(move);
        break;
      case 'sleep':
      case 'yawn':
      case 'sleep_stir':
        this.morph('eyes_closed', strength, 'blink');
        if (key === 'yawn') {
          this.morph('mouth_open', strength);
          if (!this.morphTargets.has('mouth_open'))
            bend('jaw', strength * fallback.mouth);
        }
        pitch(move);
        break;
      case 'look_around':
        break;
      case 'hungry':
      case 'eat':
        this.morph('mouth_suck', strength);
        bend('jaw', move);
        break;
      case 'sick':
        this.morph('brows_sad', strength, 'cry', strength * fallback.poutCry);
        pitch(move);
        break;
      case 'bath':
        this.morph('smile', strength);
        bend('upperarm_L', move);
        bend('upperarm_R', -move);
        break;
    }
  }
}
