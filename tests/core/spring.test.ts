import { expect, it } from 'vitest';
import { stepSpring, stepSpringVec3, volumeScale } from '../../src/core/spring';

const settings = { stiffness: 390, damping: 17 };
const rest = { value: 0, velocity: 0 };

it('anticipates under load, overshoots on release, then settles without mutating inputs', () => {
  let state = stepSpring(rest, -0.1, 0.075, settings);
  expect(rest).toEqual({ value: 0, velocity: 0 });
  expect(state.value).toBeLessThan(-0.04);
  state = stepSpring(state, 0, 0.19, settings);
  expect(state.value).toBeGreaterThan(0);
  for (let i = 0; i < 6; i++) state = stepSpring(state, 0, 10, settings);
  expect(state.value).toBeCloseTo(0, 5);
  expect(state.velocity).toBeCloseTo(0, 5);
  expect(stepSpring(state, 1, -1, settings)).toBe(state);
  expect(stepSpring(state, 1, Number.NaN, settings)).toBe(state);
});

it('remains stable on hitches even with stiff springs', () => {
  const state = stepSpring(rest, 3, Infinity, { stiffness: 1e6, damping: 1e4 });
  expect(state.value).toBeCloseTo(3);
});

it('steps each vector axis independently and keeps deformations volume-preserving', () => {
  const zero = [0, 0, 0] as const;
  const out = stepSpringVec3(
    { value: zero, velocity: zero },
    [-1, 0, 1],
    0.075,
    settings,
  );
  expect(out.value).toEqual([-out.value[2], 0, out.value[2]]);
  expect(out.velocity).toEqual([-out.velocity[2], 0, out.velocity[2]]);
  for (const stretch of [-0.5, 0, 0.5]) {
    const [x, y, z] = volumeScale(stretch);
    expect(x * y * z).toBeCloseTo(1);
    expect(Math.sign(y - 1)).toBe(Math.sign(stretch));
  }
});
