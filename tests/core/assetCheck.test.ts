import { expect, test } from 'vitest';
import {
  assetNodes,
  babyBones,
  babyClips,
  babyMorphs,
  tripoContract,
  tripoAnimationContract,
} from '../../src/config/assets';
import { checkAsset, type AssetSummary } from '../../src/core/assetCheck';

const empty: AssetSummary = {
  nodes: [],
  bones: [],
  morphs: [],
  clips: [],
  meshes: [],
  bytes: 0,
};

test('validates newborn names and budgets, including individual hit zones', () => {
  const baby = {
    ...empty,
    nodes: assetNodes.baby.required,
    bones: babyBones,
    morphs: babyMorphs.required,
    clips: babyClips.required,
  };
  expect(checkAsset('char_baby_girl_newborn.glb', baby)).toEqual([]);

  const issues = checkAsset('char_baby_girl_newborn.glb', {
    ...baby,
    nodes: [],
    clips: [],
    bones: Array.from({ length: 41 }, (_, index) => `bone_${index}`),
    morphs: Array.from({ length: 25 }, (_, index) => `morph_${index}`),
    meshes: [
      { name: 'hit_head', triangles: 65, vertices: 100 },
      { name: 'body', triangles: 14_000, vertices: 65_536 },
    ],
    bytes: 1_500_001,
  });
  expect(issues).toEqual([
    expect.stringContaining('Missing nodes: mouth,'),
    expect.stringContaining('Missing bones: root,'),
    expect.stringContaining('Missing morphs: blink, blink_L, blink_R,'),
    expect.stringContaining('Missing clips: pose_bouncer, idle,'),
    'Bones: 41 exceeds 40',
    'Morphs: 25 exceeds 24',
    'GLB bytes: 1500001 exceeds 1500000',
    'Triangles: 14065 exceeds 14000',
    'hit_head triangles: 65 exceeds 64',
    'body vertices: 65536 exceeds 65535',
  ]);
});

test.each(['hand_L_grip', 'hand_R_grip'])(
  'requires the Tripo empty %s',
  (missing) => {
    const issues = checkAsset(tripoContract.key + '.glb', {
      ...empty,
      bones: tripoContract.bones,
      clips: tripoContract.clips,
      nodes: Object.values(tripoContract.grips).filter(
        (name) => name !== missing,
      ),
    });
    expect(issues).toEqual(['Missing nodes: ' + missing]);
  },
);

test('checks animation-only assets with a subset of the rig and no mesh data', () => {
  const { sleepKey, allKey, sleepClips, bytes } = tripoAnimationContract;
  const summary = { ...empty, bones: ['Head', 'Pelvis'], bytes };
  expect(
    checkAsset(sleepKey + '.glb', { ...summary, clips: sleepClips }),
  ).toEqual([]);
  expect(
    checkAsset(sleepKey + '.glb', { ...summary, clips: sleepClips.slice(1) }),
  ).toEqual(['Missing clips: ' + sleepClips[0]]);
  expect(
    checkAsset(allKey + '.glb', { ...summary, clips: ['meshy_future_clip'] }),
  ).toEqual([]);
  expect(
    checkAsset(allKey + '.glb', {
      ...summary,
      bones: ['unmapped'],
      clips: ['stand_idle'],
      bytes: bytes + 1,
    }),
  ).toEqual([
    'Unknown bones: unmapped',
    'Invalid clip names: stand_idle',
    'GLB bytes: 1500001 exceeds 1500000',
  ]);
});

test('checks room-specific nodes', () => {
  expect(
    checkAsset('room_bedroom.glb', {
      ...empty,
      nodes: ['cam_main', 'anchor_baby'],
    }),
  ).toEqual([
    'Missing room nodes: hit_lamp, anchor_bassinet, cam_sleep, lamp_shade, cam_stand, anchor_stand',
  ]);
  expect(
    checkAsset('room_bedroom.glb', {
      ...empty,
      nodes: [
        'cam_main',
        'anchor_baby',
        'hit_lamp',
        'anchor_bassinet',
        'cam_sleep',
        'lamp_shade',
        'cam_stand',
        'anchor_stand',
      ],
    }),
  ).toEqual([]);
  expect(
    checkAsset('room_other.glb', {
      ...empty,
      nodes: ['cam_main', 'anchor_baby'],
    }),
  ).toEqual([]);
});

test('checks per-object budgets for grouped items and props', () => {
  const item = { name: 'bottle', triangles: 1500, vertices: 3000 };
  expect(
    checkAsset('items_newborn.glb', { ...empty, meshes: [item, item] }),
  ).toEqual([]);
  expect(
    checkAsset('items_newborn.glb', {
      ...empty,
      meshes: [{ ...item, triangles: 1501 }],
    }),
  ).toEqual(['bottle triangles: 1501 exceeds 1500']);
  expect(
    checkAsset('props_group.glb', {
      ...empty,
      meshes: [{ ...item, triangles: 3001 }],
    }),
  ).toEqual(['bottle triangles: 3001 exceeds 3000']);
  expect(
    checkAsset('props_adult_hand.glb', {
      ...empty,
      meshes: [{ ...item, triangles: 2001 }],
      bones: ['a', 'b', 'c', 'd', 'e', 'f', 'g'],
    }),
  ).toEqual(['Triangles: 2001 exceeds 2000', 'Bones: 7 exceeds 6']);
});

test('rejects filenames outside the asset naming convention', () => {
  expect(checkAsset('baby.glb', empty)).toEqual([
    'Unrecognized GLB filename: baby.glb',
  ]);
});
