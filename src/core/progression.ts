import { PROGRESSION, expRequired, levelReward } from '../config/progression';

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
  const state = {
    ...input,
    careCoinsWindow: windowAt(input.careCoinsWindow, now),
    petExpWindow: windowAt(input.petExpWindow, now),
    milestonesSeen: [...input.milestonesSeen],
  };
  const previousStage = stageOf(state.level);
  const levelUps: number[] = [];
  const milestones: string[] = [];
  let expGained = 0;
  let coinsGained = 0;
  if (
    statBefore <= PROGRESSION.statLimit &&
    (action !== 'pet' || state.petExpWindow.count < PROGRESSION.petExpLimit)
  ) {
    expGained = PROGRESSION.exp[action];
    if (action === 'pet') state.petExpWindow.count += expGained;
    if (state.careCoinsWindow.count < PROGRESSION.careCoinLimit) {
      state.careCoinsWindow.count++;
      state.coins++;
      coinsGained++;
    }
    state.exp += expGained;
    while (state.exp >= expRequired(state.level)) {
      state.exp -= expRequired(state.level);
      state.level++;
      levelUps.push(state.level);
      const reward = levelReward(state.level);
      state.coins += reward;
      coinsGained += reward;
      const milestone = PROGRESSION.milestones[state.level];
      if (milestone && !state.milestonesSeen.includes(milestone)) {
        state.milestonesSeen.push(milestone);
        milestones.push(milestone);
      }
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
