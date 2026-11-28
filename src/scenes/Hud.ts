import Phaser from 'phaser';
import { LAYOUT } from '../config/layout';
import { startAutosave } from '../core/autosave';
import { createBaby, isGameOver, tick, type StatKey } from '../core/babyState';
import { initialProgress } from '../core/progression';
import { load, save } from '../core/save';
import type { Session } from '../core/session';
import { t } from '../i18n/vi';
export class Hud extends Phaser.Scene {
  private session!: Session;
  private bars = new Map<StatKey, Phaser.GameObjects.Rectangle>();
  private coins!: Phaser.GameObjects.Text;
  private blink = false;
  constructor() {
    super('Hud');
  }
  create(): void {
    const now = Date.now();
    this.session = {
      room: 'Bedroom',
      data: load(localStorage, now)?.data ?? {
        version: 2,
        savedAt: now,
        profile: { gender: 'boy', name: '' },
        baby: createBaby(now),
        progress: initialProgress(),
      },
    };
    this.registry.set('session', this.session);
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
    keys.forEach((key, i) => {
      const x = 8 + (i % 3) * 118,
        y = 8 + Math.floor(i / 3) * 28;
      this.add.image(x, y, `ui_icon_${key}`).setOrigin(0);
      this.add.rectangle(x + 20, y + 5, 80, 8, 0x6a5149).setOrigin(0);
      this.bars.set(
        key,
        this.add.rectangle(x + 20, y + 5, 80, 8, 0x81b66a).setOrigin(0),
      );
    });
    this.add.image(9, 68, 'ui_icon_coin').setOrigin(0);
    this.coins = this.add.text(28, 67, '', {
      color: '#392a37',
      fontSize: '14px',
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
      delay: 1000,
      loop: true,
      callback: () => {
        this.session.data.baby = tick(this.session.data.baby, Date.now(), {
          offline: false,
        });
        this.draw();
        if (isGameOver(this.session.data.baby)) {
          console.log('Game over');
          save(localStorage, this.session.data, Date.now());
          this.scene.pause(this.session.room);
          this.scene.pause();
        }
      },
    });
    const stop = startAutosave(() =>
      save(localStorage, this.session.data, Date.now()),
    );
    this.events.once('shutdown', stop);
    this.draw();
  }
  navigate(room: string): void {
    if (room === 'Shop') return this.toast(t('comingSoon'));
    if (room === this.session.room) return;
    if (this.session.data.baby.asleep) return this.toast(t('sleeping'));
    this.scene.stop(this.session.room);
    this.session.room = room as Session['room'];
    this.scene.launch(room);
    this.scene.bringToTop();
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
      bar.width = (80 * value) / 100;
      bar.setFillStyle(value < 30 && this.blink ? 0xff3333 : 0x81b66a);
    });
    this.coins.setText(
      `${this.session.data.progress.coins}   Lv ${this.session.data.progress.level}`,
    );
  }
}
