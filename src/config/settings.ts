export const settingsConfig = {
  key: 'babylove.settings',
  defaults: { music: true, effects: true, vibration: true },
  touchVibrationMs: 18,
  purchaseVibrationMs: 15,
} as const;

export type Settings = {
  [Key in keyof typeof settingsConfig.defaults]: boolean;
};
