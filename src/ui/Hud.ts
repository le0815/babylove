import {
  expRequired,
  levelReward,
  type Milestone,
} from '../config/progression';
import { STATS } from '../config/stats';
import { feedbackConfig } from '../config/ui';
import type { StatKey } from '../core/babyState';
import type { grantExp } from '../core/progression';
import type { SaveData } from '../core/save';
import { returnDeadline } from './returnDeadline';
import { t } from '../i18n/vi';

export type Reward = Pick<
  ReturnType<typeof grantExp>,
  'expGained' | 'coinsGained' | 'levelUps' | 'milestones'
>;
export function fly(
  parent: HTMLElement,
  label: string,
  from: { x: number; y: number },
  to: Element,
) {
  const target = to.getBoundingClientRect();
  const bounds = parent.getBoundingClientRect();
  const chip = document.createElement('span');
  chip.className = 'reward-flight';
  chip.textContent = label;
  chip.style.left = from.x - bounds.left + 'px';
  chip.style.top = from.y - bounds.top + 'px';
  parent.append(chip);
  const dx = target.left + target.width / 2 - from.x;
  const dy = target.top + target.height / 2 - from.y;
  const flight = chip.animate(
    [{ translate: '0 0' }, { translate: dx + 'px ' + dy + 'px', opacity: 0 }],
    { duration: feedbackConfig.flightMs, easing: 'ease-in' },
  );
  const remove = () => chip.remove();
  void flight.finished.then(remove, remove);
  return flight;
}

