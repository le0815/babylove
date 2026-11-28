import type { StatKey } from '../core/babyState';
import type { CareAction } from '../core/progression';
export type ItemDefinition = {
  price: number;
  unlock: number;
  kind: 'consumable' | 'durable' | 'once';
  cooldownMs?: number;
  passive?: boolean;
  tab: 'food' | 'hygiene' | 'toy' | 'medicine';
  effects: Partial<Record<StatKey, number>>;
  action?: CareAction;
  primary?: StatKey;
};
export const ITEMS = {
  milk_bottle: {
    price: 5,
    unlock: 1,
    kind: 'consumable',
    tab: 'food',
    effects: { fullness: 30, mood: 5 },
    action: 'feed',
    primary: 'fullness',
  },
  diaper_s: {
    price: 3,
    unlock: 1,
    kind: 'consumable',
    tab: 'hygiene',
    effects: { hygiene: 35 },
    action: 'diaper',
    primary: 'hygiene',
  },
  wet_wipe: {
    price: 1,
    unlock: 1,
    kind: 'consumable',
    tab: 'hygiene',
    effects: { hygiene: 10 },
  },
  baby_soap: {
    price: 4,
    unlock: 1,
    kind: 'consumable',
    tab: 'hygiene',
    effects: { hygiene: 40, mood: 5 },
    action: 'bath',
    primary: 'hygiene',
  },
  rattle: {
    price: 10,
    unlock: 1,
    kind: 'durable',
    cooldownMs: 1200000,
    tab: 'toy',
    effects: { mood: 10 },
    action: 'toy',
    primary: 'mood',
  },
  pacifier: {
    price: 8,
    unlock: 2,
    kind: 'durable',
    cooldownMs: 1800000,
    tab: 'toy',
    effects: { mood: 8 },
    action: 'toy',
    primary: 'mood',
  },
  vitamin_d: {
    price: 6,
    unlock: 3,
    kind: 'consumable',
    tab: 'medicine',
    effects: { immunity: 5, health: 3 },
  },
  fever_syrup: {
    price: 15,
    unlock: 3,
    kind: 'consumable',
    tab: 'medicine',
    effects: { health: 10 },
  },
  warm_blanket: {
    passive: true,
    price: 20,
    unlock: 4,
    kind: 'durable',
    tab: 'medicine',
    effects: {},
  },
  vaccine_hepb: {
    price: 30,
    unlock: 2,
    kind: 'once',
    tab: 'medicine',
    effects: { immunity: 25 },
  },
  vaccine_bcg: {
    price: 30,
    unlock: 6,
    kind: 'once',
    tab: 'medicine',
    effects: { immunity: 25 },
  },
  music_mobile: {
    passive: true,
    price: 35,
    unlock: 8,
    kind: 'durable',
    tab: 'toy',
    effects: {},
  },
} satisfies Record<string, ItemDefinition>;
export type ItemKey = keyof typeof ITEMS;
