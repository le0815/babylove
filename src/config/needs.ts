export const needsConfig = {
  bounceMs: 3000,
  lowStatsForCry: 2,
  cryIntervalMs: [20_000, 40_000],
  cryDurationMs: 2400,
  cueIntervalMs: [8000, 14_000],
  // Above the persistent hungry/sick reactions, below care and touch.
  reactionPriority: 1.5,
} as const;
