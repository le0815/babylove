import {
  Color,
  DataTexture,
  DirectionalLight,
  HemisphereLight,
  Mesh,
  MeshStandardMaterial,
  MeshToonMaterial,
  NearestFilter,
  PerspectiveCamera,
  PointLight,
  RedFormat,
  Scene,
  Vector3,
  MathUtils,
} from 'three';
import type { Object3D } from 'three';
import { RENDER } from '../config/render';
import { AssetLoader } from './assets/AssetLoader';

function registerColliders(root: Object3D) {
  const colliders = new Map<string, Mesh>();
  root.traverse((node) => {
    if (!(node instanceof Mesh) || !node.name.startsWith('hit_')) return;
    node.visible = false;
    colliders.set(node.name, node);
  });
  return colliders;
}

function applyToonMaterials(scene: Scene) {
  const gradient = new DataTexture(
    Uint8Array.from(RENDER.toonGradient),
    RENDER.toonGradient.length,
    1,
    RedFormat,
  );
  gradient.minFilter = gradient.magFilter = NearestFilter;
  gradient.needsUpdate = true;
  const materials = new Map<MeshStandardMaterial, MeshToonMaterial>();
  scene.traverse((node) => {
    if (!(node instanceof Mesh) || !node.visible) return;
    const convert = (source: MeshStandardMaterial) => {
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
        source.dispose();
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

function createLighting(scene: Scene, shade: Mesh, glow: MeshToonMaterial) {
  const {
    day,
    night,
    keyPosition,
    lampColor,
    glowColor,
    lampRange,
    transitionMs,
  } = RENDER.lighting;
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
  glow.emissive.setHex(glowColor);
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
    glow.emissiveIntensity = MathUtils.lerp(night.glow, day.glow, daylight);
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

  const camera = room.scene.getObjectByName('cam_main');
  const anchor = room.scene.getObjectByName('anchor_baby');
  const shade = room.scene.getObjectByName('lamp_shade');
  if (
    !(camera instanceof PerspectiveCamera) ||
    !anchor ||
    !(shade instanceof Mesh)
  )
    throw new Error('Bedroom requires cam_main, anchor_baby, and lamp_shade');

  const scene = new Scene();
  scene.add(room.scene, baby.scene);
  anchor.updateWorldMatrix(true, false);
  anchor.matrixWorld.decompose(
    baby.scene.position,
    baby.scene.quaternion,
    baby.scene.scale,
  );

  const roomColliders = registerColliders(room.scene);
  const babyColliders = registerColliders(baby.scene);
  const lampCollider = roomColliders.get('hit_lamp');
  if (!lampCollider) throw new Error('Bedroom requires hit_lamp');
  // The blockout export applied the lamp translation twice to its collider.
  lampCollider.position.copy(shade.position);

  const correction = new Vector3(...RENDER.babyColliderCorrection);
  for (const name of ['hit_chest', 'hit_belly', 'hit_cheek_L', 'hit_cheek_R']) {
    const collider = babyColliders.get(name);
    if (!collider?.parent) continue;
    const center = baby.scene.worldToLocal(
      collider.getWorldPosition(new Vector3()),
    );
    center.add(correction);
    collider.position.copy(
      collider.parent.worldToLocal(baby.scene.localToWorld(center)),
    );
  }

  applyToonMaterials(scene);
  if (!(shade.material instanceof MeshToonMaterial))
    throw new Error('Bedroom requires a toon lamp shade material');

  return {
    scene,
    camera,
    baby,
    roomColliders,
    babyColliders,
    lighting: createLighting(scene, shade, shade.material),
  };
}
