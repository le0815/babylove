import { expect, it } from 'vitest';
import { STATS } from '../../src/config/stats';
import { dailyGreeting, fill, pickLine } from '../../src/core/funLines';
import { newGame } from '../../src/core/newGame';
import { dailyGift } from '../../src/core/dailyGift';
import { funLines } from '../../src/i18n/funLines';

const midday = Date.UTC(2026, 11, 8, 12);
const dayMs = 86_400_000;
const first = () => 0;

it('picks across the group and skips the previous line when possible', () => {
  expect(pickLine(['a', 'b', 'c'], () => 0.999)).toBe('c');
  expect(pickLine(['a', 'b', 'c'], first, 'a')).toBe('b');
  expect(pickLine(['a', 'a', 'b'], first, 'a')).toBe('b');
  expect(pickLine(['a', 'a'], first, 'a')).toBe('a');
  expect(pickLine(['a'], first, 'a')).toBe('a');
});

it('fills every name literally, including replacement tokens in the name', () => {
  expect(fill('{name} và {name}', '$&')).toBe('$& và $&');
  expect(fill('Chào bạn!', 'An')).toBe('Chào bạn!');
});

it.each([
  [5, 'night', 'morning'],
  [11, 'morning', 'noon'],
  [14, 'noon', 'afternoon'],
  [18, 'afternoon', 'evening'],
  [23, 'evening', 'night'],
])('switches time groups exactly at %i:00', (hour, before, after) => {
  const now = Date.UTC(2026, 11, 8, hour);
  expect(dailyGreeting(null, now - 1, 0, 0, first)?.group).toBe(before);
  expect(dailyGreeting(null, now, 0, 0, first)?.group).toBe(after);
});

it('greets once per local day, keeps an unbounded streak, and resets after a gap', () => {
  const initial = dailyGreeting(null, midday, 0, 2, first)!;
  expect(initial.state.streak).toBe(1);
  expect(initial.text).toBe(funLines.greeting.noon[0]);
  expect(dailyGreeting(initial.state, midday + 1, 0, 0, first)).toBeNull();
  expect(dailyGreeting(initial.state, midday - dayMs, 0, 0, first)).toBeNull();
  const next = dailyGreeting(initial.state, midday + dayMs, 0, 1, first)!;
  expect(next.state).toEqual({ day: initial.state.day + 1, streak: 2 });
  const long = dailyGreeting(
    { ...next.state, streak: 30 },
    midday + 2 * dayMs,
    0,
    0,
    first,
  )!;
  expect(long.state.streak).toBe(31);
  expect(long.group).toBe('noon');
  expect(
    dailyGreeting(long.state, midday + 4 * dayMs, 0, 0, first)?.state.streak,
  ).toBe(1);
});

it.each([
  [Date.UTC(2026, 11, 8, 17), -420],
  [Date.UTC(2026, 11, 9, 5, 30), 330],
])(
  'uses the same local midnight as daily gifts at %i with offset %i',
  (midnight, offset) => {
    const prev = newGame('boy', 'An', midnight - 1, offset).greeting!;
    expect(dailyGreeting(prev, midnight - 1, offset, 0, first)).toBeNull();
    const result = dailyGreeting(prev, midnight, offset, 0, first)!;
    expect(result.state).toEqual({ day: prev.day + 1, streak: 2 });
    expect(result.state.day).toBe(dailyGift(null, midnight, offset)?.day);
    expect(result.group).toBe('night');
  },
);

it.each([
  [7, 'monday'],
  [11, 'friday'],
  [12, 'weekend'],
  [13, 'weekend'],
])(
  'picks the weekday group before the time group on Dec %i below the chance',
  (date, group) => {
    const now = Date.UTC(2026, 11, date - 1, 23);
    expect(dailyGreeting(null, now, -420, 0, () => 0.399)?.group).toBe(group);
    expect(dailyGreeting(null, now, -420, 0, () => 0.4)?.group).toBe('morning');
  },
);

it.each([3, 7, 30])(
  'prioritizes streak %i on its exact day, behind comeback',
  (streak) => {
    const monday = Date.UTC(2026, 11, 7, 9);
    const previous = dailyGreeting(null, monday - dayMs, 0, 0, first)!.state;
    const state = { ...previous, streak: streak - 1 };
    const milestone = dailyGreeting(state, monday, 0, 11.999, first)!;
    expect(milestone.group).toBe('streak' + streak);
    expect(milestone.state.streak).toBe(streak);
    expect(dailyGreeting(milestone.state, monday + 1, 0, 0, first)).toBeNull();
    expect(dailyGreeting(state, monday, 0, 12, first)).toMatchObject({
      group: 'comeback',
      state: milestone.state,
    });
  },
);

it('supports comeback on the same local day and through exactly 24 hours', () => {
  const state = dailyGreeting(null, midday, 0, 0, first)!.state;
  expect(dailyGreeting(state, midday, 0, 11.999, first)).toBeNull();
  expect(dailyGreeting(state, midday, 0, 12, first)).toMatchObject({
    state,
    group: 'comeback',
  });
  expect(
    dailyGreeting(
      state,
      midday,
      0,
      23.999,
      first,
      funLines.greeting.comeback[0],
    )?.text,
  ).toBe(funLines.greeting.comeback[1]);
  expect(dailyGreeting(null, midday, 0, 24, first)?.group).toBe('comeback');
  expect(
    dailyGreeting(null, midday, 0, 24 + 1 / STATS.millisecondsPerHour, first),
  ).toBeNull();
});
