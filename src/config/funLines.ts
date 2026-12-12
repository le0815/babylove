// Giờ địa phương và điều kiện hiện câu thoại. Mốc giờ là đầu mỗi buổi.
export const funLineConfig = {
  hours: { morning: 5, noon: 11, afternoon: 14, evening: 18, night: 23 },
  streakMilestones: { 3: 'streak3', 7: 'streak7', 30: 'streak30' },
  // Thứ theo Date.getUTCDay() trên đồng hồ địa phương.
  weekdayGroups: [
    'weekend',
    'monday',
    undefined,
    undefined,
    undefined,
    'friday',
    'weekend',
  ],
  comebackMinHours: 12,
  weekdayChance: 0.4,
  touchChance: 0.2,
  touchCooldownMs: 20_000,
  bubbleMs: 4_500,
} as const;
