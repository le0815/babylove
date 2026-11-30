import { expect, it } from 'vitest';
import { newGame, validName } from '../../src/core/newGame';
import { updateRecords } from '../../src/core/records';
import { load, parse, save } from '../../src/core/save';
it('validates names and creates fresh state', () => {
  expect(validName('')).toBe(false);
  expect(validName('   ')).toBe(false);
  expect(validName('á'.repeat(12))).toBe(true);
  expect(validName('a'.repeat(13))).toBe(false);
  const s = newGame('girl', ' Mai ', 100);
  expect(s.profile).toEqual({ gender: 'girl', name: 'Mai', createdAt: 100 });
  expect(s.progress.coins).toBe(50);
  expect(s.inventory.counts.milk_bottle).toBe(3);
});
it('migrates creation time and keeps maxima', () => {
  const s = newGame('boy', 'An', 100);
  const old = { ...s, version: 3, profile: { gender: 'boy', name: 'An' } };
  expect(parse(JSON.stringify(old))?.profile.createdAt).toBe(100);
  expect(
    updateRecords(
      { bestLevel: 8, longestDays: 1 },
      {
        ...s,
        savedAt: 100 + 2 * 86400000,
        progress: { ...s.progress, level: 4 },
      },
    ),
  ).toEqual({ bestLevel: 8, longestDays: 2 });
});
it('persists records separately and handles corrupt or unavailable storage', async () => {
  const { readRecords, saveRecords, RECORDS_KEY } =
    await import('../../src/core/records');
  const map = new Map<string, string>();
  const storage = {
    getItem: (key: string) => map.get(key) ?? null,
    setItem: (key: string, value: string) => {
      map.set(key, value);
    },
    removeItem: (key: string) => {
      map.delete(key);
    },
  };
  expect(readRecords(storage)).toEqual({ bestLevel: 0, longestDays: 0 });
  map.set(RECORDS_KEY, '{');
  expect(readRecords(storage).bestLevel).toBe(0);
  const game = newGame('boy', 'An', 0);
  save(storage, game, 86400000);
  const loaded = load(storage, 4 * 86400000)!;
  expect(loaded.absent).toBe(true);
  expect(saveRecords(storage, loaded.data)).toEqual({
    bestLevel: 1,
    longestDays: 1,
  });
  expect(readRecords(storage).longestDays).toBe(1);
  const broken = {
    ...storage,
    getItem: () => {
      throw Error();
    },
    setItem: () => {
      throw Error();
    },
  };
  expect(saveRecords(broken, game).bestLevel).toBe(1);
});
