import { expect, it } from 'vitest';
import { CHARACTER } from '../../src/config/character';
import { STATS } from '../../src/config/stats';
import { LAYOUT } from '../../src/config/ui';
import { createBaby } from '../../src/core/babyState';
import { interaction, rewardTouch } from '../../src/core/interaction';
it('reduces mood for excessive touches without going below zero', () => {
  const baby = createBaby(0);
  expect(interaction(baby, false)).toEqual(baby);
  expect(interaction(baby, true).mood).toBe(baby.mood - LAYOUT.spamMood);
  expect(interaction({ ...baby, mood: 1 }, true).mood).toBe(0);
});

it('classifies touches and ignores sleeping or crying babies', async () => {
  const { classifyTouch } = await import('../../src/core/interaction');
  const base = {
    localY: LAYOUT.headBoundary - 1,
    moved: false,
    recentTouches: 1,
    asleep: false,
    crying: false,
  };
  expect(classifyTouch(base)).toBe('head');
  expect(classifyTouch({ ...base, localY: LAYOUT.headBoundary })).toBe('belly');
  expect(classifyTouch({ ...base, moved: true })).toBe('swipe');
  expect(classifyTouch({ ...base, recentTouches: LAYOUT.spamCount + 1 })).toBe(
    'spam',
  );
  expect(classifyTouch({ ...base, asleep: true })).toBe('ignored');
  expect(classifyTouch({ ...base, crying: true })).toBe('ignored');
});

it('rewards positive reactions under one shared rolling hourly cap', () => {
  const baby = createBaby(0);
  const limit = CHARACTER.mood.maxTouchesPerHour;
  const taps = Array.from({ length: limit - 1 }, (_, index) => index);
  const last = rewardTouch(baby, taps, limit);
  expect(last.state.mood).toBe(baby.mood + 1);
  expect(last.touches).toHaveLength(limit);
  expect(rewardTouch(last.state, last.touches, limit + 1).state).toBe(
    last.state,
  );
  expect(
    rewardTouch(last.state, last.touches, STATS.millisecondsPerHour).state.mood,
  ).toBe(baby.mood + 2);
  const full = { ...baby, mood: STATS.max };
  expect(rewardTouch(full, [], 0)).toEqual({ state: full, touches: [] });
});
