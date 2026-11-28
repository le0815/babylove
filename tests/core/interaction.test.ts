import { expect, it } from 'vitest';
import { createBaby } from '../../src/core/babyState';
import { interaction } from '../../src/core/interaction';
it('reduces mood for excessive touches without going below zero', () => {
  const baby = createBaby(0);
  expect(interaction(baby, false)).toEqual(baby);
  expect(interaction(baby, true).mood).toBe(78);
  expect(interaction({ ...baby, mood: 1 }, true).mood).toBe(0);
});
