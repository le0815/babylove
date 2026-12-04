import type { Reaction } from '../core/animState';
import type { TrayKey } from './itemTray';

export const audioConfig = {
  basePath: 'assets/audio/',
  formats: ['ogg', 'm4a'],
  musicVolume: 0.5,
  effectsVolume: 0.55,
  scrubIntervalMs: 330,
  effects: [
    'laugh',
    'giggle',
    'pout',
    'cry',
    'suckle',
    'chew',
    'scrub',
    'shower',
    'light_on',
    'light_off',
    'ui',
    'buy',
    'coin',
    'level',
    'wipe',
    'diaper',
    'touch',
  ],
  music: ['day', 'lullaby'],
} as const;

export type Effect = (typeof audioConfig.effects)[number];
export type Music = (typeof audioConfig.music)[number];

export const reactionSounds: Partial<Record<Reaction, Effect>> = {
  laugh: 'laugh',
  giggle: 'giggle',
  refuse: 'pout',
  cry: 'cry',
  grasp: 'touch',
  kick: 'touch',
  pet: 'touch',
  soothe: 'touch',
  sleep_stir: 'touch',
};

export const itemSounds: Partial<Record<TrayKey, Effect>> = {
  milk_bottle: 'suckle',
  vitamin_d: 'chew',
  fever_syrup: 'chew',
  wet_wipe: 'wipe',
  diaper_s: 'diaper',
};
