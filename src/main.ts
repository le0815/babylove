import { reactionClips } from './config/reactionClips';
import { GameAudio } from './game/Audio';
import { itemSounds, reactionSounds } from './config/audio';
import { faceTextures, type FaceKey } from './config/face';
import type { BabyGender } from './config/assets';
import { clipSetQuery, type ClipSet } from './config/clipSets';
import { parseClipSet } from './core/clipSet';
import {
  chooseFace,
  sampleFaceBlink,
  sampleFaceTransition,
  type FaceTransition,
  type TransitionFace,
} from './core/face';
import { needsConfig } from './config/needs';
import { settingsConfig } from './config/settings';
import { emptyNeeds, updateNeeds } from './core/needs';
import { createSettings, readSettings } from './ui/Settings';
import { createStatsMenu } from './ui/StatsMenu';
import { createLifecycle } from './ui/Lifecycle';
import { createSpeechBubble } from './ui/SpeechBubble';
import { createTutorial } from './ui/Tutorial';
import { dailyGift } from './core/dailyGift';
import { dailyGreeting, fill, pickLine } from './core/funLines';
import { funLineConfig } from './config/funLines';
import { funLines } from './i18n/funLines';
import { saveRecords } from './core/records';
import { advanceTutorial } from './core/tutorial';
import { changeSleep, updateSleep } from './core/sleep';
import { STATS } from './config/stats';
import { createHud, type Reward } from './ui/Hud';
import { createShop } from './ui/Shop';
import { buy } from './core/inventory';
import { grantExp } from './core/progression';
import { feedbackConfig } from './config/ui';
import { newGame } from './core/newGame';
import { startAutosave } from './core/autosave';
import { itemAvailability, useItem } from './core/care';
import { settleBath } from './core/hygiene';
import { hygiene as hygieneConfig } from './config/hygiene';
import { Hygiene } from './game/Hygiene';
import { BabySurface } from './game/BabySurface';
import { CareProps } from './game/CareProps';
import { StageSpace, type Point } from './game/StageSpace';
import { ITEMS, type ItemKey } from './config/items';
import { careGestures, feedConfig, type TrayKey } from './config/itemTray';
import { renderItemIcons } from './game/ItemModels';
import { createItemTray } from './ui/ItemTray';
import './style.css';
import { Vector3, type WebGLRenderer } from 'three';
import { RENDER } from './config/render';
import {
  canPet,
  emptyTouches,
  resolveTouch,
  zoneOf,
  type Reaction,
} from './core/animState';
import { isGameOver, tick, type StatKey } from './core/babyState';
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
import { clearSave, load, resumeSaved, save } from './core/save';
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
      readonly mode: BathMode | null;
      readonly idleClip: string | null;
      readonly clipSet: ClipSet;
      readonly babyModel: string | null;
      readonly clipTime: number | null;
      playIdle(name: string | null): void;
      go(key: ScreenKey): Promise<void>;
      bathMode(mode: BathMode): Promise<void>;
      grantExp(n: number): void;
      grantCoins(n: number): void;
      grant(key: ItemKey, n: number): void;
      setLamp(on: boolean): void;
      readonly face: FaceKey;
      forceFace(key: FaceKey | null): void;
      setStat(key: StatKey, value: number): void;
      readonly review?: ReviewControls;
      readonly hygiene: Hygiene['snapshot'] | null;
      readonly rendererInfo: WebGLRenderer['info'];
      readonly lastGesture: RoutedGesture | null;
      readonly lastBubble: string | null;
      readonly frameCount: number;
      readonly coreTickCount: number;
      readonly ready: boolean;
      readonly reaction: Reaction | null;
      readonly reactionPath: ReactionPath | null;
      readonly reactionClip: string | null;
      readonly bottleParent: string | null;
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
let forcedFace: FaceKey | null = null;
let active:
  | {
      navigate(key: ScreenKey, mode?: BathMode): Promise<void>;
      refresh(): void;
      feedback(outcome: Reward): void;
      setLamp(on: boolean): void;
      updateLampFace(now: number): TransitionFace | null;
      rooms: Awaited<ReturnType<typeof createRoomManager>>;
      baby: BabyController;
      input: InputRouter;
      reactionFx: ReactionFx;
      hygiene?: Hygiene;
      props: CareProps;
      coreTick(): void;
      followTutorial(): void;
    }
  | undefined;
