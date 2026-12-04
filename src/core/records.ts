import { lifecycle } from '../config/lifecycle';
import { SAVE } from '../config/save';
import { STATS } from '../config/stats';
import type { SaveData, Storage } from './save';
export type Records = { bestLevel: number; longestDays: number };
export const RECORDS_KEY = SAVE.recordsKey;
const DAY_MS = lifecycle.hoursPerDay * STATS.millisecondsPerHour;
export function updateRecords(records: Records, save: SaveData): Records {
  return {
    bestLevel: Math.max(records.bestLevel, save.progress.level),
    longestDays: Math.max(
      records.longestDays,
      Math.max(0, Math.floor((save.savedAt - save.profile.createdAt) / DAY_MS)),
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
export function saveRecords(storage: Storage, save: SaveData): Records {
  const records = updateRecords(readRecords(storage), save);
  try {
    storage.setItem(RECORDS_KEY, JSON.stringify(records));
  } catch {
    /* Storage may be unavailable. */
  }
  return records;
}
