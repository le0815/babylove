import {
  Box3,
  Euler,
  Group,
  MathUtils,
  Quaternion,
  Vector3,
  type Object3D,
  type Scene,
} from 'three';
import {
  careGestures,
  feedConfig,
  itemAnchors,
  trayConfig,
  type TrayKey,
} from '../config/itemTray';
import { reactionClips } from '../config/reactionClips';
import { hygieneFx } from '../config/hygiene';
import { smoothstep } from '../core/renderCurves';
import { StageSpace, type Point } from './StageSpace';

const oralProps = {
  milk_bottle: {
    size: feedConfig.milkSize,
    angle: feedConfig.milkTilt,
    tip: 'top',
  },
  pacifier: { size: feedConfig.pacifierSize, angle: 0, tip: 'back' },
  vitamin_d: {
    size: feedConfig.medicineSize,
    angle: feedConfig.medicineTilt,
    tip: 'top',
  },
  fever_syrup: {
    size: feedConfig.medicineSize,
    angle: feedConfig.medicineTilt,
    tip: 'top',
  },
} as const;

function modelFrom(models: Object3D, key: TrayKey) {
  const model = models.getObjectByName('item_' + key)?.clone();
  if (!model) return null;
  model.position.set(0, 0, 0);
  model.visible = true;
  const box = new Box3().setFromObject(model, true);
  const size = box.getSize(new Vector3());
  const center = box.getCenter(new Vector3());
  const group = new Group();
  group.add(model);
  group.name = 'care_' + key;
  return { model, box, size, center, group };
}

type Arrival = 'ok' | 'refused' | 'stop';
type Flight = {
  key: TrayKey;
  prop: Group;
  target: Object3D;
  grip?: Object3D;
  from: Point;
  origin: Point;
  at: number;
  phase: 'approach' | 'return' | 'hold';
  holdMs: number;
  angle: number;
  arrive: (now: number, held: boolean) => Arrival;
};

export class CareProps {
  private flight?: Flight;
  private diaper?: {
    prop: Group;
    at: number | null;
    fallFrom: Vector3;
    rotation: Quaternion;
  };
  private readonly end = new Vector3();
  private readonly start = new Vector3();
  private readonly projected = new Vector3();
  private readonly orientation = new Quaternion();
  private readonly tilt = new Quaternion();
  private readonly angles = new Euler();
  private readonly bottleUp = new Vector3();
  private readonly babyForward = new Vector3();
  private readonly babyUp = new Vector3();
  private readonly gripWorldQuat = new Quaternion();
  private readonly worldUp = new Vector3(0, 1, 0);

  constructor(
    private readonly models: Object3D,
    private readonly baby: Object3D,
    private readonly space: StageSpace,
    private readonly getScene: () => Scene,
  ) {}

  get busy() {
    return this.flight !== undefined;
  }

  get bottleParent() {
    return this.flight?.key === 'milk_bottle'
      ? (this.flight.prop.parent?.name ?? null)
      : null;
  }

  get eating() {
    return (
      this.flight?.phase === 'hold' &&
      !!this.flight.prop.parent &&
      careGestures[this.flight.key] === 'eat'
    );
  }

  fly(
    key: TrayKey,
    from: Point,
    origin: Point,
    now: number,
    arrive: Flight['arrive'],
    heldBottle: boolean,
  ) {
    if (this.flight) return;
    const item = modelFrom(this.models, key);
    const grip = heldBottle
      ? this.baby.getObjectByName('bottle_grip')
      : undefined;
    const target =
      this.baby.getObjectByName(itemAnchors[key]) ??
      grip ??
      this.baby.getObjectByName('hit_chest');
    if (!target || !item) {
      arrive(now, false);
      return;
    }
    const oral = oralProps[key as keyof typeof oralProps];
    const size = grip
      ? feedConfig.heldMilkSize
      : (oral?.size ?? feedConfig.milkSize);
    const scale = size / Math.max(item.size.x, item.size.y, item.size.z);
    if (oral?.tip === 'top') item.center.y = item.box.max.y;
    if (oral?.tip === 'back') item.center.z = item.box.min.z;
    item.model.position.copy(item.center.multiplyScalar(-1));
    // Keep the point of contact at the group origin as the prop turns and shrinks.
    item.model.scale.multiplyScalar(scale);
    item.model.position.multiplyScalar(scale);

    this.getScene().add(item.group);
    this.flight = {
      key,
      prop: item.group,
      target,
      grip,
      from: this.space.logical(from),
      origin: this.space.logical(origin),
      at: now,
      phase: 'approach',
      holdMs: oral ? feedConfig.contactMs : 0,
      angle: MathUtils.degToRad(oral?.angle ?? 0),
      arrive,
    };
    this.moveFlight(now);
  }

