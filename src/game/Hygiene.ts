import { MathUtils, Vector3, type Object3D, type Scene } from 'three';
import {
  bathRegion,
  addFoam,
  bathCoverage,
  canRinse,
  rinseBath,
  startBath,
  type Bath,
  type BathRegion,
} from '../core/bathCoverage';
import {
  diaperGesture,
  dirtLevel,
  scrubTime,
  startDiaper,
} from '../core/hygiene';
import {
  babySurface,
  hygiene as config,
  hygieneFx as fx,
  hygieneInput as controls,
} from '../config/hygiene';
import type { ItemKey } from '../config/items';
import { t } from '../i18n/vi';
import { type BabySurface, type SurfaceHit } from './BabySurface';
import { type CareProps } from './CareProps';
import { bathMark, BathMarks } from './fx/BathMarks';
import type { Particles } from './fx/Particles';
import { Shower } from './Shower';
import { pointerPoint, StageSpace, type Point } from './StageSpace';

type Tool = 'sponge' | 'wipe' | 'diaper';
type Contact = {
  id: number;
  start: Point;
  last: Point;
  at: number;
  startedOnBaby: boolean;
};
type FoamSpot = { bone: Object3D; local: Vector3; size: number };
type Label = Parameters<typeof t>[0];

export class Hygiene {
  private bath?: Bath;
  private wipeMs = 0;
  private tool?: Tool;
  private contact?: Contact;
  private diaper: ReturnType<typeof startDiaper> = null;
  private lastFoamAt = -Infinity;
  private lastBubbleAt = -Infinity;
  private lastWaterAt = -Infinity;
  private nextSparkleAt = 0;
  private shower: Shower;
  private readonly marks = new BathMarks(
    config.foamCap + babySurface.dirt.length,
  );
  private readonly indicator = document.createElement('output');
  private readonly toolIcon = document.createElement('span');
  private readonly toolImage = new Image();
  private readonly spots = new Map<number, FoamSpot>();
  private readonly rubbed = new Map<BathRegion, number>();
  private readonly cleaned = new Map<BathRegion, number>();
  private readonly world = new Vector3();
  private readonly direction = new Vector3();
  private readonly projected = new Vector3();
  private dirt: {
    node: Object3D;
    region: BathRegion;
    size: number;
    level: number;
    opacity: number;
  }[] = [];
  private label?: Label;

  constructor(
    private readonly ui: HTMLElement,
    private readonly canvas: HTMLCanvasElement,
    private readonly space: StageSpace,
    private surface: BabySurface,
    private readonly props: CareProps,
    private baby: Object3D,
    private readonly scene: () => Scene,
    private readonly particles: Particles,
    private readonly icons: ReadonlyMap<ItemKey, string>,
    private readonly wipeIcon: string | undefined,
    private readonly actions: {
      playBath(): void;
      scrub(at: number, tool: 'sponge' | 'wipe'): void;
      finishBath(bath: Bath, finished: boolean): void;
      useWipe(): void;
      useDiaper(): void;
      refused(): void;
      value(): number;
    },
  ) {
    this.shower = new Shower(ui, space);
    this.indicator.className = 'hygiene-hint';
    this.indicator.hidden = true;
    this.indicator.setAttribute('role', 'status');
    this.toolIcon.className = 'hygiene-tool';
    this.toolIcon.hidden = true;
    this.toolIcon.setAttribute('aria-hidden', 'true');
    this.toolImage.alt = '';
    ui.append(this.indicator, this.toolIcon);
    this.setBaby(baby, surface);

    canvas.addEventListener('pointerdown', this.press, true);
    canvas.addEventListener('pointermove', this.move, true);
    canvas.addEventListener('pointerup', this.endPointer, true);
    canvas.addEventListener('pointercancel', this.endPointer, true);
    canvas.addEventListener('lostpointercapture', this.endPointer, true);
  }

  setBaby(baby: Object3D, surface: BabySurface) {
    this.baby = baby;
    this.surface = surface;
    this.dirt = babySurface.dirt.flatMap(({ collider, size, level }, index) => {
      const node = baby.getObjectByName('dirt_' + index);
      const region = bathRegion(collider);
      return node && region ? [{ node, region, size, level, opacity: 0 }] : [];
    });
  }

