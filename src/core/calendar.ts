import { lifecycle } from '../config/lifecycle';
import { STATS } from '../config/stats';

// Offset follows Date.getTimezoneOffset(), in minutes west of UTC.
export function localTimeMs(now: number, offsetMinutes: number): number {
  return (
    now - (offsetMinutes / lifecycle.minutesPerHour) * STATS.millisecondsPerHour
  );
}

export function calendarDay(now: number, offsetMinutes: number): number {
  return Math.floor(
    localTimeMs(now, offsetMinutes) /
      (lifecycle.hoursPerDay * STATS.millisecondsPerHour),
  );
}
