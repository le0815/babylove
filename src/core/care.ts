import { ITEMS, type ItemKey, type ItemDefinition } from '../config/items';
import { STATS } from '../config/stats';
import type { StatKey } from './babyState';
import { grantCare } from './progression';
import type { SaveData } from './save';
export function useItem(save: SaveData, key: ItemKey, now: number) {
  const item: ItemDefinition = ITEMS[key];
  const fail = (result: 'refused' | 'empty' | 'cooldown' | 'locked') => ({
    save,
    result,
    expGained: 0,
    coinsGained: 0,
    levelUps: [],
    milestones: [],
    soothe: false,
  });
  if (save.progress.level < item.unlock) return fail('locked');
  if (item.passive) return fail('empty');
  if (
    item.kind === 'consumable'
      ? (save.inventory.counts[key] ?? 0) <= 0
      : !save.inventory.owned[key] || !!save.inventory.vaccinated[key]
  )
    return fail('empty');
  if ((save.inventory.cooldowns[key] ?? 0) > now) return fail('cooldown');
  if (key === 'milk_bottle' && save.baby.fullness > 90) return fail('refused');
  const baby = { ...save.baby };
  for (const [stat, amount] of Object.entries(item.effects) as [
    StatKey,
    number,
  ][])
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
    item.action && item.primary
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