  get snapshot() {
    return {
      coverage: this.bath ? bathCoverage(this.bath) : 0,
      foam: this.bath?.foam.length ?? 0,
      rinseMs: this.bath?.rinseMs ?? 0,
      wipeMs: this.wipeMs,
      diaper: this.diaper?.step ?? null,
      dirt: dirtLevel(this.actions.value()),
      value: this.actions.value(),
    };
  }

  get bathHint() {
    return this.bath ? (canRinse(this.bath) ? 'bathRinse' : 'bathScrub') : null;
  }

  private say(label?: Label) {
    if (this.label === label) return;
    this.label = label;
    this.indicator.hidden = !label;
    this.indicator.classList.toggle(
      'lower-hint',
      label === 'bathRinse' ||
        label === 'diaperRemove' ||
        label === 'diaperReplace' ||
        label === 'diaperRetry',
    );
    this.indicator.textContent = label ? t(label) : '';
  }

  setTutorial(active: boolean) {
    this.indicator.classList.toggle('follows-tutorial', active);
  }

  private placeTool(p: Point) {
    if (!this.tool) return;
    const bounds = this.ui.getBoundingClientRect();
    this.toolIcon.style.left = p.x - bounds.left + 'px';
    this.toolIcon.style.top = p.y - bounds.top + 'px';
    this.toolIcon.hidden = false;
  }

  private select(tool: Tool, start: Point) {
    this.tool = tool;
    this.toolIcon.dataset.tool = tool;
    this.toolIcon.replaceChildren();
    if (tool !== 'sponge') {
      const icon =
        tool === 'wipe'
          ? (this.wipeIcon ?? this.icons.get('wet_wipe'))
          : this.icons.get('diaper_s');
      if (icon) {
        this.toolImage.src = icon;
        this.toolIcon.append(this.toolImage);
      }
    }
    this.placeTool(start);
  }

  get bathing() {
    return this.bath !== undefined;
  }

  get busy() {
    return this.bathing || this.usingTool;
  }

  get usingTool() {
    return this.tool !== undefined || this.diaper !== null || this.showering;
  }

  get showering() {
    return this.shower.held;
  }

  soap(point: Point, dragged: boolean) {
    this.clearTool();
    this.bath = startBath();
    this.select('sponge', point);
    this.say('bathScrub');
    if (dragged) {
      const hit = this.surface.hit(this.space.logical(point));
      if (hit) this.lather(hit, performance.now());
    }
  }

  wipe(point: Point) {
    if (this.bath || this.diaper || this.tool === 'wipe') return;
    this.clearTool();
    this.select('wipe', point);
    this.say('wipeScrub');
  }

  changeDiaper(point: Point, dragged: boolean) {
    if (this.diaper?.step === 'replace') {
      if (dragged && this.surface.hit(this.space.logical(point)))
        this.replace();
      return;
    }
    if (this.diaper || this.bath) return;
    const change = startDiaper(this.actions.value(), performance.now());
    if (!change) {
      this.actions.refused();
      return;
    }
    this.clearTool();
    this.diaper = change;
    this.props.showOldDiaper();
    this.say('diaperRemove');
  }

  private replace() {
    if (!this.diaper || performance.now() >= this.diaper.until) return;
    this.diaper = null;
    this.clearTool();
    this.actions.useDiaper();
    this.say();
  }

  private clearTool() {
    this.tool = undefined;
    this.contact = undefined;
    this.toolIcon.hidden = true;
    this.wipeMs = 0;
    this.rubbed.clear();
  }

  leave(settle: boolean) {
    if (this.bath && settle) this.actions.finishBath(this.bath, false);
    if (!settle) this.cleaned.clear();
    this.bath = undefined;
    this.diaper = null;
    this.clearTool();
    this.say();
    this.shower.reset();
    this.spots.clear();
    this.lastFoamAt = this.lastBubbleAt = this.lastWaterAt = -Infinity;
    this.props.reset();
  }

