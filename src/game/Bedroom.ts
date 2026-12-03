import {
  Color,
  DirectionalLight,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  PerspectiveCamera,
  PointLight,
  Scene,
  SphereGeometry,
  Vector3,
  MathUtils,
} from 'three';
import type { Object3D, WebGLRenderer } from 'three';
import { CHARACTER } from '../config/character';
import { tripoRig } from '../config/rigTripo';
import { tripoContract } from '../config/assets';
import { RENDER } from '../config/render';
import { AssetLoader } from './assets/AssetLoader';
import { createContactShadow } from './fx/ContactShadow';
import { Particles } from './fx/Particles';
import { createSoftMaterials } from './materials';
import { attachTripoFingers } from './baby/TripoPose';

function registerColliders(root: Object3D) {
  const colliders = new Map<string, Mesh>();
  root.traverse((node) => {
    if (!(node instanceof Mesh) || !node.name.startsWith('hit_')) return;
    node.visible = false;
    colliders.set(node.name, node);
  });
  return colliders;
}

// The imported rig has no hit proxies. Attach them in bind space so taps
// follow the head, feet and individual palms as the pose changes.
function addTripoColliders(root: Object3D) {
  const geometry = new SphereGeometry(1, 8, 6);
  const material = new MeshBasicMaterial();
  const attach = (
    zone: string,
    role: string,
    radius: number,
    offset = new Vector3(),
  ) => {
    const joint = root.getObjectByName(tripoRig[role])!;
    const proxy = new Mesh(geometry, material);
    proxy.name = 'hit_' + zone;
    proxy.position.copy(
      joint.worldToLocal(joint.getWorldPosition(new Vector3()).add(offset)),
    );
    proxy.scale.setScalar(radius);
    proxy.visible = false;
    joint.add(proxy);
  };
  attach('head', 'head', 0.092, new Vector3(0, 0.1, 0.015));
  attach('belly', 'waist', 0.061, new Vector3(0, 0.015, 0.026));
  attach('chest', 'chest', 0.052, new Vector3(0, 0, 0.022));
  for (const side of ['L', 'R']) {
    attach('hand_' + side, 'finger_middle1_' + side, 0.024);
    attach('foot_' + side, 'foot_' + side, 0.027);
    attach(
      'cheek_' + side,
      'head',
      0.033,
      new Vector3(side === 'L' ? 0.053 : -0.053, 0.061, 0.083),
    );
  }
}

function applyBakedMaterials(
  room: Object3D,
  shade: Mesh,
  contrast: { value: number },
) {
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
        material.onBeforeCompile = (shader) => {
          shader.uniforms.bakedContrast = contrast;
          shader.uniforms.bakedContrastPivot = {
            value: RENDER.materials.room.bakedContrastPivot,
          };
          shader.fragmentShader =
            `uniform float bakedContrast, bakedContrastPivot;\n${shader.fragmentShader}`.replace(
              '#include <opaque_fragment>',
              `float bakedLuma = dot(outgoingLight, vec3(0.2126, 0.7152, 0.0722));
               outgoingLight *= 1.0 + bakedContrast * (bakedLuma - bakedContrastPivot);
               #include <opaque_fragment>`,
            );
        };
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
  const { roomMultiplier, shadeMultiplier } = RENDER.lighting.night;
  const roomTint = new Color(roomMultiplier);
  const shadeTint = new Color(shadeMultiplier);
  return [...materials.values()].map((material) => ({
    material,
    dayColor: material.color.clone(),
    nightColor: material.color
      .clone()
      .multiply(material === shade.material ? shadeTint : roomTint),
  }));
}

