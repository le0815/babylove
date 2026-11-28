import { initialInventory } from '../../src/core/inventory';
import { describe, expect, it, vi } from 'vitest';
import { initialProgress } from '../../src/core/progression';
import { SAVE } from '../../src/config/save';
import { STATS } from '../../src/config/stats';
import { createBaby, tick } from '../../src/core/babyState';
import {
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
  version: 4,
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
      JSON.stringify({ ...data, version: 5 }),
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
  it('saves and applies offline time, capped and protected from clock rollback', () => {
    const s = storage();
    expect(load(s, 0)).toBeNull();
    expect(save(s, data, 0)).toBe(true);
    expect(hasSave(s)).toBe(true);
    for (const hours of [2, 100]) {
      const now = hours * STATS.millisecondsPerHour;
      expect(load(s, now)).toEqual({
        data: { ...data, baby: tick(data.baby, now, { offline: true }) },
        offlineHours: Math.min(hours, STATS.offlineMaxHours),
      });
    }
    expect(load(s, -1)).toEqual({ data, offlineHours: 0 });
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
  expect(callback).toHaveBeenCalledTimes(3);
  Object.defineProperty(doc, 'hidden', { value: false });
  doc.dispatchEvent(new Event('visibilitychange'));
  expect(callback).toHaveBeenCalledTimes(3);
  stop();
  vi.advanceTimersByTime(SAVE.autosaveMs);
  doc.dispatchEvent(new Event('visibilitychange'));
  page.dispatchEvent(new Event('pagehide'));
  expect(callback).toHaveBeenCalledTimes(3);
  vi.useRealTimers();
});
