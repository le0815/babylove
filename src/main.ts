import './style.css';
import { Vector3, type WebGLRenderer } from 'three';
import { RENDER } from './config/render';
import { createBaby } from './core/babyState';
import { interaction } from './core/interaction';
import { BabyController, type BabyReaction } from './game/baby/BabyController';
import { loadBedroom } from './game/Bedroom';
import { InputRouter, type RoutedGesture } from './game/InputRouter';
import { startGameLoop } from './game/GameLoop';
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
      readonly reaction: BabyReaction | null;
      readonly lampOn: boolean;
      readonly asleep: boolean;
      readonly camera: string | null;
      screenPointOf(name: string): { x: number; y: number } | null;
    };
  }
}

const stage = document.querySelector<HTMLElement>('#stage');
const canvas = document.querySelector<HTMLCanvasElement>('#scene');
const ui = document.querySelector<HTMLElement>('#ui');
if (!stage || !canvas || !ui) throw new Error('Stage, canvas, or UI missing');

const { renderer, setCamera, syncDpr } = createRenderer(stage, canvas);
let active:
  | {
      bedroom: Awaited<ReturnType<typeof loadBedroom>>;
      baby: BabyController;
      input: InputRouter;
      gaze: () => Vector3;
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
    get asleep() {
      return active?.bedroom.asleep ?? false;
    },
    get camera() {
      return active?.bedroom.camera.name ?? null;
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

void loadBedroom()
  .then((bedroom) => {
    const baby = new BabyController(bedroom.baby, performance.now());
    let babyState = createBaby(Date.now());
    setCamera(bedroom.camera);
    const lampButton = document.createElement('button');
    lampButton.type = 'button';
    lampButton.className = 'sleep-lamp';
    lampButton.textContent = t('lightOn');
    lampButton.hidden = true;
    ui.append(lampButton);

    let pointerGaze: Vector3 | null = null;
    let petDuringStroke = false;
    const cameraPosition = new Vector3();
    const head = bedroom.baby.scene.getObjectByName('head');
    const pet = (point: Vector3, now: number) => {
      if (head)
        baby.pet(head.worldToLocal(point.clone()).x < 0 ? 'R' : 'L', now);
    };
    const toggleLamp = (now: number) => {
      bedroom.lighting.toggle();
      const asleep = !bedroom.lighting.lampOn;
      bedroom.placeBaby(asleep);
      baby.setAsleep(asleep, now);
      pointerGaze = null;
      petDuringStroke = false;
      lampButton.hidden = !asleep;
      setCamera(bedroom.camera);
    };
    lampButton.addEventListener('click', (event) =>
      toggleLamp(event.timeStamp),
    );

    const input = new InputRouter(
      canvas,
      () => bedroom.camera,
      (pointer) => {
        pointerGaze = pointer.gaze;
        const stroke = pointer.strokeTarget;
        if (
          stroke &&
          bedroom.babyColliders.has(stroke.name) &&
          !petDuringStroke
        ) {
          pet(stroke.point, pointer.time);
          petDuringStroke = baby.reaction === 'pet';
        }
        if (pointer.type === 'up' || pointer.type === 'cancel') {
          baby.releasePet(pointer.time);
          petDuringStroke = false;
        }
      },
    );
    for (const collider of [
      ...bedroom.roomColliders.values(),
      ...bedroom.babyColliders.values(),
    ]) {
      input.registerTarget(collider);
    }
    input.subscribe((event) => {
      lastGesture = event;
      const { gesture, target } = event;
      if (target === 'hit_lamp' && gesture.type === 'tap') {
        toggleLamp(gesture.t);
        return;
      }
      if (!target || !bedroom.babyColliders.has(target)) return;
      if (bedroom.asleep) {
        if (gesture.type === 'tap') baby.stir(gesture.t);
        return;
      }

      if (
        gesture.type === 'tap' ||
        gesture.type === 'stroke' ||
        gesture.type === 'spam'
      )
        babyState = interaction(babyState, gesture.type === 'spam');

      if (gesture.type === 'spam') baby.react('cry', gesture.t);
      if (gesture.type === 'tap') {
        if (target === 'hit_cheek_L' || target === 'hit_cheek_R')
          baby.tapCheek(target === 'hit_cheek_L' ? 'L' : 'R', gesture.t);
        if (target.startsWith('hit_foot_')) baby.react('kick', gesture.t);
        else baby.react(target === 'hit_head' ? 'laugh' : 'giggle', gesture.t);
      }
      if (gesture.type === 'swipe') baby.react('wave_arms', gesture.t);
      if (gesture.type === 'stroke' && !petDuringStroke && event.point)
        pet(event.point, gesture.t);
    });
    active = {
      bedroom,
      baby,
      input,
      gaze: () =>
        pointerGaze ?? bedroom.camera.getWorldPosition(cameraPosition),
    };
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
      baby.update(deltaMs, timestamp, active.gaze());
      bedroom.updateEffects(deltaMs);
      bedroom.lighting.update(deltaMs);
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
