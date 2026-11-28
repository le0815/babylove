import type { SaveData, Storage } from './save';
export type Records = { bestLevel: number; longestDays: number };
export const RECORDS_KEY = 'babylove.records';
const DAY_MS = 86400000;
export function updateRecords(
  records: Records,
  save: SaveData,
  now: number,
): Records {
  return {
    bestLevel: Math.max(records.bestLevel, save.progress.level),
    longestDays: Math.max(
      records.longestDays,
      Math.max(0, Math.floor((now - save.profile.createdAt) / DAY_MS)),
    ),
  };
}
export function readRecords(storage: Storage): Records {
  try {
    const value = JSON.parse(storage.getItem(RECORDS_KEY) ?? 'null');
    return value &&
      Number.isSafeInteger(value.bestLevel) &&
      value.bestLevel >= 0 &&
      Number.isSafeInteger(value.longestDays) &&
      value.longestDays >= 0
      ? value
      : { bestLevel: 0, longestDays: 0 };
  } catch {
    return { bestLevel: 0, longestDays: 0 };
  }
}
export function saveRecords(
  storage: Storage,
  save: SaveData,
  now: number,
): Records {
  const records = updateRecords(readRecords(storage), save, now);
  try {
    storage.setItem(RECORDS_KEY, JSON.stringify(records));
  } catch {
    /* Storage may be unavailable. */
  }
  return records;
}
