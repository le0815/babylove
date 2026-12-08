import { newGame } from '../../src/core/newGame';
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
  const save = newGame('boy', 'A', 0);
  let outcome = rewardTouch(save, [], 0);
  expect(outcome.reward?.expGained).toBe(1);
  expect(outcome.save.progress.coins).toBe(save.progress.coins + 1);
  for (let i = 1; i < CHARACTER.mood.maxTouchesPerHour; i++)
    outcome = rewardTouch(outcome.save, outcome.touches, i);
  expect(outcome.save.baby.mood).toBe(
    save.baby.mood + CHARACTER.mood.maxTouchesPerHour,
  );
  expect(outcome.save.progress.exp).toBe(10);
  expect(rewardTouch(outcome.save, outcome.touches, 11).save).toBe(
    outcome.save,
  );
  expect(rewardTouch(outcome.save, [], 11).reward?.expGained).toBe(0);
  expect(
    rewardTouch(outcome.save, outcome.touches, STATS.millisecondsPerHour).reward
      ?.expGained,
  ).toBe(1);
  expect(
    rewardTouch({ ...save, baby: { ...save.baby, mood: 91 } }, [], 0).reward
      ?.expGained,
  ).toBe(0);
  const full = { ...save, baby: { ...save.baby, mood: STATS.max } };
  expect(rewardTouch(full, [], 0).save).toBe(full);
});
