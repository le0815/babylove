import { CHARACTER } from '../config/character';
import { faceConfig, reactionFaces, type FaceKey } from '../config/face';
import { STATS } from '../config/stats';
import { nextBlinkAt, sampleBlink, type AnimState } from './animState';
import type { BabyState } from './babyState';

export type FaceTransition = {
  kind: 'sleep' | 'wake';
  startedAt: number;
};
export type TransitionFace = 'sleepy' | 'yawn' | 'eyes_closed';

export function sampleFaceTransition(
  transition: FaceTransition,
  now: number,
): TransitionFace | null {
  let elapsed = now - transition.startedAt;
  if (transition.kind === 'sleep') {
    const { drowsyMs, yawnMs, settleMs } = faceConfig.sleep;
    if (elapsed < drowsyMs) return 'sleepy';
    elapsed -= drowsyMs;
    if (elapsed < yawnMs) return 'yawn';
    return elapsed < yawnMs + settleMs ? 'sleepy' : null;
  }
  const { closedMs, drowsyMs } = faceConfig.wake;
  if (elapsed < closedMs) return 'eyes_closed';
  elapsed -= closedMs;
  if (elapsed < drowsyMs) return 'sleepy';
  return elapsed < drowsyMs + CHARACTER.blink.durationMs ? 'eyes_closed' : null;
}

type FaceBlink = { startedAt: number; second: boolean };
export function sampleFaceBlink(
  blink: FaceBlink | null,
  now: number,
  rng: () => number,
) {
  return blink
    ? sampleBlink(blink.startedAt, now, rng, blink.second)
    : { startedAt: nextBlinkAt(now, rng), second: false, weight: 0 };
}

type FaceReaction = Pick<AnimState, 'zone' | 'startedAt' | 'endsAt'> & {
  key: AnimState['key'] | 'tickle';
};

export function chooseFace(
  {
    asleep,
    transition,
    reaction,
    stats,
    eating,
    blinking,
  }: {
    asleep: boolean;
    transition: TransitionFace | null;
    reaction: Readonly<FaceReaction> | null;
    stats: Pick<BabyState, 'fullness' | 'sick' | 'mood' | 'energy'>;
    eating: boolean;
    blinking: boolean;
  },
  now: number,
): FaceKey {
  if (asleep) return 'eyes_closed';
  if (transition) return transition;

  const active = reaction && now < reaction.endsAt ? reaction : null;
  const key = active?.key;
  const mapped = key && reactionFaces[key];
  if (mapped === 'cry') return mapped;
  if (eating) return reactionFaces.eat;

  if (active) {
    const elapsed = now - active.startedAt;
    if (
      elapsed < faceConfig.surpriseMs &&
      (key === 'tickle' ||
        ((key === 'laugh' || key === 'giggle') &&
          active.zone !== null &&
          faceConfig.surpriseTapZones.includes(active.zone)))
    )
      return 'surprise';
    if (key === 'soothe' && stats.energy < CHARACTER.idle.tiredEnergy)
      return 'sleepy';
    if (
      mapped &&
      key !== 'eat' &&
      (key !== 'grasp' || elapsed >= faceConfig.graspHappyMs)
    )
      return mapped;
  }
  if (stats.fullness < STATS.hungry || stats.sick || stats.mood < STATS.moodSad)
    return 'pout';
  return blinking ? 'eyes_closed' : 'neutral';
}
