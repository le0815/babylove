import { settingsConfig, type Settings } from '../config/settings';
import { parseSettings } from '../core/settings';
import { t } from '../i18n/vi';
import { action } from './Lifecycle';

export function readSettings() {
  try {
    return parseSettings(localStorage.getItem(settingsConfig.key));
  } catch {
    return parseSettings(null);
  }
}

export function createSettings(
  ui: HTMLElement,
  initial: Settings,
  onChange: (settings: Settings) => void,
) {
  let settings = initial;
  const panel = document.createElement('dialog');
  panel.className = 'settings-panel';
  panel.setAttribute('aria-labelledby', 'settings-title');
  const title = document.createElement('h2');
  title.id = 'settings-title';
  title.textContent = t('settings');
  panel.append(title);
  const labels = {
    music: 'settingsMusic',
    effects: 'settingsEffects',
    vibration: 'settingsVibration',
  } as const;
  for (const key of Object.keys(labels) as (keyof Settings)[]) {
    const row = document.createElement('label');
    const name = document.createElement('span');
    name.textContent = t(labels[key]);
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.setAttribute('role', 'switch');
    input.checked = settings[key];
    input.onchange = () => {
      settings = { ...settings, [key]: input.checked };
      try {
        localStorage.setItem(settingsConfig.key, JSON.stringify(settings));
      } catch {
        // Keep settings for this session if browser storage is unavailable.
      }
      onChange(settings);
    };
    row.append(name, input);
    panel.append(row);
  }
  panel.append(action('close', () => panel.close()));
  ui.append(panel);
  return () => panel.showModal();
}
