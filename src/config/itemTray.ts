import type { ItemKey } from './items';
import type { Reaction } from '../core/animState';

export const trayItems = {
  home: [
    'rattle',
    'pacifier',
    'vitamin_d',
    'fever_syrup',
    'vaccine_hepb',
    'vaccine_bcg',
  ],
  kitchen: ['milk_bottle'],
  tub: ['baby_soap', 'wet_wipe'],
  changing: ['diaper_s', 'wet_wipe'],
  sleep: ['pacifier'],
} as const satisfies Record<string, readonly ItemKey[]>;

export const careGestures = {
  milk_bottle: 'eat',
  baby_soap: 'bath',
  wet_wipe: 'bath',
  diaper_s: 'kick',
  rattle: 'wave_arms',
  pacifier: 'soothe',
  vitamin_d: 'eat',
  fever_syrup: 'eat',
  vaccine_bcg: 'giggle',
  vaccine_hepb: 'giggle',
} as const satisfies Partial<Record<ItemKey, Reaction>>;

export type TrayKey = keyof typeof careGestures;
export const trayConfig = {
  previewSize: 96,
  previewPadding: 1.05,
  previewCamera: [0.55, 0.46, 1],
  previewCameraAbove: [0.55, 1.05, 1],
  sky: 0xfffaf1,
  ground: 0xe9c9b5,
  ambient: 2,
  sun: 2,
  flightMs: 400,
  flightArcPx: 40,
  feedbackMs: 1400,
  blanket: [0, 0.082, 0.14],
  // Anchor-local, at the head end of the crib (negative Z).
  mobile: [-0.13, 0.5, -0.28],
  mobileScale: 0.29,
  blanketThickness: 0.38,
  feedbackRisePx: 18,
  spinRadPerMs: 0.00044,
} as const;