const query = new URLSearchParams(location.search);
const requestedClipSet = parseClipSet(query.get(clipSetQuery));
const legacy = query.get('baby') === 'legacy';
const reviewing = import.meta.env.DEV && !legacy && query.get('review') === '1';
const preview = newGame('boy', t('defaultName'), Date.now());
let data = preview;
let playing = false;
let settings = readSettings();
const audio = new GameAudio(settings);
const vibrate = (duration: number) => {
  if (settings.vibration) navigator.vibrate?.(duration);
};
let hiddenAt: number | null = null;
const persist = (now = hiddenAt ?? Date.now()) => {
  if (!playing) return;
  data = { ...data, savedAt: now };
  save(localStorage, data, now);
};
const playUi = document.createElement('div');
playUi.id = 'play-ui';
playUi.hidden = true;
ui.append(playUi);
const bubble = createSpeechBubble(playUi);
const gazeOrigin = new Vector3();
const gazePoint = new Vector3();
let lastGesture: RoutedGesture | null = null;
let frameCount = 0;
let coreTickCount = 0;
let review: ReturnType<typeof createTripoReview> | undefined;
const getReaction = () => active?.baby.reaction ?? null;
const getLampOn = () => !data.baby.asleep;
const getClipSet = (): ClipSet => active?.rooms.meshy.clipSet ?? 'false';
const projection = new Vector3();
function screenPointOf(
  rooms: Awaited<ReturnType<typeof createRoomManager>>,
  name: string,
) {
  const node = rooms.scene.getObjectByName(name);
  if (!node) return null;
  const camera = review?.camera ?? rooms.camera;
  camera.updateWorldMatrix(true, false);
  const point = node.getWorldPosition(projection).project(camera);
  const bounds = canvas!.getBoundingClientRect();
  return {
    x: bounds.left + ((point.x + 1) / 2) * bounds.width,
    y: bounds.top + ((1 - point.y) / 2) * bounds.height,
  };
}
const { queryKey, enabledValue } = RENDER.debug;
const updateDebug =
  query.get(queryKey) === enabledValue
    ? createRenderDebug(
        ui,
        renderer,
        () => lastGesture,
        getReaction,
        getLampOn,
        getClipSet,
        () => active?.baby.boneCount ?? 0,
        () => active?.baby.triangleCount ?? 0,
        () => active?.hygiene?.snapshot,
      )
    : undefined;

