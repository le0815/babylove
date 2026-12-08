export const lifecycle = {
  minNameLength: 1,
  maxNameLength: 12,
  tutorialCoins: 10,
  minutesPerHour: 60,
  hoursPerDay: 24,
  dailyGiftCoins: [10, 15, 20, 25, 30, 40, 60],
  sleep: {
    tiredEnergy: 30,
    wakeMoodPenalty: 10,
    rewardStartBelow: 50,
    rewardEnergy: 90,
    autoWakeMs: 60_000,
  },
} as const;
