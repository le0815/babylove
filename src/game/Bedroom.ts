import {
  Scene,
  PerspectiveCamera,
  Mesh,
  MathUtils,
  type WebGLRenderer,
} from 'three';
import {
  registerColliders,
  addTripoColliders,
  applyBakedMaterials,
  createLighting,
} from './roomScene';
import { CHARACTER } from '../config/character';
import { tripoContract } from '../config/assets';
import { RENDER } from '../config/render';
import { AssetLoader } from './assets/AssetLoader';
import { createContactShadow } from './fx/ContactShadow';
import { Particles } from './fx/Particles';
import { createSoftMaterials } from './materials';
import { attachTripoFingers } from './baby/TripoPose';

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
