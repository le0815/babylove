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
  TubeGeometry,
  Vector3,
  type WebGLRenderer,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import {
  newbornItems,
  selectBabyConfig,
  type BabyGender,
} from '../config/assets';
import type { ClipSet } from '../config/clipSets';
import type { ReactionPose } from '../config/reactionClips';
import {
  changingView,
  screenConfig,
  screens,
  type ScreenKey,
  type BathMode,
} from '../config/screens';
import { RENDER } from '../config/render';
import { AssetLoader } from './assets/AssetLoader';
import { prepareBabyModel } from './baby/BabyModel';
import { MeshyClips } from './baby/MeshyClips';
import { createSoftMaterials } from './materials';
import {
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
  clipSet: ClipSet = 'false',
  gender: BabyGender = 'boy',
) {
  const loader = new AssetLoader();
  const materials = createSoftMaterials(
    renderer,
    legacy ? undefined : RENDER.materials.tripo,
  );
  const boyClips = new MeshyClips(clipSet, loader);
  const defaultClips = new MeshyClips('false', loader);
  const warned = new Set<string>();
  function warn(message: string) {
    if (import.meta.env.DEV && !warned.has(message)) {
      console.warn(message);
      warned.add(message);
    }
  }

  type Model = ReturnType<typeof prepareBabyModel> & { key: string };
  let girlUnavailable = false;
  async function loadBaby(gender: BabyGender, current?: Model): Promise<Model> {
    const config = selectBabyConfig(gender, clipSet, legacy);
    if (current?.key === config.key) return current;
    if (!legacy && gender === 'girl') {
      if (!girlUnavailable) {
        try {
          if (loader.has(config.key)) return await loadModel(config);
        } catch {
          // The optional model may be listed before its file is available.
        }
        girlUnavailable = true;
        warn(
          config.key +
            ' unavailable; using ' +
            selectBabyConfig('boy', clipSet).key,
        );
      }
      return loadBaby('boy', current);
    }
    return loadModel(config);
  }
  async function loadModel({
    key,
    faces,
  }: ReturnType<typeof selectBabyConfig>) {
    const asset = await loader.load(key, 'owned');
    return {
      key,
      ...prepareBabyModel(asset, faces, loader, renderer, materials),
    };
  }
  function clipsFor(gender: BabyGender) {
    return selectBabyConfig(gender, clipSet, legacy).clipSet === 'false'
      ? defaultClips
      : boyClips;
  }

  const [initialModel, items] = await Promise.all([
    loadBaby(gender),
    loader.load(newbornItems.key),
  ]);
  let model = initialModel;
  let meshy = clipsFor(gender);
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
  let applyView: (asleep?: boolean) => {
    clip: string;
    reactionPose: ReactionPose;
    restLegs: boolean;
  };
  let activeShadow: ReturnType<typeof createContactShadow>;
  function placeBaby(
    transform: Pick<typeof screens.sleep, 'offset' | 'rotation'>,
    scale: number,
  ) {
    model.asset.scene.position.fromArray(transform.offset);
    const [x, y, z] = transform.rotation;
    model.asset.scene.rotation.set(
      MathUtils.degToRad(x),
      MathUtils.degToRad(y),
      MathUtils.degToRad(z),
    );
    model.asset.scene.scale.setScalar(scale);
  }

  async function resolve(key: ScreenKey, bath: BathMode, review = false) {
    const view =
      key === 'bathroom' && bath === 'changing' ? changingView : screens[key];
    let fallback =
      review || (legacy && key === 'home') || !loader.has(view.room);
    const [loaded] = await Promise.all([
      fallback
        ? room(screenConfig.fallbackRoom)
        : room(view.room).catch(() => {
            fallback = true;
            return room(screenConfig.fallbackRoom);
          }),
      review ? undefined : meshy.prepare(key === 'sleep'),
    ]);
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
    return function apply(applyAsleep = !lampOn) {
      applyView = apply;
      lampOn = !applyAsleep;
      const requestedClip =
        key === 'sleep' && applyAsleep ? screens.sleep.asleepClip : view.clip;
      const clip =
        !review &&
        (meshy.idlePool(requestedClip) ||
          model.asset.animations.some((c) => c.name === requestedClip))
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
      surface.add(model.asset.scene);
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
        model.asset.scene.position.set(0, 0, 0);
        model.asset.scene.rotation.set(0, 0, 0);
        model.asset.scene.scale.setScalar(1);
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
          lying && !fallback ? surface : model.asset.scene,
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
      shadow.update(lying && !fallback ? surface : model.asset.scene);
      activeShadow = shadow;
      shadow.mesh.visible = model.asset.scene.visible;
      const night = view.lighting === 'night';
      loaded.lighting.preset(
        night ? screenConfig.sleepDaylight : 1,
        !night || lampOn,
      );
      return {
        clip,
        reactionPose: view.reactionPose,
        restLegs:
          !review &&
          clip === screenConfig.fallbackClip &&
          (key === 'home' || lying),
      };
    };
  }
  return {
    get baby() {
      return model.asset;
    },
    get babyModel() {
      return model.key;
    },
    get meshy() {
      return meshy;
    },
    get faces() {
      return model.faces;
    },
    async selectBaby(
      gender: BabyGender,
      isCurrent: () => boolean,
      beforeReplace: () => void,
    ) {
      const next = await loadBaby(gender, model);
      const clips = clipsFor(gender);
      if (next === model && clips === meshy) return;
      await clips.prepare(screen === 'sleep');
      if (!isCurrent()) {
        if (next !== model) next.dispose();
        return;
      }
      if (next !== model) {
        beforeReplace();
        next.asset.scene.visible = model.asset.scene.visible;
        model.dispose();
        model = next;
      }
      meshy = clips;
      return applyView();
    },
    itemModels: items.scene,
    showBaby(visible: boolean) {
      model.asset.scene.visible = activeShadow.mesh.visible = visible;
    },
    showOwned(inventory: Inventory) {
      blanket.visible = screen === 'sleep' && !!inventory.owned.warm_blanket;
      mobile.visible = screen === 'sleep' && !!inventory.owned.music_mobile;
      mobileStand.visible = mobile.visible;
    },
    get babyColliders() {
      return model.colliders;
    },
    get careColliders() {
      return model.careColliders;
    },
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
      const target = lampOn ? screens.sleep.clip : screens.sleep.asleepClip;
      const available =
        !legacy &&
        (meshy.idlePool(target) ||
          model.asset.animations.some((clip) => clip.name === target));
      if (available) placeBaby(screens.sleep, screens.sleep.scale);
      return target;
    },
    update(deltaMs: number) {
      current.lighting.update(deltaMs);
      if (mobile.visible && screen === 'sleep')
        spin.rotation.y += deltaMs * trayConfig.spinRadPerMs;
    },
  };
}
