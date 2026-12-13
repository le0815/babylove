import { lifecycle } from '../config/lifecycle';
import { STATS } from '../config/stats';
import type { dailyGift } from '../core/dailyGift';
import { fill, pickLine } from '../core/funLines';
import { validName } from '../core/newGame';
import type { Records } from '../core/records';
import type { SaveData } from '../core/save';
import { funLines } from '../i18n/funLines';
import { t } from '../i18n/vi';
import { returnDeadline } from './returnDeadline';

export function action(label: Parameters<typeof t>[0], run: () => void) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = t(label);
  button.onclick = run;
  return button;
}

function paragraph(text: string) {
  const p = document.createElement('p');
  p.textContent = text;
  return p;
}

export function createLifecycle(
  ui: HTMLElement,
  resume: () => void,
  creating: (gender: SaveData['profile']['gender']) => void,
  previewGender: (gender: SaveData['profile']['gender']) => void,
  start: (gender: SaveData['profile']['gender'], name: string) => void,
) {
  const card = document.createElement('section');
  card.className = 'lifecycle-card';
  card.setAttribute('aria-labelledby', 'lifecycle-title');
  const title = document.createElement('h1');
  title.id = 'lifecycle-title';
  title.tabIndex = -1;
  const content = document.createElement('div');
  card.append(title, content);

  const dialog = document.createElement('dialog');
  dialog.className = 'lifecycle-dialog';
  dialog.setAttribute('aria-labelledby', 'lifecycle-dialog-title');
  const dialogTitle = document.createElement('h2');
  dialogTitle.id = 'lifecycle-dialog-title';
  const body = document.createElement('div');
  dialog.append(dialogTitle, body);
  ui.append(card, dialog);
  let lastLine: string | undefined;
  function line(lines: readonly string[], name = '') {
    lastLine = pickLine(lines, Math.random, lastLine);
    const p = paragraph(fill(lastLine, name));
    p.className = 'lifecycle-line';
    return p;
  }
  function open(label: Parameters<typeof t>[0], ...nodes: HTMLElement[]) {
    if (dialog.open) return;
    dialogTitle.textContent = t(label);
    body.replaceChildren(...nodes);
    dialog.showModal();
  }
  function show(label: Parameters<typeof t>[0], ...nodes: HTMLElement[]) {
    title.textContent = t(label);
    content.replaceChildren(...nodes);
    card.hidden = false;
    title.focus({ preventScroll: true });
  }
  function create() {
    creating('boy');
    const form = document.createElement('form');
    const genders = document.createElement('fieldset');
    const group = document.createElement('legend');
    group.textContent = t('gender');
    genders.append(group);
    for (const gender of ['boy', 'girl'] as const) {
      const label = document.createElement('label');
      const radio = document.createElement('input');
      radio.type = 'radio';
      radio.name = 'gender';
      radio.value = gender;
      radio.checked = gender === 'boy';
      radio.onchange = () => {
        if (radio.checked) previewGender(gender);
      };
      const text = document.createElement('span');
      text.textContent = t(gender);
      label.append(radio, text);
      genders.append(label);
    }
    const label = document.createElement('label');
    label.textContent = t('name');
    const name = document.createElement('input');
    name.name = 'babyName';
    name.maxLength = lifecycle.maxNameLength;
    name.required = true;
    name.autocomplete = 'off';
    name.setAttribute('aria-describedby', 'baby-name-hint');
    label.append(name);
    const hint = paragraph(
      t('nameHint')
        .replace('{min}', String(lifecycle.minNameLength))
        .replace('{max}', String(lifecycle.maxNameLength)),
    );
    hint.id = 'baby-name-hint';
    const submit = document.createElement('button');
    submit.textContent = t('start');
    submit.disabled = true;
    name.oninput = () => (submit.disabled = !validName(name.value));
    form.onsubmit = (event) => {
      event.preventDefault();
      if (!validName(name.value)) return;
      const gender =
        new FormData(form).get('gender') === 'girl' ? 'girl' : 'boy';
      start(gender, name.value);
    };
    form.append(genders, label, hint, submit);
    show('createTitle', line(funLines.firstOpen), form);
  }
  return {
    welcome(save: SaveData | null) {
      const newBaby = action('newBaby', () => {
        if (!save) return create();
        const cancel = action('cancel', () => dialog.close());
        cancel.dataset.secondary = '';
        open(
          'newBaby',
          line(funLines.confirmNew, save.profile.name),
          cancel,
          action('confirm', () => {
            dialog.close();
            create();
          }),
        );
      });
      if (save) newBaby.dataset.secondary = '';
      show(
        'gameTitle',
        line(funLines.tagline, save?.profile.name),
        ...(save
          ? [
              paragraph(returnDeadline(save.savedAt)),
              action('continueGame', resume),
            ]
          : []),
        newBaby,
      );
    },
    ended(records: Records, absent: boolean, name: string) {
      const stats = document.createElement('dl');
      for (const [label, value] of [
        ['bestLevel', records.bestLevel],
        ['longestDays', records.longestDays],
      ] as const) {
        const term = document.createElement('dt');
        term.textContent = t(label);
        const detail = document.createElement('dd');
        detail.textContent = String(value);
        stats.append(term, detail);
      }
      show(
        'gameOverTitle',
        line(funLines.gameOver, name),
        ...(absent ? [paragraph(t('gameOverAbsence'))] : []),
        paragraph(t('gameOverText')),
        stats,
        action('restart', create),
      );
    },
    hide() {
      card.hidden = true;
      if (dialog.open) dialog.close();
    },
    rules(accept: () => void) {
      dialog.oncancel = (event) => event.preventDefault();
      open(
        'tutorialRulesTitle',
        paragraph(
          t('tutorialRules').replace(
            '{hours}',
            String(STATS.absenceResetHours),
          ),
        ),
        paragraph(
          t('tutorialBonus').replace(
            '{coins}',
            String(lifecycle.tutorialCoins),
          ),
        ),
        action('understood', () => {
          dialog.close();
          accept();
        }),
      );
    },
    gift(offer: NonNullable<ReturnType<typeof dailyGift>>, claim: () => void) {
      dialog.oncancel = (event) => event.preventDefault();
      const days = document.createElement('ol');
      days.className = 'gift-days';
      lifecycle.dailyGiftCoins.forEach((coins, index) => {
        const day = index + 1;
        const entry = document.createElement('li');
        const caption = document.createElement('span');
        caption.textContent = t('giftDay').replace('{day}', String(day));
        const amount = document.createElement('strong');
        amount.textContent = t('giftAmount').replace('{coins}', String(coins));
        if (day === offer.streak) entry.setAttribute('aria-current', 'step');
        entry.append(caption, amount);
        days.append(entry);
      });
      open(
        'dailyGift',
        days,
        action('claimGift', () => {
          dialog.close();
          claim();
        }),
      );
    },
  };
}
