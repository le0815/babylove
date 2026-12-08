import { lifecycle } from '../config/lifecycle';
import { SAVE } from '../config/save';
import { createBaby } from './babyState';
import { initialInventory } from './inventory';
import { initialProgress } from './progression';
import type { SaveData } from './save';
export const validName = (name: string): boolean => {
  const n = name.trim();
  return (
    n.length >= lifecycle.minNameLength && n.length <= lifecycle.maxNameLength
  );
};
export function newGame(
  gender: 'boy' | 'girl',
  name: string,
  now: number,
): SaveData {
  return {
    version: SAVE.version,
    tutorial: 'touch',
    dailyGift: null,
    sleepRewardPending: false,
    savedAt: now,
    profile: { gender, name: name.trim(), createdAt: now },
    baby: createBaby(now),
    progress: initialProgress(),
    inventory: initialInventory(),
  };
}
