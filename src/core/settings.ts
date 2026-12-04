import { settingsConfig, type Settings } from '../config/settings';

export function parseSettings(raw: string | null): Settings {
  const defaults = settingsConfig.defaults;
  if (!raw) return { ...defaults };
  try {
    const saved: unknown = JSON.parse(raw);
    if (!saved || typeof saved !== 'object') return { ...defaults };
    const { music, effects, vibration } = saved as Partial<Settings>;
    return {
      music: typeof music === 'boolean' ? music : defaults.music,
      effects: typeof effects === 'boolean' ? effects : defaults.effects,
      vibration:
        typeof vibration === 'boolean' ? vibration : defaults.vibration,
    };
  } catch {
    return { ...defaults };
  }
}
