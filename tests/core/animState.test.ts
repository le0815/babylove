import { describe, expect, it } from 'vitest';
import { CHARACTER } from '../../src/config/character';
import { LAYOUT } from '../../src/config/ui';
import {
  activeReaction,
  chooseIdle,
  emptyTouches,
  nextBlinkAt,
  nextIdleAt,
  resolveTouch,
  sampleBlink,
  sampleReaction,
  startReaction,
  zoneOf,
  type Zone,
} from '../../src/core/animState';

const { blendMs, blink, idle, reactions } = CHARACTER;

describe('character animation state', () => {
  it('blends from the sampled outgoing pose, then releases to neutral', () => {
    const first = startReaction(null, 'laugh', 0);
    expect(sampleReaction(first, -1)[0].strength).toBe(0);
    const before = sampleReaction(first, blendMs);
    const second = startReaction(first, 'giggle', blendMs, 'belly');
    expect(sampleReaction(second, blendMs)[0]).toEqual(before[0]);
    const mixed = sampleReaction(second, blendMs + blendMs / 2);
    expect(mixed[0].strength).toBeCloseTo(before[0].strength / 2);
    expect(mixed[1]).toMatchObject({ key: 'giggle', zone: 'belly' });
    expect(mixed[1].strength).toBeGreaterThan(0);
    const repeat = startReaction(second, 'giggle', blendMs * 2, 'belly');
    expect(sampleReaction(repeat, blendMs * 2)).toHaveLength(1);
    expect(
      sampleReaction(first, reactions.laugh.durationMs / 2)[0].strength,
    ).toBe(1);
    expect(sampleReaction(first, reactions.laugh.durationMs)).toEqual([]);
    expect(activeReaction(null, 0)).toBeNull();
  });

  it('orders touch over care, care over need, and need over idle', () => {
    const fidget = startReaction(null, 'kick', 0, null, 0);
    const need = startReaction(fidget, 'hungry', 10);
    const care = startReaction(need, 'eat', 20);
    const touch = startReaction(care, 'laugh', 30);
    expect(startReaction(need, 'yawn', 40)).toBe(need);
    expect(startReaction(care, 'sick', 40)).toBe(care);
    expect(startReaction(touch, 'eat', 40)).toBe(touch);
    expect(startReaction(touch, 'giggle', 40)?.key).toBe('giggle');
    const cry = startReaction(touch, 'cry', 40);
    expect(startReaction(cry, 'laugh', 5000)).toBe(cry);
    expect(startReaction(cry, 'soothe', 5000)?.key).toBe('soothe');
    expect(startReaction(null, 'pet', 0)?.endsAt).toBe(
      reactions.pet.durationMs,
    );
  });

  it.each([
    ['head', 'laugh'],
    ['cheek_L', 'giggle'],
    ['cheek_R', 'giggle'],
    ['chest', 'giggle'],
    ['belly', 'giggle'],
    ['hand_L', 'grasp'],
    ['hand_R', 'grasp'],
    ['foot_L', 'kick'],
    ['foot_R', 'kick'],
  ] as const)('maps %s taps to %s', (zone, key) => {
    expect(zoneOf('hit_' + zone)).toBe(zone);
    expect(
      resolveTouch(emptyTouches, 'tap', zone, 0, null, false),
    ).toMatchObject({ key, mood: 'gain' });
  });

  it('counts only eligible taps and escalates one more tap within the warning window', () => {
    expect(zoneOf(null)).toBeNull();
    expect(zoneOf('head')).toBeNull();
    expect(zoneOf('hit_lamp')).toBeNull();
    let history = emptyTouches;
    const tap = (now: number) => {
      const result = resolveTouch(history, 'tap', 'head', now, null, false);
      history = result.history;
      return result;
    };
    for (let time = 0; time < LAYOUT.spamCount; time++)
      expect(tap(time).key).toBe('laugh');
    expect(tap(LAYOUT.spamMs)).toMatchObject({ key: 'refuse', mood: 'spam' });
    expect(tap(2 * LAYOUT.spamMs)).toMatchObject({
      key: 'cry',
      mood: null,
      history: emptyTouches,
    });
    history = { taps: [0, 1], refusedAt: 1 };
    expect(tap(LAYOUT.spamMs + 2)).toMatchObject({
      key: 'laugh',
      history: { taps: [LAYOUT.spamMs + 2] },
    });
  });

  it('ignores crying touches except holds and keeps sleeping babies asleep', () => {
    for (const gesture of ['tap', 'stroke'] as const) {
      expect(
        resolveTouch(emptyTouches, gesture, 'head', 0, 'cry', false).key,
      ).toBeNull();
    }
    expect(
      resolveTouch(emptyTouches, 'hold', 'foot_L', 0, 'cry', false).key,
    ).toBe('soothe');
    for (const gesture of ['hold', 'stroke'] as const) {
      expect(
        resolveTouch(emptyTouches, gesture, 'head', 0, 'sleep', true),
      ).toEqual({ history: emptyTouches, key: null, mood: null });
    }
    for (const reaction of ['sleep', 'sleep_stir'] as const) {
      expect(
        resolveTouch(emptyTouches, 'tap', 'head', 0, reaction, true),
      ).toEqual({ history: emptyTouches, key: 'sleep_stir', mood: null });
    }
    for (const zone of [
      'head',
      'cheek_L',
      'cheek_R',
      'chest',
      'belly',
    ] satisfies Zone[]) {
      expect(
        resolveTouch(emptyTouches, 'stroke', zone, 0, null, false),
      ).toMatchObject({ key: 'pet', mood: 'gain' });
    }
    expect(
      resolveTouch(emptyTouches, 'stroke', 'hand_L', 0, null, false).key,
    ).toBeNull();
  });

  it('schedules 5–12 second idle actions and weights yawning when tired', () => {
    expect(nextIdleAt(5, () => 0)).toBe(5 + idle.minMs);
    expect(nextIdleAt(5, () => 1)).toBe(5 + idle.maxMs);
    expect(
      [0, 0.25, 0.5, 0.75, 1].map((roll) => chooseIdle(30, () => roll)),
    ).toEqual(['look_around', 'wave_arms', 'kick', 'yawn', 'yawn']);
    expect(chooseIdle(29, () => 0.5)).toBe('yawn');
  });

  it('samples blinks and allows just one extra blink per interval', () => {
    const start = nextBlinkAt(10, () => 0);
    expect(start).toBe(10 + blink.minIntervalMs);
    expect(nextBlinkAt(10, () => 1)).toBe(10 + blink.maxIntervalMs);
    expect(sampleBlink(start, start - 1, () => 0).weight).toBe(0);
    expect(
      sampleBlink(start, start + blink.durationMs / 2, () => 0).weight,
    ).toBe(1);
    const end = start + blink.durationMs;
    expect(sampleBlink(start, end, () => 1).startedAt).toBe(
      end + blink.maxIntervalMs,
    );
    const double = sampleBlink(start, end, () => 0);
    expect(double).toEqual({
      startedAt: end + blink.doubleGapMs,
      weight: 0,
      second: true,
    });
    const secondEnd = double.startedAt + blink.durationMs;
    expect(sampleBlink(double.startedAt, secondEnd, () => 0, true)).toEqual({
      startedAt: secondEnd + blink.minIntervalMs,
      weight: 0,
      second: false,
    });
  });
});
