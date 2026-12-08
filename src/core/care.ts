import { ITEMS, type ItemKey, type ItemDefinition } from '../config/items';
import { feedConfig } from '../config/itemTray';
import { STATS } from '../config/stats';
import type { StatKey } from './babyState';
import { grantCare } from './progression';
import type { SaveData } from './save';
export function itemAvailability(save: SaveData, key: ItemKey, now: number) {
  const item: ItemDefinition = ITEMS[key];
  if (save.progress.level < item.unlock) return 'locked';
  if (item.passive) return 'empty';
  if (
    item.kind === 'consumable'
      ? (save.inventory.counts[key] ?? 0) <= 0
      : !save.inventory.owned[key] || !!save.inventory.vaccinated[key]
  )
    return 'empty';
  if ((save.inventory.cooldowns[key] ?? 0) > now) return 'cooldown';
  if (item.tab === 'food' && save.baby.fullness > feedConfig.fullnessLimit)
    return 'refused';
  return 'ok';
}

export function useItem(
  save: SaveData,
  key: ItemKey,
  now: number,
  consumeOnly = false,
) {
  const item: ItemDefinition = ITEMS[key];
  const result = itemAvailability(save, key, now);
  if (result !== 'ok')
    return {
      save,
      result,
      expGained: 0,
      coinsGained: 0,
      levelUps: [],
      milestones: [],
      soothe: false,
    } as const;
  const baby = { ...save.baby };
  for (const [stat, amount] of Object.entries(
    consumeOnly ? {} : item.effects,
  ) as [StatKey, number][])
    baby[stat] = Math.max(STATS.min, Math.min(STATS.max, baby[stat] + amount));
  const inventory = {
    ...save.inventory,
    counts: { ...save.inventory.counts },
    cooldowns: { ...save.inventory.cooldowns },
    vaccinated: { ...save.inventory.vaccinated },
  };
  if (item.kind === 'consumable')
    inventory.counts[key] = (inventory.counts[key] ?? 0) - 1;
  if (item.cooldownMs) inventory.cooldowns[key] = now + item.cooldownMs;
  if (item.kind === 'once') inventory.vaccinated[key] = true;
  const reward =
    !consumeOnly && item.action && item.primary
      ? grantCare(save.progress, item.action, save.baby[item.primary], now)
      : null;
  return {
    save: {
      ...save,
      baby,
      inventory,
      progress: reward?.state ?? save.progress,
    },
    result: 'ok' as const,
    expGained: reward?.expGained ?? 0,
    coinsGained: reward?.coinsGained ?? 0,
    levelUps: reward?.levelUps ?? [],
    milestones: reward?.milestones ?? [],
    soothe: key === 'pacifier',
    ...(reward?.stageChanged ? { stageChanged: reward.stageChanged } : {}),
  };
}