  suspend() {
    this.contact = undefined;
    this.shower.release();
  }

  private press = (event: PointerEvent) => {
    if (!this.usingTool || !event.isPrimary || event.button !== 0) return;
    event.stopImmediatePropagation();
    const client = pointerPoint(event);
    const point = this.space.logical(client);
    const hit = this.surface.hit(point);
    this.contact = {
      id: event.pointerId,
      start: point,
      last: point,
      at: event.timeStamp,
      startedOnBaby: !!hit,
    };
    this.canvas.setPointerCapture(event.pointerId);
    this.placeTool(client);
  };

  private move = (event: PointerEvent) => {
    const client = pointerPoint(event);
    if (this.tool) this.placeTool(client);
    const contact = this.contact;
    if (!contact || event.pointerId !== contact.id) return;
    event.stopImmediatePropagation();
    for (const sample of event.getCoalescedEvents?.() || [event])
      this.scrub(sample, contact);
    // Chrome can return an empty array for synthetic and some captured events.
    if (event.timeStamp > contact.at) this.scrub(event, contact);
  };

  private scrub(event: PointerEvent, contact: Contact) {
    const point = this.space.logical(pointerPoint(event));
    const elapsed = event.timeStamp - contact.at;
    const speed =
      elapsed > 0
        ? Math.hypot(point.x - contact.last.x, point.y - contact.last.y) /
          elapsed
        : 0;
    contact.last = point;
    contact.at = event.timeStamp;
    if (!this.tool || this.tool === 'diaper' || speed < controls.scrubMinSpeed)
      return;
    const hit = this.surface.hit(point);
    if (!hit) return;
    if (this.tool === 'sponge' && this.bath) {
      if (event.timeStamp - this.lastFoamAt >= controls.foamIntervalMs)
        this.lather(hit, event.timeStamp);
      if (
        speed >= controls.bubbleMinSpeed &&
        event.timeStamp - this.lastBubbleAt >= controls.bubbleIntervalMs
      ) {
        this.lastBubbleAt = event.timeStamp;
        this.particles.emit('bubble', hit.point, fx.bubbles);
      }
    } else if (this.tool === 'wipe') {
      this.actions.scrub(event.timeStamp, 'wipe');
      const before = this.wipeMs;
      this.wipeMs = scrubTime(before, elapsed, speed, true);
      const progress =
        (this.rubbed.get(hit.region) ?? 0) +
        (this.wipeMs - before) / config.wipeMs;
      this.rubbed.set(hit.region, progress);
      if (this.wipeMs >= config.wipeMs) {
        this.actions.useWipe();
        const value = this.actions.value();
        for (const region of this.rubbed.keys())
          this.cleaned.set(region, value);
        this.clearTool();
        this.say();
      }
    }
  }

  private endPointer = (event: PointerEvent) => {
    const contact = this.contact;
    if (!contact || contact.id !== event.pointerId) return;
    event.stopImmediatePropagation();
    this.contact = undefined;
    if (!this.diaper || event.type !== 'pointerup') return;
    const point = this.space.logical(pointerPoint(event));
    const onBaby =
      this.diaper.step === 'remove'
        ? contact.startedOnBaby
        : !!this.surface.hit(point);
    const next = diaperGesture(
      this.diaper,
      performance.now(),
      point.y - contact.start.y,
      onBaby,
    );
    if (next.step === 'done') this.replace();
    else if (next.step === 'replace' && this.diaper.step === 'remove') {
      this.diaper = next;
      this.props.removeDiaper(performance.now());
      this.select('diaper', pointerPoint(event));
      this.say('diaperReplace');
    }
  };

  private lather(hit: SurfaceHit, at: number) {
    const before = this.bath!;
    const after = addFoam(before, hit.region);
    if (before === after) return;
    this.lastFoamAt = at;
    this.bath = after;
    this.actions.scrub(at, 'sponge');
    this.spots.set(before.placed, {
      bone: hit.bone,
      local: hit.bone.worldToLocal(hit.point.clone()),
      size: MathUtils.randFloat(...fx.foamSize),
    });
    if (!before.placed) this.actions.playBath();
    if (canRinse(after)) {
      this.shower.show(this.scene(), at);
      this.say('bathRinse');
    }
  }

