import Phaser from 'phaser';
import { ITEMS, type ItemDefinition, type ItemKey } from '../config/items';
import { LAYOUT } from '../config/layout';
import { buy } from '../core/inventory';
import type { Session } from '../core/session';
import { t } from '../i18n/vi';
type Tab = ItemDefinition['tab'];
export class Shop extends Phaser.Scene {
  private session!: Session;
  private tab: Tab = 'food';
  private objects: Phaser.GameObjects.GameObject[] = [];
  constructor() {
    super('Shop');
  }
  create(data: { tab?: Tab }): void {
    this.session = this.registry.get('session') as Session;
    if (import.meta.env.DEV)
      this.events.once('shutdown', () => {
        delete (window as Window & { __shopTab?: string }).__shopTab;
      });
    this.tab = data.tab ?? 'food';
    this.render();
  }
  private render(): void {
    if (import.meta.env.DEV)
      (window as Window & { __shopTab?: string }).__shopTab = this.tab;
    this.objects.forEach((o) => o.destroy());
    this.objects = [];
    const l = LAYOUT.shop;
    this.objects.push(
      this.add
        .rectangle(l.x, l.y, l.width, l.height, 0xfff4e0)
        .setStrokeStyle(2, 0x6a5149)
        .setInteractive(),
    );
    (['food', 'hygiene', 'toy', 'medicine'] as Tab[]).forEach((tab, i) => {
      const text = this.add
        .text(l.tabX + i * l.tabGap, l.tabY, t(tab), {
          color: '#392a37',
          backgroundColor: this.tab === tab ? '#f4c6a4' : '#ffffff',
          padding: { x: 5, y: 8 },
        })
        .setInteractive();
      text.on('pointerdown', () => {
        this.tab = tab;
        this.render();
      });
      this.objects.push(text);
    });
    (Object.keys(ITEMS) as ItemKey[])
      .filter((key) => ITEMS[key].tab === this.tab)
      .forEach((key, i) => {
        const item: ItemDefinition = ITEMS[key],
          y = l.rowY + i * l.rowHeight;
        this.objects.push(
          this.add.image(l.iconX, y, `item_${key}`).setScale(2),
        );
        const label = this.add.text(
          l.nameX,
          y - 13,
          `${t(key)}\n${item.price} xu`,
          { color: '#392a37', fontSize: '14px' },
        );
        this.objects.push(label);
        const status = this.session.data.inventory.vaccinated[key]
          ? t('vaccinated')
          : this.session.data.progress.level < item.unlock
            ? `${t('locked')} ${item.unlock}`
            : item.kind !== 'consumable' &&
                this.session.data.inventory.owned[key]
              ? t('owned')
              : t('buy');
        const button = this.add
          .text(l.buyX, y - 12, status, {
            color: '#392a37',
            backgroundColor: '#f4c6a4',
            fontSize: '12px',
            padding: { x: 4, y: 10 },
          })
          .setInteractive();
        button.on('pointerdown', () => {
          const result = buy(this.session.data, key, Date.now());
          this.session.data = result.save;
          if (result.result === 'no_coins') {
            const toast = this.add.text(l.nameX, l.closeY, t('noCoins'), {
              color: '#392a37',
              backgroundColor: '#ffffff',
            });
            this.time.delayedCall(LAYOUT.toastMs, () => toast.destroy());
          } else this.render();
        });
        this.objects.push(button);
      });
    const close = this.add
      .text(l.closeX, l.closeY, t('close'), {
        color: '#392a37',
        backgroundColor: '#f4c6a4',
        padding: { x: 8, y: 14 },
      })
      .setInteractive();
    close.on('pointerdown', () => {
      this.scene.stop();
      this.scene.resume(this.session.room);
    });
    this.objects.push(close);
  }
}
