import {
  MathUtils,
  Vector3,
  type Object3D,
  type PerspectiveCamera,
} from 'three';
import { RENDER } from '../../config/render';
import {
  takeParticlePulse,
  type ParticleCadence,
} from '../../core/particleCadence';
import { stepSpring } from '../../core/spring';
import type { BabyController } from '../baby/BabyController';
import type { CharacterEvents } from '../baby/characterEvents';
import type { ParticleKind, Particles, ParticleStyle } from './Particles';

const { reactions, eyeOffset, surfaceLift } = RENDER.particles;
const cameraFx = RENDER.reactionCamera;

export class ReactionFx {
  private readonly point = new Vector3();
  private readonly view = new Vector3();
  private readonly headTop: Object3D | undefined;
  private readonly eyes: readonly [Object3D | undefined, Object3D | undefined];
  private baseFov: number;
  private punch = { value: 0, velocity: 0 };
  private crying: ParticleCadence | undefined;
  private sleeping: ParticleCadence | undefined;
  private strokeStart: number | undefined;
  private petting: ParticleCadence = { nextAt: 0, emitted: 0 };

  constructor(
    private readonly baby: BabyController,
    private readonly rig: Object3D,
    private readonly particles: Particles,
    private camera: PerspectiveCamera,
    private readonly lampOn: () => boolean,
    private readonly viewCamera = () => camera,
  ) {
    this.headTop = rig.getObjectByName('head_top');
    this.eyes = [rig.getObjectByName('eye_L'), rig.getObjectByName('eye_R')];
    this.baseFov = camera.fov;
    this.unsubscribe = baby.events.on('reactionStarted', (event) =>
      this.onReaction(event),
    );
  }

  private readonly unsubscribe: () => void;

  dispose() {
    this.unsubscribe();
    this.camera.fov = this.baseFov;
    this.camera.updateProjectionMatrix();
  }

  private onReaction({
    key,
    zone,
    point,
    time,
  }: CharacterEvents['reactionStarted']) {
    const burst = (rule: {
      kind: ParticleKind;
      count: readonly [number, number];
      style: ParticleStyle;
    }) => this.emit(rule.kind, MathUtils.randInt(...rule.count), rule.style);

    switch (key) {
      case 'laugh':
      case 'giggle':
        if (cameraFx.enabled && this.lampOn()) {
          this.punch = {
            value: Math.max(this.punch.value, cameraFx.strength[key]),
            velocity: 0,
          };
        }
        this.atAnchor(this.headTop);
        if (key === 'giggle' && point) this.point.set(...point);
        burst(reactions[key]);
        break;
      case 'soothe':
        this.atAnchor(this.headTop);
        if (point) this.point.set(...point);
        burst(reactions.soothe);
        break;
      case 'kick':
        this.atAnchor(this.rig.getObjectByName(zone ?? 'foot_R'));
        burst(reactions.kick);
        break;
      case 'cry':
        this.crying = { nextAt: time, emitted: 0 };
        break;
      case 'sleep':
      case 'sleep_stir':
        this.sleeping ??= {
          nextAt: time + reactions.sleep.initialDelayMs,
          emitted: 0,
        };
        break;
    }
  }

  stroke(point: Vector3, now: number, start: number) {
    if (this.strokeStart !== start) {
      this.strokeStart = start;
      this.petting = { nextAt: now, emitted: 0 };
    }
    const pulse = takeParticlePulse(this.petting, now, reactions.pet);
    if (pulse === this.petting) return;
    this.petting = pulse;
    this.point.copy(point);
    this.emit(reactions.pet.kind, reactions.pet.count);
  }

  update(now: number, deltaMs: number, asleep: boolean) {
    if (this.baby.reaction === 'cry' && this.crying) {
      const pulse = takeParticlePulse(this.crying, now, reactions.cry);
      if (pulse !== this.crying) {
        this.crying = pulse;
        this.emitTear(this.eyes[0], 1);
        this.emitTear(this.eyes[1], -1);
      }
    } else {
      this.crying = undefined;
    }

    if (!asleep) this.sleeping = undefined;
    if (
      this.sleeping &&
      (this.baby.reaction === 'sleep' || this.baby.reaction === 'sleep_stir')
    ) {
      const pulse = takeParticlePulse(this.sleeping, now, reactions.sleep);
      if (pulse !== this.sleeping) {
        this.sleeping = pulse;
        this.atAnchor(this.headTop);
        this.emit(reactions.sleep.kind, reactions.sleep.count);
      }
    }

    const camera = this.viewCamera();
    if (this.camera !== camera) {
      this.camera.fov = this.baseFov;
      this.camera.updateProjectionMatrix();
      this.camera = camera;
      this.baseFov = camera.fov;
      this.punch = { value: 0, velocity: 0 };
    }
    if (!this.lampOn()) this.punch = { value: 0, velocity: 0 };
    else if (this.punch.value || this.punch.velocity)
      this.punch = stepSpring(this.punch, 0, deltaMs / 1000, cameraFx);
    if (
      Math.abs(this.punch.value) < cameraFx.settleThreshold &&
      Math.abs(this.punch.velocity) < cameraFx.settleThreshold
    )
      this.punch = { value: 0, velocity: 0 };
    const fov = this.baseFov * (1 - MathUtils.clamp(this.punch.value, 0, 0.02));
    if (this.camera.fov !== fov) {
      this.camera.fov = fov;
      this.camera.updateProjectionMatrix();
    }
  }

  private atAnchor(anchor: Object3D | undefined) {
    if (anchor) anchor.getWorldPosition(this.point);
    else this.baby.gazeOrigin(this.point);
  }

  private emitTear(eye: Object3D | undefined, side: number) {
    if (eye) eye.getWorldPosition(this.point);
    else
      this.baby.headPoint(
        this.point.set(side * eyeOffset[0], eyeOffset[1], eyeOffset[2]),
      );
    this.emit(reactions.cry.kind, reactions.cry.countPerEye);
  }

  private emit(kind: ParticleKind, count: number, style?: ParticleStyle) {
    this.viewCamera().getWorldDirection(this.view);
    this.point.addScaledVector(this.view, -surfaceLift);
    this.particles.emit(kind, this.point, count, style);
  }
}
