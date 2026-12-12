import { initialInventory } from '../../src/core/inventory';
import { describe, expect, it, vi } from 'vitest';
import { initialProgress } from '../../src/core/progression';
import { SAVE } from '../../src/config/save';
import { STATS } from '../../src/config/stats';
import { createBaby, isGameOver, tick } from '../../src/core/babyState';
import {
  clearSave,
  comeBackBefore,
  hasSave,
  load,
  migrations,
  parse,
  save,
  serialize,
  type SaveData,
} from '../../src/core/save';
import { startAutosave } from '../../src/core/autosave';

const data: SaveData = {
  version: 6,
  tutorial: 'done',
  dailyGift: null,
  greeting: null,
  sleepRewardPending: false,
  inventory: initialInventory(),
  progress: initialProgress(),
  savedAt: 0,
  profile: { gender: 'girl', name: 'Mai', createdAt: 0 },
  baby: createBaby(0),
};
function storage() {
  const map = new Map<string, string>();
  return {
    getItem: (key: string) => map.get(key) ?? null,
    setItem: (key: string, value: string) => {
      map.set(key, value);
    },
    removeItem: (key: string) => {
      map.delete(key);
    },
  };
}
describe('save', () => {
  it('round trips and validates malformed saves', () => {
    expect(parse(serialize(data))).toEqual(data);
    for (const raw of [
      null,
      '{',
      '{}',
      JSON.stringify({ ...data, version: 7 }),
      JSON.stringify({ ...data, baby: {} }),
      JSON.stringify({ ...data, profile: {} }),
      JSON.stringify({ ...data, savedAt: null }),
      JSON.stringify({ ...data, version: -1 }),
      JSON.stringify({ ...data, version: 0 }),
    ])
      expect(parse(raw)).toBeNull();
  });
  it('runs migrations and rejects invalid results', () => {
    expect(
      parse(JSON.stringify({ ...data, version: 1, progress: undefined })),
    ).toEqual(data);
    migrations[0] = () => ({ ...data, version: 1 });
    expect(parse('{"version":0}')).toEqual(data);
    migrations[0] = () => ({});
    expect(parse('{"version":0}')).toBeNull();
    delete migrations[0];
  });
  it('migrates v4 without repeating the tutorial and validates the v5 fields', () => {
    const old = {
      ...data,
      version: 4,
      tutorial: undefined,
      dailyGift: undefined,
      sleepRewardPending: undefined,
      baby: { ...data.baby, asleep: true },
    };
    expect(parse(JSON.stringify(old))).toEqual({ ...data, baby: old.baby });
    const current: SaveData = {
      ...data,
      tutorial: 'sleep',
      dailyGift: { day: 20800, streak: 7 },
      sleepRewardPending: true,
    };
    expect(parse(serialize(current))).toEqual(current);
    for (const invalid of [
      { tutorial: 'unknown' },
      { sleepRewardPending: null },
      { dailyGift: undefined },
      { dailyGift: { day: 3.1, streak: 1 } },
      { dailyGift: { day: 10, streak: 1.1 } },
      { dailyGift: { day: 10, streak: 0 } },
      { dailyGift: { day: 10, streak: 8 } },
    ]) {
      expect(parse(JSON.stringify({ ...current, ...invalid }))).toBeNull();
    }
  });
  it('migrates v5 with no greeting and accepts an unbounded streak in v6', () => {
    const current: SaveData = {
      ...data,
      tutorial: 'sleep',
      dailyGift: { day: 20800, streak: 7 },
      greeting: { day: 20800, streak: 55 },
    };
    const v5 = { ...current, version: 5, greeting: undefined };
    expect(parse(JSON.stringify(v5))).toEqual({ ...current, greeting: null });
    expect(parse(serialize(current))).toEqual(current);
    for (const greeting of [
      undefined,
      [],
      { day: 1.5, streak: 1 },
      { day: 1, streak: 0 },
      { day: 1, streak: 1.5 },
      { day: 1, streak: Number.MAX_SAFE_INTEGER + 1 },
    ]) {
      expect(parse(JSON.stringify({ ...current, greeting }))).toBeNull();
    }
  });
  it('clears the current save while preserving the backup', () => {
    const s = storage();
    save(s, data, 0);
    s.setItem(SAVE.backupKey, 'backup');
    clearSave(s);
    expect(hasSave(s)).toBe(false);
    expect(s.getItem(SAVE.backupKey)).toBe('backup');
    expect(() =>
      clearSave({
        ...s,
        removeItem: () => {
          throw Error();
        },
      }),
    ).not.toThrow();
  });
  it('backs up corrupt data and handles storage errors', () => {
    const s = storage();
    s.setItem(SAVE.key, '{');
    expect(load(s, 0)).toBeNull();
    expect(s.getItem(SAVE.backupKey)).toBe('{');
    expect(save(s, data, 1)).toBe(true);
    expect(s.getItem(SAVE.backupKey)).toBe('{');
    s.setItem(SAVE.key, '{');
    expect(hasSave(s)).toBe(false);
    const bad = {
      ...s,
      getItem: () => {
        throw Error();
      },
      setItem: () => {
        throw Error();
      },
    };
    expect(load(bad, 0)).toBeNull();
    expect(hasSave(bad)).toBe(false);
    expect(save(bad, data, 0)).toBe(false);
    expect(
      save(
        {
          ...s,
          setItem: () => {
            throw Error();
          },
        },
        data,
        0,
      ),
    ).toBe(false);
  });
  it('applies normal offline catch-up through exactly 24 hours', () => {
    const s = storage();
    expect(load(s, 0)).toBeNull();
    expect(save(s, data, 0)).toBe(true);
    expect(hasSave(s)).toBe(true);
    for (const hours of [2, 24]) {
      const now = hours * STATS.millisecondsPerHour;
      expect(load(s, now)).toEqual({
        data: { ...data, baby: tick(data.baby, now, { offline: true }) },
        offlineHours: hours,
        absent: false,
      });
    }
  });
  it.each([
    { asleep: false, sick: null },
    { asleep: true, sick: null },
    { asleep: false, sick: 'fever' },
  ] as const)('resets every stat after 24 hours for %o', (condition) => {
    const s = storage();
    const savedAt = 2 * STATS.millisecondsPerHour;
    const saved = { ...data, savedAt, baby: { ...data.baby, ...condition } };
    save(s, saved, savedAt);
    const loaded = load(s, savedAt + 24 * STATS.millisecondsPerHour + 1)!;
    expect(loaded).toEqual({
      data: {
        ...saved,
        baby: {
          ...saved.baby,
          health: 0,
          immunity: 0,
          mood: 0,
          fullness: 0,
          hygiene: 0,
          energy: 0,
        },
      },
      offlineHours: 24 + 1 / STATS.millisecondsPerHour,
      absent: true,
    });
    expect(isGameOver(loaded.data.baby)).toBe(true);
  });
  it('applies no offline penalty when the clock rolls back', () => {
    const s = storage();
    const saved = { ...data, savedAt: STATS.millisecondsPerHour };
    save(s, saved, saved.savedAt);
    expect(load(s, saved.savedAt - 1)).toEqual({
      data: saved,
      offlineHours: 0,
      absent: false,
    });
  });
  it('returns the comeback deadline 24 hours after the save', () => {
    expect(comeBackBefore(1234)).toBe(1234 + 24 * STATS.millisecondsPerHour);
  });
});
it('autosaves on interval, hidden and pagehide, and stops', () => {
  vi.useFakeTimers();
  const doc = new EventTarget() as Document;
  Object.defineProperty(doc, 'hidden', { value: true, configurable: true });
  const page = new EventTarget() as Window;
  const callback = vi.fn();
  const stop = startAutosave(callback, doc, page);
  vi.advanceTimersByTime(SAVE.autosaveMs);
  doc.dispatchEvent(new Event('visibilitychange'));
  page.dispatchEvent(new Event('pagehide'));
  expect(callback).toHaveBeenCalledTimes(2);
  Object.defineProperty(doc, 'hidden', { value: false });
  doc.dispatchEvent(new Event('visibilitychange'));
  vi.advanceTimersByTime(SAVE.autosaveMs);
  expect(callback).toHaveBeenCalledTimes(3);
  stop();
  vi.advanceTimersByTime(SAVE.autosaveMs);
  doc.dispatchEvent(new Event('visibilitychange'));
  page.dispatchEvent(new Event('pagehide'));
  expect(callback).toHaveBeenCalledTimes(3);
  vi.useRealTimers();
});
