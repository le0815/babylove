import { needsConfig } from '../config/needs';
import {
  screens,
  screenOrder,
  type ScreenKey,
  type BathMode,
} from '../config/screens';
import { STATS } from '../config/stats';
import type { BabyState } from '../core/babyState';
import { t } from '../i18n/vi';

const icons = {
  home: '<path d="M4 15 16 5l12 10M8 14v12h6v-8h5v8h5V14"/>',
  kitchen:
    '<g transform="rotate(32 16 16)"><path d="M13 8V6a3 3 0 0 1 6 0v2m-8 4h10v3l2 3v7a3 3 0 0 1-3 3h-8a3 3 0 0 1-3-3v-7l2-3z"/><rect x="10" y="8" width="12" height="4" rx="2"/><path d="M17 19h5m-5 4h4"/></g>',
  bathroom:
    '<path d="M13 5C11 10 5 15 5 20a8 8 0 0 0 16 0c0-5-6-11-8-15ZM9 20q0 4 4 4"/><circle cx="24" cy="10" r="3"/><circle cx="27" cy="18" r="1.4"/>',
  sleep:
    '<path d="M21 5a12 12 0 1 0 6 18A13 13 0 0 1 21 5Z"/><path d="m25 7 .8 2.2L28 10l-2.2.8L25 13l-.8-2.2L22 10l2.2-.8Z"/>',
};
export function createScreenNav(
  ui: HTMLElement,
  go: (key: ScreenKey) => void,
  change: (mode: BathMode) => void,
  toggleLamp: () => void,
) {
  const nav = document.createElement('nav');
  nav.className = 'screen-nav';
  nav.style.setProperty('--need-bounce-ms', needsConfig.bounceMs + 'ms');
  nav.ariaLabel = t('rooms');
  const buttons = screenOrder.map((key) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.screen = key;
    button.ariaLabel = t(screens[key].label);
    button.innerHTML =
      '<svg aria-hidden="true" viewBox="0 0 32 32">' + icons[key] + '</svg>';
    button.onclick = () => go(key);
    nav.append(button);
    return button;
  });
  const actions = document.createElement('div');
  actions.className = 'room-actions';
  const bathButtons = (['tub', 'changing'] as const).map((mode) => {
    const button = document.createElement('button');
    button.textContent = t(mode);
    button.onclick = () => change(mode);
    actions.append(button);
    return button;
  });
  const lamp = document.createElement('button');
  lamp.className = 'sleep-lamp';
  lamp.onclick = toggleLamp;
  ui.append(nav, actions, lamp);
  return (
    screen: ScreenKey,
    mode: BathMode,
    lampOn: boolean,
    stats: BabyState,
  ) => {
    screenOrder.forEach((key, i) => {
      const button = buttons[i];
      const value = stats[screens[key].stat];
      button.style.setProperty('--level', value + '%');
      button.classList.toggle('low', value < STATS.warning);
      button.setAttribute('aria-current', key === screen ? 'page' : 'false');
    });
    actions.hidden = screen !== 'bathroom';
    bathButtons[0].ariaPressed = String(mode === 'tub');
    bathButtons[1].ariaPressed = String(mode === 'changing');
    lamp.hidden = screen !== 'sleep';
    lamp.textContent = t(lampOn ? 'lightOff' : 'lightOn');
  };
}
