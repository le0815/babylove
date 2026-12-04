import { Vector3, type Camera } from 'three';
import { LAYOUT } from '../config/ui';

export type Point = { x: number; y: number };
export const pointerPoint = (event: PointerEvent): Point => ({
  x: event.clientX,
  y: event.clientY,
});

export class StageSpace {
  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly getCamera: () => Camera,
  ) {}

  get camera() {
    return this.getCamera();
  }

  logical(point: Point): Point {
    const rect = this.canvas.getBoundingClientRect();
    return {
      x: ((point.x - rect.left) / rect.width) * LAYOUT.designWidth,
      y: ((point.y - rect.top) / rect.height) * LAYOUT.designHeight,
    };
  }

  client(point: Point): Point {
    const rect = this.canvas.getBoundingClientRect();
    return {
      x: rect.left + (point.x / LAYOUT.designWidth) * rect.width,
      y: rect.top + (point.y / LAYOUT.designHeight) * rect.height,
    };
  }

  fromNdc(point: Point): Point {
    return {
      x: ((point.x + 1) / 2) * LAYOUT.designWidth,
      y: ((1 - point.y) / 2) * LAYOUT.designHeight,
    };
  }

  toNdc(point: Point, depth = 0, out = new Vector3()) {
    return out.set(
      (2 * point.x) / LAYOUT.designWidth - 1,
      1 - (2 * point.y) / LAYOUT.designHeight,
      depth,
    );
  }
}
