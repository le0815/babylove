import { DISPLAY } from '../config';
export function integerScale(width: number, height: number): number {
  return Math.max(
    1,
    Math.floor(Math.min(width / DISPLAY.width, height / DISPLAY.height)),
  );
}
