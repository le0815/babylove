import type { Reaction, Zone } from './animState';
import { stepSpring, type SpringSettings, type SpringState } from './spring';

export interface Secondary3dConfig {
  readonly spring: SpringSettings;
  readonly gaze: {
    readonly headShare: number;
    readonly chestYawShare: number;
    readonly chestPitchShare: number;
    readonly spineYawShare: number;
    readonly spinePitchShare: number;
    readonly headTiltRatio: number;
    readonly chestRollRatio: number;
  };
  readonly breath: {
    readonly awakePeriodMs: number;
    readonly sleepPeriodMs: number;
    readonly chestPitchRad: number;
    readonly sleepChestPitchRad: number;
    readonly spinePitchRad: number;
    readonly shoulderRollRad: number;
    readonly swayPeriodMs: number;
    readonly swayRollRad: number;
    readonly swayYawRad: number;
  };
  readonly impulse: {
    readonly decayMs: number;
    readonly headPitchRad: number;
    readonly cheekYawRad: number;
    readonly cheekRollRad: number;
    readonly bellyPitchRad: number;
    readonly handYawRad: number;
    readonly footPitchRad: number;
    readonly petLeanRollRad: number;
    readonly petNuzzlePitchRad: number;
  };
  readonly reaction3d: {
    readonly laughChestPitchRad: number;
    readonly laughShoulderRad: number;
    readonly cryChestPitchRad: number;
    readonly cryShoulderRad: number;
    readonly cryArmForwardRad: number;
    readonly cryArmInwardRad: number;
    readonly cryArmSobRad: number;
    readonly cryForearmCurlRad: number;
    readonly cryFistCurl: number;
    readonly refuseSpineYawRad: number;
    readonly yawnChestPitchRad: number;
  };
}

export interface Secondary3dState {
  readonly pitch: SpringState;
  readonly yaw: SpringState;
  readonly roll: SpringState;
  readonly petRoll: SpringState;
  readonly petPitch: SpringState;
  readonly targetPitch: number;
  readonly targetYaw: number;
  readonly targetRoll: number;
  readonly impulseUntil: number;
}

export interface Secondary3dPose {
  readonly spine: readonly [pitch: number, yaw: number, roll: number];
  readonly chest: readonly [pitch: number, yaw: number, roll: number];
  readonly head: readonly [pitch: number, yaw: number, roll: number];
  readonly shoulderL: number;
  readonly shoulderR: number;
  readonly cryArmL: readonly [pitch: number, yaw: number, roll: number];
  readonly cryArmR: readonly [pitch: number, yaw: number, roll: number];
  readonly cryForearmL: number;
  readonly cryForearmR: number;
  readonly fistCurl: number;
}

const ZERO_SPRING: SpringState = { value: 0, velocity: 0 };

export function createSecondary3dState(): Secondary3dState {
  return {
    pitch: ZERO_SPRING,
    yaw: ZERO_SPRING,
    roll: ZERO_SPRING,
    petRoll: ZERO_SPRING,
    petPitch: ZERO_SPRING,
    targetPitch: 0,
    targetYaw: 0,
    targetRoll: 0,
    impulseUntil: 0,
  };
}

export function triggerSecondaryImpulse(
  state: Secondary3dState,
  zone: Zone | null | undefined,
  key: Reaction,
  now: number,
  config: Secondary3dConfig,
): Secondary3dState {
  const imp = config.impulse;
  let targetPitch = 0;
  let targetYaw = 0;
  let targetRoll = 0;

  if (key === 'pet') {
    return state;
  }

  switch (zone) {
    case 'head':
      targetPitch = -imp.headPitchRad;
      break;
    case 'cheek_L':
      targetYaw = -imp.cheekYawRad;
      targetRoll = imp.cheekRollRad;
      break;
    case 'cheek_R':
      targetYaw = imp.cheekYawRad;
      targetRoll = -imp.cheekRollRad;
      break;
    case 'chest':
    case 'belly':
      targetPitch = imp.bellyPitchRad;
      break;
    case 'hand_L':
      targetYaw = imp.handYawRad;
      break;
    case 'hand_R':
      targetYaw = -imp.handYawRad;
      break;
    case 'foot_L':
    case 'foot_R':
      targetPitch = imp.footPitchRad;
      break;
    default:
      if (key === 'laugh' || key === 'giggle')
        targetPitch = -imp.headPitchRad * 0.6;
      else if (key === 'refuse') targetYaw = imp.cheekYawRad * 0.7;
      break;
  }

  return {
    ...state,
    targetPitch,
    targetYaw,
    targetRoll,
    impulseUntil: now + imp.decayMs,
  };
}

