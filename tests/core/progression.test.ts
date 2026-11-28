import { describe, expect, it } from 'vitest';
import { expRequired } from '../../src/config/progression';
import {
  grantCare,
  initialProgress,
  spendCoins,
  stageOf,
} from '../../src/core/progression';

describe('progression', () => {
  it('calculates levels and stages', () => {
    expect([
      expRequired(1),
      expRequired(2),
      expRequired(30),
      expRequired(31),
    ]).toEqual([50, 75, 775, 775]);
    expect([10, 11, 20, 21].map(stageOf)).toEqual([
      'newborn',
      'infant',
      'infant',
      'toddler',
    ]);
    const result = grantCare(
      { ...initialProgress(), level: 10, exp: 1000 },
      'feed',
      90,
      0,
    );
    expect(result.levelUps).toEqual([11, 12, 13]);
    expect(result.stageChanged).toBe('infant');
    expect(result.milestones).toEqual(['sit']);
    expect(
      grantCare({ ...result.state, level: 10, exp: 275 }, 'feed', 0, 0)
        .milestones,
    ).toEqual([]);
  });
  it('limits rewards and resets hourly', () => {
    let state = initialProgress();
    for (let i = 0; i < 31; i++) state = grantCare(state, 'feed', 0, 1).state;
    expect(state.careCoinsWindow.count).toBe(30);
    expect(grantCare(state, 'feed', 91, 1).expGained).toBe(0);
    expect(grantCare(state, 'feed', 0, 3600000).coinsGained).toBe(1);
    state = initialProgress();
    for (let i = 0; i < 10; i++) state = grantCare(state, 'pet', 0, 1).state;
    expect(grantCare(state, 'pet', 0, 1).expGained).toBe(0);
    expect(grantCare(state, 'pet', 0, 3600000).expGained).toBe(1);
    expect(grantCare(state, 'pet', 0, -1).expGained).toBe(1);
    expect(spendCoins(state, state.coins + 1)).toBeNull();
    expect(spendCoins(state, -1)).toBeNull();
    expect(spendCoins(state, 1)?.coins).toBe(state.coins - 1);
  });
});
