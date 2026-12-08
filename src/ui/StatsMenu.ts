import { STATS } from '../config/stats';
import type { StatKey } from '../core/babyState';
import type { SaveData } from '../core/save';
import { t } from '../i18n/vi';
import { action } from './Lifecycle';
import { returnDeadline } from './returnDeadline';

export interface StatsMenuActions {
  setStat(key: StatKey, value: number): void;
  setMany(values: Partial<Record<StatKey, number>>): void;
  addCoins(amount: number): void;
}

export function createStatsMenu(
  ui: HTMLElement,
  read: () => SaveData,
  actions: StatsMenuActions,
) {
  const panel = document.createElement('dialog');
  panel.className = 'stats-panel';
  panel.setAttribute('aria-labelledby', 'stats-title');

  const title = document.createElement('h2');
  title.id = 'stats-title';
  title.textContent = t('statsMenu');
  panel.append(title);

  const list = document.createElement('div');
  list.className = 'stats-sliders';
  const keys = Object.keys(STATS.initial) as StatKey[];
  const rows = new Map<
    StatKey,
    { input: HTMLInputElement; value: HTMLElement }
  >();

  for (const key of keys) {
    const row = document.createElement('label');
    row.className = 'stat-row';
    const top = document.createElement('div');
    top.className = 'stat-row-head';
    const name = document.createElement('span');
    name.textContent = t(key);
    const val = document.createElement('strong');
    top.append(name, val);

    const input = document.createElement('input');
    input.type = 'range';
    input.min = '0';
    input.max = '100';
    input.step = '1';
    input.ariaLabel = t(key);
    input.oninput = () => {
      const n = Number(input.value);
      val.textContent = n + '%';
      actions.setStat(key, n);
    };

    row.append(top, input);
    list.append(row);
    rows.set(key, { input, value: val });
  }
  panel.append(list);

  const presets = document.createElement('div');
  presets.className = 'stats-presets';
  presets.append(
    action('statsFillAll', () => {
      actions.setMany({
        health: 100,
        immunity: 100,
        mood: 100,
        fullness: 100,
        hygiene: 100,
        energy: 100,
      });
      sync();
    }),
    action('statsLowNeeds', () => {
      actions.setMany({
        mood: 20,
        fullness: 20,
        hygiene: 20,
        energy: 20,
      });
      sync();
    }),
    action('statsAddCoins', () => {
      actions.addCoins(100);
      sync();
    }),
  );
  panel.append(presets);

  const deadline = document.createElement('p');
  deadline.className = 'stats-deadline';
  panel.append(deadline);

  panel.append(action('close', () => panel.close()));
  ui.append(panel);

  function sync() {
    const data = read();
    for (const key of keys) {
      const entry = rows.get(key)!;
      const rounded = Math.round(data.baby[key]);
      entry.input.value = String(rounded);
      entry.value.textContent = rounded + '%';
    }
    deadline.textContent = returnDeadline(data.savedAt);
  }

  return () => {
    sync();
    if (!panel.open) panel.showModal();
  };
}
