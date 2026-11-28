import { ITEMS } from '../config/items';
import { STATS } from '../config/stats';
import { grantCare } from './progression';
import type { SaveData } from './save';

export function useItem(save: SaveData, key: keyof typeof ITEMS, now: number) {
  const item = ITEMS[key];
  if (key === 'milk_bottle' && save.baby.fullness > 90)
    return {
      save,
      result: 'refused' as const,
      expGained: 0,
      coinsGained: 0,
      levelUps: [],
      milestones: [],
    };
  // TODO: consume inventory when the shop and inventory are implemented in T1.6.
  const before = save.baby[item.stat];
  const baby = {
    ...save.baby,
    [item.stat]: Math.min(STATS.max, before + item.amount),
    mood: Math.min(STATS.max, save.baby.mood + item.mood),
  };
  const reward = item.action
    ? grantCare(save.progress, item.action, before, now)
    : null;
  return {
    save: { ...save, baby, progress: reward?.state ?? save.progress },
    result: 'ok' as const,
    expGained: reward?.expGained ?? 0,
    coinsGained: reward?.coinsGained ?? 0,
    levelUps: reward?.levelUps ?? [],
    milestones: reward?.milestones ?? [],
    ...(reward?.stageChanged ? { stageChanged: reward.stageChanged } : {}),
  };
}
