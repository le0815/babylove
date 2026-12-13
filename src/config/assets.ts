import { idlePools } from './idlePools';
import { bassinetClips, meshyBassinetClips, type ClipSet } from './clipSets';
import { faceTextures } from './face';
import { ITEMS } from './items';
import { tripoRig } from './rigTripo';
import type { SaveData } from '../core/save';

export type BabyGender = SaveData['profile']['gender'];

export const babyModelKeys = {
  boy: 'char_baby_boy_newborn_tripo_v1',
  girl: 'char_baby_girl_newborn_tripo_v1',
} as const satisfies Record<BabyGender, string>;
export const legacyBabyKey = 'char_baby_boy_newborn';

export function selectBabyConfig(
  gender: BabyGender,
  requestedClips: ClipSet,
  legacy = false,
) {
  return {
    key: legacy ? legacyBabyKey : babyModelKeys[gender],
    faces: legacy ? undefined : faceTextures[gender],
    clipSet: !legacy && gender === 'boy' ? requestedClips : 'false',
  } as const;
}

export const newbornItems = {
  key: 'items_newborn',
  nodes: Object.keys(ITEMS).map((key) => 'item_' + key),
  children: { item_music_mobile: ['spin'], item_wet_wipe: ['lid', 'wipe'] },
};
export const tripoContract = {
  key: babyModelKeys.boy,
  clips: [
    'idle_bounce',
    'wave_arms',
    'grasp',
    bassinetClips.fall,
    bassinetClips.wake,
    ...Object.values(idlePools).flat(),
  ],
  bytes: 1_700_000,
  bones: Object.values(tripoRig),
  grips: { L: 'hand_L_grip', R: 'hand_R_grip' },
  triangles: 30_000,
};
export const tripoAnimationContract = {
  sleepKey: tripoContract.key + '_meshy',
  allKey: tripoContract.key + '_meshy_all',
  sleepClips: Object.values(meshyBassinetClips),
  prefix: 'meshy_',
  rigRoot: 'Armature',
  bytes: 1_500_000,
};
// Names and model budgets from ART_3D §§3–6, 8, 10. Blockout scope from TASKS.md A3.0.
export const assetFilePatterns = {
  baby: /^char_baby_(boy|girl)_[a-z0-9]+(?:_[a-z0-9]+)*\.glb$/,
  room: /^room_[a-z0-9]+(?:_[a-z0-9]+)*\.glb$/,
  items: /^items_[a-z0-9]+(?:_[a-z0-9]+)*\.glb$/,
  props: /^props_[a-z0-9]+(?:_[a-z0-9]+)*\.glb$/,
};

export type AssetType = keyof typeof assetFilePatterns;

export const babyBones = [
  'root',
  'hips',
  'spine',
  'chest',
  'neck',
  'head',
  'jaw',
  'eye_L',
  'eye_R',
  'hair_tuft',
  'shoulder_L',
  'upperarm_L',
  'forearm_L',
  'hand_L',
  'finger_L',
  'finger_index_L',
  'finger_middle_L',
  'finger_ring_L',
  'finger_pinky_L',
  'thumb_L',
  'thumb_tip_L',
  'shoulder_R',
  'upperarm_R',
  'forearm_R',
  'hand_R',
  'finger_R',
  'finger_index_R',
  'finger_middle_R',
  'finger_ring_R',
  'finger_pinky_R',
  'thumb_R',
  'thumb_tip_R',
  'thigh_L',
  'shin_L',
  'foot_L',
  'thigh_R',
  'shin_R',
  'foot_R',
];

export const babyMorphs = {
  required: [
    'blink',
    'blink_L',
    'blink_R',
    'smile',
    'cry',
    'eyes_happy',
    'eyes_sleepy',
    'eyes_closed',
    'smile_open',
    'frown',
    'pout',
    'mouth_open',
    'mouth_suck',
    'chew',
    'brows_sad',
    'brows_up',
    'eyes_wide',
    'mouth_o',
    'cheek_squish_L',
    'cheek_squish_R',
  ],
};

export const babyClips = {
  required: [
    'pose_bouncer',
    'idle',
    'laugh',
    'giggle',
    'cry',
    'pet',
    'grasp',
    'kick',
    'wave_arms',
    'look_around',
    'yawn',
    'refuse',
    'pose_bassinet',
    'sleep',
  ],
  later: [
    'eat',
    'sleep_stir',
    'wake',
    'bath',
    'soothe',
    'hungry',
    'sick',
    'celebrate',
    'scared',
    'pose_tub',
    'pose_changing',
    'pose_highchair',
    'pose_playmat',
    'pose_held',
  ],
};

export const assetNodes = {
  baby: {
    required: [
      'mouth',
      'hand_L_grip',
      'hand_R_grip',
      'head_top',
      'belly_center',
      'hit_head',
      'hit_cheek_L',
      'hit_cheek_R',
      'hit_chest',
      'hit_belly',
      'hit_hand_L',
      'hit_hand_R',
      'hit_foot_L',
      'hit_foot_R',
    ],
  },
  room: {
    required: ['cam_main', 'anchor_baby'],
    later: ['anchor_tray', 'window_main'],
  },
  items: { required: [] },
  props: { required: [] },
};

export const roomNodes = new Map<
  string,
  { required: readonly string[]; later?: readonly string[] }
>([
  [
    'bedroom',
    {
      required: [
        'hit_lamp',
        'anchor_bassinet',
        'cam_sleep',
        'lamp_shade',
        'cam_stand',
        'anchor_stand',
      ],
      later: ['anchor_lamp'],
    },
  ],
  [
    'bathroom',
    {
      required: [
        'cam_changing',
        'anchor_changing',
        'anchor_shower',
        'shower_head',
        'tub_water',
        'hit_shower',
      ],
    },
  ],
  ['kitchen', { required: ['hit_fridge', 'anchor_tray'] }],
  [
    'sleep',
    { required: ['hit_lamp', 'anchor_lamp', 'lamp_shade', 'anchor_bed'] },
  ],
  ['playroom', { required: ['hit_toy_shelf'] }],
  ['medicine', { required: ['hit_medicine_cabinet'] }],
]);

export const assetBudgets = {
  baby: { triangles: 14_000, bones: 40, morphs: 24, bytes: 1_500_000 },
  room: { triangles: 40_000, bytes: 1_500_000 },
  items: { trianglesPerObject: 1_500, bytes: 1_000_000 },
  props: { trianglesPerObject: 3_000 },
};

export const adultHandBudget = { triangles: 2_000, bones: 6 };
export const babyColliderTriangleBudget = 64;
export const meshVertexBudget = 65_535;
