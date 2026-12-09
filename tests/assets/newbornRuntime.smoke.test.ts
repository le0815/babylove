import { readFile } from 'node:fs/promises';
import { expect, test, vi } from 'vitest';
import {
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  MultiplyBlending,
  PMREMGenerator,
  WebGLCubeRenderTarget,
  type WebGLRenderer,
  Raycaster,
  Vector2,
  Vector3,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createBaby } from '../../src/core/babyState';
import { ReactionFx } from '../../src/game/fx/ReactionFx';
import { AssetLoader } from '../../src/game/assets/AssetLoader';
import { BabyController } from '../../src/game/baby/BabyController';
import { loadBedroom } from '../../src/game/Bedroom';

test('decodes and exercises both newborn views', async () => {
  vi.stubGlobal('self', globalThis);
  vi.stubGlobal('createImageBitmap', async () => ({ width: 64, height: 64 }));
  vi.stubGlobal('document', {
    createElement: () => ({
      getContext: () => ({
        beginPath() {},
        arc() {},
        ellipse() {},
        closePath() {},
        moveTo() {},
        lineTo() {},
        bezierCurveTo() {},
        quadraticCurveTo() {},
        setTransform() {},
        rotate() {},
        fillRect() {},
        fill() {},
        stroke() {},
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
    const reflection = new WebGLCubeRenderTarget(1);
    vi.spyOn(PMREMGenerator.prototype, 'fromScene').mockReturnValue(reflection);
    const room = await loadBedroom({} as WebGLRenderer, 32, true);
    const baby = new BabyController(room.baby, 0);
    const scene = room.baby.scene;
    const fx = new ReactionFx(
      baby,
      scene,
      room.particles,
      room.camera,
      () => room.lighting.lampOn,
      () => room.camera,
    );
    const update = (delta: number, now: number) =>
      baby.update(
        delta,
        now,
        { ...createBaby(0), asleep: room.asleep },
        room.camera.getWorldPosition(new Vector3()),
        false,
      );
    const face = scene.getObjectByName('char_baby_boy_newborn_body') as Mesh;
    const eye = scene.getObjectByName('char_baby_boy_newborn_eye_L') as Mesh;
    const shade = room.scene.getObjectByName('lamp_shade') as Mesh;
    const root = scene.getObjectByName('root')!;
    const head = scene.getObjectByName('head')!;
    const weight = (name: string) =>
      face.morphTargetInfluences![face.morphTargetDictionary![name]];
    expect(face.material).toBeInstanceOf(MeshStandardMaterial);
    expect((face.material as MeshStandardMaterial).vertexColors).toBe(false);
    expect(face.geometry.getAttribute('vertexAO')).toBe(
      face.geometry.getAttribute('color'),
    );
    expect(eye.material).toBeInstanceOf(MeshStandardMaterial);
    expect((eye.material as MeshStandardMaterial).envMap).toBe(
      reflection.texture,
    );
    expect(shade.material).toBeInstanceOf(MeshBasicMaterial);
    expect((shade.material as MeshBasicMaterial).vertexColors).toBe(true);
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
    expect(baby.reactionPath).toBe('clip');
    update(0, 0);
    update(300, 300);
    expect(weight('smile_open')).toBeGreaterThan(0.8);
    const awakeFov = room.camera.fov;
    fx.update(300, 16, false);
    expect(room.camera.fov).toBeLessThan(awakeFov);
    expect(room.particles.count).toBeGreaterThan(0);
    baby.stroke(300, { zone: 'cheek_L', point: null }, 0);
    update(0, 300);
    update(300, 600);
    const leftTilt = head.quaternion.y;
    expect(weight('eyes_closed')).toBeGreaterThan(0.9);
    baby.releasePet(600);
    update(750, 1350);
    update(150, 1500);
    expect(weight('eyes_closed')).toBeLessThan(0.01);
    baby.stroke(1500, { zone: 'cheek_R', point: null }, 0);
    update(0, 1500);
    update(300, 1800);
    expect(head.quaternion.y * leftTilt).toBeLessThan(0);
    const seatShadow = room.scene.getObjectByName(
      'contact_shadow_bouncer',
    ) as Mesh;
    const bedShadow = room.scene.getObjectByName(
      'contact_shadow_bassinet',
    ) as Mesh;
    expect((seatShadow.material as MeshBasicMaterial).blending).toBe(
      MultiplyBlending,
    );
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
    baby.setAsleep(true, 1800);
    expect(room.camera.name).toBe('cam_sleep');
    expect(room.asleep).toBe(true);
    expect(baby.reaction).toBe('sleep');
    expect(baby.reactionPath).toBe('clip');
    expect([seatShadow.visible, bedShadow.visible]).toEqual([false, true]);
    expect(root.position.distanceTo(awakeRoot)).toBeGreaterThan(0.07);
    expect(targetAt('hit_head')).toBe('hit_head');
    expect(weight('eyes_closed')).toBe(1);
    room.particles.update(2400);
    fx.update(2800, 16, true);
    expect(room.particles.count).toBeGreaterThan(0);
    baby.react('sleep_stir', 2800);
    update(220, 3020);
    expect(baby.reaction).toBe('sleep_stir');
    expect(weight('eyes_closed')).toBe(1);
    room.lighting.toggle();
    room.placeBaby(false);
    baby.setAsleep(false, 3050);
    expect(room.camera.name).toBe('cam_main');
    expect(room.asleep).toBe(false);
    expect(targetAt('hit_lamp')).toBe('hit_lamp');
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
}, 30_000);
