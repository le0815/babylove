import { expect, test } from 'vitest';
import { isAssetManifest, type ManifestEntry } from '../../src/core/manifest';

const entry: ManifestEntry = {
  key: 'room_bedroom',
  file: '/assets/3d/room_bedroom.glb',
  type: 'glb',
  room: 'bedroom',
  preload: true,
};

test('accepts schema v2 with GLB, KTX2 and audio entries', () => {
  expect(
    isAssetManifest({
      version: 2,
      assets: [
        entry,
        {
          key: 'boy_v1_tex_eyes_closed',
          file: '/assets/3d/boy-v1-tex_eyes_closed.png',
          type: 'texture',
          preload: false,
        },
        {
          key: 'fx_atlas',
          file: '/assets/3d/fx_atlas.ktx2',
          type: 'ktx2',
          preload: false,
        },
        {
          key: 'music',
          file: '/assets/audio/music.ogg',
          type: 'audio',
          preload: false,
        },
      ],
    }),
  ).toBe(true);
});

test.each([
  null,
  [],
  'manifest',
  { version: 1, assets: [] },
  { version: 2, assets: {} },
])('rejects invalid manifest envelope %#', (value) => {
  expect(isAssetManifest(value)).toBe(false);
});

test.each([
  null,
  { ...entry, key: 1 },
  { ...entry, key: 'bad key' },
  { ...entry, file: 1 },
  { ...entry, file: '/assets/../file.glb' },
  { ...entry, file: 'https://example.com/file.glb' },
  { ...entry, type: 'image' },
  { ...entry, room: false },
  { ...entry, room: ' ' },
  { ...entry, preload: 'true' },
])('rejects invalid entry %#', (value) => {
  expect(isAssetManifest({ version: 2, assets: [value] })).toBe(false);
});

test('rejects duplicate keys', () => {
  expect(isAssetManifest({ version: 2, assets: [entry, entry] })).toBe(false);
});
