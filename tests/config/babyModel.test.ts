import { expect, test } from 'vitest';
import { selectBabyConfig } from '../../src/config/assets';
import type { ClipSet } from '../../src/config/clipSets';

test.each<ClipSet>(['false', 'true', 'all'])(
  'applies Meshy=%s only to the boy model',
  (clipSet) => {
    expect(selectBabyConfig('boy', clipSet)).toMatchObject({
      key: 'char_baby_boy_newborn_tripo_v1',
      faces: {
        eyes_closed: 'boy_v1_tex_eyes_closed',
        happy: 'boy_v1_face_happy',
      },
      clipSet,
    });
    expect(selectBabyConfig('girl', clipSet)).toEqual({
      key: 'char_baby_girl_newborn_tripo_v1',
      faces: {
        eyes_closed: 'girl_v1_tex_eyes_closed',
        surprise: 'girl_v1_face_surprise',
        happy: 'girl_v1_face_happy',
        sleepy: 'girl_v1_face_sleepy',
        yawn: 'girl_v1_face_yawn',
        cry: 'girl_v1_face_cry',
        pout: 'girl_v1_face_pout',
        suck: 'girl_v1_face_suck',
      },
      clipSet: 'false',
    });
  },
);

test('keeps the explicit legacy model without expression atlases or Meshy', () => {
  expect(selectBabyConfig('boy', 'all', true)).toEqual({
    key: 'char_baby_boy_newborn',
    faces: undefined,
    clipSet: 'false',
  });
});
