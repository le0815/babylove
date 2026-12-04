import type { ScreenKey } from '../config/screens';
import type { TutorialStep } from '../core/tutorial';
import { t } from '../i18n/vi';
import { action } from './Lifecycle';

type Point = { x: number; y: number };

export function createTutorial(
  ui: HTMLElement,
  pointOfHead: () => Point | null,
  skip: () => void,
) {
  const guide = document.createElement('section');
  guide.className = 'tutorial-guide';
  const note = document.createElement('p');
  note.setAttribute('role', 'status');
  const skipButton = action('skip', skip);
  guide.append(note, skipButton);
  const hand = document.createElement('span');
  hand.className = 'tutorial-hand';
  hand.setAttribute('aria-hidden', 'true');
  hand.innerHTML =
    '<svg viewBox="0 0 44 48"><path d="M12 23V6a4 4 0 0 1 8 0v10a3.5 3.5 0 0 1 7 0v4-1a3.5 3.5 0 0 1 7 0v5a3.5 3.5 0 0 1 7 0v7c0 8-5 15-13 15h-3c-5 0-9-3-12-7L4 28a4 4 0 0 1 6-5l2 2z"/></svg>';
  ui.append(guide, hand);
  let target: HTMLElement | null = null;
  let followsBaby = false;

  function point(at: Point | null) {
    hand.hidden = !at;
    if (!at) return;
    const rect = ui.getBoundingClientRect();
    hand.style.left = at.x - rect.left + 'px';
    hand.style.top = at.y - rect.top + 'px';
  }

  function updateHand() {
    if (followsBaby) return point(pointOfHead());
    const rect = target?.getBoundingClientRect();
    point(
      rect?.width
        ? { x: rect.left + rect.width / 2, y: rect.bottom - rect.height / 3 }
        : null,
    );
  }
  window.addEventListener('resize', updateHand);

  return {
    followBaby() {
      if (followsBaby || target?.classList.contains('bath-shower'))
        updateHand();
    },
    show(
      step: TutorialStep,
      screen: ScreenKey,
      bathHint: 'bathScrub' | 'bathRinse' | null,
    ) {
      const [label, selector] = (
        {
          touch: ['tutorialTouch', ''],
          food: ['tutorialFood', '[data-screen="kitchen"]'],
          milk: ['tutorialMilk', '[data-item="milk_bottle"]'],
          bath:
            screen === 'bathroom'
              ? bathHint === 'bathRinse'
                ? [bathHint, '.bath-shower']
                : bathHint === 'bathScrub'
                  ? [bathHint, '']
                  : ['tutorialBath', '[data-item="baby_soap"]']
              : ['tutorialBathRoom', '[data-screen="bathroom"]'],
          sleep:
            screen === 'sleep'
              ? ['tutorialSleep', '.sleep-lamp']
              : ['tutorialSleepRoom', '[data-screen="sleep"]'],
          rules: [null, ''],
          done: [null, ''],
        } as const satisfies Record<
          TutorialStep,
          readonly [Parameters<typeof t>[0] | null, string]
        >
      )[step];
      guide.hidden = label === null;
      if (label && note.textContent !== t(label)) note.textContent = t(label);
      skipButton.hidden = step !== 'bath' && step !== 'sleep';
      const next = selector ? ui.querySelector<HTMLElement>(selector) : null;
      if (next !== target) {
        target?.classList.remove('tutorial-target');
        next?.classList.add('tutorial-target');
        target = next;
      }
      guide.classList.toggle(
        'below-actions',
        screen === 'bathroom' || screen === 'sleep',
      );
      guide.classList.toggle(
        'rinse-guide',
        step === 'bath' && bathHint === 'bathRinse',
      );
      followsBaby =
        step === 'touch' || (step === 'bath' && bathHint === 'bathScrub');
      updateHand();
    },
  };
}
