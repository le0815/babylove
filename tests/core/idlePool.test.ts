import { expect, test } from 'vitest';
import { nextIdleClip } from '../../src/core/idlePool';
const pool = ['base', 'b', 'c', 'd'];
test('weights the base and omits the preceding variant', () => {
  expect(
    [0, 0.59, 0.6, 0.99].map((n) => nextIdleClip(pool, 'c', 0, () => n)),
  ).toEqual(['base', 'base', 'b', 'd']);
});
test('can keep the base for two loops, then switches if a variant exists', () => {
  expect(nextIdleClip(pool, 'base', 1, () => 0)).toBe('base');
  expect(nextIdleClip(pool, 'base', 2, () => 0)).toBe('b');
  expect(nextIdleClip(['base'], 'base', 2, () => 0)).toBe('base');
});
