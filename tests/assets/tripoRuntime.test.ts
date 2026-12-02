import { readFile } from 'node:fs/promises';
import { expect, test, vi } from 'vitest';
import {
  Vector2,
  Vector3,
  SkinnedMesh,
  Raycaster,
  PerspectiveCamera,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createBaby } from '../../src/core/babyState';
import { BabyController } from '../../src/game/baby/BabyController';
import { AssetLoader } from '../../src/game/assets/AssetLoader';
import { loadBedroom } from '../../src/game/Bedroom';
import { Object3D, type WebGLRenderer } from 'three';
import { createTripoReview } from '../../src/game/baby/TripoReview';

vi.mock('../../src/game/fx/Particles', () => ({
  Particles: class {
    mesh = new Object3D();
  },
}));

test('seated Tripo fits cam_main and closes both hands reproducibly', async () => {
  vi.stubGlobal('self', globalThis);
  vi.stubGlobal('createImageBitmap', async () => ({
    width: 2048,
    height: 2048,
  }));
  try {
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const load = async (key: string) =>
      loader.parseAsync(
        Uint8Array.from(
          await readFile(
            new URL('../../public/assets/3d/' + key + '.glb', import.meta.url),
          ),
        ).buffer,
        '',
      );
    vi.spyOn(AssetLoader.prototype, 'preload').mockResolvedValue([]);
    vi.spyOn(AssetLoader.prototype, 'load').mockImplementation(load);
    const room = await loadBedroom({} as WebGLRenderer, 32);
    const asset = room.baby,
      root = asset.scene;
    const baby = new BabyController(asset, 0);
    const cam = room.scene.getObjectByName('cam_main') as PerspectiveCamera;
    room.scene.updateMatrixWorld(true);
    const body = root.getObjectByProperty('isSkinnedMesh', true) as SkinnedMesh;
    expect(baby.boneCount).toBe(51);
    vi.stubGlobal('window', new EventTarget());
    const review = createTripoReview(root, cam, baby, vi.fn());
    const finger = root.getObjectByName('L_Index3')!;
    const open = finger.quaternion.clone();
    review.controls.step('hold');
    review.controls.pause(500);
    const closed = finger.quaternion.clone();
    expect(open.angleTo(closed)).toBeGreaterThan(0.5);
    expect(root.getObjectByName('player_finger_R')!.visible).toBe(true);
    review.controls.step('wave_arms');
    review.update(800);
    review.controls.setCamera('hand_R');
    expect(review.camera.name).toBe('hand_R');
    review.controls.step('hold');
    review.controls.pause(500);
    expect(finger.quaternion.toArray()).toEqual(closed.toArray());
    review.controls.step('idle');
    review.controls.pause(0);
    review.update(5000);
    expect(root.getObjectByName('player_finger_R')!.visible).toBe(false);
    root.updateMatrixWorld(true);
    const seat = room.scene.getObjectByName('bouncer')!;
    const ray = new Raycaster(new Vector3(), new Vector3(0, -1, 0));
    let top = -Infinity,
      bottom = Infinity,
      penetration = -Infinity;
    const vertex = new Vector3();
    for (let i = 0; i < body.geometry.attributes.position.count; i++) {
      body.localToWorld(body.getVertexPosition(i, vertex));
      if (i % 16 === 0 && vertex.y < 0.3) {
        ray.ray.origin.set(vertex.x, 0.7, vertex.z);
        const hit = ray.intersectObject(seat)[0];
        if (hit) penetration = Math.max(penetration, hit.point.y - vertex.y);
      }
      vertex.project(cam);
      top = Math.max(top, vertex.y);
      bottom = Math.min(bottom, vertex.y);
    }
    const height = (top - bottom) / 2;

    expect(height).toBeGreaterThan(0.44);
    expect(height).toBeLessThan(0.46);
    expect(penetration).toBeLessThanOrEqual(0);
    expect(penetration).toBeGreaterThan(-0.002);
    expect(baby.triangleCount).toBe(29_702);
    for (const side of ['L', 'R'] as const) {
      const zone = `hand_${side}` as const;
      const collider = room.babyColliders.get('hit_' + zone)!;
      const center = collider.getWorldPosition(new Vector3()).project(cam);
      ray.setFromCamera(new Vector2(center.x, center.y), cam);
      expect(
        ray.intersectObjects([...room.babyColliders.values()], false)[0]?.object
          .name,
      ).toBe(collider.name);
      baby.react('grasp', 0, { zone, point: null });
      baby.update(16, 500, createBaby(0), cam.position, false);
      expect(root.getObjectByName('player_finger_' + side)!.visible).toBe(true);
      const other = side === 'L' ? 'R' : 'L';
      expect(root.getObjectByName('player_finger_' + other)!.visible).toBe(
        false,
      );
      baby.update(16, 1100, createBaby(0), cam.position, false);
    }
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});
