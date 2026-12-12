import { funLineConfig } from '../config/funLines';
import { STATS } from '../config/stats';
import { funLines } from '../i18n/funLines';
import { calendarDay, localTimeMs } from './calendar';

export type GreetingState = { day: number; streak: number };
export type GreetingGroup = keyof typeof funLines.greeting;

export function pickLine(
  lines: readonly string[],
  rng: () => number,
  avoid?: string,
): string {
  const others = lines.filter((line) => line !== avoid);
  const candidates = others.length ? others : lines;
  return candidates[Math.floor(rng() * candidates.length)];
}

export function fill(text: string, name: string): string {
  return text.replaceAll('{name}', () => name);
}

function timeGroup(hour: number): GreetingGroup {
  const { morning, noon, afternoon, evening, night } = funLineConfig.hours;
  if (hour < morning || hour >= night) return 'night';
  if (hour < noon) return 'morning';
  if (hour < afternoon) return 'noon';
  if (hour < evening) return 'afternoon';
  return 'evening';
}

export function dailyGreeting(
  state: GreetingState | null,
  now: number,
  offsetMinutes: number,
  offlineHours: number,
  rng: () => number,
  avoid?: string,
): { state: GreetingState; group: GreetingGroup; text: string } | null {
  if (offlineHours > STATS.absenceResetHours) return null;
  const day = calendarDay(now, offsetMinutes);
  const newDay = !state || day > state.day;
  const comeback = offlineHours >= funLineConfig.comebackMinHours;
  if (!newDay && !comeback) return null;

  const next = newDay
    ? { day, streak: state?.day === day - 1 ? state.streak + 1 : 1 }
    : state;
  const milestones: Readonly<Partial<Record<number, GreetingGroup>>> =
    funLineConfig.streakMilestones;
  let group = comeback ? 'comeback' : milestones[next.streak];
  if (!group) {
    const local = new Date(localTimeMs(now, offsetMinutes));
    const weekday = funLineConfig.weekdayGroups[local.getUTCDay()];
    group =
      weekday && rng() < funLineConfig.weekdayChance
        ? weekday
        : timeGroup(local.getUTCHours());
  }
  return {
    state: next,
    group,
    text: pickLine(funLines.greeting[group], rng, avoid),
  };
}
