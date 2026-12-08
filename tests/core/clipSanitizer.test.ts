import { describe, expect, it } from 'vitest';
import { clipSanitizeConfig } from '../../src/config/clipSets';
import {
  alignQuaternionHemisphere,
  clampQuaternionExcursion,
  sanitizePositionTrack,
  sanitizeQuaternionTrack,
} from '../../src/core/clipSanitizer';
import { smoothstep } from '../../src/core/renderCurves';

function axisAngleQuat(
  ax: number,
  ay: number,
  az: number,
  deg: number,
): [number, number, number, number] {
  const half = (deg * Math.PI) / 360;
  const s = Math.sin(half);
  const len = Math.hypot(ax, ay, az) || 1;
  return [(ax / len) * s, (ay / len) * s, (az / len) * s, Math.cos(half)];
}

function quatAngleDeg(values: ArrayLike<number>, i: number, j: number): number {
  const a = i * 4;
  const b = j * 4;
  const dot = Math.min(
    1,
    Math.abs(
      values[a] * values[b] +
        values[a + 1] * values[b + 1] +
        values[a + 2] * values[b + 2] +
        values[a + 3] * values[b + 3],
    ),
  );
  return (2 * Math.acos(dot) * 180) / Math.PI;
}

describe('clipSanitizer', () => {
  it('aligns antipodal quaternion flips to a continuous hemisphere', () => {
    const q0 = axisAngleQuat(0, 1, 0, 10);
    const q1 = axisAngleQuat(0, 1, 0, 20);
    const flipped = [-q1[0], -q1[1], -q1[2], -q1[3]];
    const res = alignQuaternionHemisphere([...q0, ...flipped]);
    expect(res.flipped).toBe(true);
    const dot =
      res.values[0] * res.values[4] +
      res.values[1] * res.values[5] +
      res.values[2] * res.values[6] +
      res.values[3] * res.values[7];
    expect(dot).toBeGreaterThan(0.99);
  });

  it('leaves smooth quaternion tracks untouched', () => {
    const times = [0, 0.1, 0.2, 0.3];
    const values = [
      ...axisAngleQuat(1, 0, 0, 0),
      ...axisAngleQuat(1, 0, 0, 5),
      ...axisAngleQuat(1, 0, 0, 10),
      ...axisAngleQuat(1, 0, 0, 15),
    ];
    const res = sanitizeQuaternionTrack(times, values, clipSanitizeConfig);
    expect(res.modified).toBe(false);
    expect(res.times.length).toBe(4);
  });

  it('removes oscillating IK-flip outlier clusters while preserving endpoints', () => {
    const times = [0, 0.033, 0.067, 0.1, 0.133, 0.167];
    const values = [
      ...axisAngleQuat(0, 0, 1, 0),
      ...axisAngleQuat(0, 0, 1, 2),
      ...axisAngleQuat(0, 0, 1, 140),
      ...axisAngleQuat(0, 0, 1, 135),
      ...axisAngleQuat(0, 0, 1, 4),
      ...axisAngleQuat(0, 0, 1, 6),
    ];
    const res = sanitizeQuaternionTrack(times, values, clipSanitizeConfig);
    expect(res.modified).toBe(true);
    expect(res.values.slice(0, 4)).toEqual(
      Float32Array.from(values.slice(0, 4)),
    );
    expect(res.values.slice(-4)).toEqual(Float32Array.from(values.slice(-4)));
    for (let i = 0; i < res.times.length - 1; i++) {
      expect(quatAngleDeg(res.values, i, i + 1)).toBeLessThan(15);
    }
  });

  it('smooths abrupt single-frame step teleports without altering endpoints', () => {
    const times: number[] = [];
    const values: number[] = [];
    for (let f = 0; f <= 15; f++) {
      times.push(f / 30);
      const deg = f === 0 ? 0 : f === 15 ? 0 : 95;
      values.push(...axisAngleQuat(1, 0, 0, deg));
    }
    const res = sanitizeQuaternionTrack(times, values, clipSanitizeConfig);
    expect(res.modified).toBe(true);
    expect(res.values.slice(0, 4)).toEqual(
      Float32Array.from(values.slice(0, 4)),
    );
    expect(res.values.slice(-4)).toEqual(Float32Array.from(values.slice(-4)));
    let maxStep = 0;
    for (let i = 0; i < res.times.length - 1; i++) {
      maxStep = Math.max(maxStep, quatAngleDeg(res.values, i, i + 1));
    }
    expect(maxStep).toBeLessThan(25);
  });

  it('handles single-key tracks gracefully', () => {
    const q = axisAngleQuat(0, 1, 0, 10);
    const resQ = sanitizeQuaternionTrack([0], q, clipSanitizeConfig);
    expect(resQ.modified).toBe(false);
    const resP = sanitizePositionTrack([0], [1, 2, 3], clipSanitizeConfig);
    expect(resP.modified).toBe(false);
  });

  it('soft-clamps excessive quaternion excursion from frame 0', () => {
    const values = [
      ...axisAngleQuat(1, 0, 0, 0),
      ...axisAngleQuat(1, 0, 0, 10),
      ...axisAngleQuat(1, 0, 0, 75),
      ...axisAngleQuat(1, 0, 0, 0),
    ];
    const res = clampQuaternionExcursion(values, 26);
    expect(res.modified).toBe(true);
    expect(quatAngleDeg(res.values, 0, 1)).toBeCloseTo(10, 1);
    expect(quatAngleDeg(res.values, 0, 2)).toBeLessThanOrEqual(26.1);
    expect(quatAngleDeg(res.values, 0, 3)).toBeCloseTo(0, 3);
    expect(clampQuaternionExcursion(values.slice(0, 4), 26).modified).toBe(
      false,
    );
  });

  it('smooths sudden position jumps while leaving smooth position tracks unchanged', () => {
    const smoothPos = sanitizePositionTrack(
      [0, 0.1, 0.2],
      [0, 0, 0, 0, 0.002, 0, 0, 0.004, 0],
      clipSanitizeConfig,
    );
    expect(smoothPos.modified).toBe(false);

    const times: number[] = [];
    const values: number[] = [];
    for (let f = 0; f <= 10; f++) {
      times.push(f / 30);
      values.push(0, f >= 5 ? 0.02 : 0, 0);
    }
    const res = sanitizePositionTrack(times, values, clipSanitizeConfig);
    expect(res.modified).toBe(true);
    expect(res.values[1]).toBeCloseTo(0, 5);
    expect(res.values[res.values.length - 2]).toBeCloseTo(0.02, 5);
    let maxJump = 0;
    for (let i = 0; i < res.times.length - 1; i++) {
      maxJump = Math.max(
        maxJump,
        Math.abs(res.values[(i + 1) * 3 + 1] - res.values[i * 3 + 1]),
      );
    }
    expect(maxJump).toBeLessThan(0.006);
  });

  it('evaluates smoothstep S-curve cleanly at boundaries and midpoint', () => {
    expect(smoothstep(-1)).toBe(0);
    expect(smoothstep(0)).toBe(0);
    expect(smoothstep(0.5)).toBe(0.5);
    expect(smoothstep(1)).toBe(1);
    expect(smoothstep(2)).toBe(1);
  });
});
