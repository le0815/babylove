import {
  MathUtils,
  Quaternion,
  Vector3,
  type Object3D,
  type Scene,
} from 'three';
import { hygieneInput } from '../config/hygiene';
import { LAYOUT } from '../config/ui';
import { t } from '../i18n/vi';
import { pointerPoint, StageSpace, type Point } from './StageSpace';

export class Shower {
  readonly button = document.createElement('button');
  held = false;
  x: number = hygieneInput.showerStartX;
  private readyAt: number | null = null;
  private pointer: number | null = null;
  private offset = 0;
  private model?: {
    head: Object3D;
    nozzle: Object3D;
    position: Vector3;
    rotation: Quaternion;
  };
  private readonly worldPoint = new Vector3();
  private readonly position = new Vector3();
  private readonly direction = new Vector3();
  private readonly center = new Vector3();
  private readonly rinseRotation = new Quaternion().setFromAxisAngle(
    new Vector3(1, 0, 0),
    MathUtils.degToRad(hygieneInput.showerTilt),
  );

  constructor(
    ui: HTMLElement,
    private readonly space: StageSpace,
  ) {
    const { button } = this;
    button.type = 'button';
    button.className = 'bath-shower';
    button.hidden = true;
    button.ariaLabel = t('bathShower');
    const icon = document.createElement('span');
    icon.textContent = t('showerIcon');
    icon.ariaHidden = 'true';
    button.append(icon);
    ui.append(button);
    button.onpointerdown = (event) => {
      if (!event.isPrimary || event.button !== 0) return;
      event.preventDefault();
      this.pointer = event.pointerId;
      this.offset = this.x - this.space.logical(pointerPoint(event)).x;
      this.held = true;
      button.setPointerCapture(event.pointerId);
    };
    button.onpointermove = (event) => {
      if (event.pointerId !== this.pointer) return;
      this.x = MathUtils.clamp(
        this.space.logical(pointerPoint(event)).x + this.offset,
        ...hygieneInput.showerRange,
      );
    };
    const release = (event: PointerEvent) => {
      if (event.pointerId === this.pointer) this.release();
    };
    button.onpointerup =
      button.onpointercancel =
      button.onlostpointercapture =
        release;
    button.onkeydown = (event) => {
      if (event.key === ' ' || event.key === 'Enter') {
        event.preventDefault();
        this.held = true;
      } else if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault();
        event.stopPropagation();
        const delta =
          event.key === 'ArrowLeft'
            ? -hygieneInput.showerKeyStep
            : hygieneInput.showerKeyStep;
        this.x = MathUtils.clamp(this.x + delta, ...hygieneInput.showerRange);
      }
    };
    button.onkeyup = (event) => {
      if (event.key === ' ' || event.key === 'Enter') this.release();
    };
    button.onblur = () => this.release();
  }

  show(scene: Scene, now: number) {
    if (this.readyAt !== null) return;
    this.readyAt = now;
    const head = scene.getObjectByName('shower_head');
    const nozzle = head?.getObjectByName('anchor_shower');
    if (head && nozzle) {
      this.model = {
        head,
        nozzle,
        position: head.position.clone(),
        rotation: head.quaternion.clone(),
      };
    }
    this.button.classList.toggle('shower-fallback', !this.model);
    this.button.hidden = false;
  }

  release() {
    this.pointer = null;
    this.held = false;
  }

  reset() {
    if (this.model) {
      const { head, position, rotation } = this.model;
      head.position.copy(position);
      head.quaternion.copy(rotation);
      this.model = undefined;
    }
    this.release();
    this.readyAt = null;
    this.button.hidden = true;
    this.x = hygieneInput.showerStartX;
  }

  update(now: number, reference: Object3D) {
    const camera = this.space.camera;
    camera.updateWorldMatrix(true, false);
    camera.getWorldDirection(this.direction);
    const depth = reference
      .getWorldPosition(this.position)
      .addScaledVector(this.direction, -hygieneInput.showerDepthOffset)
      .project(camera).z;
    this.space
      .toNdc({ x: this.x, y: hygieneInput.showerY }, depth, this.worldPoint)
      .unproject(camera);

    const model = this.model;
    let button: Point = { x: this.x, y: hygieneInput.showerY };
    if (model) {
      const { head, nozzle, position, rotation } = model;
      const part = MathUtils.smoothstep(
        now - this.readyAt!,
        0,
        hygieneInput.showerDropMs,
      );
      head.position.copy(position);
      head.quaternion.copy(rotation);
      const restNozzle = nozzle.getWorldPosition(this.center);
      this.worldPoint.lerp(restNozzle, 1 - part);
      head.quaternion.slerp(this.rinseRotation, part);
      const parent = head.parent!;
      parent.worldToLocal(this.position.copy(this.worldPoint));
      parent.worldToLocal(nozzle.getWorldPosition(this.center));
      head.position.add(this.position.sub(this.center));
      button = this.space.fromNdc(
        this.position.copy(this.worldPoint).project(camera),
      );
    }
    this.button.style.left = (button.x / LAYOUT.designWidth) * 100 + '%';
    this.button.style.top = (button.y / LAYOUT.designHeight) * 100 + '%';
    this.button.classList.toggle('running', this.held);
    return this.worldPoint;
  }
}
