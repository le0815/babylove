import { expect, it } from 'vitest';
import { initialInventory, buy } from '../../src/core/inventory';
import { useItem } from '../../src/core/care';
import { createBaby, tick } from '../../src/core/babyState';
import { initialProgress } from '../../src/core/progression';
import { parse, type SaveData } from '../../src/core/save';
const base: SaveData = {
  version: 6,
  tutorial: 'done',
  dailyGift: null,
  greeting: null,
  sleepRewardPending: false,
  savedAt: 0,
  profile: { gender: 'boy', name: '', createdAt: 0 },
  baby: createBaby(0),
  progress: initialProgress(),
  inventory: initialInventory(),
};
it('purchases, locks and checks ownership and balance', () => {
  expect(buy(base, 'vitamin_d', 0).result).toBe('locked');
  expect(
    buy({ ...base, progress: { ...base.progress, coins: 0 } }, 'rattle', 0)
      .result,
  ).toBe('no_coins');
  const result = buy(base, 'rattle', 0);
  expect(result.result).toBe('ok');
  expect(result.save.progress.coins).toBe(40);
  expect(buy(result.save, 'rattle', 0).result).toBe('owned');
});
it('consumes items, enforces cooldown and vaccinates once', () => {
  let s = base;
  for (let i = 0; i < 3; i++) s = useItem(s, 'milk_bottle', 0).save;
  // Reset fullness so each feed is accepted.
  s = { ...base, inventory: { ...base.inventory, counts: { milk_bottle: 1 } } };
  s = useItem(s, 'milk_bottle', 0).save;
  expect(useItem(s, 'milk_bottle', 0).result).toBe('empty');
  s = buy(base, 'rattle', 0).save;
  s = useItem(s, 'rattle', 100).save;
  expect(useItem(s, 'rattle', 101).result).toBe('cooldown');
  expect(useItem(s, 'rattle', 1200100).result).toBe('ok');
  s = {
    ...base,
    progress: { ...base.progress, level: 2 },
    inventory: {
      ...base.inventory,
      owned: { vaccine_hepb: true, pacifier: true },
    },
  };
  expect(useItem(s, 'pacifier', 0).soothe).toBe(true);
  s = useItem(s, 'vaccine_hepb', 0).save;
  expect(s.inventory.vaccinated.vaccine_hepb).toBe(true);
  expect(useItem(s, 'vaccine_hepb', 0).result).toBe('empty');
});
it('migrates v2 inventory and applies mobile during sleep', () => {
  const old = { ...base, version: 2, inventory: undefined };
  expect(parse(JSON.stringify({ ...old, version: 2 }))?.inventory).toEqual(
    initialInventory(),
  );
  const baby = { ...createBaby(0), asleep: true, energy: 10 };
  expect(
    tick(baby, 3600000, { offline: false, musicMobile: true }).energy,
  ).toBeCloseTo(42.5);
});

it('passive items cannot be used actively', () => {
  const s = {
    ...base,
    progress: { ...base.progress, level: 8 },
    inventory: {
      ...base.inventory,
      owned: { warm_blanket: true, music_mobile: true },
    },
  };
  expect(useItem(s, 'warm_blanket', 0).result).toBe('empty');
  expect(useItem(s, 'music_mobile', 0).result).toBe('empty');
});
