import { createBaby } from './babyState';
import { initialInventory } from './inventory';
import { initialProgress } from './progression';
import type { SaveData } from './save';
export const validName = (name: string): boolean => {
  const n = name.trim();
  return n.length >= 1 && n.length <= 12;
};
export function newGame(
  gender: 'boy' | 'girl',
  name: string,
  now: number,
): SaveData {
  return {
    version: 4,
    savedAt: now,
    profile: { gender, name: name.trim(), createdAt: now },
    baby: createBaby(now),
    progress: initialProgress(),
    inventory: initialInventory(),
  };
}
