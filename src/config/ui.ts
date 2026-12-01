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
