import { INITIAL_INVENTORY } from '../config/newGame';
import { ITEMS, type ItemKey, type ItemDefinition } from '../config/items';
import { spendCoins } from './progression';
import type { SaveData } from './save';
export type Inventory = {
  counts: Partial<Record<ItemKey, number>>;
  owned: Partial<Record<ItemKey, boolean>>;
  cooldowns: Partial<Record<ItemKey, number>>;
  vaccinated: Partial<Record<ItemKey, boolean>>;
};
export function initialInventory(): Inventory {
  return {
    counts: { ...INITIAL_INVENTORY },
    owned: {},
    cooldowns: {},
    vaccinated: {},
  };
}
export function buy(save: SaveData, key: ItemKey, _now: number) {
  void _now;
  const item: ItemDefinition = ITEMS[key];
  if (save.progress.level < item.unlock)
    return { save, result: 'locked' as const };
  if (item.kind !== 'consumable' && save.inventory.owned[key])
    return { save, result: 'owned' as const };
  const progress = spendCoins(save.progress, item.price);
  if (!progress) return { save, result: 'no_coins' as const };
  const inventory = {
    ...save.inventory,
    counts: { ...save.inventory.counts },
    owned: { ...save.inventory.owned },
  };
  if (item.kind === 'consumable')
    inventory.counts[key] = (inventory.counts[key] ?? 0) + 1;
  else inventory.owned[key] = true;
  return { save: { ...save, progress, inventory }, result: 'ok' as const };
}
