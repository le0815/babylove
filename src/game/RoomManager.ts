import {
  MathUtils,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Scene,
  Object3D,
  SkinnedMesh,
  type Texture,
  type WebGLRenderer,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { tripoContract } from '../config/assets';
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
  const baby = await loader.load(
    legacy ? 'char_baby_boy_newborn' : tripoContract.key,
  );
  if (!legacy) addTripoColliders(baby.scene);
  const babyColliders = registerColliders(baby.scene);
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
  let texture: Promise<Texture | undefined> | undefined;
  let closed = false;
  function eyes(shut: boolean) {
    closed = shut;
    if (!shut) {
      for (const [mat, open] of maps) mat.map = open;
      return;
    }
    if (legacy) return;
    texture ??= loader.loadTexture(screenConfig.closedEyes).catch(() => {
      warn(
        'Optional closed-eye texture unavailable: ' + screenConfig.closedEyes,
      );
      return undefined;
    });
    void texture.then((map) => {
      if (closed && map) for (const mat of maps.keys()) mat.map = map;
    });
  }

  const particles = new Particles(maxParticles);
  function prepare(asset: GLTF) {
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
    const baked = applyBakedMaterials(
      root,
      shade instanceof Mesh ? shade : undefined,
      contrast,
    );
    const shadows = new Map<string, ReturnType<typeof createContactShadow>>();
    const lighting = createLighting(
      scene,
      shade ?? root.getObjectByName('hit_lamp'),
      (value) => {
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
        .then(prepare)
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
  async function resolve(key: ScreenKey, bath: BathMode, review = false) {
    const view =
      key === 'bathroom' && bath === 'changing' ? changingView : screens[key];
    let fallback = review || !loader.has(view.room);
    const loaded = fallback
      ? await room(screenConfig.fallbackRoom)
      : await room(view.room).catch(() => {
          fallback = true;
          return room(screenConfig.fallbackRoom);
        });
    if (fallback && !review)
      warn(view.room + ' unavailable; using ' + screenConfig.fallbackRoom);
    const lying =
      key === 'sleep' || (key === 'bathroom' && bath === 'changing');
    const standing = fallback && !review && !legacy && key === 'home';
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
    const clip =
      !review && baby.animations.some((c) => c.name === view.clip)
        ? view.clip
        : screenConfig.fallbackClip;
    if (clip !== view.clip && !legacy && !review)
      warn(view.clip + ' unavailable; using ' + clip);
    return () => {
      current = loaded;
      screen = key;
      mode = bath;
      camera = node instanceof PerspectiveCamera ? node : loaded.camera;
      const bouncer = loaded.root.getObjectByName('bouncer');
      if (fallback && bouncer) bouncer.visible = !standing;
      const surface = anchor ?? loaded.anchor;
      surface.add(baby.scene);
      baby.scene.position.fromArray(placement.offset);
      const authoredLie =
        fallback && lying && clip !== screenConfig.fallbackClip;
      const [x, y, z] = authoredLie ? view.rotation : placement.rotation;
      const missingLie =
        !fallback && lying && clip === screenConfig.fallbackClip;
      const pitch = missingLie ? x + screenConfig.lying.rotation[0] : x;
      if (authoredLie) baby.scene.position.fromArray(view.offset);
      baby.scene.rotation.set(
        MathUtils.degToRad(pitch),
        MathUtils.degToRad(y),
        MathUtils.degToRad(z),
      );
      baby.scene.scale.setScalar(placement.scale);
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
          baby.scene,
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
      shadow.mesh.visible = true;
      const night = view.lighting === 'night';
      loaded.lighting.preset(
        night ? screenConfig.sleepDaylight : 1,
        !night || lampOn,
      );
      eyes(night && !lampOn);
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
    babyColliders,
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
      eyes(!lampOn);
    },
  };
}
