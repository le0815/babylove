import { initialProgress, type ProgressState } from './progression';
import { initialInventory, type Inventory } from './inventory';
import { SAVE } from '../config/save';
import { lifecycle } from '../config/lifecycle';
import type { DailyGift } from './dailyGift';
import type { GreetingState } from './funLines';
import { isTutorialStep, type TutorialStep } from './tutorial';
import { STATS } from '../config/stats';
import { clearStats, tick, type BabyState } from './babyState';

export interface Storage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}
export type SaveData = {
  version: 6;
  tutorial: TutorialStep;
  dailyGift: DailyGift | null;
  greeting: GreetingState | null;
  sleepRewardPending: boolean;
  inventory: Inventory;
  progress: ProgressState;
  savedAt: number;
  profile: { gender: 'boy' | 'girl'; name: string; createdAt: number };
  baby: BabyState;
};
export const migrations: Record<number, (old: unknown) => unknown> = {
  5: (old) => ({ ...(old as object), version: 6, greeting: null }),
  4: (old) => ({
    ...(old as object),
    version: 5,
    tutorial: 'done',
    dailyGift: null,
    sleepRewardPending: false,
  }),
  3: (old) => {
    const value = old as { savedAt: number; profile: object };
    return {
      ...value,
      version: 4,
      profile: { ...value.profile, createdAt: value.savedAt },
    };
  },
  2: (old) => ({
    ...(old as object),
    version: 3,
    inventory: initialInventory(),
  }),
  1: (old) => ({ ...(old as object), version: 2, progress: initialProgress() }),
};
const object = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);
const finite = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value);

export function serialize(data: SaveData): string {
  return JSON.stringify(data);
}
export function parse(raw: string | null): SaveData | null {
  if (raw === null) return null;
  try {
    let value: unknown = JSON.parse(raw);
    if (!object(value) || !Number.isInteger(value.version)) return null;
    let version = value.version as number;
    if (version < 0 || version > SAVE.version) return null;
    while (version < SAVE.version) {
      const migrate = migrations[version];
      if (!migrate) return null;
      value = migrate(value);
      if (!object(value) || value.version !== version + 1) return null;
      version++;
    }
    if (
      !object(value) ||
      !finite(value.savedAt) ||
      !object(value.profile) ||
      !object(value.baby) ||
      !object(value.progress) ||
      !object(value.inventory)
    )
      return null;
    const { profile, baby, progress, inventory, dailyGift, greeting } = value;
    const validWindow = (w: unknown) =>
      object(w) &&
      finite(w.startedAt) &&
      Number.isInteger(w.count) &&
      (w.count as number) >= 0;
    if (
      !isTutorialStep(value.tutorial) ||
      typeof value.sleepRewardPending !== 'boolean' ||
      (dailyGift !== null &&
        (!object(dailyGift) ||
          !Number.isSafeInteger(dailyGift.day) ||
          !Number.isInteger(dailyGift.streak) ||
          (dailyGift.streak as number) < 1 ||
          (dailyGift.streak as number) > lifecycle.dailyGiftCoins.length)) ||
      (greeting !== null &&
        (!object(greeting) ||
          !Number.isSafeInteger(greeting.day) ||
          !Number.isSafeInteger(greeting.streak) ||
          (greeting.streak as number) < 1)) ||
      !object(inventory.counts) ||
      !object(inventory.owned) ||
      !object(inventory.cooldowns) ||
      !object(inventory.vaccinated) ||
      !Object.values(inventory.counts).every(
        (n) => Number.isSafeInteger(n) && (n as number) >= 0,
      ) ||
      !Object.values(inventory.owned).every((v) => typeof v === 'boolean') ||
      !Object.values(inventory.vaccinated).every(
        (v) => typeof v === 'boolean',
      ) ||
      !Object.values(inventory.cooldowns).every(finite) ||
      !Number.isInteger(progress.level) ||
      (progress.level as number) < 1 ||
      !finite(progress.exp) ||
      progress.exp < 0 ||
      !Number.isSafeInteger(progress.coins) ||
      (progress.coins as number) < 0 ||
      !validWindow(progress.careCoinsWindow) ||
      !validWindow(progress.petExpWindow) ||
      !Array.isArray(progress.milestonesSeen) ||
      !progress.milestonesSeen.every((m: unknown) => typeof m === 'string') ||
      (profile.gender !== 'boy' && profile.gender !== 'girl') ||
      typeof profile.name !== 'string' ||
      !finite(profile.createdAt) ||
      !Object.keys(STATS.initial).every(
        (key) =>
          finite(baby[key]) &&
          (baby[key] as number) >= STATS.min &&
          (baby[key] as number) <= STATS.max,
      ) ||
      !finite(baby.lastTickAt) ||
      typeof baby.asleep !== 'boolean' ||
      ![null, 'cold', 'fever', 'stomachache'].includes(
        baby.sick as string | null,
      )
    )
      return null;
    return value as SaveData;
  } catch {
    return null;
  }
}
const absenceResetMs = STATS.absenceResetHours * STATS.millisecondsPerHour;

export function comeBackBefore(savedAt: number): number {
  return savedAt + absenceResetMs;
}

export function resumeSaved(data: SaveData, now: number) {
  const lastSeenAt = data.savedAt;
  const elapsed = Math.max(0, now - lastSeenAt);
  const offlineHours = elapsed / STATS.millisecondsPerHour;
  if (elapsed > absenceResetMs) {
    return {
      data: { ...data, baby: clearStats(data.baby) },
      offlineHours,
      absent: true,
    };
  }
  return {
    data: {
      ...data,
      baby:
        now < lastSeenAt
          ? data.baby
          : tick(data.baby, now, {
              offline: true,
              musicMobile: !!data.inventory.owned.music_mobile,
            }),
    },
    offlineHours,
    absent: false,
  };
}

export function load(
  storage: Storage,
  now: number,
): { data: SaveData; offlineHours: number; absent: boolean } | null {
  try {
    const raw = storage.getItem(SAVE.key);
    const data = parse(raw);
    if (!data) {
      if (raw !== null) storage.setItem(SAVE.backupKey, raw);
      return null;
    }
    return resumeSaved(data, now);
  } catch {
    return null;
  }
}
export function save(storage: Storage, data: SaveData, now: number): boolean {
  try {
    const previous = storage.getItem(SAVE.key);
    if (previous !== null && parse(previous) === null) {
      storage.setItem(SAVE.backupKey, previous);
    }
    storage.setItem(SAVE.key, serialize({ ...data, savedAt: now }));
    return true;
  } catch {
    return false;
  }
}
export function hasSave(storage: Storage): boolean {
  try {
    return parse(storage.getItem(SAVE.key)) !== null;
  } catch {
    return false;
  }
}

export function clearSave(storage: Storage): void {
  try {
    storage.removeItem(SAVE.key);
  } catch {
    /* Storage may be unavailable. */
  }
}
