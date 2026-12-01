import { CHARACTER } from '../config/character';
import { LAYOUT } from '../config/ui';

const { blendMs, blink, idle, reactions } = CHARACTER;
export type Reaction = keyof typeof reactions;
export type Zone = keyof typeof tapReactions;

const tapReactions = {
  head: 'laugh',
  cheek_L: 'giggle',
  cheek_R: 'giggle',
  chest: 'giggle',
  belly: 'giggle',
  hand_L: 'grasp',
  hand_R: 'grasp',
  foot_L: 'kick',
  foot_R: 'kick',
} as const;

export type AnimationLayer = {
  key: Reaction;
  zone: Zone | null;
  strength: number;
  motion: number;
};

export type AnimState = {
  key: Reaction;
  zone: Zone | null;
  startedAt: number;
  endsAt: number;
  priority: number;
  from: AnimationLayer[];
  authored?: boolean;
};

export function zoneOf(target: string | null): Zone | null {
  if (!target?.startsWith('hit_')) return null;
  const zone = target.slice(4);
  return Object.hasOwn(tapReactions, zone) ? (zone as Zone) : null;
}

export function canPet(zone: Zone | null): boolean {
  return (
    zone === 'head' ||
    zone === 'chest' ||
    zone === 'belly' ||
    zone === 'cheek_L' ||
    zone === 'cheek_R'
  );
}

export function activeReaction(state: AnimState | null, now: number) {
  return state && now < state.endsAt ? state : null;
}

export function sampleReaction(
  state: AnimState | null,
  now: number,
): AnimationLayer[] {
  state = activeReaction(state, now);
  if (!state) return [];
  const { durationMs, morph, angle, cycles } = reactions[state.key];
  const elapsed = Math.max(0, now - state.startedAt);
  const blend = Math.min(1, elapsed / blendMs);
  const release = Math.min(1, (state.endsAt - now) / blendMs);
  const progress = (elapsed % durationMs) / durationMs;
  const looping = isLoop(state.key);
  const envelope =
    looping || state.key === 'refuse' ? 1 : Math.sin(Math.PI * progress);
  const strength = blend * release * envelope;
  const incoming = {
    key: state.key,
    zone: state.zone,
    strength: (state.authored ? blend * release : strength) * morph,
    motion: strength * angle * Math.sin(2 * Math.PI * cycles * progress),
  };
  if (blend >= 1) return [incoming];

  const outgoing = state.from.map((layer) => ({
    ...layer,
    strength: layer.strength * (1 - blend),
    motion: layer.motion * (1 - blend),
  }));
  const matching = outgoing.find(
    (layer) => layer.key === incoming.key && layer.zone === incoming.zone,
  );
  if (matching) {
    matching.strength += incoming.strength;
    matching.motion += incoming.motion;
  } else {
    outgoing.push(incoming);
  }
  return outgoing;
}

export function isLoop(key: Reaction) {
  return 'loop' in reactions[key];
}

export function startReaction(
  state: AnimState | null,
  key: Reaction,
  now: number,
  zone: Zone | null = null,
  priority: number = reactions[key].priority,
): AnimState | null {
  const current = activeReaction(state, now);
  if (
    current &&
    current.priority > priority &&
    !(key === 'soothe' && (current.key === 'cry' || current.key === 'refuse'))
  )
    return state;
  return {
    key,
    zone,
    priority,
    startedAt: now,
    endsAt:
      isLoop(key) && key !== 'pet' ? Infinity : now + reactions[key].durationMs,
    from: sampleReaction(current, now),
  };
}

type TouchHistory = { taps: readonly number[]; refusedAt: number };
export const emptyTouches: TouchHistory = { taps: [], refusedAt: -Infinity };

export function resolveTouch(
  history: TouchHistory,
  gesture: 'tap' | 'stroke' | 'hold',
  zone: Zone,
  now: number,
  current: Reaction | null,
  asleep: boolean,
): {
  history: TouchHistory;
  key: Reaction | null;
  mood: 'gain' | 'spam' | null;
} {
  const result = { history, key: null, mood: null };
  if (gesture === 'hold')
    return { ...result, history: emptyTouches, key: 'soothe' };
  if (current === 'cry') return result;
  if (asleep)
    return { ...result, key: gesture === 'tap' ? 'sleep_stir' : null };
  if (gesture === 'stroke')
    return canPet(zone) ? { ...result, key: 'pet', mood: 'gain' } : result;

  const taps = [
    ...history.taps.filter((tap) => now - tap <= LAYOUT.spamMs),
    now,
  ];
  if (now - history.refusedAt <= LAYOUT.spamMs)
    return { history: emptyTouches, key: 'cry', mood: null };
  if (taps.length > LAYOUT.spamCount)
    return { history: { taps, refusedAt: now }, key: 'refuse', mood: 'spam' };
  return {
    history: { ...history, taps },
    key: tapReactions[zone],
    mood: 'gain',
  };
}

export function nextIdleAt(now: number, rng: () => number) {
  return now + idle.minMs + rng() * (idle.maxMs - idle.minMs);
}

const idleActions = ['look_around', 'wave_arms', 'kick', 'yawn'] as const;
export function chooseIdle(energy: number, rng: () => number): Reaction {
  const yawnWeight = energy < idle.tiredEnergy ? idle.tiredYawnWeight : 1;
  return idleActions[
    Math.min(
      idleActions.length - 1,
      Math.floor(rng() * (idleActions.length - 1 + yawnWeight)),
    )
  ];
}

export function nextBlinkAt(now: number, rng: () => number): number {
  return (
    now +
    blink.minIntervalMs +
    rng() * (blink.maxIntervalMs - blink.minIntervalMs)
  );
}

export function sampleBlink(
  startedAt: number,
  now: number,
  rng: () => number,
  second = false,
) {
  const progress = (now - startedAt) / blink.durationMs;
  if (progress >= 1) {
    const double = !second && rng() < blink.doubleChance;
    return {
      startedAt: double ? now + blink.doubleGapMs : nextBlinkAt(now, rng),
      weight: 0,
      second: double,
    };
  }
  return {
    startedAt,
    weight: progress > 0 ? Math.sin(Math.PI * progress) : 0,
    second,
  };
}
