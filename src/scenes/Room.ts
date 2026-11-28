import Phaser from 'phaser';
import { LAYOUT } from '../config/layout';
import { useItem } from '../core/care';
import type { Session } from '../core/session';
import { Baby } from '../objects/Baby';
import { t } from '../i18n/vi';
import type { Hud } from './Hud';
import type { ITEMS } from '../config/items';

type RoomName = Session['room'];
type ItemKey = keyof typeof ITEMS;
export class Room extends Phaser.Scene {
  private session!: Session;
  private baby!: Baby;
  private roomName: RoomName;
  constructor(name: RoomName) {
    super(name);
    this.roomName = name;
  }
  create(): void {
    this.session = this.registry.get('session') as Session;
    const room = this.roomName;
    if (room === 'Bathroom') {
      this.cameras.main.setBackgroundColor('#fff4e0');
      this.add.text(
        LAYOUT.placeholderX,
        LAYOUT.placeholderY,
        t('bathroomPlaceholder'),
        { color: '#392a37' },
      );
    } else
      this.add
        .image(
          0,
          0,
          room === 'Kitchen'
            ? 'bg_kitchen'
            : this.session.data.baby.asleep
              ? 'bg_bedroom_night'
              : 'bg_bedroom',
        )
        .setOrigin(0);
    this.baby = new Baby(
      this,
      this.session,
      LAYOUT.rooms[room].x,
      LAYOUT.rooms[room].y,
    );
    if (room !== 'Bedroom') {
      this.add.image(LAYOUT.trayX, LAYOUT.trayY, 'ui_food_tray');
      const items: ItemKey[] =
        room === 'Kitchen'
          ? ['milk_bottle']
          : ['baby_soap', 'wet_wipe', 'diaper_s'];
      items.forEach((key, i) =>
        this.addItem(key, LAYOUT.itemX + i * LAYOUT.itemSpacing),
      );
    }
    let startX = 0,
      startY = 0,
      backgroundTouch = false;
    this.input.on(
      'pointerdown',
      (p: Phaser.Input.Pointer, objects: Phaser.GameObjects.GameObject[]) => {
        backgroundTouch = objects.length === 0;
        startX = p.x;
        startY = p.y;
      },
    );
    this.input.on('pointerup', (p: Phaser.Input.Pointer) => {
      const dx = p.x - startX;
      if (
        !backgroundTouch ||
        Math.abs(dx) <= LAYOUT.roomSwipe ||
        Math.abs(dx) <= Math.abs(p.y - startY)
      )
        return;
      const rooms: RoomName[] = ['Bedroom', 'Kitchen', 'Bathroom'];
      const index = rooms.indexOf(room) + (dx < 0 ? 1 : -1);
      if (rooms[index]) (this.scene.get('Hud') as Hud).navigate(rooms[index]);
    });
    if (import.meta.env.DEV)
      (
        window as Window & {
          __babylove?: { anim: () => string; room: () => string };
        }
      ).__babylove = {
        anim: () => this.baby.sprite.anims.currentAnim?.key ?? '',
        room: () => room,
      };
  }
  updateLight(): void {
    const bg = this.children.getAt(0) as Phaser.GameObjects.Image;
    bg.setTexture(
      this.session.data.baby.asleep ? 'bg_bedroom_night' : 'bg_bedroom',
    );
    this.baby.idle();
  }
  private addItem(key: ItemKey, x: number): void {
    const icon = this.add
      .image(x, LAYOUT.itemY, `item_${key}`)
      .setScale(LAYOUT.itemScale)
      .setInteractive({
        hitArea: new Phaser.Geom.Rectangle(
          8 - LAYOUT.itemHitSize / LAYOUT.itemScale / 2,
          8 - LAYOUT.itemHitSize / LAYOUT.itemScale / 2,
          LAYOUT.itemHitSize / LAYOUT.itemScale,
          LAYOUT.itemHitSize / LAYOUT.itemScale,
        ),
        hitAreaCallback: Phaser.Geom.Rectangle.Contains,
        draggable: true,
      });
    this.input.setDraggable(icon);
    let held: Phaser.GameObjects.Image | undefined;
    let elapsed = 0;
    let last = 0;
    let completed = false;
    let wasInside = false;
    let bubbles: Phaser.GameObjects.Arc | undefined;
    icon.on('dragstart', (p: Phaser.Input.Pointer) => {
      held = this.add.image(p.x, p.y, `item_${key}_held`);
      icon.setAlpha(0.5);
      elapsed = 0;
      last = this.time.now;
      completed = false;
      wasInside = false;
    });
    icon.on('drag', (p: Phaser.Input.Pointer) => {
      held?.setPosition(p.x, p.y);
      if (key === 'baby_soap') {
        const now = this.time.now;
        if (this.baby.contains(p.x, p.y, 'all')) {
          if (wasInside) elapsed += now - last;
          wasInside = true;
          if (!bubbles) bubbles = this.add.circle(p.x, p.y, 8, 0xffffff, 0.8);
          bubbles.setPosition(p.x, p.y);
          if (elapsed >= LAYOUT.soapMs && !completed) {
            this.apply(key);
            completed = true;
          }
        } else {
          bubbles?.destroy();
          bubbles = undefined;
          wasInside = false;
        }
        last = now;
      }
    });
    icon.on('dragend', (p: Phaser.Input.Pointer) => {
      held?.destroy();
      bubbles?.destroy();
      bubbles = undefined;
      icon.setAlpha(1);
      if (
        key !== 'baby_soap' &&
        this.baby.contains(p.x, p.y, key === 'milk_bottle' ? 'head' : 'belly')
      )
        this.apply(key);
    });
  }
  private apply(key: ItemKey): void {
    const result = useItem(this.session.data, key, Date.now());
    this.session.data = result.save;
    this.baby.play(
      key === 'milk_bottle'
        ? result.result === 'refused'
          ? 'refuse'
          : 'eat'
        : 'giggle',
      true,
    );
  }
}
export class Bedroom extends Room {
  constructor() {
    super('Bedroom');
  }
}
export class Kitchen extends Room {
  constructor() {
    super('Kitchen');
  }
}
export class Bathroom extends Room {
  constructor() {
    super('Bathroom');
  }
}
