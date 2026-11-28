import Phaser from 'phaser';
import manifest from '../../assets/manifest.json';
import { LAYOUT } from '../config/layout';
import { startAutosave } from '../core/autosave';
import {
  createBaby,
  derive,
  isGameOver,
  tick,
  type StatKey,
} from '../core/babyState';
import { classifyTouch, interaction } from '../core/interaction';
import { grantCare, initialProgress } from '../core/progression';
import { load, save, type SaveData } from '../core/save';
import { t } from '../i18n/vi';

export class Bedroom extends Phaser.Scene {
  private dataSave!: SaveData;
  private baby!: Phaser.GameObjects.Sprite;
  private background!: Phaser.GameObjects.Image;
  private bars = new Map<StatKey, Phaser.GameObjects.Rectangle>();
  private coinText!: Phaser.GameObjects.Text;
  private blink = false;
  private downY = 0;
  private held = false;
  private touches: number[] = [];
  private crying = false;
  private touching = false;
  private hold?: Phaser.Time.TimerEvent;
  private idleTimer?: Phaser.Time.TimerEvent;
  constructor() {
    super('Bedroom');
  }
  create(): void {
    const now = Date.now();
    this.dataSave = load(localStorage, now)?.data ?? {
      version: 2,
      savedAt: now,
      profile: { gender: 'boy', name: '' },
      baby: createBaby(now),
      progress: initialProgress(),
    };
    for (const asset of manifest.filter((a) => a.key.includes('_newborn_'))) {
      this.anims.create({
        key: asset.key,
        frames: this.anims.generateFrameNumbers(asset.key, {
          start: 0,
          end: asset.frames - 1,
        }),
        frameRate: asset.fps,
        repeat:
          asset.key.includes('_idle_') ||
          asset.key.endsWith('_sleep') ||
          asset.key.endsWith('_cry')
            ? -1
            : 0,
      });
    }
    this.background = this.add
      .image(
        0,
        0,
        this.dataSave.baby.asleep ? 'bg_bedroom_night' : 'bg_bedroom',
      )
      .setOrigin(0);
    this.baby = this.add
      .sprite(LAYOUT.babyX, LAYOUT.babyY, this.key('idle_normal'))
      .setOrigin(0.5, 1);
    this.baby.setInteractive({ pixelPerfect: true });
    this.baby.on(
      'pointerdown',
      (p: Phaser.Input.Pointer, x: number, y: number) => {
        if (this.dataSave.baby.asleep) return;
        const now = Date.now();
        this.touching = true;
        this.held = false;
        this.downY = y;
        this.touches = this.touches.filter((t) => now - t < LAYOUT.spamMs);
        this.touches.push(now);
        const kind = classifyTouch({
          localY: y,
          moved: false,
          recentTouches: this.touches.length,
          asleep: false,
          crying: this.crying,
        });
        if (kind === 'spam') {
          this.dataSave.baby = interaction(this.dataSave.baby, true);
          this.crying = true;
          this.play('cry');
          this.drawHud();
        }
        this.hold = this.time.delayedCall(LAYOUT.holdMs, () => {
          this.held = true;
          this.crying = false;
          this.idle();
        });
        this.baby.setData('downX', p.x);
        this.baby.setData('downY', p.y);
      },
    );
    this.input.on('pointerup', (p: Phaser.Input.Pointer) => {
      this.hold?.remove();
      if (!this.touching) return;
      this.touching = false;
      if (this.held) return;
      const moved =
        Math.hypot(
          p.x - this.baby.getData('downX'),
          p.y - this.baby.getData('downY'),
        ) > LAYOUT.swipeDistance;
      const kind = classifyTouch({
        localY: this.downY,
        moved,
        recentTouches: this.touches.length,
        asleep: this.dataSave.baby.asleep,
        crying: this.crying,
      });
      if (kind === 'head') this.play('laugh', true);
      if (kind === 'belly' || kind === 'swipe') {
        this.dataSave.progress = grantCare(
          this.dataSave.progress,
          'pet',
          this.dataSave.baby.mood,
          Date.now(),
        ).state;
        this.play(kind === 'belly' ? 'giggle' : 'idle_happy', true);
        this.drawHud();
      }
    });
    this.add
      .text(LAYOUT.lightX, LAYOUT.lightY, t('light'), {
        color: '#392a37',
        backgroundColor: '#fff4e0',
        padding: { x: 8, y: 8 },
      })
      .setInteractive()
      .on('pointerdown', () => {
        this.dataSave.baby.asleep = !this.dataSave.baby.asleep;
        this.crying = false;
        this.background.setTexture(
          this.dataSave.baby.asleep ? 'bg_bedroom_night' : 'bg_bedroom',
        );
        this.idle();
      });
    ['bedroom', 'kitchen', 'bathroom', 'shop'].forEach((room, i) => {
      const button = this.add
        .sprite(
          LAYOUT.navX + i * LAYOUT.navSpacing,
          LAYOUT.navY,
          `ui_btn_room_${room}`,
        )
        .setInteractive();
      button.on('pointerdown', () => button.setFrame(1));
      button.on('pointerout', () => button.setFrame(0));
      button.on('pointerup', () => {
        button.setFrame(0);
        if (room !== 'bedroom') {
          const toast = this.add.text(
            LAYOUT.toastX,
            LAYOUT.toastY,
            t('comingSoon'),
            {
              color: '#392a37',
              backgroundColor: '#fff4e0',
            },
          );
          this.time.delayedCall(LAYOUT.toastMs, () => toast.destroy());
        }
      });
    });
    this.createHud();
    this.drawHud();
    this.time.addEvent({
      delay: LAYOUT.blinkMs,
      loop: true,
      callback: () => {
        this.blink = !this.blink;
        this.drawHud();
      },
    });
    if (import.meta.env.DEV)
      (window as Window & { __babylove?: { anim: () => string } }).__babylove =
        { anim: () => this.baby.anims.currentAnim?.key ?? '' };
    this.idle();
    this.scheduleIdle();
    const stop = startAutosave(() =>
      save(localStorage, this.dataSave, Date.now()),
    );
    this.events.once('shutdown', () => {
      stop();
      this.idleTimer?.remove();
    });
    this.time.addEvent({
      delay: 1000,
      loop: true,
      callback: () => {
        this.dataSave.baby = tick(this.dataSave.baby, Date.now(), {
          offline: false,
        });
        this.drawHud();
        if (isGameOver(this.dataSave.baby)) {
          console.log('Game over');
          save(localStorage, this.dataSave, Date.now());
          this.scene.pause();
        }
      },
    });
  }
  private key(action: string): string {
    return `char_baby_${this.dataSave.profile.gender}_newborn_${action}`;
  }
  private play(action: string, once = false): void {
    this.baby.removeAllListeners(Phaser.Animations.Events.ANIMATION_COMPLETE);
    this.baby.play(this.key(action), true);
    if (once)
      this.baby.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () =>
        this.idle(),
      );
  }
  private idle(): void {
    this.play(
      this.dataSave.baby.asleep
        ? 'sleep'
        : this.crying
          ? 'cry'
          : `idle_${derive(this.dataSave.baby).moodLevel}`,
    );
  }
  private scheduleIdle(): void {
    this.idleTimer = this.time.delayedCall(
      Phaser.Math.Between(LAYOUT.idleMin, LAYOUT.idleMax),
      () => {
        if (!this.crying && !this.dataSave.baby.asleep)
          this.play(
            Phaser.Utils.Array.GetRandom([
              'blink',
              'yawn',
              'look_around',
              'wave_arms',
            ]),
            true,
          );
        this.scheduleIdle();
      },
    );
  }
  private createHud(): void {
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
    this.coinText = this.add.text(28, 67, '', {
      color: '#392a37',
      fontSize: '14px',
    });
  }
  private drawHud(): void {
    this.bars.forEach((bar, key) => {
      const value = this.dataSave.baby[key];
      bar.width = (80 * value) / 100;
      bar.setFillStyle(value < 30 && this.blink ? 0xff3333 : 0x81b66a);
    });
    this.coinText.setText(
      `${this.dataSave.progress.coins}   Lv ${this.dataSave.progress.level}`,
    );
  }
}
