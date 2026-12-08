import type { SaveData } from './save';
import { grantCare } from './progression';
import { CHARACTER } from '../config/character';
import { LAYOUT } from '../config/ui';
import { STATS } from '../config/stats';
import type { BabyState } from './babyState';
export function interaction(
  state: BabyState,
  spam: boolean | 'gain',
): BabyState {
  if (spam === 'gain')
    return {
      ...state,
      mood: Math.min(STATS.max, state.mood + CHARACTER.mood.touchGain),
    };
  return spam
    ? { ...state, mood: Math.max(STATS.min, state.mood - LAYOUT.spamMood) }
    : state;
}

export function classifyTouch(input: {
  localY: number;
  moved: boolean;
  recentTouches: number;
  asleep: boolean;
  crying: boolean;
}): 'head' | 'belly' | 'swipe' | 'spam' | 'ignored' {
  if (input.asleep || input.crying) return 'ignored';
  if (input.recentTouches > LAYOUT.spamCount) return 'spam';
  if (input.moved) return 'swipe';
  return input.localY < LAYOUT.headBoundary ? 'head' : 'belly';
}

// The ledger belongs to the runtime session and shares a rolling cap across
// all positive touch reactions.
export function rewardTouch(
  save: SaveData,
  recent: readonly number[],
  now: number,
) {
  const state = save.baby;
  const touches = recent.filter(
    (time) => now - time < STATS.millisecondsPerHour,
  );
  if (
    touches.length >= CHARACTER.mood.maxTouchesPerHour ||
    state.mood >= STATS.max
  )
    return { save, touches, reward: null };
  const reward = grantCare(save.progress, 'pet', state.mood, now);
  return {
    save: { ...save, baby: interaction(state, 'gain'), progress: reward.state },
    reward,
    touches: [...touches, now],
  };
}
