import { readFile } from 'node:fs/promises';
import { expect, test, vi } from 'vitest';
import {
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  MeshToonMaterial,
  Raycaster,
  Vector2,
  Vector3,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { AssetLoader } from '../../src/game/assets/AssetLoader';
import { BabyController } from '../../src/game/baby/BabyController';
import { loadBedroom } from '../../src/game/Bedroom';

test('decodes and exercises both newborn views', async () => {
  vi.stubGlobal('self', globalThis);
  vi.stubGlobal('createImageBitmap', async () => ({ width: 64, height: 64 }));
  vi.stubGlobal('document', {
    createElement: () => ({
      getContext: () => ({
        fillRect() {},
        fillText() {},
        createRadialGradient: () => ({ addColorStop() {} }),
      }),
    }),
  });
  try {
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    vi.spyOn(AssetLoader.prototype, 'preload').mockResolvedValue([]);
    vi.spyOn(AssetLoader.prototype, 'load').mockImplementation(async (key) => {
      const bytes = await readFile(
        new URL(`../../public/assets/3d/${key}.glb`, import.meta.url),
      );
      return loader.parseAsync(Uint8Array.from(bytes).buffer, '');
    });
    const room = await loadBedroom();
    const baby = new BabyController(room.baby, 0);
    const scene = room.baby.scene;
    const face = scene.getObjectByName('char_baby_boy_newborn_body') as Mesh;
    const eye = scene.getObjectByName('char_baby_boy_newborn_eye_L') as Mesh;
    const shade = room.scene.getObjectByName('lamp_shade') as Mesh;
    const root = scene.getObjectByName('root')!;
    const head = scene.getObjectByName('head')!;
    const weight = (name: string) =>
      face.morphTargetInfluences![face.morphTargetDictionary![name]];
    expect(face.material).toBeInstanceOf(MeshToonMaterial);
    expect(eye.material).toBeInstanceOf(MeshStandardMaterial);
    expect(shade.material).toBeInstanceOf(MeshBasicMaterial);
    const dayColor = (shade.material as MeshBasicMaterial).color.clone();
    const project = (name: string) => {
      room.camera.aspect = 9 / 16;
      room.camera.updateProjectionMatrix();
      room.scene.updateMatrixWorld(true);
      return room.scene
        .getObjectByName(name)!
        .getWorldPosition(new Vector3())
        .project(room.camera);
    };
    const targetAt = (name: string) => {
      const point = project(name);
      expect(Math.abs(point.x)).toBeLessThan(1);
      expect(Math.abs(point.y)).toBeLessThan(1);
      const ray = new Raycaster();
      ray.setFromCamera(new Vector2(point.x, point.y), room.camera);
      return ray.intersectObjects(
        [...room.roomColliders.values(), ...room.babyColliders.values()],
        false,
      )[0]?.object.name;
    };
    expect(room.camera.name).toBe('cam_main');
    expect(targetAt('hit_lamp')).toBe('hit_lamp');
    expect(targetAt('hit_cheek_L')).toBe('hit_cheek_L');
    expect(targetAt('hit_cheek_R')).toBe('hit_cheek_R');
    expect(weight('smile')).toBeCloseTo(0.22);
    baby.react('laugh', 0);
    baby.update(300, 300);
    expect(weight('smile_open')).toBeGreaterThan(0.8);
    baby.pet('L', 300);
    baby.update(300, 600);
    const leftTilt = head.quaternion.y;
    expect(weight('eyes_closed')).toBeGreaterThan(0.9);
    baby.releasePet(600);
    baby.update(750, 1350);
    expect(weight('eyes_closed')).toBeLessThan(0.01);
    baby.pet('R', 1350);
    baby.update(300, 1650);
    expect(head.quaternion.y).toBeCloseTo(-leftTilt, 3);
    const seatShadow = room.scene.getObjectByName(
      'contact_shadow_bouncer',
    ) as Mesh;
    const bedShadow = room.scene.getObjectByName(
      'contact_shadow_bassinet',
    ) as Mesh;
    expect(seatShadow.geometry.index?.count).toBeGreaterThan(0);
    expect(bedShadow.geometry.index?.count).toBeGreaterThan(0);
    expect([seatShadow.visible, bedShadow.visible]).toEqual([true, false]);
    const awakeRoot = root.position.clone();
    room.lighting.toggle();
    room.lighting.update(1000);
    expect((shade.material as MeshBasicMaterial).color.r).toBeLessThan(
      dayColor.r,
    );
    room.placeBaby(true);
    baby.setAsleep(true, 1650);
    expect(room.camera.name).toBe('cam_sleep');
    expect(room.asleep).toBe(true);
    expect([seatShadow.visible, bedShadow.visible]).toEqual([false, true]);
    expect(root.position.distanceTo(awakeRoot)).toBeGreaterThan(0.07);
    expect(targetAt('hit_head')).toBe('hit_head');
    expect(weight('eyes_closed')).toBe(1);
    baby.stir(1700);
    baby.update(220, 1920);
    expect(baby.reaction).toBe('sleep_stir');
    expect(weight('eyes_closed')).toBe(1);
    room.placeBaby(false);
    baby.setAsleep(false, 1950);
    expect(room.camera.name).toBe('cam_main');
    expect(room.asleep).toBe(false);
    expect(targetAt('hit_lamp')).toBe('hit_lamp');
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});
