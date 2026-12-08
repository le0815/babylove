import { CHARACTER } from '../config/character';
import { faceConfig, reactionFaces, type FaceKey } from '../config/face';
import { STATS } from '../config/stats';
import { nextBlinkAt, sampleBlink, type AnimState } from './animState';
import type { BabyState } from './babyState';

export type FaceTransition = {
  kind: 'sleep' | 'wake';
  startedAt: number;
  durationMs: number;
};
export type TransitionFace = 'sleepy' | 'yawn' | 'eyes_closed' | 'neutral';

export function sampleFaceTransition(
  transition: FaceTransition,
  now: number,
): TransitionFace | null {
  const elapsed = now - transition.startedAt;
  const { durationMs } = transition;
  if (elapsed >= durationMs) return null;
  const progress = elapsed / durationMs;
  if (transition.kind === 'sleep') {
    const { yawnStart, yawnEnd } = faceConfig.sleep;
    if (progress < yawnStart) return 'sleepy';
    return progress < yawnEnd ? 'yawn' : 'eyes_closed';
  }
  const { sleepyStart, blinkStart } = faceConfig.wake;
  if (progress < sleepyStart) return 'eyes_closed';
  if (progress < blinkStart) return 'sleepy';
  return elapsed < durationMs * blinkStart + CHARACTER.blink.durationMs
    ? 'eyes_closed'
    : 'neutral';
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
