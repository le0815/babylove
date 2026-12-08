import { describe, expect, it, vi } from 'vitest';
import { needsConfig } from '../../src/config/needs';
import { STATS } from '../../src/config/stats';
import { createBaby } from '../../src/core/babyState';
import { emptyNeeds, updateNeeds } from '../../src/core/needs';

const baby = createBaby(0);
const low = STATS.warning - 1;
const hungry = { ...baby, fullness: low };
const unhealthy = { ...baby, health: low };
const [min, max] = needsConfig.cryIntervalMs;

describe('needs schedule', () => {
  it('schedules no crying for one low stat other than fullness or at the threshold', () => {
    const rng = vi.fn(() => 0);
    const stats = {
      ...baby,
      fullness: STATS.hungry,
      hygiene: low,
      health: STATS.warning,
    };
    expect(updateNeeds(emptyNeeds, stats, false, 100, rng)).toEqual({
      schedule: emptyNeeds,
      reaction: null,
      stopCry: false,
    });
    expect(rng).not.toHaveBeenCalled();
  });

  it('schedules an awake hungry baby between 20 and 40 seconds using injected RNG', () => {
    const first = updateNeeds(emptyNeeds, hungry, false, 100, () => 0);
    expect(first.schedule.cryAt).toBe(100 + min);
    expect(
      updateNeeds(emptyNeeds, hungry, false, 100, () => 1).schedule.cryAt,
    ).toBe(100 + max);
    const early = updateNeeds(
      first.schedule,
      hungry,
      false,
      100 + min - 1,
      () => 0,
    );
    expect(early.reaction).toBe('refuse');
    expect(early.schedule.cryAt).toBe(first.schedule.cryAt);
    const due = updateNeeds(early.schedule, hungry, false, 100 + min, () => 1);
    expect(due.reaction).toBe('cry');
    expect(due.schedule.cryAt).toBe(100 + min + max);
    expect(due.schedule.cryUntil).toBe(100 + min + needsConfig.cryDurationMs);
    const active = updateNeeds(
      due.schedule,
      hungry,
      false,
      due.schedule.cryUntil! - 1,
      () => 0,
    );
    expect(active.reaction).toBeNull();
    expect(active.stopCry).toBe(false);
    const ended = updateNeeds(
      active.schedule,
      hungry,
      false,
      due.schedule.cryUntil!,
      () => 0,
    );
    expect(ended.stopCry).toBe(true);
    expect(ended.reaction).toBeNull();
    expect(ended.schedule.cryUntil).toBeNull();
    expect(
      updateNeeds(ended.schedule, hungry, false, due.schedule.cryAt!, () => 0)
        .reaction,
    ).toBe('cry');
  });

  it('counts all stats and uses a yawn for low health without hunger', () => {
    const stats = { ...unhealthy, immunity: low };
    const first = updateNeeds(emptyNeeds, stats, false, 0, () => 0);
    expect(first.schedule.cryAt).toBe(min);
    const tired = updateNeeds(
      first.schedule,
      stats,
      false,
      needsConfig.cueIntervalMs[0],
      () => 0,
    );
    expect(tired.reaction).toBe('yawn');
    expect(
      updateNeeds(emptyNeeds, unhealthy, false, 0, () => 0).schedule.cryAt,
    ).toBeNull();
  });

  it('cancels active crying after care, while blocked, and while asleep; restarts the wait when eligible', () => {
    const first = updateNeeds(emptyNeeds, hungry, false, 0, () => 0);
    const crying = updateNeeds(first.schedule, hungry, false, min, () => 0);
    for (const [stats, blocked] of [
      [baby, false],
      [hungry, true],
      [{ ...hungry, asleep: true }, false],
    ] as const) {
      const cancelled = updateNeeds(
        crying.schedule,
        stats,
        blocked,
        min + 1,
        () => 0,
      );
      expect(cancelled).toEqual({
        schedule: emptyNeeds,
        reaction: null,
        stopCry: true,
      });
      const again = updateNeeds(
        cancelled.schedule,
        hungry,
        false,
        max,
        () => 0,
      );
      expect(again.schedule.cryAt).toBe(max + min);
      expect(again.reaction).toBeNull();
    }
  });
});
