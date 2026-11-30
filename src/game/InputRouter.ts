import { Raycaster, Vector2 } from 'three';
import type { Camera, Object3D, Vector3 } from 'three';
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
};

type Subscriber = (event: RoutedGesture) => void;

export class InputRouter {
  private state = createGestureState();
  private readonly targets = new Set<Object3D>();
  private readonly subscribers = new Set<Subscriber>();
  private readonly raycaster = new Raycaster();
  private readonly ndc = new Vector2();

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly camera: Camera,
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
        ((event.clientX - bounds.left) / (bounds.width || 1)) *
        LAYOUT.designWidth,
      y:
        ((event.clientY - bounds.top) / (bounds.height || 1)) *
        LAYOUT.designHeight,
      t: event.timeStamp,
    };
    const draggable =
      type === 'down' &&
      this.hitTest(sample)?.object.userData.draggable === true;
    if (type === 'down') this.canvas.setPointerCapture(id);
    this.apply(classifyGesture(this.state, sample, draggable));
  }

  private hitTest({ x, y }: { x: number; y: number }) {
    this.camera.updateWorldMatrix(true, false);
    for (const target of this.targets) target.updateWorldMatrix(true, false);
    this.ndc.set(
      (x / LAYOUT.designWidth) * 2 - 1,
      1 - (y / LAYOUT.designHeight) * 2,
    );
    this.raycaster.setFromCamera(this.ndc, this.camera);
    return this.raycaster.intersectObjects([...this.targets], false)[0];
  }

  private apply(update: ReturnType<typeof classifyGesture>): void {
    this.state = update.state;
    for (const gesture of update.gestures) {
      const hit =
        this.hitTest(
          gesture.type === 'swipe' || gesture.type === 'drag-start'
            ? gesture.start
            : gesture,
        ) ??
        (gesture.type === 'stroke' ? this.hitTest(gesture.start) : undefined);
      const name: unknown = hit?.object.userData.targetName;
      const event = {
        gesture,
        target: typeof name === 'string' ? name : hit?.object.name || null,
        point: hit?.point ?? null,
      };
      for (const subscriber of this.subscribers) subscriber(event);
    }
  }
}