function createLighting(
  scene: Scene,
  shade: Mesh,
  updateMaterials: (daylight: number) => void,
) {
  const {
    day,
    night,
    keyPosition,
    fillPosition,
    lampColor,
    lampRange,
    transitionMs,
  } = RENDER.lighting;
  const sky = new HemisphereLight();
  const key = new DirectionalLight();
  const fill = new DirectionalLight();
  const point = new PointLight(lampColor, day.lamp, lampRange);
  const lampDayColor = point.color.clone();
  const lampBounceColor = new Color(night.lampBounceColor);
  const daytime = {
    sky: new Color(day.sky),
    ground: new Color(day.ground),
    key: new Color(day.keyColor),
    fill: new Color(day.fillColor),
  };
  const nighttime = {
    sky: new Color(night.characterSky),
    ground: new Color(night.characterGround),
    key: new Color(night.characterKey),
    fill: new Color(night.characterFill),
  };

  key.position.set(...keyPosition);
  fill.position.set(...fillPosition);
  shade.getWorldPosition(point.position);
  scene.add(sky, key, fill, point);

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
    fill.color.lerpColors(nighttime.fill, daytime.fill, daylight);
    // The room's baked materials ignore these lights and have their own night tint.
    const brightness = MathUtils.lerp(night.characterBrightness, 1, daylight);
    fill.intensity = day.fill * brightness;
    sky.intensity = day.hemisphere * brightness;
    key.intensity = day.key * brightness;
    point.color.lerpColors(lampBounceColor, lampDayColor, daylight);
    point.intensity = MathUtils.lerp(night.lampBounce, day.lamp, daylight);
    updateMaterials(daylight);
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

export async function loadBedroom(
  renderer: WebGLRenderer,
  maxParticles: number,
  legacy = false,
) {
  const loader = new AssetLoader();
  await loader.preload();
  const [room, baby] = await Promise.all([
    loader.load('room_bedroom'),
    loader.load(legacy ? 'char_baby_boy_newborn' : tripoContract.key),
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
  if (!legacy) addTripoColliders(baby.scene);
  const babyColliders = registerColliders(baby.scene);
  if (!roomColliders.has('hit_lamp'))
    throw new Error('Bedroom requires hit_lamp');
  const roomContrast = {
    value: RENDER.materials.room.bakedDayContrast as number,
  };
  const bakedMaterials = applyBakedMaterials(room.scene, shade, roomContrast);
  const softMaterials = createSoftMaterials(
    renderer,
    legacy ? undefined : RENDER.materials.tripo,
  );
  softMaterials.apply(baby.scene, 'character');
  if (!legacy)
    attachTripoFingers(baby.scene, (prop) =>
      softMaterials.apply(prop, 'character'),
    );

  const seatShadow = createContactShadow(baby.scene, seat, {
    mesh: bouncer,
    radiusX: 0.13,
    radiusZ: 0.17,
    offsetZ: 0.03,
    opacity: 0.42,
  });
  const bedShadow = createContactShadow(baby.scene, mattress, {
    mesh: bassinet,
    radiusX: 0.17,
    radiusZ: 0.27,
    offsetZ: 0.04,
    opacity: 0.35,
  });
  seatShadow.mesh.name = 'contact_shadow_bouncer';
  bedShadow.mesh.name = 'contact_shadow_bassinet';
  const particles = new Particles(maxParticles);
  scene.add(seatShadow.mesh, bedShadow.mesh, particles.mesh);

  const lighting = createLighting(scene, shade, (daylight) => {
    roomContrast.value = RENDER.materials.room.bakedDayContrast * daylight;
    softMaterials.update(daylight);
    seatShadow.setDaylight(daylight);
    bedShadow.setDaylight(daylight);
    for (const { material, dayColor, nightColor } of bakedMaterials)
      material.color.lerpColors(nightColor, dayColor, daylight);
  });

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
    if (!legacy) {
      baby.scene.scale.multiplyScalar(
        sleeping ? CHARACTER.tripo.sleepScale : CHARACTER.tripo.seatScale,
      );
      if (sleeping) {
        baby.scene.position.y += CHARACTER.tripo.sleepLift;
        baby.scene.position.z += CHARACTER.tripo.sleepCenter;
        baby.scene.rotateX(MathUtils.degToRad(CHARACTER.tripo.sleepPitch));
      } else {
        baby.scene.position.y += CHARACTER.tripo.seatOffset;
        baby.scene.position.z += CHARACTER.tripo.seatDepth;
        baby.scene.rotateX(MathUtils.degToRad(CHARACTER.tripo.seatPitch));
      }
    }
    seatShadow.mesh.visible = !sleeping;
    bedShadow.mesh.visible = sleeping;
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
    particles,
  };
}
