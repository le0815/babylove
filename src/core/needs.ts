import { needsConfig } from '../config/needs';
import { STATS } from '../config/stats';
import type { BabyState, StatKey } from './babyState';

type Schedule = {
  cryAt: number | null;
  cryUntil: number | null;
  cueAt: number | null;
};

export const emptyNeeds: Schedule = {
  cryAt: null,
  cryUntil: null,
  cueAt: null,
};
const stats = Object.keys(STATS.initial) as StatKey[];

export function updateNeeds(
  previous: Schedule,
  baby: BabyState,
  blocked: boolean,
  now: number,
  rng: () => number,
) {
  const eligible = !blocked && !baby.asleep;
  const hungry = baby.fullness < STATS.hungry;
  const tired = baby.health < STATS.warning;
  const canCry =
    eligible &&
    (hungry ||
      stats.filter((key) => baby[key] < STATS.warning).length >=
        needsConfig.lowStatsForCry);
  const canCue = eligible && (hungry || tired);
  const nextAt = ([min, max]: readonly [number, number]) =>
    now + min + rng() * (max - min);
  let cryAt = canCry
    ? (previous.cryAt ?? nextAt(needsConfig.cryIntervalMs))
    : null;
  let cryUntil = previous.cryUntil;
  let cueAt = canCue
    ? (previous.cueAt ?? nextAt(needsConfig.cueIntervalMs))
    : null;
  const stopCry = cryUntil !== null && (!canCry || now >= cryUntil);
  if (stopCry) cryUntil = null;
  let reaction: 'cry' | 'refuse' | 'yawn' | null = null;
  if (cryAt !== null && now >= cryAt) {
    reaction = 'cry';
    cryAt = nextAt(needsConfig.cryIntervalMs);
    cryUntil = now + needsConfig.cryDurationMs;
  } else if (cueAt !== null && now >= cueAt && cryUntil === null && !stopCry) {
    reaction = hungry ? 'refuse' : 'yawn';
    cueAt = nextAt(needsConfig.cueIntervalMs);
  }
  return { schedule: { cryAt, cryUntil, cueAt }, reaction, stopCry };
}
