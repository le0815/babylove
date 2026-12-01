import {
  Color,
  DataTexture,
  DirectionalLight,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  MeshToonMaterial,
  NearestFilter,
  PerspectiveCamera,
  PointLight,
  RedFormat,
  Scene,
  MathUtils,
} from 'three';
import type { Object3D } from 'three';
import { RENDER } from '../config/render';
import { AssetLoader } from './assets/AssetLoader';
import { createContactShadow, createSleepParticles } from './bedroomEffects';

function registerColliders(root: Object3D) {
  const colliders = new Map<string, Mesh>();
  root.traverse((node) => {
    if (!(node instanceof Mesh) || !node.name.startsWith('hit_')) return;
    node.visible = false;
    colliders.set(node.name, node);
  });
  return colliders;
}

function applyToonMaterials(baby: Object3D) {
  const gradient = new DataTexture(
    Uint8Array.from(RENDER.toonGradient),
    RENDER.toonGradient.length,
    1,
    RedFormat,
  );
  gradient.minFilter = gradient.magFilter = NearestFilter;
  gradient.needsUpdate = true;
  const materials = new Map<MeshStandardMaterial, MeshToonMaterial>();
  baby.traverse((node) => {
    if (!(node instanceof Mesh) || !node.visible) return;
    const convert = (source: MeshStandardMaterial) => {
      if (source.name === 'baby_eye') return source;
      let toon = materials.get(source);
      if (!toon) {
        toon = new MeshToonMaterial({
          name: source.name,
          color: source.color,
          map: source.map,
          side: source.side,
          vertexColors: source.vertexColors,
          gradientMap: gradient,
        });
        materials.set(source, toon);
      }
      return toon;
    };
    if (node.material instanceof MeshStandardMaterial)
      node.material = convert(node.material);
    else if (Array.isArray(node.material))
      node.material = node.material.map((material) =>
        material instanceof MeshStandardMaterial ? convert(material) : material,
      );
  });
}

function applyBakedMaterials(room: Object3D, shade: Mesh) {
  const materials = new Map<MeshStandardMaterial, MeshBasicMaterial>();
  room.traverse((node) => {
    if (!(node instanceof Mesh) || !node.visible) return;
    const convert = (source: MeshStandardMaterial) => {
      let material = materials.get(source);
      if (!material) {
        material = new MeshBasicMaterial({
          name: source.name,
          color: source.color,
          map: source.map,
          side: source.side,
          vertexColors: source.vertexColors,
          transparent: source.transparent,
          opacity: source.opacity,
          alphaTest: source.alphaTest,
          depthWrite: source.depthWrite,
        });
        materials.set(source, material);
      }
      return material;
    };
    if (node.material instanceof MeshStandardMaterial)
      node.material = convert(node.material);
    else if (Array.isArray(node.material))
      node.material = node.material.map((material) =>
        material instanceof MeshStandardMaterial ? convert(material) : material,
      );
  });
  return [...materials.values()].map((material) => ({
    material,
    dayColor: material.color.clone(),
    nightColor: material.color
      .clone()
      .multiply(new Color(material === shade.material ? 0x6a5e74 : 0x929ac8)),
  }));
}

