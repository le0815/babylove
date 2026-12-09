import { expect, it } from 'vitest';
import { feedConfig } from '../../src/config/itemTray';
import { bottleAxis } from '../../src/core/bottlePose';

it('points the nipple into the face and keeps the body below mouth height', () => {
  for (const bob of [-Math.PI, 0, Math.PI]) {
    const axis = bottleAxis(bob);
    expect(Math.hypot(...axis)).toBeCloseTo(1);
    expect(axis[0]).toBe(0);
    expect(axis[2]).toBeLessThan(0);
    expect(axis[1]).toBeGreaterThanOrEqual(0);
    expect(Math.acos(-axis[2])).toBeLessThanOrEqual(
      (feedConfig.heldMilkTiltLimitDeg * Math.PI) / 180 + 1e-8,
    );
  }
});