export function createHud(
  ui: HTMLElement,
  read: () => SaveData,
  openShop: () => void,
  openSettings: () => void,
  openStats?: () => void,
) {
  const bar = document.createElement('header');
  bar.className = 'hud';
  bar.innerHTML =
    '<button class="heart"><span aria-hidden="true">♥</span></button><span class="level"><b></b></span><span class="balance"></span><button class="shop-open"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 8h16l1 13H3L4 8Zm4 1V7a4 4 0 0 1 8 0v2"/></svg></button>';
  const heart = bar.querySelector('button')!;
  const level = bar.querySelector<HTMLElement>('.level')!;
  const coins = bar.querySelector<HTMLElement>('.balance')!;
  const shop = bar.querySelector<HTMLButtonElement>('.shop-open')!;
  shop.ariaLabel = shop.title = t('shop');
  shop.onclick = openShop;
  const settings = document.createElement('button');
  settings.type = 'button';
  settings.className = 'settings-open';
  settings.ariaLabel = settings.title = t('settings');
  settings.setAttribute('aria-haspopup', 'dialog');
  settings.innerHTML =
    '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M10 3h4l.5 2.5 1.6.9 2.4-.8 2 3.4-1.9 1.7v1.9l1.9 1.7-2 3.4-2.4-.8-1.6.9L14 21h-4l-.5-2.5-1.6-.9-2.4.8-2-3.4 1.9-1.7v-1.9L3.5 9.7l2-3.4 2.4.8 1.6-.9z"/><circle cx="12" cy="12" r="3"/></svg>';
  settings.onclick = openSettings;
  bar.append(settings);
  const healthBanner = document.createElement('p');
  healthBanner.className = 'health-warning';
  healthBanner.setAttribute('role', 'status');
  healthBanner.textContent = t('healthWarning');
  healthBanner.hidden = true;
  const stats = document.createElement('output');
  stats.className = 'stat-panel';
  stats.hidden = true;
  let timer: ReturnType<typeof setTimeout>;
  heart.onclick = () => {
    if (openStats) {
      openStats();
      return;
    }
    const data = read();
    const labels = (Object.keys(STATS.initial) as StatKey[]).map((key) => {
      const label = document.createElement('span');
      label.textContent = t(key) + ' ' + Math.round(data.baby[key]) + '%';
      return label;
    });
    const line = document.createElement('strong');
    line.textContent = returnDeadline(data.savedAt);
    stats.replaceChildren(...labels, line);
    stats.hidden = false;
    clearTimeout(timer);
    timer = setTimeout(() => (stats.hidden = true), feedbackConfig.statsMs);
  };
  const toast = document.createElement('output');
  toast.className = 'level-toast';
  toast.setAttribute('role', 'status');
  const dialog = document.createElement('dialog');
  dialog.className = 'milestone';
  const title = document.createElement('strong');
  title.textContent = t('milestone');
  const message = document.createElement('p');
  const close = document.createElement('button');
  close.textContent = t('close');
  close.onclick = () => dialog.close();
  dialog.append(title, message, close);
  ui.append(bar, healthBanner, stats, toast, dialog);
  const pending: Milestone[] = [];
  const showNext = () => {
    if (dialog.open || !pending.length) return;
    message.textContent = t(pending.shift()!);
    dialog.showModal();
  };
  dialog.onclose = showNext;
  let toastTimer: ReturnType<typeof setTimeout>;
  const messages: string[] = [];
  const flights = new Set<Animation>();
  function nextToast() {
    clearTimeout(toastTimer);
    if (flights.size) return;
    toast.textContent = messages.shift() ?? '';
    if (toast.textContent)
      toastTimer = setTimeout(nextToast, feedbackConfig.toastMs);
  }
  function showToast(message: string) {
    if (toast.textContent === message || messages.includes(message)) return;
    messages.push(message);
    if (!toast.textContent) nextToast();
  }
  return {
    reset() {
      pending.length = 0;
      if (dialog.open) dialog.close();
      clearTimeout(toastTimer);
      messages.length = 0;
      for (const flight of flights) flight.cancel();
      flights.clear();
      toast.textContent = '';
      stats.hidden = true;
      for (const flight of ui.querySelectorAll('.reward-flight'))
        flight.remove();
    },
    refresh(compact = false) {
      const { baby, progress } = read();
      healthBanner.hidden = baby.health >= STATS.warning;
      const health = Math.round(baby.health) + '%';
      heart.ariaLabel = heart.title = t('health') + ' ' + health;
      heart.style.setProperty('--fill', health);
      level.firstElementChild!.textContent = String(progress.level);
      level.title =
        t('level') +
        ' ' +
        progress.level +
        ' · ' +
        progress.exp +
        '/' +
        expRequired(progress.level) +
        ' ' +
        t('exp');
      level.ariaLabel = level.title;
      level.style.setProperty(
        '--exp',
        (progress.exp / expRequired(progress.level)) * 100 + '%',
      );
      coins.textContent = String(progress.coins);
      coins.ariaLabel = progress.coins + ' ' + t('coins');
      for (const el of [coins, level, shop]) el.hidden = compact;
    },
    notice: showToast,
    dismissNotice(message: string) {
      const index = messages.indexOf(message);
      if (index >= 0) messages.splice(index, 1);
      if (toast.textContent === message) nextToast();
    },
    reward(outcome: Reward, origin: { x: number; y: number }, guided: boolean) {
      const track = (flight: Animation) => {
        if (toast.textContent) messages.unshift(toast.textContent);
        toast.textContent = '';
        clearTimeout(toastTimer);
        flights.add(flight);
        const complete = () => {
          if (flights.delete(flight) && !flights.size) nextToast();
        };
        void flight.finished.then(complete, complete);
      };
      const header = bar.getBoundingClientRect();
      const from = guided
        ? { x: origin.x, y: header.top + header.height / 2 }
        : origin;
      if (outcome.expGained && !level.hidden)
        track(fly(ui, '+' + outcome.expGained + ' ' + t('exp'), from, level));
      if (outcome.coinsGained && !coins.hidden)
        track(
          fly(
            ui,
            '+' + outcome.coinsGained + ' ' + t('coins'),
            guided
              ? { x: from.x + feedbackConfig.guidedCoinOffsetPx, y: from.y }
              : { x: from.x, y: from.y + feedbackConfig.rewardOffsetPx },
            coins,
          ),
        );
      if (outcome.levelUps.length) {
        const message = outcome.levelUps
          .map((n) =>
            t('levelUp')
              .replace('{level}', String(n))
              .replace('{coins}', String(levelReward(n))),
          )
          .join(' · ');
        showToast(message);
      }
      pending.push(...outcome.milestones);
      showNext();
    },
  };
}
