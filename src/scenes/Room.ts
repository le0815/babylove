import Phaser from 'phaser';
import { LAYOUT } from '../config/layout';
import { useItem } from '../core/care';
import type { Session } from '../core/session';
import { Baby } from '../objects/Baby';
import { t } from '../i18n/vi';
import type { Hud } from './Hud';
import { ITEMS, type ItemKey, type ItemDefinition } from '../config/items';

type RoomName = Session['room'];

export class Room extends Phaser.Scene {
  private session!: Session;
  private baby!: Baby;
  private roomName: RoomName;
  private trayObjects: Phaser.GameObjects.GameObject[] = [];
  private dragging = false;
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
    this.drawTray();
    this.events.on('resume', () => this.drawTray());
    this.time.addEvent({
      delay: LAYOUT.tickMs,
      loop: true,
      callback: () => {
        if (!this.dragging) this.drawTray();
      },
    });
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
  private drawTray(): void {
    this.trayObjects.forEach((o) => o.destroy());
    this.trayObjects = [];
    this.trayObjects.push(
      this.add.image(LAYOUT.trayX, LAYOUT.trayY, 'ui_food_tray'),
    );
    const tabs =
      this.roomName === 'Kitchen'
        ? ['food']
        : this.roomName === 'Bathroom'
          ? ['hygiene']
          : ['toy', 'medicine'];
    const keys = (Object.keys(ITEMS) as ItemKey[]).filter(
      (key) =>
        !(ITEMS[key] as ItemDefinition).passive &&
        tabs.includes(ITEMS[key].tab) &&
        ((this.session.data.inventory.counts[key] ?? 0) > 0 ||
          (!!this.session.data.inventory.owned[key] &&
            !this.session.data.inventory.vaccinated[key])),
    );
    if (!keys.length) {
      const plus = this.add
        .text(LAYOUT.tray.plusX, LAYOUT.tray.y, '+', {
          color: '#392a37',
          fontSize: '32px',
        })
        .setOrigin(0.5)
        .setInteractive();
      plus.on('pointerdown', () =>
        (this.scene.get('Hud') as Hud).openShop(tabs[0]),
      );
      this.trayObjects.push(plus);
    }
    const start =
      keys.length >= 6
        ? LAYOUT.trayX - ((keys.length - 1) * LAYOUT.tray.gap) / 2
        : LAYOUT.tray.startX;
    keys.forEach((key, i) => this.addItem(key, start + i * LAYOUT.tray.gap));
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
    this.trayObjects.push(icon);
    const remaining = Math.max(
      0,
      (this.session.data.inventory.cooldowns[key] ?? 0) - Date.now(),
    );
    if (remaining) icon.setAlpha(0.4);
    const count = this.session.data.inventory.counts[key];
    const badge = this.add
      .text(
        x,
        LAYOUT.tray.badgeY,
        remaining
          ? `${Math.ceil(remaining / 1000)}s`
          : count === undefined
            ? ''
            : `${count}`,
        { color: '#392a37', fontSize: '12px', backgroundColor: '#fff4e0' },
      )
      .setOrigin(0.5);
    this.trayObjects.push(badge);
    this.input.setDraggable(icon);
    let held: Phaser.GameObjects.Image | undefined;
    let elapsed = 0;
    let last = 0;
    let completed = false;
    let wasInside = false;
    let bubbles: Phaser.GameObjects.Arc | undefined;
    icon.on('dragstart', (p: Phaser.Input.Pointer) => {
      this.dragging = true;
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
      this.dragging = false;
      if (
        key !== 'baby_soap' &&
        this.baby.contains(
          p.x,
          p.y,
          key === 'milk_bottle'
            ? 'head'
            : this.roomName === 'Bedroom'
              ? 'all'
              : 'belly',
        )
      )
        this.apply(key);
      this.drawTray();
    });
  }
  private apply(key: ItemKey): void {
    const result = useItem(this.session.data, key, Date.now());
    this.session.data = result.save;
    if (result.result !== 'ok' && result.result !== 'refused') return;
    if (result.soothe) {
      this.baby.soothe();
      return;
    }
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
