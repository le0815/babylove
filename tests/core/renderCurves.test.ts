import { describe, expect, it } from 'vitest';
import {
  particleOpacity,
  particleScale,
  radialAlpha,
} from '../../src/core/renderCurves';

describe('radialAlpha', () => {
  it('produces a centered, symmetric alpha falloff and white RGB', () => {
    const data = radialAlpha(5, 2);
    const alpha = (x: number, y: number) => data[(y * 5 + x) * 4 + 3];
    expect(data).toHaveLength(100);
    expect([...data.slice(0, 4)]).toEqual([255, 255, 255, 0]);
    expect(alpha(2, 2)).toBe(255);
    expect(alpha(1, 2)).toBe(alpha(3, 2));
    expect(alpha(2, 1)).toBe(alpha(1, 2));
    expect(alpha(1, 2)).toBeGreaterThan(alpha(0, 2));
    expect(alpha(0, 2)).toBeGreaterThan(0);
    expect(radialAlpha(5, 3)[(2 * 5 + 1) * 4 + 3]).toBeLessThan(alpha(1, 2));
  });
});

describe('particle lifetime curves', () => {
  const curve = {
    scale: [0.4, 1, 0.8] as const,
    peakAt: 0.25,
    fadeIn: 0.2,
    fadeOut: 0.6,
  };

  it('eases in and out with a sustained full-opacity interval', () => {
    for (const progress of [-1, 0, 1, 2])
      expect(particleOpacity(progress, curve)).toBe(0);
    expect(particleOpacity(0.1, curve)).toBeCloseTo(0.5);
    expect(particleOpacity(0.4, curve)).toBe(1);
    expect(particleOpacity(0.8, curve)).toBeCloseTo(0.5);
  });

  it('interpolates scale through the peak and clamps at the endpoints', () => {
    expect(particleScale(-1, curve)).toBe(0.4);
    expect(particleScale(0.125, curve)).toBeCloseTo(0.7);
    expect(particleScale(0.25, curve)).toBe(1);
    expect(particleScale(0.625, curve)).toBeCloseTo(0.9);
    expect(particleScale(2, curve)).toBe(0.8);
  });
});