export function stepSecondary3d(
  state: Secondary3dState,
  deltaMs: number,
  now: number,
  gaze: { readonly yaw: number; readonly pitch: number },
  asleep: boolean,
  reaction: Reaction | null,
  petDirection: number,
  config: Secondary3dConfig,
): { readonly state: Secondary3dState; readonly pose: Secondary3dPose } {
  const seconds = Math.max(0, deltaMs) * 0.001;
  const activeImpulse = now < state.impulseUntil;
  const pitch = stepSpring(
    state.pitch,
    activeImpulse ? state.targetPitch : 0,
    seconds,
    config.spring,
  );
  const yaw = stepSpring(
    state.yaw,
    activeImpulse ? state.targetYaw : 0,
    seconds,
    config.spring,
  );
  const roll = stepSpring(
    state.roll,
    activeImpulse ? state.targetRoll : 0,
    seconds,
    config.spring,
  );

  const petting = reaction === 'pet';
  const petRoll = stepSpring(
    state.petRoll,
    petting
      ? (petDirection ? -Math.sign(petDirection) : 1) *
          config.impulse.petLeanRollRad
      : 0,
    seconds,
    config.spring,
  );
  const petPitch = stepSpring(
    state.petPitch,
    petting ? config.impulse.petNuzzlePitchRad : 0,
    seconds,
    config.spring,
  );

  // Multi-harmonic 3D breathing and subtle overlapping sway.
  const b = config.breath;
  const period = asleep ? b.sleepPeriodMs : b.awakePeriodMs;
  const phase = (2 * Math.PI * now) / period;
  const breathWave = Math.sin(phase);
  // Delayed phase for overlapping action between spine and chest.
  const breathLag = Math.sin(phase - 0.55);
  const chestBreath =
    (asleep ? b.sleepChestPitchRad : b.chestPitchRad) * breathWave;
  const spineBreath = b.spinePitchRad * breathLag * (asleep ? 0.5 : 1);
  const shoulderBreath = b.shoulderRollRad * breathWave * (asleep ? 0.45 : 1);

  const swayPhase = (2 * Math.PI * now) / b.swayPeriodMs;
  const swayRoll = asleep ? 0 : b.swayRollRad * Math.sin(swayPhase);
  const swayYaw = asleep ? 0 : b.swayYawRad * Math.sin(swayPhase * 0.7 + 0.9);

  // Subtle 3D depth rhythm layered onto active reactions.
  let reactChestPitch = 0;
  let reactSpineYaw = 0;
  let reactShoulder = 0;
  let cryArmL: [number, number, number] = [0, 0, 0];
  let cryArmR: [number, number, number] = [0, 0, 0];
  let cryForearmL = 0;
  let cryForearmR = 0;
  let fistCurl = 0;
  const r = config.reaction3d;
  if (!asleep && reaction) {
    if (reaction === 'laugh' || reaction === 'giggle') {
      const pulse = Math.sin((2 * Math.PI * now) / 380);
      reactChestPitch = r.laughChestPitchRad * pulse;
      reactShoulder = r.laughShoulderRad * Math.abs(pulse);
    } else if (reaction === 'cry') {
      const sob = Math.sin((2 * Math.PI * now) / 460);
      reactChestPitch = r.cryChestPitchRad * sob;
      reactShoulder = r.cryShoulderRad * (0.5 + 0.5 * sob);
      const sobL = Math.sin((2 * Math.PI * now) / 460);
      const sobR = Math.sin((2 * Math.PI * now) / 460 + 1.35);
      cryArmL = [
        -r.cryArmForwardRad - r.cryArmSobRad * (0.5 + 0.5 * sobL),
        -r.cryArmInwardRad,
        0.08 * sobL,
      ];
      cryArmR = [
        -r.cryArmForwardRad - r.cryArmSobRad * (0.5 + 0.5 * sobR),
        r.cryArmInwardRad,
        -0.08 * sobR,
      ];
      cryForearmL = -r.cryForearmCurlRad * (0.7 + 0.3 * sobL);
      cryForearmR = -r.cryForearmCurlRad * (0.7 + 0.3 * sobR);
      fistCurl = r.cryFistCurl;
    } else if (reaction === 'refuse') {
      reactSpineYaw = r.refuseSpineYawRad * Math.sin((2 * Math.PI * now) / 420);
    } else if (reaction === 'yawn') {
      reactChestPitch =
        -r.yawnChestPitchRad * Math.sin((Math.PI * (now % 1800)) / 1800);
    }
  }

  // Distribute 3D gaze down the kinetic chain (Spine -> Chest -> Head) with banking roll.
  const g = config.gaze;
  const spinePitch =
    -gaze.pitch * g.spinePitchShare + spineBreath + pitch.value * 0.35;
  const spineYaw =
    gaze.yaw * g.spineYawShare + swayYaw + yaw.value * 0.3 + reactSpineYaw;
  const spineRoll = swayRoll + roll.value * 0.25 + petRoll.value * 0.25;

  const chestPitch =
    -gaze.pitch * g.chestPitchShare +
    chestBreath +
    pitch.value * 0.55 +
    petPitch.value * 0.35 +
    reactChestPitch;
  const chestYaw = gaze.yaw * g.chestYawShare + yaw.value * 0.45;
  const chestRoll =
    -gaze.yaw * g.chestRollRatio + roll.value * 0.45 + petRoll.value * 0.45;

  const headPitch =
    -gaze.pitch * g.headShare +
    pitch.value * 0.65 +
    petPitch.value * 0.65 -
    chestBreath * 0.35;
  const headYaw = gaze.yaw * g.headShare + yaw.value * 0.6;
  const headRoll =
    -gaze.yaw * g.headTiltRatio + roll.value * 0.7 + petRoll.value * 0.85;

  const shoulderDelta = shoulderBreath + reactShoulder;

  return {
    state: {
      ...state,
      pitch,
      yaw,
      roll,
      petRoll,
      petPitch,
    },
    pose: {
      spine: [spinePitch, spineYaw, spineRoll],
      chest: [chestPitch, chestYaw, chestRoll],
      head: [headPitch, headYaw, headRoll],
      shoulderL: shoulderDelta,
      shoulderR: -shoulderDelta,
      cryArmL,
      cryArmR,
      cryForearmL,
      cryForearmR,
      fistCurl,
    },
  };
}
