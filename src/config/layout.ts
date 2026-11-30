// Interaction timings and thresholds still used by src/core/interaction.ts.
// Moves to src/config/ui.ts with the 3D input layer (T3.1).
export const LAYOUT = {
  headBoundary: 80,
  tickMs: 1000,
  holdMs: 2000,
  spamMs: 3000,
  spamCount: 6,
  spamMood: 2,
  idleMin: 5000,
  idleMax: 12000,
} as const;
