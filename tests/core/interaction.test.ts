import { expect, it } from 'vitest';
import { createBaby } from '../../src/core/babyState';
import { interaction } from '../../src/core/interaction';
it('reduces mood for excessive touches without going below zero', () => {
  const baby = createBaby(0);
  expect(interaction(baby, false)).toEqual(baby);
  expect(interaction(baby, true).mood).toBe(78);
  expect(interaction({ ...baby, mood: 1 }, true).mood).toBe(0);
});

it('classifies touches and ignores sleeping or crying babies', async () => {
  const { classifyTouch } = await import('../../src/core/interaction');
  const base = {
    localY: 20,
    moved: false,
    recentTouches: 1,
    asleep: false,
    crying: false,
  };
  expect(classifyTouch(base)).toBe('head');
  expect(classifyTouch({ ...base, localY: 100 })).toBe('belly');
  expect(classifyTouch({ ...base, moved: true })).toBe('swipe');
  expect(classifyTouch({ ...base, recentTouches: 7 })).toBe('spam');
  expect(classifyTouch({ ...base, asleep: true })).toBe('ignored');
  expect(classifyTouch({ ...base, crying: true })).toBe('ignored');
});
