import {
  PROGRESSION,
  expRequired,
  levelReward,
  type Milestone,
} from '../config/progression';

type Window = { startedAt: number; count: number };
export type ProgressState = {
  level: number;
  exp: number;
  coins: number;
  careCoinsWindow: Window;
  petExpWindow: Window;
  milestonesSeen: string[];
};
export type CareAction = keyof typeof PROGRESSION.exp;
export const initialProgress = (): ProgressState => ({
  level: 1,
  exp: 0,
  coins: PROGRESSION.initialCoins,
  careCoinsWindow: { startedAt: 0, count: 0 },
  petExpWindow: { startedAt: 0, count: 0 },
  milestonesSeen: [],
});
export const stageOf = (level: number): 'newborn' | 'infant' | 'toddler' =>
  level <= 10 ? 'newborn' : level <= 20 ? 'infant' : 'toddler';
const windowAt = (window: Window, now: number): Window =>
  now < window.startedAt || now - window.startedAt >= PROGRESSION.hourMs
    ? { startedAt: now, count: 0 }
    : { ...window };
export function grantCare(
  input: ProgressState,
  action: CareAction,
  statBefore: number,
  now: number,
) {
  const petExpWindow = windowAt(input.petExpWindow, now);
  const allowed =
    statBefore <= PROGRESSION.statLimit &&
    (action !== 'pet' || petExpWindow.count < PROGRESSION.petExpLimit);
  const exp = allowed ? PROGRESSION.exp[action] : 0;
  const careCoinsWindow = windowAt(input.careCoinsWindow, now);
  if (action === 'pet') petExpWindow.count += exp;
  const coin = Number(
    allowed && careCoinsWindow.count < PROGRESSION.careCoinLimit,
  );
  careCoinsWindow.count += coin;
  const reward = grantExp(
    { ...input, careCoinsWindow, petExpWindow, coins: input.coins + coin },
    exp,
  );
  return { ...reward, coinsGained: reward.coinsGained + coin };
}

export function grantExp(input: ProgressState, expGained: number) {
  const state = { ...input, milestonesSeen: [...input.milestonesSeen] };
  const previousStage = stageOf(state.level);
  const levelUps: number[] = [];
  const milestones: Milestone[] = [];
  let coinsGained = 0;
  state.exp += expGained;
  while (expGained > 0 && state.exp >= expRequired(state.level)) {
    state.exp -= expRequired(state.level);
    state.level++;
    levelUps.push(state.level);
    const reward = levelReward(state.level);
    state.coins += reward;
    coinsGained += reward;
    const milestone =
      PROGRESSION.milestones[
        state.level as keyof typeof PROGRESSION.milestones
      ];
    if (milestone && !state.milestonesSeen.includes(milestone)) {
      state.milestonesSeen.push(milestone);
      milestones.push(milestone);
    }
  }
  const stage = stageOf(state.level);
  return {
    state,
    expGained,
    coinsGained,
    levelUps,
    ...(stage !== previousStage ? { stageChanged: stage } : {}),
    milestones,
  };
}
export function spendCoins(
  state: ProgressState,
  n: number,
): ProgressState | null {
  if (!Number.isSafeInteger(n) || n < 0 || state.coins < n) return null;
  return { ...state, coins: state.coins - n };
}
