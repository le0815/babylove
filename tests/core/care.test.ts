import { initialInventory } from '../../src/core/inventory';
import { expect, it } from 'vitest';
import { useItem } from '../../src/core/care';
import { createBaby } from '../../src/core/babyState';
import { initialProgress } from '../../src/core/progression';
import type { SaveData } from '../../src/core/save';
const save: SaveData = {
  version: 6,
  tutorial: 'done',
  dailyGift: null,
  greeting: null,
  sleepRewardPending: false,
  inventory: initialInventory(),
  savedAt: 0,
  profile: { gender: 'boy', name: '', createdAt: 0 },
  baby: createBaby(0),
  progress: initialProgress(),
};
it('applies each care item, clamps stats and grants rewards', () => {
  for (const [key, stat, amount, exp] of [
    ['milk_bottle', 'fullness', 30, 5],
    ['diaper_s', 'hygiene', 35, 4],
    ['wet_wipe', 'hygiene', 10, 0],
    ['baby_soap', 'hygiene', 40, 8],
  ] as const) {
    const input = { ...save, baby: { ...save.baby, [stat]: 50 } };
    const result = useItem(input, key, 0);
    expect(result.save.baby[stat]).toBe(Math.min(100, 50 + amount));
    expect(result.expGained).toBe(exp);
    expect(result.coinsGained).toBe(exp ? 1 : 0);
  }
  expect(useItem(save, 'baby_soap', 0).save.baby.hygiene).toBe(100);
});
it('refuses food above 90 but accepts it at 90', () => {
  const input = { ...save, baby: { ...save.baby, fullness: 91 } };
  const result = useItem(input, 'milk_bottle', 0);
  expect(result.result).toBe('refused');
  expect(result.save).toBe(input);
  expect(
    useItem(
      { ...input, baby: { ...input.baby, fullness: 90 } },
      'milk_bottle',
      0,
    ).expGained,
  ).toBe(5);
});

it('rejects owned level-locked items without modifying the save', () => {
  const input = {
    ...save,
    inventory: {
      ...save.inventory,
      counts: { vitamin_d: 1 },
      owned: { pacifier: true, vaccine_bcg: true },
    },
  };
  for (const key of ['pacifier', 'vitamin_d', 'vaccine_bcg'] as const) {
    const result = useItem(input, key, 1000);
    expect(result.result).toBe('locked');
    expect(result.save).toBe(input);
    expect(result.soothe).toBe(false);
  }
});