  private diaperPoint(target: Object3D, out: Vector3) {
    const camera = this.space.camera;
    target.getWorldPosition(out);
    camera.getWorldDirection(this.start);
    out.addScaledVector(this.start, -hygieneFx.diaperDepth);
    camera.getWorldQuaternion(this.orientation);
    this.start.set(0, -1, 0).applyQuaternion(this.orientation);
    return out.addScaledVector(this.start, hygieneFx.diaperScreenDrop);
  }

  showOldDiaper() {
    const item = modelFrom(this.models, 'diaper_s');
    const target = this.baby.getObjectByName('hit_belly');
    if (!item || !target) return;
    this.clearDiaper();
    const scale =
      hygieneFx.diaperSize / Math.max(item.size.x, item.size.y, item.size.z);
    item.model.position.copy(item.center.multiplyScalar(-scale));
    item.model.scale.multiplyScalar(scale);
    const center = this.diaperPoint(target, new Vector3());
    const rotation = this.orientation
      .clone()
      .multiply(
        this.tilt.setFromAxisAngle(
          this.start.set(1, 0, 0),
          MathUtils.degToRad(hygieneFx.diaperTilt),
        ),
      );
    item.group.position.copy(center);
    item.group.quaternion.copy(rotation);
    this.getScene().add(item.group);
    this.diaper = { prop: item.group, at: null, fallFrom: center, rotation };
  }

  private clearDiaper() {
    this.diaper?.prop.removeFromParent();
    this.diaper = undefined;
  }

  removeDiaper(now: number) {
    if (this.diaper) this.diaper.at = now;
  }

  reset() {
    this.cancelFlight();
    this.clearDiaper();
  }

  cancelFlight() {
    this.flight?.prop.removeFromParent();
    this.flight = undefined;
  }

  private heldBottleWorldPose(
    mouth: Object3D,
    bobRad: number,
    outPos: Vector3,
    outQuat: Quaternion,
  ) {
    this.baby.updateMatrixWorld(true);
    mouth.getWorldPosition(outPos);
    const babyQuat = this.baby.getWorldQuaternion(this.gripWorldQuat);
    this.babyForward.set(0, 0, 1).applyQuaternion(babyQuat).normalize();
    this.babyUp.set(0, 1, 0).applyQuaternion(babyQuat).normalize();
    const tiltRad = MathUtils.degToRad(feedConfig.heldMilkTiltDeg) + bobRad;
    // +Y of the bottle points from bottom to nipple tip: backward into mouth and slightly up.
    this.bottleUp
      .copy(this.babyForward)
      .multiplyScalar(-Math.sin(tiltRad))
      .addScaledVector(this.babyUp, Math.cos(tiltRad))
      .normalize();
    outPos.addScaledVector(this.bottleUp, feedConfig.heldMilkLipDepth);
    outQuat.setFromUnitVectors(this.worldUp, this.bottleUp);
  }

  private placeHeldBottle(
    prop: Group,
    grip: Object3D,
    mouth: Object3D,
    elapsed: number,
    holdMs: number,
    pullOut = 0,
  ) {
    const bob =
      elapsed < holdMs
        ? MathUtils.degToRad(feedConfig.heldMilkBobDeg) *
          Math.sin((2 * Math.PI * elapsed) / feedConfig.heldMilkBobMs)
        : 0;
    this.heldBottleWorldPose(mouth, bob, this.end, this.tilt);
    if (pullOut > 0) {
      // Pull the bottle outward along its own axis (-bottleUp) away from the mouth.
      this.end.addScaledVector(this.bottleUp, -pullOut);
    }
    grip.worldToLocal(this.end);
    prop.position.copy(this.end);
    grip.getWorldQuaternion(this.gripWorldQuat).invert();
    prop.quaternion.copy(this.gripWorldQuat).multiply(this.tilt);
  }

