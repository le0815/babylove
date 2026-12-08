import { expect, it } from 'vitest';
import { dailyGift, type DailyGift } from '../../src/core/dailyGift';

const rewardDate = Date.UTC(2026, 11, 4);
const dayMs = 86_400_000;

it('claims each calendar day once and loops after seven consecutive days', () => {
  let last: DailyGift | null = null;
  for (const [index, coins] of [10, 15, 20, 25, 30, 40, 60, 10].entries()) {
    const now = rewardDate + index * dayMs;
    const offer: NonNullable<ReturnType<typeof dailyGift>> = dailyGift(
      last,
      now,
      0,
    )!;
    expect(offer).toMatchObject({ streak: (index % 7) + 1, coins });
    last = { day: offer.day, streak: offer.streak };
    expect(dailyGift(last, now + dayMs - 1, 0)).toBeNull();
    expect(dailyGift(last, now - dayMs, 0)).toBeNull();
  }
  expect(dailyGift(last, rewardDate + 9 * dayMs, 0)?.coins).toBe(10);
});

it('uses local midnight with offsets on either side of UTC', () => {
  for (const [midnight, offset] of [
    [Date.UTC(2026, 11, 3, 17), -420],
    [Date.UTC(2026, 11, 4, 5, 30), 330],
  ]) {
    const previous = dailyGift(null, midnight - 1, offset)!;
    expect(dailyGift(previous, midnight, offset)?.coins).toBe(15);
    expect(dailyGift(previous, midnight - 1, offset)).toBeNull();
  }
});

it('keeps consecutive local dates when DST changes the offset', () => {
  const last = dailyGift(null, Date.UTC(2026, 2, 8, 5), 300)!;
  expect(dailyGift(last, Date.UTC(2026, 2, 9, 4), 240)?.coins).toBe(15);
});
