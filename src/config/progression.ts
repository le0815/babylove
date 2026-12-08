export const PROGRESSION = {
  initialCoins: 50,
  hourMs: 3600000,
  careCoinLimit: 30,
  petExpLimit: 10,
  statLimit: 90,
  exp: { feed: 5, bath: 8, diaper: 4, sleep: 10, toy: 4, pet: 1, cure: 10 },
  milestones: {
    5: 'laugh',
    11: 'sit',
    15: 'crawl',
    21: 'walk',
    25: 'talk',
  } as const satisfies Record<number, string>,
} as const;
export const expRequired = (level: number): number =>
  50 + 25 * (Math.min(level, 30) - 1);
export const levelReward = (level: number): number => 20 + 5 * level;

export type Milestone =
  (typeof PROGRESSION.milestones)[keyof typeof PROGRESSION.milestones];
