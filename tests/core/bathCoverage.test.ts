import { describe, expect, it } from 'vitest';
import { hygiene } from '../../src/config/hygiene';
import {
  addFoam,
  bathCoverage,
  bathHygiene,
  bathRegion,
  canRinse,
  rinseBath,
  startBath,
  type BathRegion,
} from '../../src/core/bathCoverage';

const regions: BathRegion[] = [
  'head',
  'face',
  'chest',
  'belly',
  'leftArm',
  'rightArm',
  'leftLeg',
  'rightLeg',
];
const createFoam = (count: number) =>
  regions.slice(0, count).reduce(addFoam, startBath());
const allHits = (count: number) =>
  new Set(Array.from({ length: count }, (_, i) => i));

describe('bath coverage', () => {
  it('maps both cheeks to the face and each limb separately', () => {
    expect(
      [
        'hit_head',
        'hit_face',
        'hit_chest',
        'hit_belly',
        'hit_hand_L',
        'hit_arm_R',
        'hit_foot_L',
        'hit_leg_R',
      ].map(bathRegion),
    ).toEqual(regions);
    expect(bathRegion('hit_cheek_L')).toBe('face');
    expect(bathRegion('hit_cheek_R')).toBe('face');
    expect(bathRegion('hit_shower')).toBeNull();
  });

  it('counts each region once, with space for all eight regions', () => {
    let bath = startBath();
    for (const region of regions) {
      for (let index = 0; index < hygiene.foamCap; index++)
        bath = addFoam(bath, region);
    }
    expect(bath.placed).toBe(hygiene.foamCap);
    expect(bathCoverage(bath)).toBe(1);
    expect(canRinse(createFoam(3))).toBe(false);
    expect(canRinse(createFoam(4))).toBe(true);
  });

  it('requires half coverage and positive time to start the shower', () => {
    const early = createFoam(3);
    const ready = createFoam(4);
    expect(rinseBath(early, allHits(3), 20)).toEqual({
      bath: early,
      finished: false,
    });
    expect(rinseBath(ready, allHits(4), 0)).toEqual({
      bath: ready,
      finished: false,
    });
    expect(bathCoverage(startBath())).toBe(0);
  });

  it('dissolves only foam below the shower and preserves recorded coverage', () => {
    const bath = createFoam(4);
    const half = rinseBath(bath, new Set([0, 2]), hygiene.foamDissolveMs / 2);
    expect(half.finished).toBe(false);
    expect(half.bath.foam.map(({ amount }) => amount)).toEqual([
      0.5, 1, 0.5, 1,
    ]);
    expect(bath.foam.every(({ amount }) => amount === 1)).toBe(true);
    expect(bathHygiene(half.bath, false)).toBe(5);
    expect(addFoam(half.bath, 'leftArm')).toBe(half.bath);
    const done = rinseBath(half.bath, allHits(4), hygiene.foamDissolveMs);
    expect(done.finished).toBe(true);
    expect(done.bath.foam).toHaveLength(0);
    expect(bathCoverage(done.bath)).toBe(0.5);
    expect(bathHygiene(done.bath, true)).toBe(20);
  });

  it('ends at 20 seconds of running water, including when foam remains', () => {
    const last = rinseBath(createFoam(8), new Set(), hygiene.rinseLimitMs - 1);
    expect(last.finished).toBe(false);
    const done = rinseBath(last.bath, new Set(), 10);
    expect(done.finished).toBe(true);
    expect(done.bath.rinseMs).toBe(hygiene.rinseLimitMs);
    expect(done.bath.foam).toHaveLength(8);
    expect(bathHygiene(done.bath, true)).toBe(40);
    expect(bathHygiene(done.bath, false)).toBe(0);
    expect(bathHygiene(startBath(), false)).toBe(0);
  });
});
