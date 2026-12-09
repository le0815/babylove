import { describe, expect, it } from 'vitest';
import { CHARACTER } from '../../src/config/character';
import {
  createSecondary3dState,
  stepSecondary3d,
  triggerSecondaryImpulse,
} from '../../src/core/secondaryMotion';

const config = CHARACTER.secondary3d;

describe('secondaryMotion', () => {
  it('fades sobs and finger curl together through an interrupted cry', () => {
    const frame = 1000 / 60;
    let state = createSecondary3dState();
    let previous = [0, 0, 0];
    for (let i = 1; i <= 72; i++) {
      const next = stepSecondary3d(
        state,
        frame,
        i * frame,
        { yaw: 0, pitch: 0 },
        false,
        i <= 36 ? 'cry' : 'soothe',
        0,
        config,
      );
      const { pose } = next;
      const arm = [...pose.cryArmL];
      const stepRad = Math.hypot(...arm.map((a, axis) => a - previous[axis]));
      expect((stepRad * 180) / Math.PI).toBeLessThan(3);
      expect(pose.fistCurl).toBeCloseTo(
        next.state.cryArms * config.reaction3d.cryFistCurl,
      );
      expect(Math.abs(pose.cryForearmL)).toBeLessThanOrEqual(
        next.state.cryArms * config.reaction3d.cryForearmCurlRad,
      );
      state = next.state;
      previous = arm;
    }
    expect(state.cryArms).toBe(0);
    expect(state.rhythm.cry).toBe(0);
  });

  it('keeps cry body rhythm while the authored clip owns the arms', () => {
    const { state, pose } = stepSecondary3d(
      createSecondary3dState(),
      config.reaction3d.blendMs,
      100,
      { yaw: 0, pitch: 0 },
      false,
      'cry',
      0,
      config,
      true,
    );
    expect(state.rhythm.cry).toBe(1);
    expect(Math.hypot(...pose.cryArmL)).toBe(0);
    expect(Math.abs(pose.cryForearmL)).toBe(0);
    expect(pose.fistCurl).toBe(0);
  });
  it('distributes 3D gaze down the spine -> chest -> head chain with head banking roll', () => {
    const { pose } = stepSecondary3d(
      createSecondary3dState(),
      16,
      0,
      { yaw: 0.3, pitch: 0.2 },
      false,
      null,
      0,
      config,
    );
    expect(pose.head[1]).toBeGreaterThan(pose.chest[1]);
    expect(pose.chest[1]).toBeGreaterThan(pose.spine[1]);
    expect(pose.spine[1]).toBeGreaterThan(0);
    // Natural banking roll opposes yaw
    expect(pose.head[2]).toBeLessThan(0);
    expect(pose.chest[2]).toBeLessThan(0);
  });

  it('generates directional 3D recoil impulses for distinct touch zones and settles back', () => {
    let leftCheek = triggerSecondaryImpulse(
      createSecondary3dState(),
      'cheek_L',
      'giggle',
      0,
      config,
    );
    const rightCheek = triggerSecondaryImpulse(
      createSecondary3dState(),
      'cheek_R',
      'giggle',
      0,
      config,
    );
    const lStep = stepSecondary3d(
      leftCheek,
      60,
      60,
      { yaw: 0, pitch: 0 },
      false,
      'giggle',
      0,
      config,
    );
    const rStep = stepSecondary3d(
      rightCheek,
      60,
      60,
      { yaw: 0, pitch: 0 },
      false,
      'giggle',
      0,
      config,
    );
    expect(lStep.pose.head[1]).toBeLessThan(0);
    expect(rStep.pose.head[1]).toBeGreaterThan(0);
    expect(lStep.pose.head[2]).toBeGreaterThan(0);
    expect(rStep.pose.head[2]).toBeLessThan(0);

    // Other zones
    for (const [zone, key] of [
      ['head', 'laugh'],
      ['belly', 'giggle'],
      ['hand_L', 'grasp'],
      ['hand_R', 'grasp'],
      ['foot_L', 'kick'],
      [undefined, 'laugh'],
      [undefined, 'refuse'],
      ['head', 'pet'],
    ] as const) {
      const next = triggerSecondaryImpulse(
        createSecondary3dState(),
        zone,
        key,
        0,
        config,
      );
      const stepped = stepSecondary3d(
        next,
        40,
        40,
        { yaw: 0, pitch: 0 },
        false,
        key,
        1,
        config,
      );
      expect(Number.isFinite(stepped.pose.head[0])).toBe(true);
    }

    // Settle back after impulse decays
    leftCheek = lStep.state;
    for (let t = 120; t <= 1200; t += 40) {
      leftCheek = stepSecondary3d(
        leftCheek,
        40,
        t,
        { yaw: 0, pitch: 0 },
        false,
        null,
        0,
        config,
      ).state;
    }
    expect(Math.abs(leftCheek.yaw.value)).toBeLessThan(0.01);
  });

  it('produces gentle 3D breathing when asleep and active rhythm during cry/yawn/pet', () => {
    const sleepIn = stepSecondary3d(
      createSecondary3dState(),
      16,
      config.breath.sleepPeriodMs / 4,
      { yaw: 0, pitch: 0 },
      true,
      'sleep',
      0,
      config,
    );
    const sleepOut = stepSecondary3d(
      createSecondary3dState(),
      16,
      (3 * config.breath.sleepPeriodMs) / 4,
      { yaw: 0, pitch: 0 },
      true,
      'sleep',
      0,
      config,
    );
    expect(sleepIn.pose.chest[0]).toBeGreaterThan(0);
    expect(sleepOut.pose.chest[0]).toBeLessThan(0);
    expect(sleepIn.pose.shoulderL).toBe(-sleepIn.pose.shoulderR);

    for (const reaction of ['cry', 'yawn', 'refuse', 'pet'] as const) {
      const res = stepSecondary3d(
        createSecondary3dState(),
        50,
        250,
        { yaw: 0, pitch: 0 },
        false,
        reaction,
        reaction === 'pet' ? -1 : 0,
        config,
      );
      expect(Number.isFinite(res.pose.chest[0])).toBe(true);
    }
  });
});
