import './style.css';
import { Vector3, type WebGLRenderer } from 'three';
import { CHARACTER } from './config/character';
import { RENDER } from './config/render';
import {
  canPet,
  emptyTouches,
  resolveTouch,
  zoneOf,
  type Reaction,
} from './core/animState';
import { createBaby, tick } from './core/babyState';
import { interaction, rewardTouch } from './core/interaction';
import type { ReactionPath } from './game/baby/characterEvents';
import {
  createTripoReview,
  type ReviewControls,
} from './game/baby/TripoReview';
import { BabyController } from './game/baby/BabyController';
import { loadBedroom } from './game/Bedroom';
import { InputRouter, type RoutedGesture } from './game/InputRouter';
import { startGameLoop } from './game/GameLoop';
import type { ParticleKind } from './game/fx/Particles';
import { ReactionFx } from './game/fx/ReactionFx';
import { createRenderer } from './game/renderer';
import { t } from './i18n/vi';
import { createRenderDebug } from './ui/renderDebug';

declare global {
  interface Window {
    __babylove?: {
      readonly review?: ReviewControls;
      readonly rendererInfo: WebGLRenderer['info'];
      readonly lastGesture: RoutedGesture | null;
      readonly frameCount: number;
      readonly coreTickCount: number;
      readonly ready: boolean;
      readonly reaction: Reaction | null;
      readonly reactionPath: ReactionPath | null;
      readonly lampOn: boolean;
      readonly asleep: boolean;
      readonly petting: boolean;
      readonly camera: string | null;
      readonly particleCount: number;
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
      reactionFx: ReactionFx;
    }
  | undefined;
let babyState = createBaby(Date.now());
const gazeOrigin = new Vector3();
const gazePoint = new Vector3();
let lastGesture: RoutedGesture | null = null;
let frameCount = 0;
let coreTickCount = 0;
const query = new URLSearchParams(location.search);
const legacy = query.get('baby') === 'legacy';
let review: ReturnType<typeof createTripoReview> | undefined;
const getReaction = () => active?.baby.reaction ?? null;
const getLampOn = () => active?.bedroom.lighting.lampOn ?? true;
const { queryKey, enabledValue } = RENDER.debug;
const updateDebug =
  new URLSearchParams(window.location.search).get(queryKey) === enabledValue
    ? createRenderDebug(
        ui,
        renderer,
        () => lastGesture,
        getReaction,
        getLampOn,
        () => active?.baby.boneCount ?? 0,
        () => active?.baby.triangleCount ?? 0,
      )
    : undefined;

if (import.meta.env.DEV) {
  window.__babylove = {
    get review() {
      return review?.controls;
    },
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
    get reactionPath() {
      return active?.baby.reactionPath ?? null;
    },
    get lampOn() {
      return getLampOn();
    },
    get asleep() {
      return active?.bedroom.asleep ?? false;
    },
    get petting() {
      return active?.baby.petting ?? false;
    },
    get camera() {
      return review?.camera.name ?? active?.bedroom.camera.name ?? null;
    },
    get particleCount() {
      return active?.bedroom.particles.count ?? 0;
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
      const camera = review?.camera ?? bedroom.camera;
      camera.updateWorldMatrix(true, false);
      const point = node.getWorldPosition(new Vector3()).project(camera);
      const bounds = canvas.getBoundingClientRect();
      return {
        x: bounds.left + ((point.x + 1) / 2) * bounds.width,
        y: bounds.top + ((1 - point.y) / 2) * bounds.height,
      };
    },
  };
}

void loadBedroom(renderer, maxParticles, legacy)
  .then((bedroom) => {
    const baby = new BabyController(bedroom.baby, performance.now());
    if (
      import.meta.env.DEV &&
      !legacy &&
      updateDebug &&
      query.get('review') === '1'
    )
      review = createTripoReview(
        bedroom.baby.scene,
        bedroom.camera,
        baby,
        setCamera,
      );
    const reactionFx = new ReactionFx(
      baby,
      bedroom.baby.scene,
      bedroom.particles,
      bedroom.camera,
      () => bedroom.lighting.lampOn,
      () => bedroom.camera,
    );
    let touches = emptyTouches;
    let rewards: readonly number[] = [];
    let rewardedStroke: number | undefined;
    setCamera(bedroom.camera);
    const lampButton = document.createElement('button');
    lampButton.type = 'button';
    lampButton.className = 'sleep-lamp';
    lampButton.textContent = t('lightOn');
    lampButton.hidden = true;
    ui.append(lampButton);

    const toggleLamp = (now: number) => {
      bedroom.lighting.toggle();
      const asleep = !bedroom.lighting.lampOn;
      bedroom.placeBaby(asleep);
      babyState = { ...babyState, asleep };
      baby.setAsleep(asleep, now);
      touches = emptyTouches;
      lampButton.hidden = !asleep;
      setCamera(bedroom.camera);
    };
    lampButton.addEventListener('click', (event) =>
      toggleLamp(event.timeStamp),
    );

    const input = new InputRouter(canvas, () => bedroom.camera);
    for (const collider of [
      ...bedroom.roomColliders.values(),
      ...bedroom.babyColliders.values(),
    ]) {
      input.registerTarget(collider);
    }
    input.subscribe((event) => {
      if (review) return;
      lastGesture = event;
      const { gesture, target } = event;
      if (target === 'hit_lamp' && gesture.type === 'tap') {
        toggleLamp(gesture.t);
        return;
      }
      if (gesture.type === 'stroke-end') {
        baby.releasePet(gesture.t);
        return;
      }
      const zone =
        target && bedroom.babyColliders.has(target) ? zoneOf(target) : null;
      const stroking =
        gesture.type === 'stroke-start' || gesture.type === 'stroke-move';
      if (stroking && !canPet(zone)) baby.trackPetContact(gesture.t, false);
      if (zone && gesture.type === 'swipe' && !babyState.asleep) {
        baby.react('wave_arms', gesture.t, { zone, point: event.point });
        return;
      }
      const touch = stroking ? 'stroke' : gesture.type;
      if (!zone || (touch !== 'tap' && touch !== 'stroke' && touch !== 'hold'))
        return;
      const { key, mood, history } = resolveTouch(
        touches,
        touch,
        zone,
        gesture.t,
        baby.reaction,
        babyState.asleep,
      );
      touches = history;
      if (!key) return;
      const contact = { zone, point: event.point };
      const accepted =
        key === 'pet'
          ? baby.stroke(gesture.t, contact, event.directionX ?? 0)
          : baby.react(key, gesture.t, contact);
      if (!accepted) return;
      if (key === 'pet' && event.point)
        reactionFx.stroke(event.point, gesture.t, gesture.start.t);
      if (mood === 'spam') babyState = interaction(babyState, true);
      if (
        mood === 'gain' &&
        (!stroking || rewardedStroke !== gesture.start.t)
      ) {
        const reward = rewardTouch(babyState, rewards, gesture.t);
        babyState = reward.state;
        rewards = reward.touches;
        if (stroking) rewardedStroke = gesture.start.t;
      }
    });
    active = { bedroom, baby, input, reactionFx };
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
    if (active && review) {
      review.update(deltaMs);
      renderer.render(active.bedroom.scene, review.camera);
    } else if (active) {
      const { bedroom, baby, input, reactionFx } = active;
      input.advanceTime(timestamp);
      if (baby.petting) {
        const target = input.pointerTarget();
        baby.trackPetContact(
          timestamp,
          target !== null &&
            bedroom.babyColliders.has(target) &&
            canPet(zoneOf(target)),
        );
      }
      const finger = input.pointerWorldPoint(
        baby.gazeOrigin(gazeOrigin),
        CHARACTER.look.pointerPlaneOffset,
        gazePoint,
      );
      baby.update(
        deltaMs,
        timestamp,
        babyState,
        finger ?? bedroom.camera.getWorldPosition(gazePoint),
        finger !== null,
      );
      bedroom.lighting.update(deltaMs);
      reactionFx.update(timestamp, deltaMs, babyState.asleep);
      bedroom.particles.update(deltaMs);
      renderer.render(bedroom.scene, bedroom.camera);
    } else {
      renderer.clear();
    }
    if (import.meta.env.DEV) frameCount++;
    updateDebug?.(deltaMs);
  },
  () => {
    if (active) babyState = tick(babyState, Date.now(), { offline: false });
    if (import.meta.env.DEV) coreTickCount++;
  },
);
