import { hygiene, hygieneInput } from '../config/hygiene';
import { STATS } from '../config/stats';
import { bathHygiene, type Bath } from './bathCoverage';
import { grantCare } from './progression';
import type { SaveData } from './save';

export function settleBath(
  save: SaveData,
  bath: Bath,
  finished: boolean,
  now: number,
) {
  const reward = finished
    ? grantCare(save.progress, 'bath', save.baby.hygiene, now)
    : null;
  return {
    save: {
      ...save,
      baby: {
        ...save.baby,
        hygiene: Math.min(
          STATS.max,
          save.baby.hygiene + bathHygiene(bath, finished),
        ),
        mood: Math.min(
          STATS.max,
          save.baby.mood +
            (finished && save.baby.sick !== 'cold' ? hygiene.bathMood : 0),
        ),
      },
      progress: reward?.state ?? save.progress,
    },
    reward,
  };
}

export const dirtLevel = (value: number) =>
  hygiene.dirtyBelow.filter((threshold) => value < threshold).length;

export function scrubTime(
  previous: number,
  elapsed: number,
  speed: number,
  onBaby: boolean,
) {
  if (!onBaby || speed < hygieneInput.scrubMinSpeed || elapsed <= 0)
    return previous;
  return Math.min(
    hygiene.wipeMs,
    previous + Math.min(elapsed, hygieneInput.maxScrubSampleMs),
  );
}

type DiaperChange = { step: 'remove' | 'replace'; until: number };
export function startDiaper(value: number, now: number): DiaperChange | null {
  return value < hygiene.diaperThreshold
    ? { step: 'remove', until: now + hygiene.diaperLimitMs }
    : null;
}

export function diaperGesture(
  change: DiaperChange,
  now: number,
  down: number,
  onBaby: boolean,
) {
  if (now >= change.until) return { step: 'expired' as const };
  if (change.step === 'remove' && onBaby && down >= hygieneInput.diaperSwipe)
    return { ...change, step: 'replace' as const };
  if (change.step === 'replace' && onBaby && down <= -hygieneInput.diaperSwipe)
    return { step: 'done' as const };
  return change;
}
