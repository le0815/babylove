import { describe, expect, it } from 'vitest';
import { createBaby, derive, isGameOver, tick } from '../../src/core/babyState';

const hour = 3600000;
describe('baby state', () => {
  it('decays online without mutating the input and recovers health', () => {
    const baby = createBaby(0);
    const next = tick(baby, hour, { offline: false });
    expect(next.fullness).toBeCloseTo(70);
    expect(next.hygiene).toBeCloseTo(74);
    expect(next.energy).toBeCloseTo(72);
    expect(next.mood).toBeCloseTo(75);
    expect(next.immunity).toBeCloseTo(49);
    expect(next.health).toBeCloseTo(82);
    expect(baby.fullness).toBe(80);
  });
  it('simulates offline time beyond 72 hours and floors all stats', () => {
    const baby = { ...createBaby(0), sick: 'cold' as const };
    const a = tick(baby, 72 * hour, { offline: true });
    const b = tick(baby, 100 * hour, { offline: true });
    expect(b.immunity).toBeLessThan(a.immunity);
    for (const key of [
      'health',
      'immunity',
      'mood',
      'fullness',
      'hygiene',
      'energy',
    ] as const)
      expect(b[key]).toBeGreaterThanOrEqual(10);
    expect(isGameOver(b)).toBe(false);
  });
  it('preserves values already below the offline floor', () => {
    const baby = { ...createBaby(0), health: 5, fullness: 3, energy: 0 };
    for (const now of [0, hour]) {
      expect(tick(baby, now, { offline: true })).toMatchObject({
        health: 5,
        fullness: 3,
        energy: 0,
      });
    }
  });
  it('applies cumulative health penalties', () => {
    const baby = {
      ...createBaby(0),
      fullness: 0,
      hygiene: 0,
      energy: 0,
      sick: 'fever' as const,
    };
    expect(tick(baby, hour, { offline: false }).health).toBeCloseTo(54);
  });
  it('handles sleep and sickness', () => {
    const baby = {
      ...createBaby(0),
      asleep: true,
      sick: 'stomachache' as const,
      energy: 50,
    };
    const next = tick(baby, hour, { offline: false });
    expect(next.energy).toBeCloseTo(75);
    expect(next.fullness).toBeCloseTo(75);
    expect(next.mood).toBeCloseTo(75);
    expect(next.health).toBeCloseTo(77);
  });
  it('combines sleep and offline reduction multipliers', () => {
    const baby = { ...createBaby(0), asleep: true, energy: 40 };
    const next = tick(baby, hour, { offline: true });
    expect(next.fullness).toBeCloseTo(77.5);
    expect(next.mood).toBeCloseTo(78.75);
    expect(next.asleep).toBe(true);
  });
  it('does not halve offline recovery', () => {
    const baby = { ...createBaby(0), health: 60, energy: 60, asleep: true };
    const next = tick(baby, hour, { offline: true });
    expect(next.health).toBeCloseTo(62);
    expect(next.energy).toBeCloseTo(85);
  });
  it('derives boundary states and game over', () => {
    const baby = createBaby(0);
    expect(
      derive({ ...baby, fullness: 29, mood: 29, health: 29, sick: 'cold' }),
    ).toEqual({
      hungry: true,
      sick: true,
      healthy: false,
      moodLevel: 'sad',
      warnings: ['health', 'mood', 'fullness'],
    });
    expect(derive({ ...baby, fullness: 30, mood: 30 }).moodLevel).toBe(
      'normal',
    );
    expect(derive({ ...baby, mood: 70 }).healthy).toBe(true);
    expect(derive({ ...baby, mood: 70 }).moodLevel).toBe('happy');
    expect(isGameOver({ ...baby, health: 1 })).toBe(false);
    expect(isGameOver({ ...baby, health: 0 })).toBe(true);
  });
  it('clamps values and ignores backwards time', () => {
    const baby = { ...createBaby(hour), health: 150, mood: -5 };
    expect(tick(baby, 0, { offline: false })).toMatchObject({
      health: 100,
      mood: 0,
      lastTickAt: hour,
    });
  });
});
