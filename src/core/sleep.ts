import { lifecycle } from '../config/lifecycle';
import { PROGRESSION } from '../config/progression';
import { STATS } from '../config/stats';
import { grantExp } from './progression';
import type { SaveData } from './save';

const settings = lifecycle.sleep;

export function changeSleep(save: SaveData, asleep: boolean) {
  if (save.baby.asleep === asleep) return { save, cry: false };
  const cry = !asleep && save.baby.energy < settings.tiredEnergy;
  return {
    save: {
      ...save,
      sleepRewardPending:
        asleep && save.baby.energy < settings.rewardStartBelow,
      baby: {
        ...save.baby,
        asleep,
        mood: cry
          ? Math.max(STATS.min, save.baby.mood - settings.wakeMoodPenalty)
          : save.baby.mood,
      },
    },
    cry,
  };
}

// Called with post-simulation stats and a monotonic timestamp on visible frames.
// fullSince belongs to the current online session and resets on hiding the page.
export function updateSleep(
  save: SaveData,
  fullSince: number | null,
  now: number,
) {
  if (!save.baby.asleep)
    return { save, fullSince: null, wake: false, reward: null };
  const nextFullSince =
    save.baby.energy >= STATS.max ? (fullSince ?? now) : null;
  const wake =
    nextFullSince !== null && now - nextFullSince >= settings.autoWakeMs;
  const reward =
    save.sleepRewardPending && save.baby.energy >= settings.rewardEnergy
      ? grantExp(save.progress, PROGRESSION.exp.sleep)
      : null;
  const rewarded = reward
    ? { ...save, progress: reward.state, sleepRewardPending: false }
    : save;
  return {
    save: wake ? changeSleep(rewarded, false).save : rewarded,
    fullSince: wake ? null : nextFullSince,
    wake,
    reward,
  };
}