function createLighting(
  scene: Scene,
  shade: Mesh,
  bakedMaterials: ReturnType<typeof applyBakedMaterials>,
) {
  const { day, night, keyPosition, lampColor, lampRange, transitionMs } =
    RENDER.lighting;
  const sky = new HemisphereLight();
  const key = new DirectionalLight();
  const point = new PointLight(lampColor, day.lamp, lampRange);
  const daytime = {
    sky: new Color(day.sky),
    ground: new Color(day.ground),
    key: new Color(day.keyColor),
  };
  const nighttime = {
    sky: new Color(night.sky),
    ground: new Color(night.ground),
    key: new Color(night.keyColor),
  };

  key.position.set(...keyPosition);
  shade.getWorldPosition(point.position);
  scene.add(sky, key, point);

  let lampOn = true;
  let daylight = 1;
  function update(deltaMs: number) {
    daylight = MathUtils.clamp(
      daylight + ((lampOn ? 1 : -1) * deltaMs) / transitionMs,
      0,
      1,
    );
    sky.color.lerpColors(nighttime.sky, daytime.sky, daylight);
    sky.groundColor.lerpColors(nighttime.ground, daytime.ground, daylight);
    key.color.lerpColors(nighttime.key, daytime.key, daylight);
    sky.intensity = MathUtils.lerp(night.hemisphere, day.hemisphere, daylight);
    key.intensity = MathUtils.lerp(night.key, day.key, daylight);
    point.intensity = MathUtils.lerp(night.lamp, day.lamp, daylight);
    for (const { material, dayColor, nightColor } of bakedMaterials)
      material.color.lerpColors(nightColor, dayColor, daylight);
  }
  update(0);
  return {
    get lampOn() {
      return lampOn;
    },
    toggle() {
      lampOn = !lampOn;
    },
    update,
  };
}

export async function loadBedroom() {
  const loader = new AssetLoader();
  await loader.preload();
  const [room, baby] = await Promise.all([
    loader.load('room_bedroom'),
    loader.load('char_baby_boy_newborn'),
  ]);

  const mainCamera = room.scene.getObjectByName('cam_main');
  const sleepCamera = room.scene.getObjectByName('cam_sleep');
  const seat = room.scene.getObjectByName('anchor_baby');
  const mattress = room.scene.getObjectByName('anchor_bassinet');
  const shade = room.scene.getObjectByName('lamp_shade');
  const bouncer = room.scene.getObjectByName('bouncer');
  const bassinet = room.scene.getObjectByName('bassinet');
  if (
    !(mainCamera instanceof PerspectiveCamera) ||
    !(sleepCamera instanceof PerspectiveCamera) ||
    !seat ||
    !mattress ||
    !(shade instanceof Mesh)
  )
    throw new Error(
      'Bedroom requires both cameras, baby anchors, and lamp_shade',
    );

  const scene = new Scene();
  scene.add(room.scene, baby.scene);
  const roomColliders = registerColliders(room.scene);
  const babyColliders = registerColliders(baby.scene);
  if (!roomColliders.has('hit_lamp'))
    throw new Error('Bedroom requires hit_lamp');
  const lighting = createLighting(
    scene,
    shade,
    applyBakedMaterials(room.scene, shade),
  );
  applyToonMaterials(baby.scene);

  const seatShadow = createContactShadow(seat, bouncer, 0.13, 0.17, 0.03, 0.42);
  const bedShadow = createContactShadow(
    mattress,
    bassinet,
    0.17,
    0.27,
    0.04,
    0.35,
  );
  seatShadow.name = 'contact_shadow_bouncer';
  bedShadow.name = 'contact_shadow_bassinet';
  const particles = createSleepParticles();
  const head = baby.scene.getObjectByName('head');
  scene.add(seatShadow, bedShadow, particles.group);

  const anchors = { seat, mattress };
  let asleep = false;
  function placeBaby(sleeping: boolean) {
    asleep = sleeping;
    // Each clip already includes the root offset for its furniture.
    const anchor = sleeping ? anchors.mattress : anchors.seat;
    anchor.updateWorldMatrix(true, false);
    anchor.matrixWorld.decompose(
      baby.scene.position,
      baby.scene.quaternion,
      baby.scene.scale,
    );
    seatShadow.visible = !sleeping;
    bedShadow.visible = sleeping;
    particles.group.visible = sleeping;
    particles.reset();
  }
  placeBaby(false);

  return {
    scene,
    get camera() {
      return asleep ? sleepCamera : mainCamera;
    },
    get asleep() {
      return asleep;
    },
    baby,
    roomColliders,
    babyColliders,
    lighting,
    placeBaby,
    updateEffects(deltaMs: number) {
      if (asleep) {
        if (head) head.getWorldPosition(particles.group.position);
        else particles.group.position.copy(baby.scene.position);
        particles.update(deltaMs);
      }
    },
  };
}
