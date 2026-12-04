// Stage dimensions and interaction thresholds in logical pixels and milliseconds.
const swipeMinDistance = 60;
const swipeMaxMs = 500;

export const LAYOUT = {
  designWidth: 360,
  designHeight: 640,
  tapSlop: 12,
  tapMaxMs: 300,
  strokeStartDistance: 40,
  strokeSpeedWindowMs: 80,
  strokeMoveIntervalMs: 24,
  strokeMaxSpeed: 1.5,
  swipeMinDistance,
  swipeMaxMs,
  swipeMinSpeed: swipeMinDistance / swipeMaxMs,
  dragStartDistance: 12,
  headBoundary: 80,
  tickMs: 1000,
  holdMs: 2000,
  spamMs: 3000,
  spamCount: 6,
  spamMood: 2,
  idleMin: 5000,
  idleMax: 12000,
} as const;

export const feedbackConfig = {
  devMaxExp: 100000,
  statsMs: 2000,
  flightMs: 950,
  toastMs: 2400,
  rewardOffsetPx: 24,
  guidedCoinOffsetPx: 80,
  levelReactionPriority: 4,
  confettiCount: 24,
  confettiRadius: 0.15,
} as const;

export const shopConfig = {
  previewFrames: 12,
  previewRotationMs: 6000,
  vibrationMs: 15,
  millisecondsPerMinute: 60_000,
  chimeHz: 880,
  chimeSeconds: 0.16,
  chimeVolume: 0.035,
} as const;
