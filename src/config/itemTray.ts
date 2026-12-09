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
  kitchen: ['milk_bottle', 'wet_wipe'],
  tub: ['baby_soap', 'wet_wipe', 'diaper_s'],
  changing: ['diaper_s', 'wet_wipe'],
  sleep: ['pacifier'],
} as const satisfies Record<string, readonly ItemKey[]>;

export const careGestures = {
  milk_bottle: 'eat',
  baby_soap: 'bath',
  wet_wipe: 'bath',
  diaper_s: 'wave_arms',
  rattle: 'wave_arms',
  pacifier: 'soothe',
  vitamin_d: 'eat',
  fever_syrup: 'eat',
  vaccine_bcg: 'giggle',
  vaccine_hepb: 'giggle',
} as const satisfies Partial<Record<ItemKey, Reaction>>;

export type TrayKey = keyof typeof careGestures;
export const itemAnchors = {
  milk_bottle: 'mouth',
  pacifier: 'mouth',
  vitamin_d: 'mouth',
  fever_syrup: 'mouth',
  rattle: 'hand_L_grip',
  vaccine_bcg: 'hand_L_grip',
  vaccine_hepb: 'hand_L_grip',
  wet_wipe: 'hit_belly',
  baby_soap: 'hit_belly',
  diaper_s: 'hit_belly',
} as const satisfies Record<TrayKey, string>;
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
  feedbackMs: 1400,
  blanket: [0, 0.082, 0.14],
  // Anchor-local, at the head end of the crib (negative Z).
  mobile: [-0.13, 0.5, -0.28],
  mobileScale: 0.29,
  blanketThickness: 0.38,
  feedbackRisePx: 18,
  spinRadPerMs: 0.00044,
} as const;

export const feedConfig = {
  fullnessLimit: 90,
  contactMs: 2000,
  shrinkMs: 230,
  arcHeight: 0.095,
  milkSize: 0.118,
  // Model metres for mouth-anchored drinking bottle (+Y points into mouth).
  heldMilkSize: 0.165,
  heldMilkTiltDeg: 16,
  heldMilkTiltLimitDeg: 22,
  heldMilkLipDepth: 0.008,
  heldMilkBobDeg: 2.8,
  heldMilkBobMs: 420,
  heldMilkPullOut: 0.12,
  pacifierSize: 0.058,
  medicineSize: 0.083,
  milkTilt: -55,
  medicineTilt: -122,
  turnDegrees: 37,
} as const;
