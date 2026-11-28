import { LAYOUT } from '../config/layout';
import { STATS } from '../config/stats';
import type { BabyState } from './babyState';
export function interaction(state: BabyState, spam: boolean): BabyState {
  return spam
    ? { ...state, mood: Math.max(STATS.min, state.mood - LAYOUT.spamMood) }
    : state;
}
