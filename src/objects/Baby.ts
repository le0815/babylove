import Phaser from 'phaser';
import manifest from '../../assets/manifest.json';
import { LAYOUT } from '../config/layout';
import { derive } from '../core/babyState';
import { classifyTouch, interaction } from '../core/interaction';
import { grantCare } from '../core/progression';
import type { Session } from '../core/session';

export class Baby {
  sprite: Phaser.GameObjects.Sprite;
  private crying = false;
  private touches: number[] = [];
  private held = false;
  private touching = false;
  private downY = 0;
  private downX = 0;
  private downScreenY = 0;
  private hold?: Phaser.Time.TimerEvent;
  private idleTimer?: Phaser.Time.TimerEvent;
  constructor(
    private scene: Phaser.Scene,
    private session: Session,
    x: number,
    y: number,
  ) {
    for (const asset of manifest.filter((a) => a.key.includes('_newborn_'))) {
      if (scene.anims.exists(asset.key)) continue;
      scene.anims.create({
        key: asset.key,
        frames: scene.anims.generateFrameNumbers(asset.key, {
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
    this.sprite = scene.add
      .sprite(x, y, this.key('idle_normal'))
      .setOrigin(0.5, 1)
      .setInteractive({ pixelPerfect: true });
    this.sprite.on(
      'pointerdown',
      (p: Phaser.Input.Pointer, _x: number, localY: number) => {
        if (session.data.baby.asleep) return;
        const now = Date.now();
        this.touching = true;
        this.held = false;
        this.downY = localY;
        this.downX = p.x;
        this.downScreenY = p.y;
        this.touches = this.touches.filter((t) => now - t < LAYOUT.spamMs);
        this.touches.push(now);
        const kind = classifyTouch({
          localY,
          moved: false,
          recentTouches: this.touches.length,
          asleep: false,
          crying: this.crying,
        });
        if (kind === 'spam') {
          session.data.baby = interaction(session.data.baby, true);
          this.crying = true;
          this.play('cry');
        }
        this.hold = scene.time.delayedCall(LAYOUT.holdMs, () => {
          this.held = true;
          this.crying = false;
          this.idle();
        });
      },
    );
    scene.input.on('pointerup', this.onUp, this);
    scene.events.once('shutdown', () => {
      scene.input.off('pointerup', this.onUp, this);
      this.idleTimer?.remove();
    });
    if (import.meta.env.DEV)
      (window as Window & { __babylove?: { anim: () => string } }).__babylove =
        { anim: () => this.sprite.anims.currentAnim?.key ?? '' };
    this.idle();
    this.scheduleIdle();
  }
  private onUp(p: Phaser.Input.Pointer): void {
    this.hold?.remove();
    if (!this.touching) return;
    this.touching = false;
    if (this.held) return;
    const kind = classifyTouch({
      localY: this.downY,
      moved:
        Math.hypot(p.x - this.downX, p.y - this.downScreenY) >
        LAYOUT.swipeDistance,
      recentTouches: this.touches.length,
      asleep: this.session.data.baby.asleep,
      crying: this.crying,
    });
    if (kind === 'head') this.play('laugh', true);
    if (kind === 'belly' || kind === 'swipe') {
      this.session.data.progress = grantCare(
        this.session.data.progress,
        'pet',
        this.session.data.baby.mood,
        Date.now(),
      ).state;
      this.play(kind === 'belly' ? 'giggle' : 'idle_happy', true);
    }
  }
  private key(action: string): string {
    return `char_baby_${this.session.data.profile.gender}_newborn_${action}`;
  }
  play(action: string, once = false): void {
    this.sprite.removeAllListeners(Phaser.Animations.Events.ANIMATION_COMPLETE);
    this.sprite.play(this.key(action), true);
    if (once)
      this.sprite.once(Phaser.Animations.Events.ANIMATION_COMPLETE, () =>
        this.idle(),
      );
  }
  idle(): void {
    this.play(
      this.session.data.baby.asleep
        ? 'sleep'
        : this.crying
          ? 'cry'
          : `idle_${derive(this.session.data.baby).moodLevel}`,
    );
  }
  private scheduleIdle(): void {
    this.idleTimer = this.scene.time.delayedCall(
      Phaser.Math.Between(LAYOUT.idleMin, LAYOUT.idleMax),
      () => {
        if (!this.crying && !this.session.data.baby.asleep)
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
  contains(x: number, y: number, part: 'head' | 'belly' | 'all'): boolean {
    const bounds = this.sprite.getBounds();
    if (!bounds.contains(x, y)) return false;
    const localY = y - bounds.y;
    return (
      part === 'all' ||
      (part === 'head'
        ? localY < LAYOUT.headBoundary
        : localY >= LAYOUT.headBoundary)
    );
  }
}
