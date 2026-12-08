import { expect, it } from 'vitest';
import { hygiene, hygieneInput } from '../../src/config/hygiene';
import {
  addFoam,
  rinseBath,
  startBath,
  type BathRegion,
} from '../../src/core/bathCoverage';
import { useItem } from '../../src/core/care';
import {
  diaperGesture,
  dirtLevel,
  scrubTime,
  settleBath,
  startDiaper,
} from '../../src/core/hygiene';
import { newGame } from '../../src/core/newGame';

const start = newGame('boy', 'Bông', 0);
const regions: BathRegion[] = ['head', 'face', 'chest', 'belly'];

it('spends soap up front and grants the bath reward at completion', () => {
  const before = { ...start, baby: { ...start.baby, hygiene: 32, mood: 50 } };
  const soap = useItem(before, 'baby_soap', 0, true);
  expect(soap.save.inventory.counts.baby_soap).toBe(1);
  expect(soap.save.baby).toEqual(before.baby);
  expect(soap.save.progress).toBe(before.progress);
  const bath = regions.reduce(addFoam, startBath());
  const full = settleBath(soap.save, bath, true, 10);
  expect(full.save.baby.hygiene).toBe(52);
  expect(full.save.baby.mood).toBe(55);
  expect(full.save.inventory.counts.baby_soap).toBe(1);
  expect(full.reward?.expGained).toBe(8);

  const half = rinseBath(bath, new Set([0, 1]), hygiene.foamDissolveMs);
  const abandoned = settleBath(soap.save, half.bath, false, 10);
  expect(abandoned.save.baby.hygiene).toBe(42);
  expect(abandoned.save.baby.mood).toBe(50);
  expect(abandoned.save.inventory.counts.baby_soap).toBe(1);
  expect(abandoned.reward).toBeNull();
  expect(settleBath(start, bath, true, 0).save.baby.hygiene).toBe(100);
  const cold = { ...before, baby: { ...before.baby, sick: 'cold' as const } };
  expect(settleBath(cold, bath, true, 0).save.baby.mood).toBe(50);
});

it('counts only motion on the baby towards the wipe, with a gap cap', () => {
  expect(scrubTime(0, 20, 2, false)).toBe(0);
  expect(scrubTime(0, 20, 0, true)).toBe(0);
  expect(scrubTime(0, 0, 2, true)).toBe(0);
  expect(scrubTime(0, 900, 2, true)).toBe(hygieneInput.maxScrubSampleMs);
  expect(scrubTime(hygiene.wipeMs - 5, 12, 2, true)).toBe(hygiene.wipeMs);
});

it('requires a dirty diaper, a downward removal, then an upward replacement within six seconds', () => {
  expect(startDiaper(50, 0)).toBeNull();
  const change = startDiaper(49, 10)!;
  expect(change.step).toBe('remove');
  expect(diaperGesture(change, 100, -80, true)).toBe(change);
  expect(diaperGesture(change, 100, 80, false)).toBe(change);
  expect(diaperGesture(change, 6010, 80, true)).toEqual({ step: 'expired' });
  const removed = diaperGesture(change, 100, 80, true);
  expect(removed.step).toBe('replace');
  if (removed.step !== 'replace')
    throw new Error('Expected an empty changing table');
  expect(diaperGesture(removed, 200, -10, true)).toBe(removed);
  expect(diaperGesture(removed, 300, -80, false)).toBe(removed);
  expect(diaperGesture(removed, 500, -80, true)).toEqual({ step: 'done' });
});

it('uses strict boundaries for the three dirt levels', () => {
  expect([100, 70, 50, 49, 30, 29, 15, 14, 0].map(dirtLevel)).toEqual([
    0, 0, 0, 1, 1, 2, 2, 3, 3,
  ]);
});
