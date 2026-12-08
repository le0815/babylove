import { Plane, Raycaster, Vector2, Vector3 } from 'three';
import type { Camera, Object3D } from 'three';
import { LAYOUT } from '../config/ui';
import {
  advanceGestureTime,
  classifyGesture,
  createGestureState,
} from '../core/gesture';
import type { Gesture, PointerSample } from '../core/gesture';

export type RoutedGesture = {
  gesture: Gesture;
  target: string | null;
  point: Vector3 | null;
  directionX?: number;
};

type Subscriber = (event: RoutedGesture) => void;

export class InputRouter {
  private state = createGestureState();
  private readonly targets = new Set<Object3D>();
  private readonly subscribers = new Set<Subscriber>();
  private readonly raycaster = new Raycaster();
  private readonly ndc = new Vector2();
  private readonly plane = new Plane();
  private readonly planeNormal = new Vector3();
  private readonly colliderCenter = new Vector3();
  private pressHit: ReturnType<InputRouter['hitTest']> | undefined;
  private previousStrokeX = 0;

  private get camera() {
    return typeof this.getCamera === 'function'
      ? this.getCamera()
      : this.getCamera;
  }

  pointerWorldPoint(planeOrigin: Vector3, out: Vector3): Vector3 | null {
    const pointer = this.state.active;
    if (!pointer) return null;
    // Keep gaze continuous when the finger crosses on or off a hit zone.
    const camera = this.setPointerRay(pointer.last);
    camera.getWorldDirection(this.planeNormal);
    this.plane.setFromNormalAndCoplanarPoint(this.planeNormal, planeOrigin);
    return this.raycaster.ray.intersectPlane(this.plane, out);
  }

  targetAt(clientX: number, clientY: number) {
    const bounds = this.canvas.getBoundingClientRect();
    return this.targetName(
      this.hitTest({
        x: ((clientX - bounds.left) * LAYOUT.designWidth) / bounds.width,
        y: ((clientY - bounds.top) * LAYOUT.designHeight) / bounds.height,
      }),
    );
  }

  pointerTarget(): string | null {
    const pointer = this.state.active;
    return pointer ? this.targetName(this.hitTest(pointer.last)) : null;
  }

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly getCamera: Camera | (() => Camera),
  ) {
    canvas.style.touchAction = 'none';
    canvas.addEventListener('pointerdown', (event) =>
      this.handlePointer(event, 'down'),
    );
    canvas.addEventListener('pointermove', (event) =>
      this.handlePointer(event, 'move'),
    );
    canvas.addEventListener('pointerup', (event) =>
      this.handlePointer(event, 'up'),
    );
    canvas.addEventListener('pointercancel', (event) =>
      this.handlePointer(event, 'cancel'),
    );
    canvas.addEventListener('lostpointercapture', (event) =>
      this.handlePointer(event, 'cancel'),
    );
  }

  registerTarget(target: Object3D): void {
    this.targets.add(target);
  }

  unregisterTarget(target: Object3D): void {
    this.targets.delete(target);
  }

  subscribe(subscriber: Subscriber): () => void {
    this.subscribers.add(subscriber);
    return () => this.unsubscribe(subscriber);
  }

  unsubscribe(subscriber: Subscriber): void {
    this.subscribers.delete(subscriber);
  }

  advanceTime(t: number): void {
    this.apply(advanceGestureTime(this.state, t));
  }

  private handlePointer(
    event: PointerEvent,
    type: PointerSample['type'],
  ): void {
    const id = event.pointerId;
    if (type === 'down') {
      if (!event.isPrimary || event.button !== 0 || this.state.active) return;
    } else if (this.state.active?.id !== id) {
      return;
    }

    const bounds = this.canvas.getBoundingClientRect();
    if (type === 'down' && (bounds.width <= 0 || bounds.height <= 0)) return;
    const sample = {
      id,
      type,
      x:
        (event.clientX - bounds.left) *
        (LAYOUT.designWidth / (bounds.width || 1)),
      y:
        (event.clientY - bounds.top) *
        (LAYOUT.designHeight / (bounds.height || 1)),
      t: event.timeStamp,
    };
    if (type === 'down') {
      this.pressHit = this.hitTest(sample);
      this.previousStrokeX = sample.x;
      this.canvas.setPointerCapture(id);
    }
    this.apply(
      classifyGesture(
        this.state,
        sample,
        this.pressHit?.object.userData.draggable === true,
        !!this.pressHit ||
          this.state.active?.phase === 'stroking' ||
          (type === 'move' && !!this.hitTest(sample)),
      ),
    );
    if (type === 'move') this.previousStrokeX = sample.x;
    if (type === 'up' || type === 'cancel') this.pressHit = undefined;
  }

  private setPointerRay({ x, y }: { x: number; y: number }) {
    this.ndc.set(
      (x / LAYOUT.designWidth) * 2 - 1,
      1 - (y / LAYOUT.designHeight) * 2,
    );
    const camera = this.camera;
    camera.updateWorldMatrix(true, false);
    this.raycaster.setFromCamera(this.ndc, camera);
    return camera;
  }

  private hitTest(point: { x: number; y: number }) {
    const camera = this.setPointerRay(point);
    for (const target of this.targets) target.updateWorldMatrix(true, false);
    const hits = this.raycaster.intersectObjects([...this.targets], false);
    const first = hits.at(0);
    if (first?.object.name === 'hit_head') {
      // A small cheek collider can sit partly inside the head collider.
      return (
        hits.find(({ object }) => object.name.startsWith('hit_cheek_')) ?? first
      );
    }
    if (
      first?.object.name === 'hit_chest' ||
      first?.object.name === 'hit_belly'
    ) {
      const other =
        first.object.name === 'hit_chest' ? 'hit_belly' : 'hit_chest';
      const second = hits.find(({ object }) => object.name === other);
      if (second) {
        // The chest and belly overlap in the bedroom's oblique view.
        const distance = (object: Object3D) => {
          object.getWorldPosition(this.colliderCenter).project(camera);
          return Math.hypot(
            this.ndc.x - this.colliderCenter.x,
            this.ndc.y - this.colliderCenter.y,
          );
        };
        if (distance(second.object) < distance(first.object)) return second;
      }
    }
    return first;
  }

  private apply(update: ReturnType<typeof classifyGesture>): void {
    this.state = update.state;
    for (const gesture of update.gestures) this.dispatch(gesture);
  }

  private targetName(hit: ReturnType<InputRouter['hitTest']>): string | null {
    const name: unknown = hit?.object.userData.targetName;
    return typeof name === 'string' ? name : hit?.object.name || null;
  }

  private dispatch(gesture: Gesture): void {
    const hit =
      gesture.type === 'hold' ||
      gesture.type === 'swipe' ||
      gesture.type === 'drag-start' ||
      gesture.type === 'tap' ||
      gesture.type === 'spam'
        ? this.pressHit
        : this.hitTest(gesture);
    const event = {
      gesture,
      target: this.targetName(hit),
      point: hit?.point ?? null,
      directionX: Math.fround(gesture.x - this.previousStrokeX),
    };
    for (const subscriber of this.subscribers) subscriber(event);
  }
}
