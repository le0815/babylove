import { screenOrder, type ScreenKey } from '../config/screens';
import { LAYOUT } from '../config/ui';

export function screenKey(value: unknown): ScreenKey {
  return screenOrder.find((screen) => screen === value) ?? 'home';
}
export function adjacentScreen(
  current: ScreenKey,
  direction: -1 | 0 | 1,
): ScreenKey {
  return screenOrder[
    (screenOrder.indexOf(current) + direction + screenOrder.length) %
      screenOrder.length
  ];
}
export function keyDirection(key: string) {
  return key === 'ArrowRight' ? 1 : key === 'ArrowLeft' ? -1 : 0;
}
export function swipeDirection(dx: number, dy: number, target: string | null) {
  if (
    target ||
    Math.abs(dx) < LAYOUT.swipeMinDistance ||
    Math.abs(dx) <= Math.abs(dy)
  )
    return 0;
  return dx < 0 ? 1 : -1;
}
