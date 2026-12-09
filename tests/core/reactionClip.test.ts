import { describe, expect, it } from 'vitest';
import { resolveReactionClip } from '../../src/core/reactionClip';
import type { ReactionPose } from '../../src/config/reactionClips';
import type { Reaction } from '../../src/core/animState';

describe('authored reaction clip resolution', () => {
  it.each<{
    key: Reaction;
    pose: ReactionPose;
    names: string[];
    expected?: string;
    withBottle?: boolean;
    loop?: boolean;
  }>([
    {
      key: 'laugh',
      pose: 'stand',
      names: ['react_laugh', 'react_laugh_seat'],
      expected: 'react_laugh',
    },
    {
      key: 'laugh',
      pose: 'seat',
      names: ['react_laugh', 'react_laugh_seat'],
      expected: 'react_laugh_seat',
    },
    {
      key: 'giggle',
      pose: 'tub',
      names: ['react_giggle', 'react_giggle_tub'],
      expected: 'react_giggle_tub',
    },
    {
      key: 'soothe',
      pose: 'lie',
      names: ['react_soothe', 'react_soothe_lie'],
      expected: 'react_soothe_lie',
    },
    {
      key: 'yawn',
      pose: 'sleep',
      names: ['react_yawn', 'react_yawn_lie', 'react_yawn_sleep'],
      expected: 'react_yawn_sleep',
    },
    {
      key: 'laugh',
      pose: 'sleep',
      names: ['react_laugh', 'react_laugh_lie'],
    },
    {
      key: 'wake',
      pose: 'sleep',
      names: ['react_wake'],
      expected: 'react_wake',
    },
    {
      key: 'pet',
      pose: 'tub',
      names: ['react_pet'],
      expected: 'react_pet',
      loop: true,
    },
    {
      key: 'cry',
      pose: 'seat',
      names: ['react_cry', 'react_cry_seat'],
      expected: 'react_cry_seat',
      loop: true,
    },
    { key: 'cry', pose: 'seat', names: ['react_cry_tub'] },
    { key: 'grasp', pose: 'stand', names: ['grasp'] },
    { key: 'eat', pose: 'seat', names: ['react_bottle'] },
    {
      key: 'eat',
      pose: 'seat',
      names: ['react_bottle'],
      expected: 'react_bottle',
      withBottle: true,
      loop: true,
    },
  ])(
    'selects $expected for $key in $pose with $names',
    ({ key, pose, names, expected, withBottle, loop = false }) => {
      expect(
        resolveReactionClip(key, pose, new Set(names), withBottle),
      ).toEqual(expected ? { name: expected, loop } : undefined);
    },
  );

  it.each([
    ['stand', 'react_kick_stand'],
    ['seat', 'react_kick_seat'],
    ['tub', 'react_kick_seat'],
    ['lie', 'react_kick'],
    ['sleep', 'react_kick_sleep'],
  ] as const)('uses the authored kick for %s', (pose, name) => {
    const names = new Set([
      'react_kick',
      'react_kick_stand',
      'react_kick_sleep',
      'react_kick_seat',
    ]);
    expect(resolveReactionClip('kick', pose, names)).toEqual({
      name,
      loop: false,
    });
    names.delete(name);
    expect(resolveReactionClip('kick', pose, names)).toBeUndefined();
  });
  it.each([
    ['lie', ''],
    ['seat', '_seat'],
    ['tub', '_seat'],
    ['sleep', '_sleep'],
    ['stand', '_stand'],
  ] as const)('routes each foot in %s', (pose, suffix) => {
    const names = new Set([
      'react_kick_L',
      'react_kick_R',
      'react_kick_L_seat',
      'react_kick_R_seat',
      'react_kick_L_sleep',
      'react_kick_R_sleep',
      'react_kick_stand',
    ]);
    for (const side of ['L', 'R'] as const) {
      const name =
        pose === 'stand' ? 'react_kick_stand' : `react_kick_${side}${suffix}`;
      expect(
        resolveReactionClip('kick', pose, names, false, `foot_${side}`),
      ).toEqual({
        name,
        loop: false,
      });
    }
  });
});
