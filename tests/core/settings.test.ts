import { expect, it } from 'vitest';
import { settingsConfig } from '../../src/config/settings';
import { parseSettings } from '../../src/core/settings';

it('restores independent boolean preferences', () => {
  expect(
    parseSettings('{"music":false,"effects":true,"vibration":false}'),
  ).toEqual({
    music: false,
    effects: true,
    vibration: false,
  });
  expect(
    parseSettings('{"effects":false,"music":0,"vibration":"off"}'),
  ).toEqual({
    ...settingsConfig.defaults,
    effects: false,
  });
});

it('uses defaults for missing, malformed, or non-object preferences', () => {
  for (const raw of [null, '', '{', 'null', 'false', '[]'])
    expect(parseSettings(raw)).toEqual(settingsConfig.defaults);
});
