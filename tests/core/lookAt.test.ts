import { expect, it } from 'vitest';
import { CHARACTER } from '../../src/config/character';
import { smoothLook, targetLook } from '../../src/core/lookAt';

const { look } = CHARACTER;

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

it('caps imported rigs at their configured yaw and nod limits', () => {
  const target = targetLook([1, 10, 1], look.tripo);
  expect(target.yaw).toBeCloseTo((look.tripo.yawDegrees * Math.PI) / 180);
  expect(target.pitch).toBeCloseTo((look.tripo.pitchDegrees * Math.PI) / 180);
});

it('follows a pressed finger faster and returns smoothly at any frame rate', () => {
  const start = { yaw: 0, pitch: 0.2 };
  const end = { yaw: 0.5, pitch: -0.2 };
  const first = smoothLook(start, end, look.returnMs);
  const split = smoothLook(smoothLook(start, end, 45), end, look.returnMs - 45);
  const follow = smoothLook(start, end, look.followMs, true);
  expect(follow.yaw).toBeCloseTo(first.yaw);
  expect(follow.yaw).toBeGreaterThan(smoothLook(start, end, look.followMs).yaw);
  expect(first.yaw).toBeCloseTo(end.yaw * (1 - Math.exp(-1)));
  expect(first.yaw).toBeCloseTo(split.yaw);
  expect(first.pitch).toBeCloseTo(split.pitch);
  expect(smoothLook(start, end, -5)).toEqual(start);
});

it('moves off the old side faster on a finger reversal and stays within the target', () => {
  const start = { yaw: 0.2, pitch: -0.1 };
  const end = { yaw: -0.2, pitch: 0.1 };
  const opposite = smoothLook(start, end, 1000 / 60, true);
  const sameSide = smoothLook(
    { yaw: 0.6, pitch: -0.3 },
    start,
    1000 / 60,
    true,
  );
  expect(start.yaw - opposite.yaw).toBeGreaterThan(0.6 - sameSide.yaw);
  expect(opposite.yaw).toBeGreaterThan(end.yaw);
  expect(opposite.pitch).toBeLessThan(end.pitch);
});
