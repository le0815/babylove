import { funLineConfig } from '../config/funLines';
import { t } from '../i18n/vi';

export function createSpeechBubble(parent: HTMLElement) {
  const bubble = document.createElement('div');
  bubble.className = 'speech-bubble';
  bubble.setAttribute('role', 'status');
  parent.append(bubble);

  let timeout: ReturnType<typeof setTimeout> | undefined;
  let last: string | null = null;
  function hide() {
    clearTimeout(timeout);
    bubble.replaceChildren();
  }
  return {
    get last() {
      return last;
    },
    show(text: string) {
      clearTimeout(timeout);
      last = text;
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = text;
      button.title = t('close');
      button.onclick = hide;
      bubble.replaceChildren(button);
      timeout = setTimeout(hide, funLineConfig.bubbleMs);
    },
    hide,
  };
}
