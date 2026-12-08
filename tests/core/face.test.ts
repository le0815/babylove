import { describe, expect, it } from 'vitest';
import { CHARACTER } from '../../src/config/character';
import { faceConfig } from '../../src/config/face';
import { STATS } from '../../src/config/stats';
import {
  chooseFace,
  sampleFaceBlink,
  sampleFaceTransition,
} from '../../src/core/face';

const defaults: Parameters<typeof chooseFace>[0] = {
  asleep: false,
  transition: null,
  reaction: null,
  stats: { fullness: 80, sick: null, mood: 80, energy: 80 },
  eating: false,
  blinking: false,
};
const reaction = (
  key: NonNullable<typeof defaults.reaction>['key'],
  zone: NonNullable<typeof defaults.reaction>['zone'] = null,
) => ({ key, zone, startedAt: 0, endsAt: 2000 });
const face = (overrides: Partial<typeof defaults>, now = 0) =>
  chooseFace({ ...defaults, ...overrides }, now);
const hungry = { ...defaults.stats, fullness: STATS.hungry - 1 };

describe('face priority', () => {
  it('puts settled sleep, then transition, then crying above other expressions', () => {
    const input = {
      reaction: reaction('cry'),
      stats: hungry,
      eating: true,
      blinking: true,
    };
    expect(face({ ...input, asleep: true, transition: 'yawn' })).toBe(
      'eyes_closed',
    );
    expect(face({ ...input, transition: 'yawn' })).toBe('yawn');
    expect(face(input)).toBe('cry');
    expect(face({ ...input, reaction: reaction('refuse') })).toBe('cry');
  });

  it('puts eating or a reaction ahead of needs and blinks', () => {
    const input = { stats: hungry, blinking: true };
    expect(face({ ...input, eating: true, reaction: reaction('pet') })).toBe(
      'suck',
    );
    expect(face({ ...input, reaction: reaction('pet') })).toBe('happy');
    expect(face({ ...input, reaction: reaction('eat') })).toBe('pout');
    expect(face({ ...input, reaction: reaction('kick') }, 2000)).toBe('pout');
    expect(face({ blinking: true })).toBe('eyes_closed');
    expect(face({})).toBe('neutral');
  });

  it('pouts for hunger, illness, low mood or a matching reaction', () => {
    expect(face({ stats: hungry })).toBe('pout');
    expect(
      face({ stats: { ...defaults.stats, mood: STATS.moodSad - 1 } }),
    ).toBe('pout');
    expect(face({ stats: { ...defaults.stats, sick: 'fever' } })).toBe('pout');
    expect(face({ reaction: reaction('hungry') })).toBe('pout');
    expect(face({ reaction: reaction('sick') })).toBe('pout');
  });

  it('uses surprise at the start of head and cheek taps and tickles', () => {
    for (const incoming of [
      reaction('laugh', 'head'),
      reaction('giggle', 'cheek_L'),
      reaction('giggle', 'cheek_R'),
      reaction('tickle'),
    ]) {
      const input = { reaction: incoming };
      expect(face(input, faceConfig.surpriseMs - 1)).toBe('surprise');
      expect(face(input, faceConfig.surpriseMs)).toBe('happy');
    }
    expect(face({ reaction: reaction('giggle', 'belly') })).toBe('happy');
    expect(face({ reaction: reaction('laugh') })).toBe('happy');
  });

  it('uses happy at release for grasp and sleepy when soothed with low energy', () => {
    const grasp = { reaction: reaction('grasp', 'hand_L') };
    expect(face(grasp, faceConfig.graspHappyMs - 1)).toBe('neutral');
    expect(face(grasp, faceConfig.graspHappyMs)).toBe('happy');
    const soothe = { reaction: reaction('soothe') };
    expect(face(soothe)).toBe('happy');
    expect(
      face({
        ...soothe,
        stats: { ...defaults.stats, energy: CHARACTER.idle.tiredEnergy - 1 },
      }),
    ).toBe('sleepy');
    expect(face({ reaction: reaction('yawn') })).toBe('yawn');
    expect(face({ reaction: reaction('look_around') })).toBe('neutral');
  });
});