  update(now: number, delta: number, asleep: boolean) {
    const scene = this.scene();
    if (this.marks.mesh.parent !== scene) scene.add(this.marks.mesh);
    if (asleep || !this.baby.visible) {
      this.marks.commit();
      return;
    }

    if (this.diaper && now >= this.diaper.until) {
      this.diaper = null;
      this.clearTool();
      this.say('diaperRetry');
      this.props.reset();
    }

    const head = this.baby.getObjectByName('hit_head') ?? this.baby;
    const bath = this.bath;
    if (bath && canRinse(bath)) {
      const nozzle = this.shower.update(now, head);
      if (this.shower.held) {
        if (this.tool) this.clearTool();
        if (now - this.lastWaterAt >= controls.waterIntervalMs) {
          this.lastWaterAt = now;
          this.particles.emit('water', nozzle, fx.waterDrops, {
            radius: fx.waterWidth,
          });
        }
        const wet = new Set<number>();
        for (const foam of bath.foam) {
          const spot = this.spots.get(foam.id)!;
          const p = this.space.fromNdc(
            spot.bone
              .localToWorld(this.projected.copy(spot.local))
              .project(this.space.camera),
          );
          if (Math.abs(p.x - this.shower.x) <= controls.showerRadius)
            wet.add(foam.id);
        }
        const rinsed = rinseBath(bath, wet, delta);
        this.bath = rinsed.bath;
        if (rinsed.finished) {
          this.bath = undefined;
          this.shower.reset();
          this.spots.clear();
          this.say();
          this.sparkle(fx.finishSparkles, head);
          this.actions.finishBath(rinsed.bath, true);
        }
      }
    }

    const eye = this.space.camera.getWorldPosition(this.direction);
    for (const foam of this.bath?.foam ?? []) {
      const spot = this.spots.get(foam.id)!;
      const point = spot.bone.localToWorld(this.world.copy(spot.local));
      this.projected.copy(eye).sub(point).normalize();
      point.addScaledVector(this.projected, fx.foamLift);
      this.marks.add(
        point,
        spot.size * Math.sqrt(foam.amount),
        foam.amount,
        bathMark.foam,
      );
    }

    const value = this.actions.value();
    const level = dirtLevel(value);
    for (const mark of this.dirt) {
      const cleanedAt = this.cleaned.get(mark.region);
      const remaining =
        cleanedAt === undefined
          ? 0
          : MathUtils.clamp(1 - (cleanedAt - value) / config.wipeGain, 0, 1);
      const faded = Math.max(
        remaining,
        Math.sqrt(this.rubbed.get(mark.region) ?? 0),
      );
      const target =
        (level >= mark.level ? fx.dirtyOpacity[level] : 0) *
        (1 - fx.wipeFade * faded);
      mark.opacity = MathUtils.lerp(
        mark.opacity,
        target,
        1 - Math.exp(-delta / fx.dirtEaseMs),
      );
      if (mark.opacity > 0.01)
        this.marks.add(
          mark.node.getWorldPosition(this.world),
          mark.size,
          mark.opacity,
          bathMark.dirt,
        );
    }
    this.marks.commit();

    if (!this.bath && value >= config.freshAt && now >= this.nextSparkleAt) {
      this.nextSparkleAt = now + fx.freshIntervalMs;
      this.sparkle(fx.freshSparkles, head);
    }
  }

  private sparkle(amount: number, head: Object3D) {
    this.space.camera.getWorldDirection(this.direction);
    this.particles.emit(
      'sparkle',
      head
        .getWorldPosition(this.world)
        .addScaledVector(this.direction, -fx.sparkleFront),
      amount,
      {
        radius: fx.sparkleRadius,
        size: amount === fx.freshSparkles ? fx.freshSize : 1,
        lifetimeScale:
          amount === fx.finishSparkles ? fx.finishSparkleLifetime : 1,
      },
    );
  }
}
