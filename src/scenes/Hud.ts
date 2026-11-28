import Phaser from 'phaser';
import { LAYOUT } from '../config/layout';
import { SAVE } from '../config/save';
import { startAutosave } from '../core/autosave';
import { isGameOver, tick, type StatKey } from '../core/babyState';
import { saveRecords } from '../core/records';
import { load, save } from '../core/save';
import type { Session } from '../core/session';
import type { Room } from './Room';
import { t } from '../i18n/vi';
export class Hud extends Phaser.Scene {
  private session!: Session;
  private bars = new Map<StatKey, Phaser.GameObjects.Rectangle>();
  private coins!: Phaser.GameObjects.Text;
  private blink = false;
  private light!: Phaser.GameObjects.Text;
  constructor() {
    super('Hud');
  }
  create(): void {
    const now = Date.now();
    const loaded = load(localStorage, now);
    if (!loaded) {
      this.scene.start('Title');
      return;
    }
    this.session = { room: 'Bedroom', data: loaded.data };
    if (isGameOver(this.session.data.baby)) {
      this.finishGame(now);
      return;
    }
    this.registry.set('session', this.session);
    if (import.meta.env.DEV)
      (window as Window & { __hudName?: () => string }).__hudName = () =>
        this.session.data.profile.name;
    this.scene.launch('Bedroom');
    this.scene.bringToTop();
    const keys: StatKey[] = [
      'health',
      'immunity',
      'mood',
      'fullness',
      'hygiene',
      'energy',
    ];
    const hud = LAYOUT.hud;
    keys.forEach((key, i) => {
      const x = hud.x + (i % hud.columns) * hud.columnSpacing,
        y = hud.y + Math.floor(i / hud.columns) * hud.rowSpacing;
      this.add.image(x, y, `ui_icon_${key}`).setOrigin(0);
      this.add
        .rectangle(
          x + hud.barOffsetX,
          y + hud.barOffsetY,
          hud.barWidth,
          hud.barHeight,
          0x6a5149,
        )
        .setOrigin(0);
      this.bars.set(
        key,
        this.add
          .rectangle(
            x + hud.barOffsetX,
            y + hud.barOffsetY,
            hud.barWidth,
            hud.barHeight,
            0x81b66a,
          )
          .setOrigin(0),
      );
    });
    this.add.image(hud.coinX, hud.coinY, 'ui_icon_coin').setOrigin(0);
    this.coins = this.add.text(hud.textX, hud.textY, '', {
      color: '#392a37',
      fontSize: '14px',
    });
    this.light = this.add
      .text(LAYOUT.lightX, LAYOUT.lightY, t('light'), {
        color: '#392a37',
        backgroundColor: '#fff4e0',
        padding: { x: 8, y: 8 },
      })
      .setInteractive()
      .on('pointerdown', () => {
        if (this.scene.isActive('Shop')) return;
        this.session.data.baby.asleep = !this.session.data.baby.asleep;
        if (this.scene.isActive('Bedroom'))
          (this.scene.get('Bedroom') as Room).updateLight();
      });
    ['Bedroom', 'Kitchen', 'Bathroom', 'Shop'].forEach((room, i) => {
      const button = this.add
        .sprite(
          LAYOUT.navX + i * LAYOUT.navSpacing,
          LAYOUT.navY,
          `ui_btn_room_${room.toLowerCase()}`,
        )
        .setInteractive();
      button.on('pointerdown', () => button.setFrame(1));
      button.on('pointerout', () => button.setFrame(0));
      button.on('pointerup', () => {
        button.setFrame(0);
        this.navigate(room);
      });
    });
    this.time.addEvent({
      delay: LAYOUT.blinkMs,
      loop: true,
      callback: () => {
        this.blink = !this.blink;
        this.draw();
      },
    });
    this.time.addEvent({
      delay: LAYOUT.tickMs,
      loop: true,
      callback: () => {
        this.session.data.baby = tick(this.session.data.baby, Date.now(), {
          offline: false,
          musicMobile: !!this.session.data.inventory.owned.music_mobile,
        });
        this.draw();
        if (isGameOver(this.session.data.baby)) {
          this.finishGame(Date.now());
        }
      },
    });
    const stop = startAutosave(() => {
      const now = Date.now();
      save(localStorage, this.session.data, now);
      saveRecords(localStorage, this.session.data, now);
    });
    this.events.once('shutdown', stop);
    this.draw();
  }
  private finishGame(now: number): void {
    const records = saveRecords(localStorage, this.session.data, now);
    localStorage.removeItem(SAVE.key);
    localStorage.removeItem(SAVE.backupKey);
    this.scene.stop(this.session.room);
    this.scene.stop('Shop');
    this.scene.start('GameOver', { records });
  }
  navigate(room: string): void {
    if (this.scene.isActive('Shop')) return;
    if (room === 'Shop') return this.openShop('food');
    if (room === this.session.room) return;
    if (this.session.data.baby.asleep) return this.toast(t('sleeping'));
    this.scene.stop(this.session.room);
    this.session.room = room as Session['room'];
    this.light.setVisible(room === 'Bedroom');
    this.scene.launch(room);
    this.scene.bringToTop();
  }
  openShop(tab: string): void {
    if (this.scene.isActive('Shop')) return;
    this.scene.pause(this.session.room);
    this.scene.launch('Shop', { tab });
    this.scene.bringToTop('Shop');
  }
  private toast(text: string): void {
    const toast = this.add.text(LAYOUT.toastX, LAYOUT.toastY, text, {
      color: '#392a37',
      backgroundColor: '#fff4e0',
    });
    this.time.delayedCall(LAYOUT.toastMs, () => toast.destroy());
  }
  private draw(): void {
    this.bars.forEach((bar, key) => {
      const value = this.session.data.baby[key];
      bar.width = (LAYOUT.hud.barWidth * value) / 100;
      bar.setFillStyle(value < 30 && this.blink ? 0xff3333 : 0x81b66a);
    });
    this.coins.setText(
      `${this.session.data.progress.coins}   Lv ${this.session.data.progress.level}  ${this.session.data.profile.name}`,
    );
  }
}
