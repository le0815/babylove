import { createHud, type Reward } from './ui/Hud';
import { createShop } from './ui/Shop';
import { buy } from './core/inventory';
import { grantExp } from './core/progression';
import { feedbackConfig } from './config/ui';
import { newGame } from './core/newGame';
import { startAutosave } from './core/autosave';
import { useItem } from './core/care';
import { ITEMS, type ItemKey } from './config/items';
import { careGestures, itemAnchors } from './config/itemTray';
import { renderItemIcons } from './game/ItemModels';
import { createItemTray } from './ui/ItemTray';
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
import { tick, type StatKey } from './core/babyState';
import { interaction, rewardTouch } from './core/interaction';
import type { ReactionPath } from './game/baby/characterEvents';
import {
  createTripoReview,
  type ReviewControls,
} from './game/baby/TripoReview';
import { BabyController } from './game/baby/BabyController';
import { createRoomManager } from './game/RoomManager';
import {
  screenKey,
  adjacentScreen,
  keyDirection,
  swipeDirection,
} from './core/screens';
import { load, save } from './core/save';
import { screenConfig, type ScreenKey, type BathMode } from './config/screens';
import { createScreenNav } from './ui/ScreenNav';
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
      readonly screen: ScreenKey | null;
      readonly idleClip: string | null;
      readonly clipTime: number | null;
      playIdle(name: string | null): void;
      go(key: ScreenKey): Promise<void>;
      bathMode(mode: BathMode): Promise<void>;
      grantExp(n: number): void;
      grantCoins(n: number): void;
      grant(key: ItemKey, n: number): void;
      setLamp(on: boolean): void;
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
      navigate(key: ScreenKey, mode?: BathMode): Promise<void>;
      refresh(): void;
      feedback(outcome: Reward): void;
      setLamp(on: boolean): void;
      rooms: Awaited<ReturnType<typeof createRoomManager>>;
      baby: BabyController;
      input: InputRouter;
      reactionFx: ReactionFx;
    }
  | undefined;
const startedAt = Date.now();
let data =
  load(localStorage, startedAt)?.data ??
  newGame('boy', t('defaultName'), startedAt);
