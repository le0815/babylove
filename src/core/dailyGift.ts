import { lifecycle } from '../config/lifecycle';
import { calendarDay } from './calendar';

export type DailyGift = { day: number; streak: number };
const { dailyGiftCoins } = lifecycle;

// Offset follows Date.getTimezoneOffset(), in minutes west of UTC.
export function dailyGift(
  last: DailyGift | null,
  now: number,
  offsetMinutes: number,
) {
  const day = calendarDay(now, offsetMinutes);
  if (last && day <= last.day) return null;
  const streak =
    last?.day === day - 1 ? (last.streak % dailyGiftCoins.length) + 1 : 1;
  return { day, streak, coins: dailyGiftCoins[streak - 1] };
}
