import { addCareColliders } from './BabySurface';
import { trayConfig } from '../config/itemTray';
import type { Inventory } from '../core/inventory';
import {
  CatmullRomCurve3,
  MathUtils,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Scene,
  Object3D,
  SkinnedMesh,
  TubeGeometry,
  Vector3,
  type Texture,
  type WebGLRenderer,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { newbornItems, tripoContract } from '../config/assets';
import {
  changingView,
  screenConfig,
  screens,
  type ScreenKey,
  type BathMode,
} from '../config/screens';
import { RENDER } from '../config/render';
import { AssetLoader } from './assets/AssetLoader';
import { attachTripoFingers } from './baby/TripoPose';
import { createSoftMaterials } from './materials';
import {
  addTripoColliders,
  applyBakedMaterials,
  createLighting,
  registerColliders,
} from './roomScene';
import { createContactShadow } from './fx/ContactShadow';
import { Particles } from './fx/Particles';

export async function createRoomManager(
  renderer: WebGLRenderer,
  maxParticles: number,
  legacy: boolean,
) {
  const loader = new AssetLoader();
  const [baby, items] = await Promise.all([
    loader.load(legacy ? 'char_baby_boy_newborn' : tripoContract.key),
    loader.load(newbornItems.key),
  ]);
  const blanket = items.scene.getObjectByName('item_warm_blanket')!;
  const mobile = items.scene.getObjectByName('item_music_mobile')!;
  const spin = mobile.getObjectByName('spin')!;
  blanket.position.fromArray(trayConfig.blanket);
  blanket.scale.y = trayConfig.blanketThickness;
  mobile.scale.setScalar(trayConfig.mobileScale);
  mobile.position.fromArray(trayConfig.mobile);
  const mobileStand = new Mesh(
    new TubeGeometry(
      new CatmullRomCurve3([
        new Vector3(-0.3, 0.42, -0.31),
        new Vector3(-0.29, 0.54, -0.31),
        new Vector3(-0.22, 0.57, -0.3),
        mobile.position.clone(),
      ]),
      16,
      0.008,
      8,
    ),
    new MeshStandardMaterial({ color: 0xf5dac1, roughness: 0.8 }),
  );
  if (!legacy) addTripoColliders(baby.scene);
  const babyColliders = registerColliders(baby.scene);
  const careColliders = legacy
    ? babyColliders
    : addCareColliders(baby.scene, babyColliders);
  const materials = createSoftMaterials(
    renderer,
    legacy ? undefined : RENDER.materials.tripo,
  );
  materials.apply(baby.scene, 'character');
  if (!legacy)
    attachTripoFingers(baby.scene, (prop) =>
      materials.apply(prop, 'character'),
    );
  const maps = new Map<MeshStandardMaterial, Texture>();
  baby.scene.traverse((node) => {
    if (!(node instanceof SkinnedMesh)) return;
    for (const mat of [node.material].flat())
      if (mat instanceof MeshStandardMaterial && mat.map)
        maps.set(mat, mat.map);
  });
  const warned = new Set<string>();
  function warn(message: string) {
    if (import.meta.env.DEV && !warned.has(message)) {
      console.warn(message);
      warned.add(message);
    }
  }
  let closedMap: Texture | undefined;
  let texture: Promise<void> | undefined;
  let eyeDelayMs = 0;
  let sleepPose = false;
  function loadEyes() {
    texture ??= loader
      .loadTexture(screenConfig.closedEyes)
      .then((map) => {
        const open = maps.values().next().value;
        if (open) {
          map.flipY = open.flipY;
          map.colorSpace = open.colorSpace;
          map.wrapS = open.wrapS;
          map.wrapT = open.wrapT;
          map.magFilter = open.magFilter;
          map.minFilter = open.minFilter;
        }
        closedMap = map;
        if (sleepPose && !lampOn && eyeDelayMs <= 0) eyes(true);
      })
      .catch(() => {
        texture = undefined;
        warn(
          'Optional closed-eye texture unavailable: ' + screenConfig.closedEyes,
        );
      });
    return texture;
  }
  function eyes(shut: boolean) {
    for (const [mat, open] of maps)
      mat.map = shut && closedMap ? closedMap : open;
  }

  const particles = new Particles(maxParticles);
  function prepare(asset: GLTF, key: string) {
    const root = asset.scene;
    const camera = root.getObjectByName('cam_main');
    const anchor = root.getObjectByName('anchor_baby');
    if (!(camera instanceof PerspectiveCamera) || !anchor)
      throw new Error('Missing cam_main or anchor_baby');
    const colliders = registerColliders(root);
    const scene = new Scene();
    scene.add(root);
    const shade = root.getObjectByName('lamp_shade');
    const contrast = { value: 0 };
    const lampMix = { value: 1 };
    const bedroom = key === screenConfig.fallbackRoom;
    const sleep = key === screens.sleep.room;
    const baked = bedroom
      ? applyBakedMaterials(
          root,
          shade instanceof Mesh ? shade : undefined,
          contrast,
        )
      : [];
    const water = root.getObjectByName('tub_water');
    if (
      water instanceof Mesh &&
      water.material instanceof MeshStandardMaterial
    ) {
      // The water shares the atlas material with the opaque tub.
      const surface = water.material.clone();
      water.material = surface;
      surface.map = null;
      surface.color.set(screenConfig.water.color);
      surface.transparent = true;
      surface.opacity = screenConfig.water.opacity;
      surface.depthWrite = false;
    }
    if (!bedroom) materials.apply(root, 'room', sleep ? lampMix : undefined);
    const shadeMaterial =
      shade instanceof Mesh && shade.material instanceof MeshStandardMaterial
        ? shade.material
        : undefined;
    const emission = shadeMaterial?.emissiveIntensity ?? 0;
    const shadows = new Map<string, ReturnType<typeof createContactShadow>>();
    const lighting = createLighting(
      scene,
      root.getObjectByName('anchor_lamp') ??
        shade ??
        root.getObjectByName('hit_lamp'),
      (value, mix) => {
        lampMix.value = mix;
        if (shadeMaterial) shadeMaterial.emissiveIntensity = emission * mix;
        contrast.value = RENDER.materials.room.bakedDayContrast * value;
        materials.update(value);
        for (const shadow of shadows.values()) shadow.setDaylight(value);
        for (const { material, dayColor, nightColor } of baked)
          material.color.lerpColors(nightColor, dayColor, value);
      },
    );
    return { root, scene, camera, anchor, colliders, lighting, shadows };
  }
  const cache = new Map<string, Promise<ReturnType<typeof prepare>>>();
  function room(key: string) {
    let loaded = cache.get(key);
    if (!loaded) {
      loaded = loader
        .load(key)
        .then((asset) => prepare(asset, key))
        .catch((error: unknown) => {
          cache.delete(key);
          throw error;
        });
      cache.set(key, loaded);
    }
    return loaded;
  }
  let current: Awaited<ReturnType<typeof room>>;
  let camera: PerspectiveCamera;
  let screen: ScreenKey = 'home';
  let mode: BathMode = 'tub';
  let lampOn = true;
  let activeShadow: ReturnType<typeof createContactShadow>;
  function placeBaby(
    transform: Pick<typeof screens.sleep, 'offset' | 'rotation'>,
    scale: number,
  ) {
    baby.scene.position.fromArray(transform.offset);
    const [x, y, z] = transform.rotation;
    baby.scene.rotation.set(
      MathUtils.degToRad(x),
      MathUtils.degToRad(y),
      MathUtils.degToRad(z),
    );
    baby.scene.scale.setScalar(scale);
  }

  async function resolve(
    key: ScreenKey,
    bath: BathMode,
    review = false,
    signal?: AbortSignal,
    asleep = !lampOn,
  ) {
    const view =
      key === 'bathroom' && bath === 'changing' ? changingView : screens[key];
    let fallback =
      review || (legacy && key === 'home') || !loader.has(view.room);
    const loaded = fallback
      ? await room(screenConfig.fallbackRoom)
      : await room(view.room).catch(() => {
          fallback = true;
          return room(screenConfig.fallbackRoom);
        });
    if (fallback && !review && view.room !== screenConfig.fallbackRoom)
      warn(view.room + ' unavailable; using ' + screenConfig.fallbackRoom);
    const lying =
      key === 'sleep' || (key === 'bathroom' && bath === 'changing');
    const standing = !review && !legacy && key === 'home';
    if (standing && !loaded.root.getObjectByName(view.anchor)) {
      const floor = new Object3D();
      floor.name = view.anchor;
      floor.position.copy(loaded.anchor.position);
      floor.position.y = screenConfig.bedroomFloorY;
      loaded.root.add(floor);
    }
    const placement =
      fallback && !standing
        ? lying
          ? screenConfig.lying
          : screenConfig.seated
        : view;
    const node = loaded.root.getObjectByName(placement.camera);
    const anchor = loaded.root.getObjectByName(placement.anchor);
    if (!(node instanceof PerspectiveCamera))
      warn('Missing camera: ' + placement.camera);
    if (!anchor) warn('Missing anchor: ' + placement.anchor);
    if (key === 'sleep' && !legacy) {
      const preload = loadEyes();
      if (asleep && !closedMap && !signal?.aborted) {
        let timer: ReturnType<typeof setTimeout>;
        let cancel!: () => void;
        const deadline = new Promise<void>((resolve) => {
          cancel = resolve;
          timer = setTimeout(resolve, screenConfig.closedEyesWaitMs);
          signal?.addEventListener('abort', cancel, { once: true });
        });
        await Promise.race([preload, deadline]);
        clearTimeout(timer!);
        signal?.removeEventListener('abort', cancel);
      }
    }
    return (applyAsleep = asleep) => {
      lampOn = !applyAsleep;
      const requestedClip =
        key === 'sleep' && applyAsleep ? screens.sleep.asleepClip : view.clip;
      const clip =
        !review && baby.animations.some((c) => c.name === requestedClip)
          ? requestedClip
          : screenConfig.fallbackClip;
      if (clip !== requestedClip && !legacy && !review)
        warn(requestedClip + ' unavailable; using ' + clip);
      current = loaded;
      screen = key;
      mode = bath;
      camera = node instanceof PerspectiveCamera ? node : loaded.camera;
      const bouncer = loaded.root.getObjectByName('bouncer');
      if (bouncer) bouncer.visible = !fallback || !standing;
      const surface = anchor ?? loaded.anchor;
      surface.add(baby.scene);
      if (key === 'sleep') {
        surface.add(blanket, mobile);
        if (!fallback) surface.add(mobileStand);
      }

      const authored = clip !== screenConfig.fallbackClip;
      const transform = authored
        ? view
        : fallback || legacy
          ? placement
          : screenConfig.fallbackPose[view.clip];
      placeBaby(transform, authored ? view.scale : placement.scale);
      if (legacy && fallback) {
        baby.scene.position.set(0, 0, 0);
        baby.scene.rotation.set(0, 0, 0);
        baby.scene.scale.setScalar(1);
      }
      loaded.scene.add(particles.mesh);
      for (const shadow of loaded.shadows.values()) shadow.mesh.visible = false;
      let shadow = loaded.shadows.get(surface.name);
      if (!shadow) {
        const furniture =
          fallback && !standing
            ? loaded.root.getObjectByName(lying ? 'bassinet' : 'bouncer')
            : undefined;
        shadow = createContactShadow(
          lying && !fallback ? surface : baby.scene,
          surface,
          furniture
            ? {
                ...(lying ? screenConfig.bedShadow : screenConfig.seatShadow),
                mesh: furniture,
              }
            : undefined,
        );
        loaded.scene.add(shadow.mesh);
        loaded.shadows.set(surface.name, shadow);
      }
      shadow.update();
      activeShadow = shadow;
      shadow.mesh.visible = baby.scene.visible;
      const night = view.lighting === 'night';
      loaded.lighting.preset(
        night ? screenConfig.sleepDaylight : 1,
        !night || lampOn,
      );
      eyeDelayMs = 0;
      sleepPose = night && clip === screens.sleep.asleepClip;
      eyes(sleepPose && !lampOn);
      return {
        clip,
        restLegs:
          !review &&
          clip === screenConfig.fallbackClip &&
          (key === 'home' || lying),
      };
    };
  }
  return {
    baby,
    itemModels: items.scene,
    showBaby(visible: boolean) {
      baby.scene.visible = activeShadow.mesh.visible = visible;
    },
    showOwned(inventory: Inventory) {
      blanket.visible = screen === 'sleep' && !!inventory.owned.warm_blanket;
      mobile.visible = screen === 'sleep' && !!inventory.owned.music_mobile;
      mobileStand.visible = mobile.visible;
    },
    babyColliders,
    careColliders,
    particles,
    resolve,
    get scene() {
      return current.scene;
    },
    get camera() {
      return camera;
    },
    get roomColliders() {
      return current.colliders;
    },
    get lighting() {
      return current.lighting;
    },
    get screen() {
      return screen;
    },
    get mode() {
      return mode;
    },
    get asleep() {
      return screen === 'sleep' && !lampOn;
    },
    toggleLamp() {
      if (screen !== 'sleep') return;
      lampOn = !lampOn;
      current.lighting.toggle();
      eyeDelayMs = screenConfig.sleepBlendMs / 2;
      const target = lampOn ? screens.sleep.clip : screens.sleep.asleepClip;
      const available =
        !legacy && baby.animations.some((clip) => clip.name === target);
      sleepPose = !lampOn && available;
      if (available) placeBaby(screens.sleep, screens.sleep.scale);
      return target;
    },
    update(deltaMs: number) {
      current.lighting.update(deltaMs);
      if (mobile.visible && screen === 'sleep')
        spin.rotation.y += deltaMs * trayConfig.spinRadPerMs;
      if (eyeDelayMs > 0) {
        eyeDelayMs -= deltaMs;
        if (eyeDelayMs <= 0) eyes(sleepPose && !lampOn);
      }
    },
  };
}
