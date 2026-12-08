import { describe, expect, it } from 'vitest';
import { screenOrder, screens, changingView } from '../../src/config/screens';
import {
  adjacentScreen,
  screenKey,
  keyDirection,
  swipeDirection,
} from '../../src/core/screens';
describe('four demo screens', () => {
  it('has a complete room, pose and stat contract in navigation order', () => {
    expect(
      screenOrder.map((key) => [key, screens[key].stat, screens[key].clip]),
    ).toEqual([
      ['home', 'mood', 'stand_idle'],
      ['kitchen', 'fullness', 'highchair_idle'],
      ['bathroom', 'hygiene', 'tub_idle'],
      ['sleep', 'energy', 'bassinet_idle'],
    ]);
    expect(screens.sleep.asleepClip).toBe('sleep_idle');
    expect(changingView).toMatchObject({
      camera: 'cam_changing',
      anchor: 'anchor_changing',
      clip: 'lie_idle',
    });
  });
  it('resolves deep links and cycles in both directions', () => {
    for (const key of screenOrder) expect(screenKey(key)).toBe(key);
    expect(screenKey(null)).toBe('home');
    expect(adjacentScreen('home', keyDirection('ArrowLeft'))).toBe('sleep');
    expect(adjacentScreen('sleep', keyDirection('ArrowRight'))).toBe('home');
    expect(adjacentScreen('home', keyDirection('Enter'))).toBe('home');
  });
  it('changes rooms only for a horizontal swipe starting on empty space', () => {
    expect(swipeDirection(-90, 10, null)).toBe(1);
    expect(swipeDirection(90, 10, null)).toBe(-1);
    expect(swipeDirection(90, 100, null)).toBe(0);
    expect(swipeDirection(20, 10, null)).toBe(0);
    expect(swipeDirection(90, 10, 'hit_head')).toBe(0);
  });
});