  private moveFlight(now: number) {
    const flight = this.flight;
    if (!flight) return;
    const { target, grip, prop, phase, at, angle } = flight;
    const elapsed = now - at;
    if (grip && phase === 'hold') {
      const exit = MathUtils.clamp(
        (elapsed - flight.holdMs) / reactionClips.fadeMs,
        0,
        1,
      );
      const easedExit = smoothstep(exit);
      this.placeHeldBottle(
        prop,
        grip,
        target,
        elapsed,
        flight.holdMs,
        easedExit * feedConfig.heldMilkPullOut,
      );
      prop.scale.setScalar(1 - easedExit);
      if (exit >= 1) this.cancelFlight();
      return;
    }
    const camera = this.space.camera;
    camera.updateWorldMatrix(true, false);
    target.getWorldPosition(this.end);
    this.projected.copy(this.end).project(camera);
    const fraction = MathUtils.clamp(elapsed / trayConfig.flightMs, 0, 1);
    const contact =
      phase === 'hold' ? 1 : phase === 'return' ? 1 - fraction : fraction;
    const tray = phase === 'return' ? flight.origin : flight.from;
    this.space.toNdc(tray, this.projected.z, this.start).unproject(camera);
    prop.position.lerpVectors(this.start, this.end, contact);
    this.projected.copy(prop.position).project(camera);
    this.projected.y += 4 * contact * (1 - contact) * feedConfig.arcHeight * 2;
    prop.position.copy(this.projected.unproject(camera));

    camera.getWorldQuaternion(this.orientation);
    this.angles.set(
      angle * contact,
      0,
      ((feedConfig.turnDegrees * Math.PI) / 180) * contact,
    );
    prop.quaternion.copy(
      this.orientation.multiply(this.tilt.setFromEuler(this.angles)),
    );
    if (grip) {
      this.heldBottleWorldPose(target, 0, this.end, this.tilt);
      prop.quaternion.slerp(this.tilt, contact);
    }
    if (phase === 'hold') {
      const exit = MathUtils.clamp(
        (elapsed - flight.holdMs) / feedConfig.shrinkMs,
        0,
        1,
      );
      const easedExit = smoothstep(exit);
      if (easedExit > 0) {
        camera.getWorldDirection(this.bottleUp);
        prop.position.addScaledVector(
          this.bottleUp,
          -easedExit * feedConfig.heldMilkPullOut,
        );
      }
      prop.scale.setScalar(1 - easedExit);
      if (exit >= 1) this.cancelFlight();
    } else if (fraction >= 1) {
      if (phase === 'return') {
        this.cancelFlight();
        return;
      }
      const result = flight.arrive(now, !!grip);
      if (this.flight !== flight) return;
      if (result === 'stop') {
        this.cancelFlight();
        return;
      }
      if (grip && result === 'ok') {
        grip.add(prop);
        this.placeHeldBottle(prop, grip, target, 0, flight.holdMs);
        prop.scale.setScalar(1);
      }
      flight.phase = result === 'refused' ? 'return' : 'hold';
      flight.at = now;
    }
  }

  update(now: number) {
    this.moveFlight(now);
    const diaper = this.diaper;
    if (!diaper) return;
    if (diaper.at === null) {
      const target = this.baby.getObjectByName('hit_belly');
      if (target) this.diaperPoint(target, diaper.prop.position);
      diaper.fallFrom.copy(diaper.prop.position);
    } else {
      const progress = (now - diaper.at) / hygieneFx.diaperFlyMs;
      if (progress >= 1) {
        this.clearDiaper();
        return;
      }
      this.space.camera.getWorldQuaternion(this.orientation);
      this.start.set(0.5, -1, 0).applyQuaternion(this.orientation);
      diaper.prop.position
        .copy(diaper.fallFrom)
        .addScaledVector(this.start, progress * hygieneFx.diaperFall);
      diaper.prop.quaternion
        .copy(diaper.rotation)
        .multiply(
          this.tilt.setFromAxisAngle(
            this.start.set(0, 1, 0),
            progress * hygieneFx.diaperTumble,
          ),
        );
      diaper.prop.scale.setScalar(1 - progress);
    }
  }
}
