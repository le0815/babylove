import type { Reaction } from '../core/animState';

export type ReactionPose = 'stand' | 'seat' | 'tub' | 'lie' | 'sleep';

export const reactionClips = {
  fadeMs: 300,
  // These takes stretch from the sleep pose. Use a lighter blend as the
  // bassinet transitions through lie_idle to keep the sleeves seated.
  weight: { react_yawn_sleep: 0.45, react_wake: 0.45 } as Partial<
    Record<string, number>
  >,
  keys: {
    laugh: 'laugh',
    giggle: 'giggle',
    kick: 'kick',
    pet: 'pet',
    soothe: 'soothe',
    refuse: 'refuse',
    cry: 'cry',
    yawn: 'yawn',
    wake: 'wake',
    eat: 'bottle',
  } as Partial<Record<Reaction, string>>,
  suffixes: {
    stand: [''],
    seat: ['_seat', ''],
    tub: ['_tub', ''],
    lie: ['_lie', ''],
    sleep: ['_sleep', '_lie', ''],
  },
  kickSuffixes: {
    stand: ['_stand'],
    seat: ['_seat'],
    tub: ['_seat'],
    lie: [''],
    sleep: [''],
  },
  held: new Set(['pet', 'cry', 'bottle']),
} as const;