if (import.meta.env.DEV) {
  window.__babylove = {
    get screen() {
      return active?.rooms.screen ?? null;
    },
    get mode() {
      return active?.rooms.mode ?? null;
    },
    get hygiene() {
      return active?.hygiene?.snapshot ?? null;
    },
    get idleClip() {
      return active?.baby.idleClip ?? null;
    },
    get clipSet() {
      return getClipSet();
    },
    get babyModel() {
      return active?.rooms.babyModel ?? null;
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
        !playing ||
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
      if (!playing) return;
      const coins = data.progress.coins + n;
      if (!Number.isSafeInteger(n) || !Number.isSafeInteger(coins) || coins < 0)
        return;
      data = { ...data, progress: { ...data.progress, coins } };
      persist();
      active?.refresh();
    },
    grant(key, n) {
      if (!playing) return;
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
    get face() {
      return active?.rooms.faces?.face ?? 'neutral';
    },
    forceFace(key) {
      if (
        key === null ||
        key === 'neutral' ||
        Object.hasOwn(faceTextures.boy, key)
      )
        forcedFace = key;
    },
    setStat(key, value) {
      if (
        !playing ||
        !Object.hasOwn(STATS.initial, key) ||
        !Number.isFinite(value)
      )
        return;
      data.baby = {
        ...data.baby,
        [key]: Math.max(STATS.min, Math.min(STATS.max, value)),
      };
      active?.coreTick();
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
    get lastBubble() {
      return bubble.last;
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
    get reactionClip() {
      return active?.baby.reactionClip ?? null;
    },
    get bottleParent() {
      return active?.props.bottleParent ?? null;
    },
    get lampOn() {
      return getLampOn();
    },
    get asleep() {
      return playing && data.baby.asleep;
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
      return active ? screenPointOf(active.rooms, name) : null;
    },
  };
}

const startupSave = reviewing ? null : load(localStorage, Date.now());
const initialGender =
  startupSave?.data.profile.gender ?? preview.profile.gender;

void createRoomManager(
  renderer,
  maxParticles,
  legacy,
  requestedClipSet,
  initialGender,
)
  .then(async (rooms) => {
    const itemPreviews = reviewing
      ? undefined
      : renderItemIcons(renderer, rooms.itemModels);
    const initial = reviewing ? 'home' : 'sleep';
    const apply = await rooms.resolve(initial, 'tub', reviewing);
    const { clip, restLegs, reactionPose } = apply();
    function createBaby() {
      const controller = new BabyController(
        rooms.baby,
        performance.now(),
        undefined,
        undefined,
        rooms.meshy,
      );
      controller.events.on('reactionStarted', ({ key }) => {
        const sound = reactionSounds[key];
        if (playing && sound) audio.play(sound);
      });
      return controller;
    }
    let baby = createBaby();
    rooms.showOwned(data.inventory);
    baby.setScreenClip(
      clip,
      rooms.asleep,
      performance.now(),
      restLegs,
      reactionPose,
    );
    if (reviewing)
      review = createTripoReview(
        rooms.baby.scene,
        rooms.camera,
        baby,
        setCamera,
      );
    const createReactionFx = () =>
      new ReactionFx(
        baby,
        rooms.baby.scene,
        rooms.particles,
        rooms.camera,
        () => rooms.lighting.lampOn,
        () => rooms.camera,
      );
    let reactionFx = createReactionFx();
    let touches = emptyTouches;
    let rewards: readonly number[] = [];
    let rewardedStroke: number | undefined;
    let checkedSpeechStroke: number | undefined;
    let lastTouchBubbleAt = -Infinity;
    let lastBubbleLine: string | undefined;
    let pendingBubble: string | undefined;
    const frameRoom = () => setCamera(rooms.camera, rooms.screen === 'kitchen');
    frameRoom();
    const input = new InputRouter(canvas, () => rooms.camera);
    const space = new StageSpace(canvas, () => rooms.camera);
    let surface = new BabySurface(rooms.baby.scene, rooms.careColliders, space);
    const props = new CareProps(
      rooms.itemModels,
      rooms.baby.scene,
      space,
      () => rooms.scene,
    );
    let desired: ScreenKey = initial;
    let fullSince: number | null = null;
    let needs = emptyNeeds;
    let desiredMode: BathMode = 'tub';
    let generation = 0;
    let lampTransition: FaceTransition | null = null;
    let wakeCry = false;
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
      const request = ++generation;
      queue = queue
        .then(async () => {
          if (request !== generation) return;
          const apply = await rooms.resolve(key, mode);
          if (request !== generation) return;
          await fade(1, 0);
          try {
            if (request !== generation) return;
            hygiene?.leave(true);
            for (const collider of rooms.roomColliders.values())
              input.unregisterTarget(collider);
            const { clip, restLegs, reactionPose } = apply(
              playing && data.baby.asleep,
            );
            for (const collider of rooms.roomColliders.values())
              input.registerTarget(collider);
            lampTransition = null;
            wakeCry = false;
            baby.setScreenClip(
              clip,
              rooms.asleep,
              performance.now(),
              restLegs,
              reactionPose,
            );
            touches = emptyTouches;
            rooms.particles.clear();
            frameRoom();
            if (playing && key === 'kitchen') advance('food');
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
    function updateLampFace(now: number) {
      if (!lampTransition) return null;
      const face = sampleFaceTransition(lampTransition, now);
      if (face === null) {
        lampTransition = null;
        if (wakeCry) baby.react('cry', now);
        wakeCry = false;
      }
      return face;
    }

    function syncLamp(cry = false, asleep = data.baby.asleep, animate = true) {
      if (rooms.screen !== 'sleep') return;
      if (rooms.lighting.lampOn === !asleep) return;
      const clip = rooms.toggleLamp();
      if (!clip) return;
      const now = performance.now();
      const durationMs = baby.setLampClip(clip, asleep, now, animate);
      lampTransition =
        durationMs === null
          ? null
          : {
              kind: asleep ? 'sleep' : 'wake',
              startedAt: now,
              durationMs,
            };
      wakeCry = !asleep && cry && lampTransition !== null;
      if (asleep) props.cancelFlight();
      else {
        rooms.particles.clear();
        if (cry && !wakeCry) baby.react('cry', now);
      }
      touches = emptyTouches;
    }
    function setLamp(on: boolean) {
      if (!playing || rooms.screen !== 'sleep' || data.baby.asleep !== on)
        return;
      const outcome = changeSleep(data, !on);
      data = outcome.save;
      fullSince = null;
      syncLamp(outcome.cry);
      audio.play(on ? 'light_on' : 'light_off');
      if (!on) {
        pendingBubble = pickLine(funLines.goodbye, Math.random, lastBubbleLine);
        advance('sleep');
      }
      persist();
      refresh();
      refreshNeeds();
      if (outcome.cry) hud?.notice(t('wakeTired'));
    }
    const toggleLamp = () => setLamp(data.baby.asleep);
    function go(key: ScreenKey, mode: BathMode = 'tub') {
      if (!playing) return;
      const step = data.tutorial;
      if (
        step === 'done' ||
        (step === 'food' && key === 'kitchen') ||
        (step === 'bath' && key === 'bathroom' && mode === 'tub') ||
        (step === 'sleep' && key === 'sleep')
      )
        void navigate(key, mode);
    }
    const nav = reviewing
      ? undefined
      : createScreenNav(playUi, go, (mode) => go('bathroom', mode), toggleLamp);
    function targetPoint(anchor: string) {
      return screenPointOf(rooms, anchor)!;
    }
    const shop = itemPreviews
      ? createShop(
          playUi,
          itemPreviews,
          () => data,
          (key) => {
            const outcome = buy(data, key, Date.now());
            if (outcome.result !== 'ok') return false;
            data = outcome.save;
            audio.play('buy');
            vibrate(settingsConfig.purchaseVibrationMs);
            persist();
            refresh();
            return true;
          },
        )
      : undefined;
    const openSettings = reviewing
      ? undefined
      : createSettings(playUi, settings, (updated) => {
          settings = updated;
          audio.setSettings(updated);
        });
    const openStats = reviewing
      ? undefined
      : createStatsMenu(playUi, () => data, {
          setStat(key, value) {
            if (!playing) return;
            const clamped = Math.max(0, Math.min(100, value));
            data = { ...data, baby: { ...data.baby, [key]: clamped } };
            persist();
            active?.refresh();
          },
          setMany(values) {
            if (!playing) return;
            const nextBaby = { ...data.baby };
            for (const [key, value] of Object.entries(values) as [
              StatKey,
              number,
            ][]) {
              nextBaby[key] = Math.max(0, Math.min(100, value));
            }
            data = { ...data, baby: nextBaby };
            persist();
            active?.refresh();
          },
          addCoins(amount) {
            if (!playing) return;
            data = {
              ...data,
              progress: {
                ...data.progress,
                coins: data.progress.coins + amount,
              },
            };
            persist();
            active?.refresh();
          },
        });
    const hud = reviewing
      ? undefined
      : createHud(
          playUi,
          () => data,
          () => {
            if (data.tutorial === 'done') shop?.open();
          },
          () => openSettings?.(),
          () => openStats?.(),
        );
    function feedback(outcome: Reward, reactToLevel = true) {
      if (outcome.expGained || outcome.coinsGained) {
        hud?.reward(outcome, targetPoint('head_top'), data.tutorial !== 'done');
        if (rooms.asleep && outcome.expGained && !outcome.levelUps.length)
          hud?.notice('+' + outcome.expGained + ' ' + t('exp'));
      }
      if (outcome.coinsGained && !outcome.levelUps.length) audio.play('coin');
      if (outcome.levelUps.length) {
        audio.play('level');
        const head = baby.headPoint(new Vector3());
        rooms.particles.emit('confetti', head, feedbackConfig.confettiCount, {
          radius: feedbackConfig.confettiRadius,
        });
        if (reactToLevel && !data.baby.asleep)
          baby.react(
            'wave_arms',
            performance.now(),
            undefined,
            feedbackConfig.levelReactionPriority,
          );
      }
    }
    function commitItem(
      key: TrayKey,
      animate = true,
      now = performance.now(),
      held = false,
    ) {
      const before = data.baby;
      const outcome = useItem(data, key, Date.now());
      data = outcome.save;
      if (outcome.result !== 'ok') {
        if (outcome.result === 'refused') baby.react('refuse', now);
        tray?.notice(t(outcome.result));
        return outcome.result;
      }
      const sound = itemSounds[key];
      if (sound) audio.play(sound);
      if (key === 'milk_bottle') advance('milk');
      persist();
      if (held)
        baby.drinkBottle(now, feedConfig.contactMs + reactionClips.fadeMs);
      else if (animate)
        baby.react(rooms.asleep ? 'sleep_stir' : careGestures[key], now);
      feedback(outcome, false);
      const gains = (Object.keys(ITEMS[key].effects) as StatKey[]).flatMap(
        (stat) => {
          const gain = Math.round(data.baby[stat] - before[stat]);
          return gain ? [t(stat) + ' +' + gain] : [];
        },
      );
      tray?.notice(gains.join(' · ') || t('used'));
      refresh();
      return outcome.result;
    }

    function activateItem(
      key: TrayKey,
      from: Point,
      origin: Point,
      dragged: boolean,
    ) {
      if (!playing || desired !== rooms.screen || desiredMode !== rooms.mode)
        return;
      if (data.baby.asleep && rooms.screen !== 'sleep') {
        hud?.notice(t('sleeping'));
        return;
      }
      const availability = itemAvailability(data, key, Date.now());
      if (availability !== 'ok' && availability !== 'refused') {
        tray?.notice(t(availability));
        return;
      }
      if (key === 'baby_soap') {
        if (!hygiene || hygiene.bathing) return;
        data = useItem(data, key, Date.now(), true).save;
        persist();
        hygiene.soap(from, dragged);
        refresh();
      } else if (key === 'wet_wipe') {
        hygiene?.wipe(from);
      } else if (key === 'diaper_s') {
        if (hygiene?.bathing) return;
        if (
          rooms.mode === 'tub' &&
          data.baby.hygiene < hygieneConfig.diaperThreshold
        ) {
          void navigate('bathroom', 'changing').then(() => {
            if (
              playing &&
              !data.baby.asleep &&
              desired === 'bathroom' &&
              rooms.screen === 'bathroom' &&
              rooms.mode === 'changing'
            )
              hygiene?.changeDiaper(from, false);
          });
        } else hygiene?.changeDiaper(from, dragged);
      } else if (!props.busy) {
        props.fly(
          key,
          from,
          origin,
          performance.now(),
          (now, held) => {
            const result = commitItem(key, true, now, held);
            return result === 'ok' || result === 'refused' ? result : 'stop';
          },
          availability === 'ok' &&
            key === 'milk_bottle' &&
            rooms.screen === 'kitchen' &&
            baby.canHoldBottle,
        );
      }
      refreshNeeds();
    }

    const hygiene = itemPreviews
      ? new Hygiene(
          playUi,
          canvas,
          space,
          surface,
          props,
          rooms.baby.scene,
          () => rooms.scene,
          rooms.particles,
          itemPreviews.icons,
          itemPreviews.wipeIcon,
          {
            playBath: () => baby.react('bath', performance.now()),
            scrub: (at, tool) =>
              audio.scrub(at, tool === 'sponge' ? 'scrub' : 'wipe'),
            finishBath(bath, finished) {
              const before = data.baby.hygiene;
              const outcome = settleBath(data, bath, finished, Date.now());
              data = outcome.save;
              if (finished) {
                if (outcome.reward) feedback(outcome.reward, false);
                baby.react('bath', performance.now());
                const gain = Math.round(data.baby.hygiene - before);
                if (gain) tray?.notice(t('hygiene') + ' +' + gain);
                advance('bath');
              }
              persist();
              if (finished) refresh();
            },
            useWipe: () => commitItem('wet_wipe', false),
            useDiaper: () => commitItem('diaper_s'),
            refused() {
              baby.react('refuse', performance.now());
              tray?.notice(t('diaperClean'));
            },
            value: () => data.baby.hygiene,
          },
        )
      : undefined;
    const tray = itemPreviews
      ? createItemTray(
          playUi,
          itemPreviews.icons,
          (p) => !!surface.hit(space.logical(p)),
          activateItem,
          (key) => {
            if (
              data.tutorial === 'done' ||
              (data.tutorial === 'milk' && key === 'milk_bottle') ||
              (data.tutorial === 'bath' && key === 'baby_soap')
            )
              shop?.open(ITEMS[key].tab);
          },
          () => hud?.notice(t('sleeping')),
          (key) =>
            playing &&
            (data.tutorial === 'done' ||
              (data.tutorial === 'milk' && key === 'milk_bottle') ||
              (data.tutorial === 'bath' && key === 'baby_soap')),
        )
      : undefined;
    const sleeping = document.createElement('p');
    sleeping.className = 'sleeping-in-crib';
    sleeping.textContent = t('sleepingInCrib');
    sleeping.hidden = true;
    playUi.append(sleeping);

    let requestedGender: BabyGender | null = initialGender;
    let selection = Promise.resolve();
    let modelRequest = 0;
    let starting = false;

    function selectGender(gender: BabyGender) {
      if (requestedGender === gender) return selection;
      requestedGender = gender;
      const request = ++modelRequest;
      const isCurrent = () => request === modelRequest;
      selection = queue.then(async () => {
        if (!isCurrent()) return;
        const previous = rooms.baby;
        const pose = await rooms.selectBaby(gender, isCurrent, () => {
          hygiene?.leave(false);
          props.reset();
          reactionFx.dispose();
          for (const collider of rooms.babyColliders.values())
            input.unregisterTarget(collider);
        });
        if (!pose) return;
        if (rooms.baby !== previous) {
          const root = rooms.baby.scene;
          baby = createBaby();
          reactionFx = createReactionFx();
          surface = new BabySurface(root, rooms.careColliders, space);
          props.setBaby(root);
          hygiene?.setBaby(root, surface);
          for (const collider of rooms.babyColliders.values())
            input.registerTarget(collider);
          faceBlink = null;
        } else {
          baby.setMeshyClips(rooms.meshy);
        }
        baby.setScreenClip(
          pose.clip,
          rooms.asleep,
          performance.now(),
          pose.restLegs,
          pose.reactionPose,
        );
        rooms.particles.clear();
        refresh();
      });
      queue = selection.catch((error: unknown) => {
        if (isCurrent()) requestedGender = null;
        console.error(error);
      });
      return selection;
    }

    function previewGender(gender: BabyGender) {
      if (!starting) void selectGender(gender);
    }

    const lifecycle = reviewing
      ? undefined
      : createLifecycle(
          ui!,
          resume,
          (gender) => {
            stage!.dataset.phase = 'create';
            syncLamp(false, false, false);
            rooms.showOwned(preview.inventory);
            refresh();
            previewGender(gender);
          },
          previewGender,
          start,
        );
    const tutorial = reviewing
      ? undefined
      : createTutorial(
          playUi,
          () =>
            screenPointOf(
              rooms,
              data.tutorial === 'bath' ? 'hit_chest' : 'hit_head',
            ),
          () => {
            hygiene?.leave(true);
            advance('skip');
            refresh();
          },
        );

    function advance(event: Parameters<typeof advanceTutorial>[1]) {
      const next = advanceTutorial(data, event);
      if (next === data) return;
      if (next.progress.coins > data.progress.coins) audio.play('coin');
      data = next;
      persist();
    }

    function refreshNeeds() {
      if (!playing) return;
      const now = performance.now();
      const blocked =
        document.hidden ||
        hiddenAt !== null ||
        data.tutorial !== 'done' ||
        props.busy ||
        !!hygiene?.busy;
      if (!blocked && (desired !== rooms.screen || desiredMode !== rooms.mode))
        return;
      const { schedule, reaction, stopCry } = updateNeeds(
        needs,
        data.baby,
        blocked,
        now,
        Math.random,
      );
      needs = schedule;
      if (stopCry && baby.reaction === 'cry')
        baby.react('look_around', now, undefined, needsConfig.reactionPriority);
      if (reaction)
        baby.react(reaction, now, undefined, needsConfig.reactionPriority);
    }

    function refresh() {
      if (reviewing) return;
      const asleepElsewhere =
        playing && data.baby.asleep && rooms.screen !== 'sleep';
      const showBaby = stage!.dataset.phase !== 'ended' && !asleepElsewhere;
      rooms.showBaby(showBaby);
      sleeping.hidden = !asleepElsewhere;
      if (!asleepElsewhere) hud?.dismissNotice(t('sleeping'));
      if (!playing) return;
      audio.setScene(data.baby.asleep ? 'lullaby' : 'day');
      playUi.classList.toggle(
        'has-room-actions',
        rooms.screen === 'sleep' || rooms.screen === 'bathroom',
      );
      hud?.refresh(rooms.asleep);
      shop?.refresh();
      tray?.refresh(
        rooms.screen === 'bathroom' ? rooms.mode : rooms.screen,
        data,
        Date.now(),
        asleepElsewhere,
      );
      rooms.showOwned(data.inventory);
      nav?.(rooms.screen, rooms.mode, rooms.lighting.lampOn, data.baby);
      hygiene?.setTutorial(data.tutorial !== 'done');
      tutorial?.show(data.tutorial, rooms.screen, hygiene?.bathHint ?? null);
      showDialog();
      if (
        pendingBubble !== undefined &&
        desired === rooms.screen &&
        desiredMode === rooms.mode &&
        !ui!.querySelector('dialog[open]')
      ) {
        showBubble(pendingBubble);
        pendingBubble = undefined;
      }
    }

    function showBubble(line: string) {
      lastBubbleLine = line;
      bubble.show(fill(line, data.profile.name));
    }

    function greet(next: typeof data, now: number, offlineHours: number) {
      const greeting = dailyGreeting(
        next.greeting,
        now,
        new Date(now).getTimezoneOffset(),
        offlineHours,
        Math.random,
        lastBubbleLine,
      );
      if (!greeting) return next;
      pendingBubble = greeting.text;
      return { ...next, greeting: greeting.state };
    }

    function currentGift() {
      const date = new Date();
      return dailyGift(
        data.dailyGift,
        date.getTime(),
        date.getTimezoneOffset(),
      );
    }

    function showDialog() {
      if (ui!.querySelector('dialog[open]')) return;
      if (data.tutorial === 'rules') {
        lifecycle?.rules(() => {
          advance('rules');
          refresh();
        });
      } else if (data.tutorial === 'done') {
        const offer = currentGift();
        if (offer)
          lifecycle?.gift(offer, () => {
            const gift = currentGift();
            if (gift?.day === offer.day && gift.streak === offer.streak) {
              data = {
                ...data,
                dailyGift: { day: gift.day, streak: gift.streak },
                progress: {
                  ...data.progress,
                  coins: data.progress.coins + gift.coins,
                },
              };
              audio.play('coin');
              persist();
            }
            refresh();
          });
      }
    }

    async function begin(next: typeof data) {
      if (starting) return;
      starting = true;
      try {
        await selectGender(next.profile.gender);
      } catch {
        return;
      } finally {
        starting = false;
      }
      const now = Date.now();
      data = { ...next, baby: { ...next.baby, lastTickAt: now } };
      playing = true;
      needs = emptyNeeds;
      hiddenAt = null;
      fullSince = null;
      touches = emptyTouches;
      rewards = [];
      rewardedStroke = undefined;
      checkedSpeechStroke = undefined;
      lastTouchBubbleAt = -Infinity;
      stage!.dataset.phase = 'playing';
      lifecycle?.hide();
      playUi.hidden = false;
      persist();
      const requested = import.meta.env.DEV ? query.get('screen') : null;
      const entry =
        data.tutorial === 'milk'
          ? 'kitchen'
          : data.tutorial !== 'done'
            ? 'home'
            : requested
              ? screenKey(requested)
              : data.baby.asleep
                ? 'sleep'
                : 'home';
      lampTransition = null;
      syncLamp(false, data.baby.asleep, false);
      void navigate(entry);
      refresh();
    }

    function start(gender: BabyGender, name: string) {
      if (starting) return;
      const now = new Date();
      pendingBubble = pickLine(funLines.named, Math.random, lastBubbleLine);
      void begin(newGame(gender, name, now.getTime(), now.getTimezoneOffset()));
    }

    function end(final: typeof data, absent: boolean) {
      playing = false;
      audio.setScene(null);
      audio.setShower(false);
      fullSince = null;
      hiddenAt = null;
      pendingBubble = undefined;
      bubble.hide();
      for (const dialog of ui!.querySelectorAll<HTMLDialogElement>(
        'dialog[open]',
      ))
        dialog.close();
      playUi.hidden = true;
      hud?.reset();
      hygiene?.leave(false);
      rooms.particles.clear();
      stage!.dataset.phase = 'ended';
      const records = saveRecords(localStorage, final);
      clearSave(localStorage);
      lifecycle?.ended(records, absent, final.profile.name);
      refresh();
      void navigate('sleep');
    }

    function resume() {
      const now = Date.now();
      const loaded = load(localStorage, now);
      if (!loaded) {
        previewGender(preview.profile.gender);
        return lifecycle?.welcome(null);
      }
      if (loaded.absent || isGameOver(loaded.data.baby)) {
        end(loaded.data, loaded.absent);
      } else {
        void begin(greet(loaded.data, now, loaded.offlineHours));
      }
    }

    function coreTick() {
      if (!playing || document.hidden) return;
      const now = Date.now();
      if (!isGameOver(data.baby))
        data.baby = tick(data.baby, now, {
          offline: false,
          musicMobile: data.inventory.owned.music_mobile,
        });
      if (isGameOver(data.baby)) {
        end({ ...data, savedAt: now }, false);
        return;
      }
      const sleep = updateSleep(data, fullSince, performance.now());
      data = sleep.save;
      fullSince = sleep.fullSince;
      if (sleep.wake) syncLamp();
      if (sleep.wake || sleep.reward) persist();
      refresh();
      if (sleep.reward) feedback(sleep.reward);
      refreshNeeds();
    }

    function resumeVisible() {
      if (document.hidden) return;
      if (playing && hiddenAt !== null) {
        const now = Date.now();
        const loaded = resumeSaved(data, now);
        hiddenAt = null;
        if (loaded.absent || isGameOver(loaded.data.baby)) {
          end(loaded.data, loaded.absent);
        } else {
          data = {
            ...greet(loaded.data, now, loaded.offlineHours),
            baby: { ...loaded.data.baby, lastTickAt: now },
          };
          persist();
          refresh();
        }
      }
    }

    if (!reviewing) {
      window.addEventListener('pagehide', () => {
        if (playing) hygiene?.leave(true);
        markHidden();
      });
      window.addEventListener('pageshow', resumeVisible);
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) markHidden();
        else resumeVisible();
      });
      startAutosave(() => persist());
      if (
        startupSave &&
        (startupSave.absent || isGameOver(startupSave.data.baby))
      ) {
        end(startupSave.data, startupSave.absent);
      } else {
        stage!.dataset.phase = 'welcome';
        lifecycle?.welcome(startupSave?.data ?? null);
      }
    }

    function markHidden() {
      if (!playing || hiddenAt !== null) return;
      hiddenAt = Date.now();
      hygiene?.suspend();
      audio.setShower(false);
      refreshNeeds();
      fullSince = null;
    }

    window.addEventListener('keydown', (event) => {
      const direction = keyDirection(event.key);
      if (
        !playing ||
        ui.querySelector('dialog[open]') ||
        !direction ||
        event.altKey ||
        event.ctrlKey ||
        event.metaKey
      )
        return;
      event.preventDefault();
      go(adjacentScreen(desired, direction));
    });
    for (const collider of [
      ...rooms.roomColliders.values(),
      ...rooms.babyColliders.values(),
    ]) {
      input.registerTarget(collider);
    }
    input.subscribe((event) => {
      if (!playing || desired !== rooms.screen || desiredMode !== rooms.mode)
        return;
      lastGesture = event;
      const { gesture, target } = event;
      if (gesture.type === 'swipe') {
        const direction = swipeDirection(
          gesture.x - gesture.start.x,
          gesture.y - gesture.start.y,
          target,
        );
        if (direction) {
          go(adjacentScreen(desired, direction));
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
      if (data.baby.asleep && rooms.screen !== 'sleep') return;
      if (gesture.type === 'stroke-end') {
        baby.releasePet(gesture.t);
        return;
      }
      if (hygiene?.usingTool || props.busy) return;
      const zone =
        target && rooms.babyColliders.has(target) ? zoneOf(target) : null;
      if (zone && gesture.type === 'tap')
        vibrate(settingsConfig.touchVibrationMs);
      const stroking =
        gesture.type === 'stroke-start' || gesture.type === 'stroke-move';
      if (stroking && !canPet(zone)) baby.trackPetContact(gesture.t, false);
      if (zone && gesture.type === 'swipe' && !data.baby.asleep) {
        if (baby.react('wave_arms', gesture.t, { zone, point: event.point }))
          audio.play('touch');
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
      if (gesture.type === 'tap' && data.tutorial === 'touch') {
        advance('touch');
        refresh();
      }
      if (
        gesture.type === 'tap' ||
        (stroking && checkedSpeechStroke !== gesture.start.t)
      ) {
        if (stroking) checkedSpeechStroke = gesture.start.t;
        if (
          !data.baby.asleep &&
          !ui.querySelector('dialog[open]') &&
          gesture.t - lastTouchBubbleAt >= funLineConfig.touchCooldownMs &&
          Math.random() < funLineConfig.touchChance
        ) {
          lastTouchBubbleAt = gesture.t;
          showBubble(pickLine(funLines.touch, Math.random, lastBubbleLine));
        }
      }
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
      get baby() {
        return baby;
      },
      input,
      get reactionFx() {
        return reactionFx;
      },
      hygiene,
      props,
      navigate,
      refresh,
      setLamp,
      updateLampFace,
      feedback,
      coreTick,
      followTutorial: () => tutorial?.followBaby(),
    };
  })
  .catch((error: unknown) => {
    console.error(error);
    const message = document.createElement('p');
    message.setAttribute('role', 'alert');
    message.textContent = t('loadError');
    ui.append(message);
  });

let faceBlink: ReturnType<typeof sampleFaceBlink> | null = null;
startGameLoop(
  (deltaMs, timestamp) => {
    syncDpr();
    if (active && review) {
      review.update(deltaMs);
      active.rooms.faces?.set(forcedFace ?? 'neutral');
      renderer.render(active.rooms.scene, review.camera);
      active.rooms.faces?.preload();
    } else if (active) {
      const { rooms, baby, input, reactionFx, props, hygiene } = active;
      if (playing) input.advanceTime(timestamp);
      if (baby.petting) {
        const target = input.pointerTarget();
        baby.trackPetContact(
          timestamp,
          target !== null &&
            rooms.babyColliders.has(target) &&
            canPet(zoneOf(target)),
        );
      }
      const stats = playing ? data.baby : preview.baby;
      const transition = active.updateLampFace(timestamp);
      const asleep = stats.asleep && !transition;
      if (rooms.baby.scene.visible) {
        const finger =
          playing && !data.baby.asleep && !hygiene?.usingTool && !props.busy
            ? input.pointerWorldPoint(baby.gazeOrigin(gazeOrigin), gazePoint)
            : null;
        baby.update(
          deltaMs,
          timestamp,
          stats,
          finger ?? rooms.camera.getWorldPosition(gazePoint),
          finger !== null,
          asleep,
        );
        if (playing) {
          reactionFx.update(timestamp, deltaMs, asleep);
          active.followTutorial();
        }
      }
      if (playing) {
        props.update(timestamp);
        hygiene?.update(timestamp, deltaMs, data.baby.asleep);
        audio.setShower(hygiene?.showering ?? false);
      }
      if (rooms.faces) {
        faceBlink =
          asleep || transition
            ? null
            : sampleFaceBlink(faceBlink, timestamp, Math.random);
        rooms.faces.set(
          forcedFace ??
            chooseFace(
              {
                asleep,
                transition,
                reaction: baby.faceReaction,
                stats,
                eating: props.eating,
                blinking: (faceBlink?.weight ?? 0) > 0,
              },
              timestamp,
            ),
        );
      }
      rooms.update(deltaMs);
      rooms.particles.update(deltaMs);
      renderer.render(rooms.scene, rooms.camera);
      rooms.faces?.preload();
    } else {
      renderer.clear();
    }
    if (import.meta.env.DEV) frameCount++;
    updateDebug?.(deltaMs);
  },
  () => {
    active?.coreTick();
    if (import.meta.env.DEV) coreTickCount++;
  },
);
