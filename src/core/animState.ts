import { RENDER } from '../config/render';

const { blendMs, blink, reactions } = RENDER.babyAnimation;

export type Reaction = keyof typeof reactions;

type Pose = { smile: number; cry: number; angle: number };
type AnimState = { key: Reaction; startedAt: number; from: Pose } | null;

const neutral: Pose = { smile: 0, cry: 0, angle: 0 };

export function sampleReaction(state: AnimState, now: number) {
  if (!state) return { key: null, pose: neutral };
  const { durationMs, morph, angle, cycles } = reactions[state.key];
  const elapsed = Math.max(0, now - state.startedAt);
  if (elapsed >= durationMs) return { key: null, pose: neutral };

  const progress = elapsed / durationMs;
  const blend = Math.min(1, elapsed / blendMs);
  const envelope = Math.sin(Math.PI * progress);
  const face = morph * envelope;
  const wiggle = angle * envelope * Math.sin(2 * Math.PI * cycles * progress);
  const outgoing = 1 - blend;

  return {
    key: state.key,
    pose: {
      smile:
        state.from.smile * outgoing + (state.key === 'cry' ? 0 : face) * blend,
      cry: state.from.cry * outgoing + (state.key === 'cry' ? face : 0) * blend,
      angle: state.from.angle * outgoing + wiggle * blend,
    },
  };
}

export function startReaction(
  state: AnimState,
  key: Reaction,
  now: number,
): AnimState {
  const current = sampleReaction(state, now);
  if (current.key && reactions[current.key].priority > reactions[key].priority)
    return state;
  return { key, startedAt: now, from: current.pose };
}

export function nextBlinkAt(now: number, rng: () => number): number {
  return (
    now +
    blink.minIntervalMs +
    rng() * (blink.maxIntervalMs - blink.minIntervalMs)
  );
}

export function sampleBlink(startedAt: number, now: number, rng: () => number) {
  const progress = (now - startedAt) / blink.durationMs;
  if (progress >= 1) return { startedAt: nextBlinkAt(now, rng), weight: 0 };
  return { startedAt, weight: progress > 0 ? Math.sin(Math.PI * progress) : 0 };
}
