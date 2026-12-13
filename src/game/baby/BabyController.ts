import {
  AnimationClip,
  AnimationMixer,
  Bone,
  Euler,
  LoopOnce,
  LoopRepeat,
  Matrix4,
  MathUtils,
  Mesh,
  Quaternion,
  Vector3,
  type AnimationAction,
  type Object3D,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { digits as tripoDigits, tripoRig } from '../../config/rigTripo';
import {
  sanitizeAnimationClip,
  TripoClips,
  type TripoGesture,
} from './TripoClips';
import { changingView, screens } from '../../config/screens';
import { bassinetClips } from '../../config/clipSets';
import { reactionClips, type ReactionPose } from '../../config/reactionClips';
import { resolveReactionClip } from '../../core/reactionClip';
import { attachTripoFingers, prepareTripoPose } from './TripoPose';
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
import {
  createSecondary3dState,
  stepSecondary3d,
  triggerSecondaryImpulse,
} from '../../core/secondaryMotion';
import { createCharacterEvents, type ReactionPath } from './characterEvents';
import type { MeshyClips } from './MeshyClips';

const { blendMs, breath, fallback, grasp, look, reactions, spring, stroke } =
  CHARACTER;
const secondsPerMs = 0.001;
const sides = ['L', 'R'] as const;
const fingers = ['index', 'middle', 'ring', 'pinky'] as const;

type Contact = { zone: Zone; point: Vector3 | null };
type BonePose = { bone: Bone; rotation: Quaternion; scale: Vector3 };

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
  private readonly isTripo: boolean;
  private readonly tripo?: ReturnType<typeof prepareTripoPose>;
  private readonly tripoClips?: TripoClips;
  private readonly legRest = new Map<Bone, Quaternion>();
  triangleCount = 0;
  get boneCount() {
    return this.bones.size;
  }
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
  private readonly headPose: BonePose;
  private readonly basis = new Quaternion();
  private readonly boneBases = new Map<string, Quaternion>();
  private readonly fingerCurls: { bone: Bone; axis: Vector3; rad: number }[] =
    [];
  private readonly eyeBases = new Map<string, Quaternion>();
  private readonly worldRotation = new Quaternion();
  private readonly offset = new Quaternion();
  private readonly euler = new Euler(0, 0, 0, 'YXZ');
  private readonly localPoint = new Vector3();
  private readonly fading = new Map<AnimationAction, number>();
  private asleep = false;
  private poseOnly = false;
  private reactionPose: ReactionPose = 'stand';
  private authoredReaction?: {
    name: string;
    loop: boolean;
    fullBody?: boolean;
  };
  readonly canHoldBottle: boolean;
  private useRestLegs?: boolean;
  private petClip = 'pet';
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
  private petAwaySince: number | undefined;
  private gaze = { yaw: 0, pitch: 0 };
  private secondary3d = createSecondary3dState();
  private petDirection = 0;

  constructor(
    asset: GLTF,
    now: number,
    private readonly rng = Math.random,
    private readonly pose = 'pose_bouncer',
    private meshy?: MeshyClips,
  ) {
    this.clips = new Map(
      asset.animations.map((clip) => [clip.name, sanitizeAnimationClip(clip)]),
    );
    const isTripo = !!asset.scene.getObjectByName(tripoRig.hips);
    this.isTripo = isTripo;
    this.canHoldBottle = !!asset.scene.getObjectByName('bottle_grip');
    const graspClip = this.clips.get('grasp');
    if (graspClip && !isTripo) {
      for (const side of sides) {
        const opposite = side === 'L' ? 'R' : 'L';
        const oppositeArm = new RegExp(
          `^(shoulder|upperarm|forearm|hand|finger(?:_[a-z]+)?|thumb(?:_tip)?)_${opposite}\\.`,
        );
        const tracks = graspClip.tracks.filter(
          ({ name }) => !oppositeArm.test(name),
        );
        const key = `grasp_${side}`;
        this.clips.set(
          key,
          new AnimationClip(
            key,
            graspClip.duration,
            tracks,
            graspClip.blendMode,
          ),
        );
      }
    }
    const pet = this.clips.get('pet');
    if (pet) this.clips.set('pet_right', mirrorPet(pet));
    const roles = new Map(
      Object.entries(tripoRig).map(([role, name]) => [name, role]),
    );
    asset.scene.traverse((node) => {
      if (node instanceof Bone)
        this.bones.set((isTripo && roles.get(node.name)) || node.name, {
          bone: node,
          rotation: node.quaternion.clone(),
          scale: node.scale.clone(),
        });
      if (node instanceof Mesh && node.visible)
        this.triangleCount +=
          (node.geometry.index?.count ??
            node.geometry.attributes.position?.count ??
            0) / 3;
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
    const head = this.bones.get('head');
    if (!head) throw new Error('Baby requires a head bone');
    this.headPose = head;
    this.head = head.bone;
    if (isTripo) {
      for (const side of sides)
        for (const role of ['thigh', 'shin', 'foot']) {
          const joint = this.bones.get(role + '_' + side)!.bone;
          this.legRest.set(joint, joint.quaternion.clone());
        }
      attachTripoFingers(asset.scene);
      if (
        ['wave_arms', 'grasp', 'idle_bounce'].some(
          (key) => !this.clips.has(key),
        )
      )
        this.tripo = prepareTripoPose((role) => this.bones.get(role)!.bone);
    }
    if (isTripo && asset.animations.length)
      this.tripoClips = new TripoClips(
        asset.scene,
        this.clips,
        this.rng,
        (name) => this.meshy?.get(name),
      );
    this.configureGaze(asset.scene);
    const poseClip = this.clips.get(pose);
    if (poseClip) {
      const poseMixer = new AnimationMixer(asset.scene);
      poseMixer.clipAction(poseClip).play();
      poseMixer.update(0);
    }

    this.capturePose();
    this.mixer = new AnimationMixer(asset.scene);
    this.blinkAt = nextBlinkAt(now, rng);
    this.idleAt = nextIdleAt(now, rng);
    this.updateClip(0);
    if (this.tripoClips) this.capturePose();
    this.morph('smile', 0.22);
    this.applyMorphs();
  }

  setMeshyClips(meshy: MeshyClips) {
    this.meshy = meshy;
  }

  get petting(): boolean {
    return this.state?.key === 'pet' && this.state.endsAt === Infinity;
  }

  get reaction(): Reaction | null {
    return this.state?.key ?? null;
  }

  get faceReaction(): Readonly<AnimState> | null {
    return this.state;
  }

  get reactionClip(): string | null {
    if (!this.state) return null;
    if (this.authoredReaction) return this.authoredReaction.name;
    const { key, zone } = this.state;
    if (!this.isTripo) return this.clips.has(key) ? key : null;
    const lying = this.reactionPose === 'lie' || this.reactionPose === 'sleep';
    if (key === 'grasp' && this.clips.has(key)) {
      const side = zone === 'hand_L' ? 'grasp_L' : 'grasp_R';
      return lying ? side + '_lie' : side;
    }
    if (key === 'wave_arms') {
      if (lying) {
        const giggle = resolveReactionClip(
          'giggle',
          this.reactionPose,
          this.clips,
        );
        if (giggle) return giggle.name;
      }
      return this.clips.has(key) ? key : null;
    }
    return null;
  }

  get reactionPath(): ReactionPath | null {
    if (!this.state) return null;
    if (this.reactionClip) return 'clip';
    return this.isTripo && reactionClips.keys[this.state.key]
      ? 'particles'
      : 'procedural';
  }

  get idleClip() {
    return this.tripoClips?.idleClip ?? null;
  }

  get clipTime() {
    return this.tripoClips?.clipTime ?? null;
  }

  playIdle(name: string | null) {
    this.tripoClips?.playIdle(name);
  }

  setScreenClip(
    name: string,
    asleep: boolean,
    now: number,
    restLegs: boolean,
    reactionPose = this.reactionPose,
  ) {
    this.reactionPose = reactionPose;
    this.poseOnly =
      !!this.tripoClips &&
      [
        screens.kitchen.clip,
        screens.bathroom.clip,
        changingView.clip,
        screens.sleep.clip,
        screens.sleep.asleepClip,
      ].some((pose) => pose === name);
    this.useRestLegs = restLegs;
    const pool = this.meshy?.idlePool(name);
    this.resetPose(asleep, now, this.baseClip(name, pool), pool);
  }

  private baseClip(name: string, pool?: readonly string[]) {
    const external = pool?.[0];
    return (
      (external ? this.meshy?.get(external) : undefined) ?? this.clips.get(name)
    );
  }

  setLampClip(name: string, asleep: boolean, now: number, animate = true) {
    const pool = this.meshy?.idlePool(name);
    const clip = this.baseClip(name, pool);
    const role = asleep ? 'fall' : 'wake';
    const transition =
      this.meshy?.bassinet(role) ?? this.clips.get(bassinetClips[role]);
    if (clip && this.tripoClips && this.poseOnly && animate && transition) {
      this.asleep = asleep;
      this.state = null;
      this.authoredReaction = undefined;
      if (asleep) this.react('sleep', now);
      this.tripoClips.playTransition(transition, clip, now, pool);
      return transition.duration / secondsPerMs;
    }
    if (clip && this.tripoClips) this.setScreenClip(name, asleep, now, false);
    else this.setAsleep(asleep, now);
    return null;
  }

  drinkBottle(now: number, durationMs: number) {
    this.react('eat', now, undefined, reactions.cry.priority, durationMs);
  }

  setAsleep(asleep: boolean, now: number) {
    if (this.asleep !== asleep) this.resetPose(asleep, now);
  }

  private resetPose(
    asleep: boolean,
    now: number,
    clip?: AnimationClip,
    pool?: readonly string[],
  ) {
    this.asleep = asleep;
    for (const { bone, rotation, scale } of this.bones.values()) {
      bone.quaternion.copy(rotation);
      bone.scale.copy(scale);
    }
    // Let the old action restore its bindings before sampling the new clip.
    if (clip && this.tripoClips) this.tripoClips.setBase(clip, pool);
    else this.tripoClips?.stop();
    this.mixer.uncacheRoot(this.mixer.getRoot());
    this.fading.clear();
    this.action = this.clipState = this.state = null;
    this.authoredReaction = undefined;
    this.gaze = { yaw: 0, pitch: 0 };
    this.secondary3d = createSecondary3dState();
    this.petDirection = 0;
    this.squash =
      this.jiggle =
      this.hair =
      this.tilt =
        { value: 0, velocity: 0 };
    this.tiltTarget = 0;
    this.petAwaySince = undefined;
    this.blinkAt = nextBlinkAt(now, this.rng);
    this.secondBlink = false;
    this.idleAt = nextIdleAt(now, this.rng);
    if (asleep) this.react('sleep', now);
    this.updateClip(0, true);
    this.capturePose();
    this.morphs.clear();
    if (asleep) this.morph('eyes_closed', 1, 'blink');
    else this.morph('smile', 0.22);
    this.applyMorphs();
  }

  releasePet(now: number) {
    this.petAwaySince = undefined;
    if (this.petting && this.state)
      this.state.endsAt = now + reactions.pet.durationMs;
  }

  trackPetContact(now: number, touching: boolean) {
    if (!this.petting) return;
    if (
      this.petAwaySince !== undefined &&
      now - this.petAwaySince > stroke.leaveGraceMs
    ) {
      this.releasePet(this.petAwaySince + stroke.leaveGraceMs);
    } else if (touching) {
      this.petAwaySince = undefined;
    } else {
      this.petAwaySince ??= now;
    }
  }

  react(
    key: Reaction,
    now: number,
    contact?: Contact,
    priority?: number,
    bottleMs?: number,
  ): boolean {
    const next = startReaction(this.state, key, now, contact?.zone, priority);
    if (next === this.state) return false;
    this.state = next;
    this.petAwaySince = undefined;
    if (this.isTripo) {
      this.secondary3d = triggerSecondaryImpulse(
        this.secondary3d,
        contact?.zone,
        key,
        now,
        CHARACTER.secondary3d,
      );
    }
    if (key === 'pet') {
      const rightCheek = contact?.zone === 'cheek_R';
      const cheek = contact?.zone === 'cheek_L' || rightCheek;
      const rightSide = cheek
        ? rightCheek
        : contact?.point &&
          this.head
            .worldToLocal(this.localPoint.copy(contact.point))
            .applyQuaternion(this.offset.copy(this.basis).invert()).x < 0;
      this.petClip =
        rightSide && this.clips.has('pet_right') ? 'pet_right' : 'pet';
    }
    this.authoredReaction = this.tripoClips
      ? (this.meshy?.reaction(key, this.reactionPose, bottleMs !== undefined) ??
        resolveReactionClip(
          key,
          this.reactionPose,
          this.clips,
          bottleMs !== undefined,
          contact?.zone,
        ))
      : undefined;
    const clip = this.authoredReaction?.fullBody
      ? this.meshy?.get(this.authoredReaction.name)
      : this.clips.get(this.authoredReaction?.name ?? key);
    if (next && clip) {
      next.authored = true;
      if (this.authoredReaction && bottleMs !== undefined)
        next.endsAt = now + bottleMs;
      else if (!isLoop(key)) next.endsAt = now + clip.duration / secondsPerMs;
    }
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
    return true;
  }

  stroke(now: number, contact: Contact, directionX: number): boolean {
    this.trackPetContact(now, true);
    const continuing = activeReaction(this.state, now)?.key === 'pet';
    if (!continuing && !this.react('pet', now, contact)) return false;
    if (!this.state) return false;
    if (directionX) {
      this.tiltTarget = -Math.sign(directionX) * stroke.tilt;
      this.petDirection = Math.sign(directionX);
    }
    this.state.endsAt = Infinity;
    return true;
  }

  headPoint(out: Vector3): Vector3 {
    return this.head.localToWorld(out.applyQuaternion(this.basis));
  }

  gazeOrigin(out: Vector3): Vector3 {
    // Use the mixer pose so last frame's gaze doesn't move the pointer plane.
    out
      .set(0, look.headCenter, 0)
      .applyQuaternion(this.basis)
      .multiply(this.headPose.scale)
      .applyQuaternion(this.headPose.rotation)
      .add(this.head.position);
    return this.head.parent?.localToWorld(out) ?? out;
  }

  update(
    deltaMs: number,
    now: number,
    stats: BabyState,
    gazePoint: Vector3,
    followingFinger: boolean,
    asleep = stats.asleep,
  ): void {
    if (this.poseOnly) {
      this.state = activeReaction(this.state, now);
      if (this.asleep && !this.state) this.react('sleep', now);
      for (const { bone, rotation } of this.bones.values())
        bone.quaternion.copy(rotation);
      this.updateClip(deltaMs, false, now);
      this.capturePose();
      this.morphs.clear();
      const layers = sampleReaction(this.state, now);
      for (const layer of layers) this.applyLayer(layer);
      this.applyGaze(gazePoint, deltaMs, followingFinger, layers, now);
      this.applyMorphs();
      return;
    }
    this.setAsleep(asleep, now);
    this.state = activeReaction(this.state, now);
    const needs = derive(stats);
    const need = asleep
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
    this.updateClip(deltaMs, false, now);
    this.capturePose();

    const layers = sampleReaction(this.state, now);
    if (!this.isTripo) this.applySprings(deltaMs, now, stats);
    this.morphs.clear();
    if (this.useRestLegs ?? this.asleep)
      for (const [joint, rest] of this.legRest) joint.quaternion.copy(rest);
    for (const layer of layers) this.applyLayer(layer);

    if (this.asleep) this.morph('eyes_closed', 1, 'blink');
    else if (!this.morphs.has('smile')) this.morph('smile', 0.22);
    this.applyGaze(gazePoint, deltaMs, followingFinger, layers, now);

    const blink = sampleBlink(this.blinkAt, now, this.rng, this.secondBlink);
    this.blinkAt = blink.startedAt;
    this.secondBlink = blink.second;
    const splitBlink =
      this.morphTargets.has('blink_L') && this.morphTargets.has('blink_R');
    const closure = Math.max(
      this.morphs.get('blink') ?? 0,
      this.asleep || (this.morphs.get('eyes_closed') ?? 0) > 0.4
        ? 0
        : blink.weight,
    );
    if (splitBlink) this.morphs.delete('blink');
    for (const name of splitBlink ? ['blink_L', 'blink_R'] : ['blink']) {
      if (this.morphTargets.has(name)) this.morphs.set(name, closure);
    }
    this.applyMorphs();
  }

  private applySprings(deltaMs: number, now: number, stats: BabyState) {
    const seconds = deltaMs * secondsPerMs;
    const elapsed = now - (this.state?.startedAt ?? now);
    const impulse =
      this.state && elapsed < spring.anticipationMs
        ? -reactions[this.state.key].squash
        : 0;
    const period = stats.asleep ? breath.sleepPeriodMs : breath.periodMs;
    const breathing = breath.depth * Math.sin((2 * Math.PI * now) / period);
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

    this.scale('head', this.squash.value * spring.headShare);
    const torso = this.bones.has('chest') ? 'chest' : 'spine';
    this.scale(torso, this.squash.value * spring.chestShare - breathing);
    this.bones.get(torso)?.bone.rotateX(this.jiggle.value * spring.chestRecoil);
    this.bones.get('hair_tuft')?.bone.rotateX(this.hair.value);

    this.rotateInBasis(
      this.head,
      this.basis,
      this.jiggle.value,
      0,
      this.tilt.value,
    );
  }

  // Absolute sampling for repeatable review captures, including out-of-order seeks.
  reviewPose({
    now,
    wave,
    grip,
    lookPhase,
    sway,
    key,
    clipTime,
    weight,
  }: {
    now: number;
    wave: number;
    grip: number;
    lookPhase: number;
    sway: number;
    key?: TripoGesture;
    clipTime: number;
    weight: number;
  }) {
    for (const { bone, rotation, scale } of this.bones.values()) {
      bone.quaternion.copy(rotation);
      bone.scale.copy(scale);
    }
    const applied = this.tripoClips?.seek(now / 1000, key, clipTime, weight);
    if (this.tripoClips) this.capturePose();
    if (!applied && (!this.tripoClips?.hasIdle || wave || grip))
      this.tripo?.(wave, grip, undefined, sway);

    const breathing =
      (this.tripoClips?.hasIdle ? 0 : breath.depth) *
      Math.sin((2 * Math.PI * now) / breath.periodMs);
    // Sample the spring with a fixed interval so a seek has no frame history.
    const bounce = stepSpring(
      { value: 0, velocity: 0 },
      breathing,
      spring.maxSeconds,
      spring,
    ).value;
    this.scale('head', bounce * spring.headShare);
    this.scale('chest', bounce * spring.chestShare - breathing);
    this.rotateInBasis(
      this.head,
      this.basis,
      Math.abs(lookPhase) * MathUtils.degToRad(CHARACTER.tripo.nod),
      lookPhase * MathUtils.degToRad(CHARACTER.tripo.yaw),
    );
  }

  private capturePose() {
    for (const { bone, rotation, scale } of this.bones.values()) {
      rotation.copy(bone.quaternion);
      scale.copy(bone.scale);
    }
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

  private updateClip(deltaMs: number, immediate = false, now = 0) {
    if (this.tripoClips) {
      const state = this.state;
      const name = this.reactionClip;
      this.tripoClips.update(
        deltaMs * secondsPerMs,
        now,
        state && name
          ? {
              name,
              startedAt: state.startedAt,
              endsAt: state.endsAt,
              loop: this.authoredReaction?.loop,
              fullBody: this.authoredReaction?.fullBody,
              hold: state.key === 'pet' && this.authoredReaction?.fullBody,
            }
          : undefined,
      );
      return;
    }
    this.mixer.update(deltaMs * secondsPerMs);
    for (const [action, end] of this.fading) {
      if (this.mixer.time < end) continue;
      this.fading.delete(action);
      this.mixer.uncacheAction(action.getClip());
    }

    let key: string | undefined = this.state?.key;
    if (key === 'pet') key = this.petClip;
    if (key === 'grasp')
      key = this.state?.zone === 'hand_L' ? 'grasp_L' : 'grasp_R';
    const base = this.asleep ? 'sleep' : 'idle';
    const clip =
      this.clips.get(key ?? '') ??
      this.clips.get(base) ??
      this.clips.get(this.asleep ? 'pose_bassinet' : this.pose);
    const previous = this.action;
    const restarting =
      clip &&
      this.state !== this.clipState &&
      clip.name === key &&
      (this.state?.key !== 'sleep' || this.clipState?.key === 'sleep');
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
        clip.name === base ||
        (clip.name === key && this.state !== null && isLoop(this.state.key));
      action.setLoop(repeat ? LoopRepeat : LoopOnce, repeat ? Infinity : 1);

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
      if (action && !immediate && (this.fading.size || clip?.name !== base))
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
    if (this.tripo || this.tripoClips) {
      this.basis.copy(headFrame);
      for (const role of [
        'spine',
        'chest',
        'head',
        'shoulder_L',
        'shoulder_R',
        'upperarm_L',
        'upperarm_R',
        'forearm_L',
        'forearm_R',
      ]) {
        const bone = this.bones.get(role)?.bone;
        if (!bone) continue;
        this.boneBases.set(
          role,
          bone
            .getWorldQuaternion(new Quaternion())
            .invert()
            .multiply(rootRotation),
        );
      }
      const worldPos = (b: Bone) => b.getWorldPosition(new Vector3());
      const worldDir = (a: Bone, b: Bone) =>
        worldPos(b).sub(worldPos(a)).normalize();
      for (const side of sides) {
        const mid1 = this.bones.get(`finger_middle1_${side}`)?.bone;
        const mid2 = this.bones.get(`finger_middle2_${side}`)?.bone;
        const idx1 = this.bones.get(`finger_index1_${side}`)?.bone;
        const pnk1 = this.bones.get(`finger_pinky1_${side}`)?.bone;
        const th1 = this.bones.get(`finger_thumb1_${side}`)?.bone;
        const th3 = this.bones.get(`finger_thumb3_${side}`)?.bone;
        if (!mid1 || !mid2 || !idx1 || !pnk1 || !th1 || !th3) continue;
        const across = worldDir(idx1, pnk1);
        const normal = worldDir(mid1, mid2).cross(across).normalize();
        if (normal.dot(worldDir(th1, th3)) < 0) normal.negate();
        for (const digit of tripoDigits) {
          const thumb = digit === 'thumb';
          const first = this.bones.get(`finger_${digit}1_${side}`)?.bone;
          const second = this.bones.get(`finger_${digit}2_${side}`)?.bone;
          if (!first || !second) continue;
          const curlWorld = worldDir(first, second)
            .cross(thumb ? worldDir(first, mid1) : normal)
            .normalize();
          for (const j of [1, 2, 3] as const) {
            const joint = this.bones.get(`finger_${digit}${j}_${side}`)?.bone;
            if (!joint) continue;
            const localAxis = curlWorld
              .clone()
              .applyQuaternion(
                joint.getWorldQuaternion(new Quaternion()).invert(),
              )
              .normalize();
            const deg = (thumb ? CHARACTER.tripo.thumb : CHARACTER.tripo.curl)[
              j - 1
            ];
            this.fingerCurls.push({
              bone: joint,
              axis: localAxis,
              rad: MathUtils.degToRad(deg),
            });
          }
        }
      }
      return;
    }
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
    now = 0,
  ) {
    const resting =
      this.asleep ||
      (this.isTripo ? !finger : this.petting) ||
      (this.reaction !== 'pet' &&
        (this.morphs.get('eyes_closed') ?? 0) > 0.4) ||
      (!finger &&
        this.reaction === 'look_around' &&
        this.reactionPath === 'clip');
    let desired = { yaw: 0, pitch: 0 };
    if (!resting) {
      // Follow the torso pose so pet/head turns can't move the gaze target axes.
      const chest = this.bones.get('chest')?.bone;
      const chestBasis = this.boneBases.get('chest');
      const frame = chest && chestBasis ? chest : this.head;
      frame
        .getWorldQuaternion(this.worldRotation)
        .multiply(chestBasis ?? this.basis)
        .invert();
      this.gazeOrigin(this.localPoint);
      this.localPoint.sub(point).negate().applyQuaternion(this.worldRotation);
      const { x, y, z } = this.localPoint;
      if (finger) {
        desired = targetLook(
          [x * look.pointerGain, y * look.pointerGain, 1],
          this.isTripo ? look.tripo : look,
        );
      } else {
        const glance =
          layers.find(({ key }) => key === 'look_around')?.motion ?? 0;
        desired = targetLook([
          x + glance * look.glanceYaw * Math.abs(z),
          y + glance * look.glancePitch * Math.abs(z),
          z,
        ]);
      }
    }
    this.gaze = smoothLook(this.gaze, desired, deltaMs, finger && !resting);
    if (this.isTripo && this.boneBases.size > 0) {
      const stepped = stepSecondary3d(
        this.secondary3d,
        deltaMs,
        now,
        this.gaze,
        this.asleep,
        this.reaction,
        this.petDirection,
        CHARACTER.secondary3d,
        this.tripoClips?.hasCryArms,
      );
      this.secondary3d = stepped.state;
      const {
        spine,
        chest,
        head,
        shoulderL,
        shoulderR,
        cryArmL,
        cryArmR,
        cryForearmL,
        cryForearmR,
        fistCurl,
      } = stepped.pose;
      const applyRole = (
        role: string,
        pitch: number,
        yaw: number,
        roll: number,
      ) => {
        const entry = this.bones.get(role);
        const basis = this.boneBases.get(role);
        if (entry && basis)
          this.rotateInBasis(entry.bone, basis, pitch, yaw, roll);
      };
      applyRole('spine', spine[0], spine[1], spine[2]);
      applyRole('chest', chest[0], chest[1], chest[2]);
      applyRole('head', head[0], head[1], head[2]);
      applyRole('shoulder_L', 0, 0, shoulderL);
      applyRole('shoulder_R', 0, 0, shoulderR);
      if (fistCurl > 0) {
        applyRole('upperarm_L', cryArmL[0], cryArmL[1], cryArmL[2]);
        applyRole('upperarm_R', cryArmR[0], cryArmR[1], cryArmR[2]);
        applyRole('forearm_L', cryForearmL, 0, 0);
        applyRole('forearm_R', cryForearmR, 0, 0);
        for (const { bone, axis, rad } of this.fingerCurls) {
          bone.rotateOnAxis(axis, rad * fistCurl);
        }
      }
      return;
    }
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

  private applyLayer(layer: AnimationLayer) {
    const { key, zone, strength } = layer;
    const clip = this.clips.has(key);
    if (!this.isTripo) this.applyBlockoutMotion(layer, clip);
    const faceWeight =
      clip && reactions[key].morph ? strength / reactions[key].morph : strength;
    const side = zone?.endsWith('_L') ? 'L' : 'R';
    switch (key) {
      case 'laugh':
      case 'giggle':
        this.morph(
          'smile_open',
          clip ? faceWeight * (key === 'laugh' ? 0.9 : 0.65) : strength,
          'smile',
        );
        this.morph(
          'eyes_happy',
          clip ? faceWeight * (key === 'laugh' ? 0.8 : 0.75) : strength,
          'blink',
          strength * fallback.happyBlink,
        );
        if (zone === 'cheek_L' || zone === 'cheek_R') {
          const squish = Math.min(
            1,
            Math.max(0, -this.squash.value * spring.cheekGain),
          );
          this.morph(
            'cheek_squish_' + side,
            Math.max(strength * strength, squish),
          );
        }
        break;
      case 'grasp': {
        this.morph('smile', strength);
        break;
      }
      case 'kick':
        this.morph(
          clip ? 'smile_open' : 'smile',
          clip ? faceWeight * 0.65 : strength,
          'smile',
        );
        break;
      case 'wave_arms':
        this.morph('smile', strength);
        break;
      case 'refuse':
        this.morph(
          'pout',
          clip ? faceWeight * 0.8 : strength,
          'cry',
          strength * fallback.poutCry,
        );
        this.morph('brows_sad', clip ? faceWeight * 0.3 : strength / 3);
        break;
      case 'cry':
        this.morph('cry', strength);
        this.morph('brows_sad', clip ? strength * 0.85 : strength);
        break;
      case 'pet':
        this.morph('eyes_closed', strength / reactions.pet.morph, 'blink');
        this.morph('smile', strength);
        break;
      case 'soothe':
        this.morph(
          'eyes_sleepy',
          strength,
          'blink',
          strength * fallback.sleepyBlink,
        );
        break;
      case 'sleep':
      case 'yawn':
      case 'sleep_stir':
        this.morph(
          'eyes_closed',
          clip && key === 'yawn' ? faceWeight * 0.9 : strength,
          'blink',
        );
        if (key === 'yawn') {
          this.morph('mouth_open', clip ? faceWeight * 0.95 : strength);
        }
        break;
      case 'look_around':
        break;
      case 'hungry':
      case 'eat':
        this.morph('mouth_suck', strength);
        break;
      case 'sick':
        this.morph('brows_sad', strength, 'cry', strength * fallback.poutCry);
        break;
      case 'bath':
        this.morph('smile', strength);
        break;
    }
  }

  private applyBlockoutMotion(
    { key, zone, strength, motion }: AnimationLayer,
    clip: boolean,
  ) {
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
        pitch(move);
        if (key === 'giggle' && (zone === 'chest' || zone === 'belly')) {
          const curl = reactions[key].angle * strength + motion;
          bend('spine', curl);
          for (const leg of sides) bend('thigh_' + leg, -curl);
        }
        if (zone === 'cheek_L' || zone === 'cheek_R') {
          const squish = MathUtils.clamp(
            -this.squash.value * spring.cheekGain,
            0,
            1,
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
        const finger = 'finger_' + side;
        bend(
          'hand_' + side,
          angle * (this.bones.has(finger) ? grasp.wristShare : 1),
        );
        bend(finger, angle);
        for (const digit of fingers) bend(`finger_${digit}_${side}`, angle);
        bend('thumb_' + side, angle * grasp.thumbShare);
        bend('thumb_tip_' + side, angle * grasp.thumbShare);
        break;
      }
      case 'kick':
        for (const leg of zone ? [side] : sides) {
          bend('thigh_' + leg, -angle + move);
          bend('shin_' + leg, angle - move);
        }
        break;
      case 'wave_arms':
        for (const arm of sides) {
          bend('upperarm_' + arm, arm === 'L' ? move : -move);
          bend('forearm_' + arm, angle);
        }
        break;
      case 'refuse':
      case 'soothe':
        yaw(move);
        break;
      case 'cry':
        bend('chest', move);
        pitch(move);
        break;
      case 'yawn':
        if (!this.morphTargets.has('mouth_open'))
          bend('jaw', strength * fallback.mouth);
        pitch(move);
        break;
      case 'pet':
      case 'sleep':
      case 'sleep_stir':
      case 'sick':
        pitch(move);
        break;
      case 'hungry':
      case 'eat':
        if (this.bones.has('jaw')) bend('jaw', move);
        else pitch(move);
        break;
      case 'bath':
        bend('upperarm_L', move);
        bend('upperarm_R', -move);
        break;
    }
  }
}
