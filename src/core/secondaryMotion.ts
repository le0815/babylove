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
    readonly blendMs: number;
    readonly laughPeriodMs: number;
    readonly sobPeriodMs: number;
    readonly sobPhaseRad: number;
    readonly cryArmRollRad: number;
    readonly refusePeriodMs: number;
    readonly yawnPeriodMs: number;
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

type Rhythm = 'laugh' | 'cry' | 'refuse' | 'yawn';

export interface Secondary3dState {
  readonly rhythm: Readonly<Record<Rhythm, number>>;
  readonly cryArms: number;
  readonly sleep: number;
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
    rhythm: { laugh: 0, cry: 0, refuse: 0, yawn: 0 },
    cryArms: 0,
    sleep: 0,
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

function stepWeight(from: number, active: boolean, step: number) {
  return active ? Math.min(1, from + step) : Math.max(0, from - step);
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
  authoredCryArms = false,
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

  const r = config.reaction3d;
  const step = Math.max(0, deltaMs) / r.blendMs;
  const sleep = stepWeight(state.sleep, asleep, step);
  const rhythm = {
    laugh: stepWeight(
      state.rhythm.laugh,
      !asleep && (reaction === 'laugh' || reaction === 'giggle'),
      step,
    ),
    cry: stepWeight(state.rhythm.cry, !asleep && reaction === 'cry', step),
    refuse: stepWeight(
      state.rhythm.refuse,
      !asleep && reaction === 'refuse',
      step,
    ),
    yawn: stepWeight(state.rhythm.yawn, !asleep && reaction === 'yawn', step),
  };
  const cryArms = stepWeight(
    state.cryArms,
    !asleep && reaction === 'cry' && !authoredCryArms,
    step,
  );

  const b = config.breath;
  const awake = 1 - sleep;
  const phase = (2 * Math.PI * now) / b.awakePeriodMs;
  const sleepPhase = (2 * Math.PI * now) / b.sleepPeriodMs;
  const breathWave = Math.sin(phase) * awake;
  const sleepWave = Math.sin(sleepPhase) * sleep;
  const chestBreath =
    b.chestPitchRad * breathWave + b.sleepChestPitchRad * sleepWave;
  const spineBreath =
    b.spinePitchRad *
    (Math.sin(phase - 0.55) * awake +
      Math.sin(sleepPhase - 0.55) * sleep * 0.5);
  const shoulderBreath = b.shoulderRollRad * (breathWave + sleepWave * 0.45);
  const swayPhase = (2 * Math.PI * now) / b.swayPeriodMs;
  const swayRoll = awake * b.swayRollRad * Math.sin(swayPhase);
  const swayYaw = awake * b.swayYawRad * Math.sin(swayPhase * 0.7 + 0.9);

  const laugh = Math.sin((2 * Math.PI * now) / r.laughPeriodMs);
  const sobPhase = (2 * Math.PI * now) / r.sobPeriodMs;
  const sobL = Math.sin(sobPhase);
  const sobR = Math.sin(sobPhase + r.sobPhaseRad);
  const yawn = Math.sin((Math.PI * (now % r.yawnPeriodMs)) / r.yawnPeriodMs);
  const reactChestPitch =
    rhythm.laugh * r.laughChestPitchRad * laugh +
    rhythm.cry * r.cryChestPitchRad * sobL -
    rhythm.yawn * r.yawnChestPitchRad * yawn;
  const reactSpineYaw =
    rhythm.refuse *
    r.refuseSpineYawRad *
    Math.sin((2 * Math.PI * now) / r.refusePeriodMs);
  const reactShoulder =
    rhythm.laugh * r.laughShoulderRad * Math.abs(laugh) +
    cryArms * r.cryShoulderRad * (0.5 + 0.5 * sobL);
  const arm = (sob: number, side: number): Secondary3dPose['cryArmL'] => [
    -cryArms * (r.cryArmForwardRad + r.cryArmSobRad * (0.5 + 0.5 * sob)),
    side * cryArms * r.cryArmInwardRad,
    -side * cryArms * r.cryArmRollRad * sob,
  ];

  const g = config.gaze;
  // Pet and recoil take part of the same axis budget as pointer tracking.
  const gazePitch =
    gaze.pitch *
    Math.max(
      0,
      1 -
        (Math.abs(pitch.value) + Math.abs(petPitch.value)) /
          (config.impulse.bellyPitchRad + config.impulse.petNuzzlePitchRad),
    );
  const gazeYaw =
    gaze.yaw *
    Math.max(0, 1 - Math.abs(yaw.value) / config.impulse.cheekYawRad);
  const gazeBank =
    gazeYaw *
    Math.max(
      0,
      1 -
        (Math.abs(roll.value) + Math.abs(petRoll.value)) /
          (config.impulse.cheekRollRad + config.impulse.petLeanRollRad),
    );
  const spinePitch =
    -gazePitch * g.spinePitchShare + spineBreath + pitch.value * 0.35;
  const spineYaw =
    gazeYaw * g.spineYawShare + swayYaw + yaw.value * 0.3 + reactSpineYaw;
  const spineRoll = swayRoll + roll.value * 0.25 + petRoll.value * 0.25;
  const chestPitch =
    -gazePitch * g.chestPitchShare +
    chestBreath +
    pitch.value * 0.55 +
    petPitch.value * 0.35 +
    reactChestPitch;
  const chestYaw = gazeYaw * g.chestYawShare + yaw.value * 0.45;
  const chestRoll =
    -gazeBank * g.chestRollRatio + roll.value * 0.45 + petRoll.value * 0.45;
  const headPitch =
    -gazePitch * g.headShare +
    pitch.value * 0.65 +
    petPitch.value * 0.65 -
    chestBreath * 0.35;
  const headYaw = gazeYaw * g.headShare + yaw.value * 0.6;
  const headRoll =
    -gazeBank * g.headTiltRatio + roll.value * 0.7 + petRoll.value * 0.85;

  const shoulderDelta = shoulderBreath + reactShoulder;

  return {
    state: {
      ...state,
      rhythm,
      cryArms,
      sleep,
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
      cryArmL: arm(sobL, -1),
      cryArmR: arm(sobR, 1),
      cryForearmL: -cryArms * r.cryForearmCurlRad * (0.7 + 0.3 * sobL),
      cryForearmR: -cryArms * r.cryForearmCurlRad * (0.7 + 0.3 * sobR),
      fistCurl: cryArms * r.cryFistCurl,
    },
  };
}
