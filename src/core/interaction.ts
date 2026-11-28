import { LAYOUT } from '../config/layout';
import { STATS } from '../config/stats';
import type { BabyState } from './babyState';
export function interaction(state: BabyState, spam: boolean): BabyState {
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
