import { describe, expect, it } from 'vitest';
import { RENDER } from '../../src/config/render';
import {
  nextBlinkAt,
  sampleBlink,
  sampleReaction,
  startReaction,
} from '../../src/core/animState';

const { blendMs, blink, reactions } = RENDER.babyAnimation;

describe('procedural animation state', () => {
  it('samples the active face and wiggle and returns to neutral at the end', () => {
    const neutral = sampleReaction(null, 0);
    const state = startReaction(null, 'laugh', 0);
    expect(sampleReaction(state, -1).pose).toEqual(neutral.pose);
    const { durationMs, morph } = reactions.laugh;
    expect(sampleReaction(state, durationMs / 2).pose.smile).toBeCloseTo(morph);
    expect(sampleReaction(state, durationMs / 4).pose.angle).not.toBe(0);
    expect(sampleReaction(state, durationMs)).toEqual(neutral);
  });

  it('preserves the outgoing pose and blends it out on an interruption', () => {
    const first = startReaction(null, 'laugh', 0);
    const second = startReaction(first, 'giggle', blendMs);
    const before = sampleReaction(first, blendMs);
    expect(sampleReaction(second, blendMs)).toEqual({
      key: 'giggle',
      pose: before.pose,
    });

    const midpoint = blendMs / 2;
    const alone = sampleReaction(startReaction(null, 'giggle', 0), midpoint);
    const blended = sampleReaction(second, blendMs + midpoint);
    expect(blended.pose.smile).toBeCloseTo(
      before.pose.smile / 2 + alone.pose.smile,
    );
  });

  it('lets crying interrupt and rejects lower priority until it ends', () => {
    const cry = startReaction(startReaction(null, 'giggle', 0), 'cry', blendMs);
    expect(startReaction(cry, 'laugh', blendMs * 2)).toBe(cry);
    const pose = sampleReaction(cry, blendMs * 2).pose;
    expect(pose.cry).toBeGreaterThan(0);
    expect(pose.smile).toBe(0);
    expect(
      startReaction(cry, 'laugh', blendMs + reactions.cry.durationMs)?.key,
    ).toBe('laugh');
  });

  it('schedules blinks with injected randomness and opens the eyes after each one', () => {
    const start = nextBlinkAt(10, () => 0);
    expect(start).toBe(10 + blink.minIntervalMs);
    expect(nextBlinkAt(10, () => 1)).toBe(10 + blink.maxIntervalMs);
    expect(sampleBlink(start, start - 1, () => 0)).toEqual({
      startedAt: start,
      weight: 0,
    });
    expect(
      sampleBlink(start, start + blink.durationMs / 2, () => 0).weight,
    ).toBe(1);
    const end = start + blink.durationMs;
    expect(sampleBlink(start, end, () => 0)).toEqual({
      startedAt: end + blink.minIntervalMs,
      weight: 0,
    });
  });
});
