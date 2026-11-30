import { expect, it } from 'vitest';
import { smoothLook, targetLook } from '../../src/core/lookAt';

it('computes signed head-space angles and clamps each axis', () => {
  expect(targetLook([0, 0, 1])).toEqual({ yaw: 0, pitch: 0 });
  expect(targetLook([1, 0, 3]).yaw).toBeCloseTo(Math.atan(1 / 3));
  const topRight = targetLook([1, 10, 1]);
  const bottomLeft = targetLook([-1, -10, 1]);
  expect(topRight.yaw).toBeCloseTo((35 * Math.PI) / 180);
  expect(topRight.pitch).toBeCloseTo((20 * Math.PI) / 180);
  expect(bottomLeft).toEqual({ yaw: -topRight.yaw, pitch: -topRight.pitch });
  expect(targetLook([0, 0, 0])).toEqual({ yaw: 0, pitch: 0 });
});

it('uses a 150 ms time constant independent of frame partitioning', () => {
  const start = { yaw: 0, pitch: 0.2 };
  const end = { yaw: 0.5, pitch: -0.2 };
  const first = smoothLook(start, end, 150);
  const split = smoothLook(smoothLook(start, end, 45), end, 105);
  expect(first.yaw).toBeCloseTo(end.yaw * (1 - Math.exp(-1)));
  expect(first.yaw).toBeCloseTo(split.yaw);
  expect(first.pitch).toBeCloseTo(split.pitch);
  expect(smoothLook(start, end, -5)).toEqual(start);
});
