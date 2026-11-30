import { describe, expect, it } from 'vitest';
import {
  accumulateFixedSteps,
  averageFps,
  clampDpr,
} from '../../src/core/display';

describe('clampDpr', () => {
  it('keeps a device DPR below the tier cap', () => {
    expect(clampDpr(1.25, 1.5)).toBe(1.25);
  });

  it('caps a higher device DPR at the tier limit', () => {
    expect(clampDpr(3, 1.5)).toBe(1.5);
  });
});

describe('averageFps', () => {
  it('measures frames per second over the whole sample', () => {
    expect(averageFps(75, 1500)).toBe(50);
  });

  it('reports zero fps before time has elapsed', () => {
    expect(averageFps(0, 0)).toBe(0);
  });
});

describe('accumulateFixedSteps', () => {
  it('carries partial time forward until a full tick is due', () => {
    const partial = accumulateFixedSteps(0, 750, 1000);
    expect(partial).toEqual({ steps: 0, remainderMs: 750 });
    expect(accumulateFixedSteps(partial.remainderMs, 250, 1000)).toEqual({
      steps: 1,
      remainderMs: 0,
    });
  });

  it('counts multiple ticks and preserves the fractional remainder', () => {
    expect(accumulateFixedSteps(500, 1750.5, 1000)).toEqual({
      steps: 2,
      remainderMs: 250.5,
    });
  });
});
