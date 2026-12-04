import { ITEMS, type ItemKey } from '../config/items';
import { trayConfig, trayItems, type TrayKey } from '../config/itemTray';
import { LAYOUT } from '../config/ui';
import type { SaveData } from '../core/save';
import { t } from '../i18n/vi';

type Point = { x: number; y: number };
type Feedback = {
  target: () => Point;
  aboveHead: Point;
  result: 'locked' | 'ok' | 'empty' | 'refused' | 'cooldown';
  message: string;
};
export function createItemTray(
  ui: HTMLElement,
  icons: ReadonlyMap<ItemKey, string>,
  hitBaby: (p: Point) => boolean,
  use: (key: TrayKey) => Feedback,
  openShop: (key: TrayKey) => void,
  lockedNotice: () => void,
  accepts: (key: TrayKey, dragged: boolean) => boolean,
) {
  const tray = document.createElement('section');
  tray.className = 'item-tray';
  tray.setAttribute('aria-label', t('itemTray'));
  const scroll = document.createElement('div');
  scroll.className = 'item-tray-scroll';
  tray.append(scroll);
  function updateEdges() {
    const remaining =
      scroll.scrollWidth - scroll.clientWidth - scroll.scrollLeft;
    tray.classList.toggle('has-before', scroll.scrollLeft > 1);
    tray.classList.toggle('has-after', remaining > 1);
  }
  scroll.addEventListener('scroll', updateEdges, { passive: true });
  new ResizeObserver(updateEdges).observe(scroll);
  const note = document.createElement('output');
  note.className = 'item-feedback';
  ui.append(tray, note);
  let view: keyof typeof trayItems | undefined;
  let sleepLocked = false;
  let timer: ReturnType<typeof setTimeout>;
  let drag:
    | {
        id: number;
        start: Point;
        ghost?: HTMLImageElement;
      }
    | undefined;
  const point = (e: PointerEvent) => ({ x: e.clientX, y: e.clientY });
  function ghost(key: TrayKey, p: Point) {
    const img = new Image();
    img.src = icons.get(key)!;
    img.alt = '';
    img.className = 'item-flight';
    ui.append(img);
    place(img, p);
    return img;
  }
  function place(el: HTMLElement, p: Point) {
    const rect = ui.getBoundingClientRect();
    el.style.left = p.x - rect.left + 'px';
    el.style.top = p.y - rect.top + 'px';
  }
  function cancel() {
    drag?.ghost?.remove();
    drag = undefined;
  }
  function activate(key: TrayKey, start: Point, origin: Point) {
    const { target, aboveHead, result, message } = use(key);
    if (result === 'ok' || result === 'refused') {
      const img = ghost(key, start);
      const translate = (p: Point) => ({
        translate: p.x - start.x + 'px ' + (p.y - start.y) + 'px',
      });
      function flightFrames() {
        const end = target();
        const frames = [
          translate(start),
          translate({
            x: (start.x + end.x) / 2,
            y: (start.y + end.y) / 2 - trayConfig.flightArcPx,
          }),
          translate(end),
        ];
        if (result === 'refused') frames.push(translate(origin));
        return frames;
      }
      const flight = img.animate(flightFrames(), {
        duration: trayConfig.flightMs * (result === 'refused' ? 2 : 1),
        easing: 'ease-in-out',
      });
      const effect = flight.effect as KeyframeEffect;
      const room = view;
      function follow() {
        if (!img.isConnected) return;
        if (view !== room || flight.playState === 'finished') {
          img.remove();
          return;
        }
        effect.setKeyframes(flightFrames());
        requestAnimationFrame(follow);
      }
      flight.onfinish = () => img.remove();
      requestAnimationFrame(follow);
    }
    clearTimeout(timer);
    note.textContent = message;
    place(note, aboveHead);
    for (const animation of note.getAnimations()) animation.cancel();
    note.animate(
      [
        { opacity: 1, translate: '0 0' },
        { opacity: 1 },
        { opacity: 0, translate: '0 -' + trayConfig.feedbackRisePx + 'px' },
      ],
      { duration: trayConfig.feedbackMs },
    );
    timer = setTimeout(() => (note.textContent = ''), trayConfig.feedbackMs);
  }
  function center(button: HTMLButtonElement) {
    const rect = button.getBoundingClientRect();
    return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
  }
  function make(key: TrayKey) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.item = key;
    const img = new Image();
    img.src = icons.get(key)!;
    img.draggable = false;
    img.alt = '';
    const name = document.createElement('strong');
    name.textContent = t(key === 'vaccine_hepb' ? 'vaccine_hepb_short' : key);
    const lock = document.createElement('span');
    lock.className = 'item-lock';
    lock.setAttribute('aria-hidden', 'true');
    lock.textContent = '🔒';
    button.append(img, lock, name, document.createElement('small'));
    button.onpointerdown = (event) => {
      if (
        sleepLocked ||
        button.disabled ||
        button.dataset.empty === 'true' ||
        !event.isPrimary ||
        event.button !== 0
      )
        return;
      cancel();
      drag = { id: event.pointerId, start: point(event) };
      button.setPointerCapture(event.pointerId);
    };
    button.onpointermove = (event) => {
      if (!drag || drag.id !== event.pointerId) return;
      const p = point(event);
      if (
        !drag.ghost &&
        Math.hypot(p.x - drag.start.x, p.y - drag.start.y) >=
          LAYOUT.dragStartDistance
      )
        drag.ghost = ghost(key, p);
      if (drag.ghost) place(drag.ghost, p);
    };
    button.onpointerup = (event) => {
      if (!drag || drag.id !== event.pointerId) return;
      const p = point(event);
      const dragged =
        !!drag.ghost ||
        Math.hypot(p.x - drag.start.x, p.y - drag.start.y) >=
          LAYOUT.dragStartDistance;
      cancel();
      if (
        !sleepLocked &&
        !button.disabled &&
        accepts(key, dragged) &&
        (!dragged || hitBaby(p))
      )
        activate(key, dragged ? p : center(button), center(button));
    };
    button.onpointercancel = button.onlostpointercapture = cancel;
    button.onclick = (event) => {
      if (sleepLocked) return lockedNotice();
      if (button.disabled) return;
      if (button.dataset.empty === 'true') openShop(key);
      else if (event.detail === 0 && accepts(key, true))
        activate(key, center(button), center(button));
    };
    return button;
  }
  return (
    next: keyof typeof trayItems,
    data: SaveData,
    now: number,
    asleepElsewhere: boolean,
  ) => {
    if (sleepLocked !== asleepElsewhere) {
      cancel();
      sleepLocked = asleepElsewhere;
      tray.classList.toggle('sleep-locked', sleepLocked);
    }
    if (view !== next) {
      cancel();
      note.textContent = '';
      scroll.replaceChildren(...trayItems[next].map(make));
      scroll.scrollTo({ left: 0, behavior: 'instant' });
      scroll.tabIndex = scroll.scrollWidth > scroll.clientWidth ? 0 : -1;
      updateEdges();
      view = next;
    }
    for (const button of tray.querySelectorAll('button')) {
      const key = button.dataset.item as TrayKey;
      const item = ITEMS[key];
      const count =
        item.kind === 'consumable'
          ? (data.inventory.counts[key] ?? 0)
          : Number(
              !!data.inventory.owned[key] && !data.inventory.vaccinated[key],
            );
      const locked = data.progress.level < item.unlock;
      const cooling = (data.inventory.cooldowns[key] ?? 0) > now;
      button.dataset.empty = String(!count);
      button.disabled =
        !sleepLocked && (locked || !!data.inventory.vaccinated[key]);
      button.setAttribute(
        'aria-disabled',
        String(sleepLocked || button.disabled),
      );
      button.classList.toggle('locked', locked);
      button.classList.toggle('cooling', cooling);
      const status = locked
        ? t('locked') + ' ' + item.unlock
        : data.inventory.vaccinated[key]
          ? t('vaccinated')
          : count
            ? String(count)
            : t('addItem');
      const detail = locked
        ? status
        : !count && !button.disabled
          ? t('empty')
          : cooling
            ? t('cooldown')
            : status;
      button.title = t(key) + ' · ' + detail;
      button.setAttribute('aria-label', button.title);
      button.lastElementChild!.textContent = status;
    }
  };
}
