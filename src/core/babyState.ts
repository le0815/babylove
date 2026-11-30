import { STATS } from '../config/stats';

export type StatKey = keyof typeof STATS.initial;
export type BabyState = Record<StatKey, number> & {
  sick: null | 'cold' | 'fever' | 'stomachache';
  asleep: boolean;
  lastTickAt: number;
};

const keys = Object.keys(STATS.initial) as StatKey[];
const clamp = (value: number, min: number) =>
  Math.max(min, Math.min(STATS.max, value));

export function createBaby(now: number): BabyState {
  return { ...STATS.initial, sick: null, asleep: false, lastTickAt: now };
}

export function clearStats(state: BabyState): BabyState {
  const result = { ...state };
  for (const key of keys) result[key] = STATS.min;
  return result;
}

export function tick(
  state: BabyState,
  now: number,
  { offline, musicMobile = false }: { offline: boolean; musicMobile?: boolean },
): BabyState {
  const hours = Math.max(
    0,
    (now - state.lastTickAt) / STATS.millisecondsPerHour,
  );
  const steps = Math.min(STATS.maxSteps, Math.ceil(hours / STATS.stepHours));
  const result = { ...state, lastTickAt: Math.max(state.lastTickAt, now) };
  for (const key of keys) result[key] = clamp(result[key], STATS.min);
  const floors = Object.fromEntries(
    keys.map((key) => [
      key,
      offline ? Math.min(result[key], STATS.offlineFloor) : STATS.min,
    ]),
  ) as Record<StatKey, number>;
  if (!steps) return result;
  const dt = hours / steps;
  for (let i = 0; i < steps; i++) {
    const sleepFactor = result.asleep ? STATS.sleepDecayMultiplier : 1;
    const decayFactor =
      sleepFactor * (offline ? STATS.offlineDecayMultiplier : 1);
    let healthRate = 0;
    if (result.fullness <= STATS.min) healthRate -= STATS.healthFullnessPenalty;
    if (result.hygiene < STATS.hygienePenaltyThreshold)
      healthRate -= STATS.healthHygienePenalty;
    if (result.energy <= STATS.min) healthRate -= STATS.healthEnergyPenalty;
    if (result.sick) healthRate -= STATS.healthSickPenalty;
    if (
      !result.sick &&
      result.fullness >= STATS.recoveryThreshold &&
      result.hygiene >= STATS.recoveryThreshold &&
      result.energy >= STATS.recoveryThreshold
    )
      healthRate += STATS.healthRecovery;
    result.health = clamp(
      result.health + healthRate * dt * (healthRate < 0 ? decayFactor : 1),
      floors.health,
    );
    result.immunity = clamp(
      result.immunity - STATS.decay.immunity * dt * decayFactor,
      floors.immunity,
    );
    result.mood = clamp(
      result.mood -
        STATS.decay.mood *
          dt *
          decayFactor *
          (result.sick ? STATS.sickMoodMultiplier : 1),
      floors.mood,
    );
    result.fullness = clamp(
      result.fullness - STATS.decay.fullness * dt * decayFactor,
      floors.fullness,
    );
    result.hygiene = clamp(
      result.hygiene - STATS.decay.hygiene * dt * decayFactor,
      floors.hygiene,
    );
    result.energy = clamp(
      result.energy +
        (result.asleep
          ? STATS.sleepEnergy * (musicMobile ? STATS.musicMobileMultiplier : 1)
          : -STATS.decay.energy * decayFactor) *
          dt,
      floors.energy,
    );
  }
  return result;
}

export function derive(state: BabyState) {
  const hungry = state.fullness < STATS.hungry;
  const sick = state.sick !== null;
  return {
    hungry,
    sick,
    healthy: !hungry && !sick,
    moodLevel:
      state.mood < STATS.moodSad
        ? ('sad' as const)
        : state.mood < STATS.moodHappy
          ? ('normal' as const)
          : ('happy' as const),
    warnings: keys.filter((key) => state[key] < STATS.warning),
  };
}
export function isGameOver(state: BabyState): boolean {
  return state.health < STATS.gameOver;
}
