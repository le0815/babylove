import { ITEMS, type ItemKey, type ItemDefinition } from '../config/items';
import { shopConfig } from '../config/ui';
import type { SaveData } from '../core/save';
import type { StatKey } from '../core/babyState';
import { t } from '../i18n/vi';
import { fly } from './Hud';

type Tab = ItemDefinition['tab'];
const tabs: Tab[] = ['food', 'hygiene', 'toy', 'medicine'];
const fallback = { food: '🍐', hygiene: '🧼', toy: '🧸', medicine: '🩹' };
const extras = {
  warm_blanket: 'blanketEffect',
  music_mobile: 'mobileEffect',
  pacifier: 'pacifierEffect',
  fever_syrup: 'feverEffect',
} as const;

export function createShop(
  ui: HTMLElement,
  previews: {
    icons: ReadonlyMap<ItemKey, string>;
    turntable(key: ItemKey): string | undefined;
  },
  read: () => SaveData,
  purchase: (key: ItemKey) => boolean,
) {
  const shop = document.createElement('dialog');
  shop.className = 'shop';
  shop.style.setProperty('--preview-frames', String(shopConfig.previewFrames));
  shop.style.setProperty(
    '--preview-duration',
    shopConfig.previewRotationMs + 'ms',
  );
  shop.ariaLabel = t('shop');
  shop.innerHTML =
    '<header><h1></h1><span class="balance"></span><button class="shop-close">×</button></header><nav></nav><section class="shelves"></section><section class="shop-detail" hidden></section>';
  shop.querySelector('h1')!.textContent = t('shop');
  const wallet = shop.querySelector<HTMLElement>('.balance')!;
  const close = shop.querySelector<HTMLButtonElement>('.shop-close')!;
  close.ariaLabel = t('close');
  close.onclick = () => shop.close();
  const nav = shop.querySelector('nav')!;
  const shelf = shop.querySelector<HTMLElement>('.shelves')!;
  const detail = shop.querySelector<HTMLElement>('.shop-detail')!;
  const heading = document.createElement('h2');
  const effects = document.createElement('p');
  const meta = document.createElement('small');
  const buy = document.createElement('button');
  detail.append(meta, heading, effects, buy);
  let selected: ItemKey | undefined;
  let audio: AudioContext | undefined;
  let previewFrame = 0;
  const cards = new Map<ItemKey, HTMLButtonElement>();
  const tabButtons = tabs.map((tab) => {
    const button = document.createElement('button');
    button.textContent = t(tab);
    button.onclick = () => selectTab(tab);
    nav.append(button);
    return button;
  });
  function selectTab(tab: Tab) {
    cancelAnimationFrame(previewFrame);
    const thumbnails: { key: ItemKey; thumb: HTMLElement }[] = [];
    shop.dataset.tab = tab;
    selected = undefined;
    detail.hidden = true;
    tabs.forEach((key, i) => (tabButtons[i].ariaPressed = String(key === tab)));
    cards.clear();
    shelf.replaceChildren();
    for (const key of Object.keys(ITEMS) as ItemKey[]) {
      if (ITEMS[key].tab !== tab) continue;
      const card = document.createElement('button');
      card.className = 'shop-card';
      card.dataset.item = key;
      const thumb = document.createElement('span');
      thumb.className = 'thumb';
      thumb.ariaHidden = 'true';
      const url = previews.icons.get(key);
      if (url) {
        const img = new Image();
        img.src = url;
        img.alt = '';
        thumb.append(img);
        thumbnails.push({ key, thumb });
      } else thumb.textContent = fallback[tab];
      const name = document.createElement('strong');
      name.textContent = t(key);
      const price = document.createElement('span');
      price.className = 'price';
      price.textContent = ITEMS[key].price + ' ' + t('coins');
      const stock = document.createElement('small');
      const lock = document.createElement('small');
      lock.className = 'unlock';
      card.append(thumb, name, price, stock, lock);
      card.onclick = () => {
        selected = key;
        refresh();
        card.scrollIntoView({ block: 'nearest' });
      };
      shelf.append(card);
      cards.set(key, card);
    }
    shelf.scrollTop = 0;
    refresh();
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const nextPreview = () => {
      const next = thumbnails.shift();
      if (!shop.open || !next) return;
      const url = previews.turntable(next.key);
      if (url) {
        const strip = new Image();
        strip.src = url;
        void strip.decode().then(
          () => {
            next.thumb.style.backgroundImage = 'url(' + url + ')';
            next.thumb.classList.add('turntable');
            next.thumb.replaceChildren();
          },
          () => {},
        );
      }
      if (thumbnails.length) previewFrame = requestAnimationFrame(nextPreview);
    };
    previewFrame = requestAnimationFrame(nextPreview);
  }
  function refresh() {
    if (!shop.open) return;
    const { progress, inventory } = read();
    wallet.textContent = String(progress.coins);
    wallet.ariaLabel = progress.coins + ' ' + t('coins');
    for (const [key, card] of cards) {
      const item = ITEMS[key];
      const locked = progress.level < item.unlock;
      card.classList.toggle('locked', locked);
      card.ariaPressed = String(selected === key);
      card.querySelector('small')!.textContent = inventory.owned[key]
        ? t('owned')
        : t('stock') + ' · ' + (inventory.counts[key] ?? 0);
      card.lastElementChild!.textContent = locked
        ? '🔒 ' + t('locked') + ' ' + item.unlock
        : '';
    }
    if (!selected) return;
    const item: ItemDefinition = ITEMS[selected];
    detail.hidden = false;
    heading.textContent = t(selected);
    const info = (Object.entries(item.effects) as [StatKey, number][]).map(
      ([key, n]) => t(key) + ' ' + (n > 0 ? '+' : '') + n,
    );
    if (Object.hasOwn(extras, selected))
      info.push(t(extras[selected as keyof typeof extras]));
    effects.textContent = info.join(' · ');
    meta.textContent =
      t(item.kind) +
      ' · ' +
      t('recovery') +
      ': ' +
      (item.cooldownMs
        ? item.cooldownMs / shopConfig.millisecondsPerMinute +
          ' ' +
          t('minutes')
        : t('noCooldown'));
    const shortage = item.price - progress.coins;
    const reason =
      progress.level < item.unlock
        ? t('locked') + ' ' + item.unlock
        : inventory.owned[selected]
          ? t('owned')
          : shortage > 0
            ? t('shortage').replace('{coins}', String(shortage))
            : '';
    buy.disabled = !!reason;
    buy.textContent =
      reason || t('buy') + ' · ' + item.price + ' ' + t('coins');
  }
  buy.onclick = () => {
    if (!selected || !purchase(selected)) return;
    refresh();
    const rect = wallet.getBoundingClientRect();
    fly(
      shop,
      '🪙',
      { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 },
      cards.get(selected)!,
    );
    navigator.vibrate?.(shopConfig.vibrationMs);
    if (window.AudioContext) {
      audio ??= new AudioContext();
      const tone = audio.createOscillator(),
        gain = audio.createGain();
      tone.frequency.value = shopConfig.chimeHz;
      gain.gain.setValueAtTime(shopConfig.chimeVolume, audio.currentTime);
      gain.gain.linearRampToValueAtTime(
        0,
        audio.currentTime + shopConfig.chimeSeconds,
      );
      tone.connect(gain).connect(audio.destination);
      tone.start();
      tone.stop(audio.currentTime + shopConfig.chimeSeconds);
    }
  };
  ui.append(shop);
  return {
    open(tab: Tab = 'food') {
      shop.showModal();
      selectTab(tab);
    },
    refresh,
  };
}
