import { describe, expect, it } from 'vitest';
import { takeParticlePulse } from '../../src/core/particleCadence';

describe('takeParticlePulse', () => {
  const cadence = { nextAt: 400, emitted: 1 };
  const settings = { intervalMs: 400, limit: 2 };

  it('waits until the due time and emits on that boundary', () => {
    expect(takeParticlePulse(cadence, 399, settings)).toBe(cadence);
    expect(takeParticlePulse(cadence, 400, settings)).toEqual({
      nextAt: 800,
      emitted: 2,
    });
  });

  it('stops once the stroke reaches its cap', () => {
    const capped = takeParticlePulse(cadence, 400, settings);
    expect(takeParticlePulse(capped, 1000, settings)).toBe(capped);
  });

  it('resumes with one pulse after a gap without catching up', () => {
    expect(takeParticlePulse(cadence, 2400, { intervalMs: 400 })).toEqual({
      nextAt: 2800,
      emitted: 2,
    });
  });
});
