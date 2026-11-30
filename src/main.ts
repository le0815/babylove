import './style.css';
import { Vector3, type WebGLRenderer } from 'three';
import { RENDER } from './config/render';
import type { Reaction } from './core/animState';
import { createBaby } from './core/babyState';
import { interaction } from './core/interaction';
import { BabyController } from './game/baby/BabyController';
import { loadBedroom } from './game/Bedroom';
import { InputRouter, type RoutedGesture } from './game/InputRouter';
import { startGameLoop } from './game/GameLoop';
import type { ParticleKind } from './game/fx/Particles';
import { createRenderer } from './game/renderer';
import { t } from './i18n/vi';
import { createRenderDebug } from './ui/renderDebug';

declare global {
  interface Window {
    __babylove?: {
      readonly rendererInfo: WebGLRenderer['info'];
      readonly lastGesture: RoutedGesture | null;
      readonly frameCount: number;
      readonly coreTickCount: number;
      readonly ready: boolean;
      readonly reaction: Reaction | null;
      readonly lampOn: boolean;
      emit(kind: ParticleKind): void;
      screenPointOf(name: string): { x: number; y: number } | null;
    };
  }
}

const stage = document.querySelector<HTMLElement>('#stage');
const canvas = document.querySelector<HTMLCanvasElement>('#scene');
const ui = document.querySelector<HTMLElement>('#ui');
if (!stage || !canvas || !ui) throw new Error('Stage, canvas, or UI missing');

const { renderer, setCamera, syncDpr, maxParticles } = createRenderer(
  stage,
  canvas,
);
let active:
  | {
      bedroom: Awaited<ReturnType<typeof loadBedroom>>;
      baby: BabyController;
      input: InputRouter;
    }
  | undefined;
let lastGesture: RoutedGesture | null = null;
let frameCount = 0;
let coreTickCount = 0;
const getReaction = () => active?.baby.reaction ?? null;
const getLampOn = () => active?.bedroom.lighting.lampOn ?? true;
const { queryKey, enabledValue } = RENDER.debug;
const updateDebug =
  new URLSearchParams(window.location.search).get(queryKey) === enabledValue
    ? createRenderDebug(ui, renderer, () => lastGesture, getReaction, getLampOn)
    : undefined;

if (import.meta.env.DEV) {
  window.__babylove = {
    get rendererInfo() {
      return renderer.info;
    },
    get lastGesture() {
      return lastGesture;
    },
    get frameCount() {
      return frameCount;
    },
    get coreTickCount() {
      return coreTickCount;
    },
    get ready() {
      return active !== undefined;
    },
    get reaction() {
      return getReaction();
    },
    get lampOn() {
      return getLampOn();
    },
    emit(kind) {
      const bedroom = active?.bedroom;
      const headTop = bedroom?.baby.scene.getObjectByName('head_top');
      if (headTop) {
        bedroom?.particles.emit(
          kind,
          headTop.getWorldPosition(new Vector3()),
          RENDER.particles.debugCount,
        );
      }
    },
    screenPointOf(name) {
      const bedroom = active?.bedroom;
      const node = bedroom?.scene.getObjectByName(name);
      if (!bedroom || !node) return null;
      bedroom.camera.updateWorldMatrix(true, false);
      const point = node
        .getWorldPosition(new Vector3())
        .project(bedroom.camera);
      const bounds = canvas.getBoundingClientRect();
      return {
        x: bounds.left + ((point.x + 1) / 2) * bounds.width,
        y: bounds.top + ((1 - point.y) / 2) * bounds.height,
      };
    },
  };
}

void loadBedroom(renderer, maxParticles)
  .then((bedroom) => {
    const baby = new BabyController(bedroom.baby, performance.now());
    let babyState = createBaby(Date.now());
    setCamera(bedroom.camera);
    const input = new InputRouter(canvas, bedroom.camera);
    for (const collider of [
      ...bedroom.roomColliders.values(),
      ...bedroom.babyColliders.values(),
    ]) {
      input.registerTarget(collider);
    }
    input.subscribe((event) => {
      lastGesture = event;
      const { gesture, target } = event;
      if (target === 'hit_lamp' && gesture.type === 'tap')
        bedroom.lighting.toggle();
      if (!target || !bedroom.babyColliders.has(target)) return;

      if (
        gesture.type === 'tap' ||
        gesture.type === 'stroke' ||
        gesture.type === 'spam'
      ) {
        babyState = interaction(babyState, gesture.type === 'spam');
      }
      if (gesture.type === 'spam') baby.react('cry', gesture.t);
      if (gesture.type === 'tap')
        baby.react(target === 'hit_head' ? 'laugh' : 'giggle', gesture.t);
    });
    active = { bedroom, baby, input };
  })
  .catch((error: unknown) => {
    console.error(error);
    const message = document.createElement('p');
    message.setAttribute('role', 'alert');
    message.textContent = t('loadError');
    ui.append(message);
  });

startGameLoop(
  (deltaMs, timestamp) => {
    syncDpr();
    if (active) {
      const { bedroom, baby, input } = active;
      input.advanceTime(timestamp);
      baby.update(deltaMs, timestamp);
      bedroom.lighting.update(deltaMs);
      bedroom.shadow.update();
      bedroom.particles.update(deltaMs);
      renderer.render(bedroom.scene, bedroom.camera);
    } else {
      renderer.clear();
    }
    if (import.meta.env.DEV) frameCount++;
    updateDebug?.(deltaMs);
  },
  () => {
    if (import.meta.env.DEV) coreTickCount++;
  },
);
