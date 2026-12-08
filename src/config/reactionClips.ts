import type { Reaction } from '../core/animState';

export type ReactionPose = 'stand' | 'seat' | 'tub' | 'lie' | 'sleep';

export const reactionClips = {
  fadeMs: 300,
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