const persist = () => {
  const now = Date.now();
  if (save(localStorage, data, now)) data = { ...data, savedAt: now };
};
const gazeOrigin = new Vector3();
const gazePoint = new Vector3();
let lastGesture: RoutedGesture | null = null;
let frameCount = 0;
let coreTickCount = 0;
const query = new URLSearchParams(location.search);
const legacy = query.get('baby') === 'legacy';
let review: ReturnType<typeof createTripoReview> | undefined;
const getReaction = () => active?.baby.reaction ?? null;
const getLampOn = () => active?.rooms.lighting.lampOn ?? true;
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
    get screen() {
      return active?.rooms.screen ?? null;
    },
    get idleClip() {
      return active?.baby.idleClip ?? null;
    },
    get clipTime() {
      return active?.baby.clipTime ?? null;
    },
    playIdle(name) {
      active?.baby.playIdle(name);
    },
    async go(key) {
      await active?.navigate(screenKey(key));
    },
    async bathMode(mode) {
      if (mode === 'tub' || mode === 'changing')
        await active?.navigate('bathroom', mode);
    },
    grantExp(n) {
      if (
        !active ||
        !Number.isSafeInteger(n) ||
        n <= 0 ||
        n > feedbackConfig.devMaxExp
      )
        return;
      const outcome = grantExp(data.progress, n);
      data = { ...data, progress: outcome.state };
      persist();
      active.refresh();
      active.feedback(outcome);
    },
    grantCoins(n) {
      const coins = data.progress.coins + n;
      if (!Number.isSafeInteger(n) || !Number.isSafeInteger(coins) || coins < 0)
        return;
      data = { ...data, progress: { ...data.progress, coins } };
      persist();
      active?.refresh();
    },
    grant(key, n) {
      if (!Object.hasOwn(ITEMS, key) || !Number.isSafeInteger(n) || n <= 0)
        return;
      if (ITEMS[key].kind === 'consumable')
        data.inventory.counts[key] = (data.inventory.counts[key] ?? 0) + n;
      else data.inventory.owned[key] = true;
      persist();
      active?.refresh();
    },
    setLamp(on) {
      active?.setLamp(on);
    },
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
      return active?.rooms.asleep ?? false;
    },
    get petting() {
      return active?.baby.petting ?? false;
    },
    get camera() {
      return review?.camera.name ?? active?.rooms.camera.name ?? null;
    },
    get particleCount() {
      return active?.rooms.particles.count ?? 0;
    },
    emit(kind) {
      const rooms = active?.rooms;
      const headTop = rooms?.baby.scene.getObjectByName('head_top');
      if (headTop) {
        rooms?.particles.emit(
          kind,
          headTop.getWorldPosition(new Vector3()),
          RENDER.particles.debugCount,
        );
      }
    },
    screenPointOf(name) {
      const rooms = active?.rooms;
      const node = rooms?.scene.getObjectByName(name);
      if (!rooms || !node) return null;
      const camera = review?.camera ?? rooms.camera;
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

void createRoomManager(renderer, maxParticles, legacy)
  .then(async (rooms) => {
    const reviewing =
      import.meta.env.DEV && !legacy && query.get('review') === '1';
    const itemPreviews = reviewing
      ? undefined
      : renderItemIcons(renderer, rooms.itemModels);
    const initial = reviewing ? 'home' : screenKey(query.get('screen'));
    const apply = await rooms.resolve(initial, 'tub', reviewing);
    const { clip, restLegs } = apply();
    const baby = new BabyController(rooms.baby, performance.now());
    data.baby = { ...data.baby, asleep: rooms.asleep };
    baby.setScreenClip(clip, rooms.asleep, performance.now(), restLegs);
    if (reviewing)
      review = createTripoReview(
        rooms.baby.scene,
        rooms.camera,
        baby,
        setCamera,
      );
    const reactionFx = new ReactionFx(
      baby,
      rooms.baby.scene,
      rooms.particles,
      rooms.camera,
      () => rooms.lighting.lampOn,
      () => rooms.camera,
    );
    let touches = emptyTouches;
    let rewards: readonly number[] = [];
    let rewardedStroke: number | undefined;
    const frameRoom = () => setCamera(rooms.camera, rooms.screen === 'kitchen');
    frameRoom();
    const input = new InputRouter(canvas, () => rooms.camera);
    let desired = initial;
    let desiredMode: BathMode = 'tub';
    let generation = 0;
    let pendingNavigation: AbortController | undefined;
    let queue = Promise.resolve();
    const fade = async (from: number, to: number) => {
      const animation = canvas.animate([{ opacity: from }, { opacity: to }], {
        duration: screenConfig.fadeMs / 2,
        fill: 'forwards',
        easing: 'ease-in-out',
      });
      await animation.finished;
      canvas.style.opacity = String(to);
      animation.cancel();
    };
    function navigate(key: ScreenKey, mode: BathMode = 'tub') {
      if (review || (key === desired && mode === desiredMode)) return queue;
      desired = key;
      desiredMode = mode;
      pendingNavigation?.abort();
      const navigation = new AbortController();
      pendingNavigation = navigation;
      const request = ++generation;
      queue = queue
        .then(async () => {
          if (request !== generation) return;
          const apply = await rooms.resolve(
            key,
            mode,
            false,
            navigation.signal,
          );
          if (request !== generation) return;
          await fade(1, 0);
          try {
            for (const collider of rooms.roomColliders.values())
              input.unregisterTarget(collider);
            const { clip, restLegs } = apply();
            for (const collider of rooms.roomColliders.values())
              input.registerTarget(collider);
            data.baby = { ...data.baby, asleep: rooms.asleep };
            baby.setScreenClip(clip, rooms.asleep, performance.now(), restLegs);
            touches = emptyTouches;
            frameRoom();
            refresh();
          } finally {
            await fade(0, 1);
          }
        })
        .catch((error: unknown) => {
          console.error(error);
          if (request === generation) {
            desired = rooms.screen;
            desiredMode = rooms.mode;
          }
        });
      return queue;
    }
    function setLamp(on: boolean) {
      if (rooms.screen !== 'sleep' || rooms.lighting.lampOn === on) return;
      const clip = rooms.toggleLamp();
      if (!clip) return;
      data.baby = { ...data.baby, asleep: rooms.asleep };
      baby.setLampClip(clip, rooms.asleep, performance.now());
      touches = emptyTouches;
      refresh();
    }
    const toggleLamp = () => setLamp(!rooms.lighting.lampOn);
    const nav = reviewing
      ? undefined
      : createScreenNav(
          ui,
          navigate,
          (mode) => navigate('bathroom', mode),
          toggleLamp,
        );
    function targetPoint(anchor: string) {
      const node = rooms.baby.scene.getObjectByName(anchor)!;
      const point = node.getWorldPosition(new Vector3()).project(rooms.camera);
      const bounds = canvas!.getBoundingClientRect();
      return {
        x: bounds.left + ((point.x + 1) * bounds.width) / 2,
        y: bounds.top + ((1 - point.y) * bounds.height) / 2,
      };
    }
    const shop = itemPreviews
      ? createShop(
          ui,
          itemPreviews,
          () => data,
          (key) => {
            const outcome = buy(data, key, Date.now());
            if (outcome.result !== 'ok') return false;
            data = outcome.save;
            persist();
            refresh();
            return true;
          },
        )
      : undefined;
    const hud = reviewing
      ? undefined
      : createHud(
          ui,
          () => data,
          () => shop?.open(),
        );
    function feedback(outcome: Reward) {
      if (outcome.expGained || outcome.coinsGained)
        hud?.reward(outcome, targetPoint('head_top'));
      if (outcome.levelUps.length) {
        const head = baby.headPoint(new Vector3());
        rooms.particles.emit('confetti', head, feedbackConfig.confettiCount, {
          radius: feedbackConfig.confettiRadius,
        });
        if (!rooms.asleep)
          baby.react(
            'wave_arms',
            performance.now(),
            undefined,
            feedbackConfig.levelReactionPriority,
          );
      }
    }
    const tray = itemPreviews
      ? createItemTray(
          ui,
          itemPreviews.icons,
          (p) => rooms.babyColliders.has(input.targetAt(p.x, p.y) ?? ''),
          (key) => {
            const before = data.baby;
            const outcome = useItem(data, key, Date.now());
            const { result } = outcome;
            data = outcome.save;
            let message: string;
            if (result === 'ok') {
              persist();
              baby.react(
                rooms.asleep ? 'sleep_stir' : careGestures[key],
                performance.now(),
              );
              feedback(outcome);
              const gains = (
                Object.keys(ITEMS[key].effects) as StatKey[]
              ).flatMap((stat) => {
                const gain = Math.round(data.baby[stat] - before[stat]);
                return gain ? [t(stat) + ' +' + gain] : [];
              });
              message = gains.join(' · ') || t('used');
            } else {
              if (result === 'refused') baby.react('refuse', performance.now());
              message = t(result);
            }
            refresh();
            return {
              result,
              message,
              target: () => targetPoint(itemAnchors[key]),
              aboveHead: targetPoint('head_top'),
            };
          },
          (key) => shop?.open(ITEMS[key].tab),
        )
      : undefined;
    if (!reviewing) startAutosave(persist);
    function refresh() {
      hud?.refresh();
      shop?.refresh();
      tray?.(
        rooms.screen === 'bathroom' ? rooms.mode : rooms.screen,
        data,
        Date.now(),
      );
      rooms.showOwned(data.inventory);
      nav?.(rooms.screen, rooms.mode, rooms.lighting.lampOn, data.baby);
    }
    refresh();
    window.addEventListener('keydown', (event) => {
      const direction = keyDirection(event.key);
      if (
        review ||
        ui.querySelector('dialog[open]') ||
        !direction ||
        event.altKey ||
        event.ctrlKey ||
        event.metaKey
      )
        return;
      event.preventDefault();
      void navigate(adjacentScreen(desired, direction));
    });
    for (const collider of [
      ...rooms.roomColliders.values(),
      ...rooms.babyColliders.values(),
    ]) {
      input.registerTarget(collider);
    }
    input.subscribe((event) => {
      if (review) return;
      lastGesture = event;
      const { gesture, target } = event;
      if (gesture.type === 'swipe') {
        const direction = swipeDirection(
          gesture.x - gesture.start.x,
          gesture.y - gesture.start.y,
          target,
        );
        if (direction) {
          void navigate(adjacentScreen(desired, direction));
          return;
        }
      }
      if (
        rooms.screen === 'sleep' &&
        target === 'hit_lamp' &&
        gesture.type === 'tap'
      ) {
        toggleLamp();
        return;
      }
      if (rooms.screen !== 'home') return;
      if (gesture.type === 'stroke-end') {
        baby.releasePet(gesture.t);
        return;
      }
      const zone =
        target && rooms.babyColliders.has(target) ? zoneOf(target) : null;
      const stroking =
        gesture.type === 'stroke-start' || gesture.type === 'stroke-move';
      if (stroking && !canPet(zone)) baby.trackPetContact(gesture.t, false);
      if (zone && gesture.type === 'swipe' && !data.baby.asleep) {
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
        data.baby.asleep,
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
      if (mood === 'spam') data.baby = interaction(data.baby, true);
      if (
        mood === 'gain' &&
        (!stroking || rewardedStroke !== gesture.start.t)
      ) {
        const reward = rewardTouch(data, rewards, Date.now());
        data = reward.save;
        if (reward.reward) {
          persist();
          refresh();
          feedback(reward.reward);
        }
        rewards = reward.touches;
        if (stroking) rewardedStroke = gesture.start.t;
      }
    });
    active = {
      rooms,
      baby,
      input,
      reactionFx,
      navigate,
      refresh,
      setLamp,
      feedback,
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
    if (active && review) {
      review.update(deltaMs);
      renderer.render(active.rooms.scene, review.camera);
    } else if (active) {
      const { rooms, baby, input, reactionFx } = active;
      input.advanceTime(timestamp);
      if (baby.petting) {
        const target = input.pointerTarget();
        baby.trackPetContact(
          timestamp,
          target !== null &&
            rooms.babyColliders.has(target) &&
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
        data.baby,
        finger ?? rooms.camera.getWorldPosition(gazePoint),
        finger !== null,
      );
      rooms.update(deltaMs);
      reactionFx.update(timestamp, deltaMs, data.baby.asleep);
      rooms.particles.update(deltaMs);
      renderer.render(rooms.scene, rooms.camera);
    } else {
      renderer.clear();
    }
    if (import.meta.env.DEV) frameCount++;
    updateDebug?.(deltaMs);
  },
  () => {
    if (active)
      data.baby = tick(data.baby, Date.now(), {
        offline: false,
        musicMobile: data.inventory.owned.music_mobile,
      });
    active?.refresh();
    if (import.meta.env.DEV) coreTickCount++;
  },
);
