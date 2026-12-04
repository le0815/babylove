import {
  expRequired,
  levelReward,
  type Milestone,
} from '../config/progression';
import { STATS } from '../config/stats';
import { feedbackConfig } from '../config/ui';
import type { StatKey } from '../core/babyState';
import type { grantExp } from '../core/progression';
import { comeBackBefore, type SaveData } from '../core/save';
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
  chip.animate(
    [{ translate: '0 0' }, { translate: dx + 'px ' + dy + 'px', opacity: 0 }],
    { duration: feedbackConfig.flightMs, easing: 'ease-in' },
  ).onfinish = () => chip.remove();
}

export function createHud(
  ui: HTMLElement,
  read: () => SaveData,
  openShop: () => void,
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
  const stats = document.createElement('output');
  stats.className = 'stat-panel';
  stats.hidden = true;
  let timer: ReturnType<typeof setTimeout>;
  heart.onclick = () => {
    const data = read();
    const deadline = new Date(comeBackBefore(data.savedAt));
    const pad = (n: number) => String(n).padStart(2, '0');
    const labels = (Object.keys(STATS.initial) as StatKey[]).map((key) => {
      const label = document.createElement('span');
      label.textContent = t(key) + ' ' + Math.round(data.baby[key]) + '%';
      return label;
    });
    const line = document.createElement('strong');
    line.textContent = t('returnBefore')
      .replace(
        '{time}',
        pad(deadline.getHours()) + ':' + pad(deadline.getMinutes()),
      )
      .replace(
        '{date}',
        pad(deadline.getDate()) + '/' + pad(deadline.getMonth() + 1),
      );
    stats.replaceChildren(...labels, line);
    stats.hidden = false;
    clearTimeout(timer);
    timer = setTimeout(() => (stats.hidden = true), feedbackConfig.statsMs);
  };
  const toast = document.createElement('output');
  toast.className = 'level-toast';
  const dialog = document.createElement('dialog');
  dialog.className = 'milestone';
  const title = document.createElement('strong');
  title.textContent = t('milestone');
  const message = document.createElement('p');
  const close = document.createElement('button');
  close.textContent = t('close');
  close.onclick = () => dialog.close();
  dialog.append(title, message, close);
  ui.append(bar, stats, toast, dialog);
  const pending: Milestone[] = [];
  const showNext = () => {
    if (dialog.open || !pending.length) return;
    message.textContent = t(pending.shift()!);
    dialog.showModal();
  };
  dialog.onclose = showNext;
  let toastTimer: ReturnType<typeof setTimeout>;
  return {
    refresh() {
      const { baby, progress } = read();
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
      for (const el of [coins, level, shop]) el.hidden = baby.asleep;
    },
    reward(outcome: Reward, origin: { x: number; y: number }) {
      if (outcome.expGained && !level.hidden)
        fly(ui, '+' + outcome.expGained + ' ' + t('exp'), origin, level);
      if (outcome.coinsGained && !coins.hidden)
        fly(
          ui,
          '+' + outcome.coinsGained + ' ' + t('coins'),
          { x: origin.x, y: origin.y + feedbackConfig.rewardOffsetPx },
          coins,
        );
      if (outcome.levelUps.length) {
        toast.textContent = outcome.levelUps
          .map((n) =>
            t('levelUp')
              .replace('{level}', String(n))
              .replace('{coins}', String(levelReward(n))),
          )
          .join(' · ');
        clearTimeout(toastTimer);
        toastTimer = setTimeout(
          () => (toast.textContent = ''),
          feedbackConfig.toastMs,
        );
      }
      pending.push(...outcome.milestones);
      showNext();
    },
  };
}
