export const ITEMS = {
  milk_bottle: { stat: 'fullness', amount: 30, mood: 5, action: 'feed' },
  diaper_s: { stat: 'hygiene', amount: 35, mood: 0, action: 'diaper' },
  wet_wipe: { stat: 'hygiene', amount: 10, mood: 0, action: null },
  baby_soap: { stat: 'hygiene', amount: 40, mood: 5, action: 'bath' },
} as const;