describe('sleep and wake faces', () => {
  const startedAt = 100;

  it.each([3200, 7433])(
    'aligns yawn and eye closure with a %i ms fall clip',
    (durationMs) => {
      const { yawnStart, yawnEnd } = faceConfig.sleep;
      const at = (elapsed: number) =>
        sampleFaceTransition(
          { kind: 'sleep', startedAt, durationMs },
          startedAt + elapsed,
        );
      expect(at(0)).toBe('sleepy');
      expect(at(Math.ceil(yawnStart * durationMs) - 1)).toBe('sleepy');
      expect(at(Math.ceil(yawnStart * durationMs))).toBe('yawn');
      expect(at(Math.ceil(yawnEnd * durationMs) - 1)).toBe('yawn');
      expect(at(Math.ceil(yawnEnd * durationMs))).toBe('eyes_closed');
      expect(at(durationMs - 1)).toBe('eyes_closed');
      expect(at(durationMs)).toBeNull();
    },
  );

  it.each([2800, 7433])(
    'opens, blinks and settles across a %i ms wake clip',
    (durationMs) => {
      const sleepyAt = Math.ceil(faceConfig.wake.sleepyStart * durationMs);
      const blinkAt = Math.ceil(faceConfig.wake.blinkStart * durationMs);
      const at = (elapsed: number) =>
        sampleFaceTransition(
          { kind: 'wake', startedAt, durationMs },
          startedAt + elapsed,
        );
      expect(at(0)).toBe('eyes_closed');
      expect(at(sleepyAt - 1)).toBe('eyes_closed');
      expect(at(sleepyAt)).toBe('sleepy');
      expect(at(blinkAt - 1)).toBe('sleepy');
      expect(at(blinkAt)).toBe('eyes_closed');
      expect(at(blinkAt + CHARACTER.blink.durationMs)).toBe('neutral');
      expect(at(durationMs)).toBeNull();
    },
  );
});

describe('face blinking', () => {
  const { minIntervalMs, maxIntervalMs, durationMs, doubleGapMs } =
    CHARACTER.blink;

  it('uses the shared blink interval and duration', () => {
    const rng = () => 1;
    const blink = sampleFaceBlink(null, 0, rng);
    expect(blink.startedAt).toBe(maxIntervalMs);
    expect(sampleFaceBlink(blink, maxIntervalMs - 1, rng).weight).toBe(0);
    expect(
      sampleFaceBlink(blink, maxIntervalMs + 1, rng).weight,
    ).toBeGreaterThan(0);
    expect(
      sampleFaceBlink(blink, maxIntervalMs + durationMs - 1, rng).weight,
    ).toBeGreaterThan(0);
    const end = maxIntervalMs + durationMs;
    expect(sampleFaceBlink(blink, end, rng)).toEqual({
      weight: 0,
      startedAt: end + maxIntervalMs,
      second: false,
    });
  });

  it('schedules the occasional second blink with a gap between closures', () => {
    const rng = () => 0;
    const first = sampleFaceBlink(null, 0, rng);
    expect(first.startedAt).toBe(minIntervalMs);
    const end = first.startedAt + durationMs;
    const second = sampleFaceBlink(first, end, rng);
    expect(second.startedAt).toBe(end + doubleGapMs);
    expect(second.second).toBe(true);
    expect(sampleFaceBlink(second, second.startedAt - 1, rng).weight).toBe(0);
    expect(
      sampleFaceBlink(second, second.startedAt + 1, rng).weight,
    ).toBeGreaterThan(0);
    expect(
      sampleFaceBlink(second, second.startedAt + durationMs, rng).second,
    ).toBe(false);
  });
});
