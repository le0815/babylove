import type { Reaction } from '../core/animState';
import type { ClipSanitizeConfig } from '../core/clipSanitizer';
import type { ReactionPose } from './reactionClips';

export const clipSetQuery = 'meshy';
export const clipSets = ['false', 'true', 'all'] as const;
export type ClipSet = (typeof clipSets)[number];

export const bassinetClips = {
  awake: 'bassinet_idle',
  fall: 'fall_asleep',
  asleep: 'sleep_idle',
  wake: 'wake_up',
} as const;

export const meshyBassinetClips = {
  awake: 'meshy_bassinet_idle',
  fall: 'meshy_fall_asleep',
  asleep: 'meshy_sleep_idle',
  wake: 'meshy_wake_up',
} as const satisfies Record<keyof typeof bassinetClips, string>;

export const clipFades = {
  bassinetSeconds: 0.25,
  fullBodyReactionMs: 380,
  bassinetLieMs: 550,
  heldCryMs: 750,
};

export const clipSanitizeConfig: ClipSanitizeConfig = {
  fps: 30,
  spikeDeg: 25,
  maxCluster: 6,
  maxDegPerSec: 360,
  maxPosMetersPerSec: 0.15,
  maxPasses: 48,
  meshyHeadMaxDeg: 26,
};

// Left arm keys around the baked IK flips in the 30 fps Blender takes.
export const bassinetArmKeyRanges: Readonly<
  Record<string, readonly [number, number]>
> = {
  [bassinetClips.fall]: [70, 73],
  [bassinetClips.wake]: [6, 9],
};

export const meshyIdlePools: Readonly<Record<string, readonly string[]>> = {
  stand_idle: ['meshy_stand_idle', 'meshy_stand_look', 'meshy_stand_wave'],
  highchair_idle: ['meshy_highchair_idle', 'meshy_highchair_var'],
  tub_idle: ['meshy_tub_idle'],
  lie_idle: ['meshy_lie_idle', 'meshy_lie_var'],
};

export const meshyReactions: Readonly<
  Record<ReactionPose, Partial<Record<Reaction, string>>>
> = {
  stand: {
    laugh: 'meshy_laugh_stand',
    giggle: 'meshy_giggle_stand',
    kick: 'meshy_kick_stand',
    pet: 'meshy_pet_stand',
    soothe: 'meshy_soothe_stand',
    refuse: 'meshy_refuse_stand',
    cry: 'meshy_cry_stand',
    yawn: 'meshy_yawn_stand',
  },
  seat: {
    laugh: 'meshy_laugh_highchair',
    cry: 'meshy_cry_highchair',
    refuse: 'meshy_refuse_highchair',
    eat: 'meshy_bottle_highchair',
    kick: 'meshy_kick_seat',
  },
  tub: {
    laugh: 'meshy_laugh_tub',
    cry: 'meshy_cry_tub',
  },
  lie: {
    laugh: 'meshy_laugh_lie',
    giggle: 'meshy_giggle_lie',
    kick: 'meshy_kick_lie',
    cry: 'meshy_cry_lie',
    pet: 'meshy_pet_lie',
    soothe: 'meshy_soothe_lie',
  },
  sleep: {},
};
