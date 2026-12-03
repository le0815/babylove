import { readFile } from 'node:fs/promises';
import { expect, test, vi } from 'vitest';
import {
  AnimationMixer,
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
    root.updateMatrixWorld(true);
    for (const side of ['L', 'R']) {
      const prop = root.getObjectByName('player_finger_' + side)!;
      const center = prop.getWorldPosition(new Vector3());
      const axis = new Vector3(0, 1, 0).transformDirection(prop.matrixWorld);
      const inward = new Vector3(
        ...(side === 'L'
          ? [0.986869, 0.014144, -0.160904]
          : [-0.602998, 0.008854, 0.797693]),
      )
        .transformDirection(prop.parent!.matrixWorld)
        .negate();
      const centralPalm = new Raycaster(center, inward).intersectObject(
        body,
      )[0];
      expect(centralPalm.distance).toBeLessThan(0.016);
      // The grip crosses the distal palm at the metacarpophalangeal joints.
      let closest = Infinity;
      for (let i = 0; i < body.geometry.attributes.position.count; i++) {
        const joint =
          body.skeleton.bones[body.geometry.attributes.skinIndex.getX(i)].name;
        if (!(
          joint === side + '_Hand' ||
          (joint.startsWith(side + '_') &&
            /(Index|Mid|Ring|Pinky)1$/.test(joint))
        ))
          continue;
        const rel = body
          .localToWorld(body.getVertexPosition(i, new Vector3()))
          .sub(center);
        const along = rel.dot(axis);
        if (Math.abs(along) < 0.02)
          closest = Math.min(
            closest,
            rel.addScaledVector(axis, -along).length(),
          );
      }
      expect(closest).toBeGreaterThan(0.0075);
      expect(closest).toBeLessThan(0.0085);
    }
    // Compare the local pose against ART's absolute finger keys at frame 15.
    const reference = await load('char_baby_boy_newborn_tripo_v1');
    const referenceMixer = new AnimationMixer(reference.scene);
    referenceMixer
      .clipAction(reference.animations.find((clip) => clip.name === 'grasp')!)
      .play();
    referenceMixer.setTime(15 / 30);
    const expected = reference.scene.getObjectByName('L_Index3')!.quaternion;
    expect(finger.quaternion.angleTo(expected)).toBeLessThan(0.001);
    const closed = finger.quaternion.clone();
    expect(open.angleTo(closed)).toBeGreaterThan(0.5);
    expect(root.getObjectByName('player_finger_R')!.visible).toBe(true);
    review.controls.step('wave_arms');
    review.update(800);
    referenceMixer.stopAllAction();
    referenceMixer
      .clipAction(
        reference.animations.find((clip) => clip.name === 'wave_arms')!,
      )
      .play();
    referenceMixer.setTime(0.8);
    const forearm = root.getObjectByName('L_Forearm')!;
    expect(
      forearm.quaternion.angleTo(
        reference.scene.getObjectByName('L_Forearm')!.quaternion,
      ),
    ).toBeLessThan(0.002);
    review.controls.setCamera('side');
    expect(review.camera.name).toBe('side');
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
    for (const ms of [0, 800]) {
      review.controls.pause(ms);
      root.updateMatrixWorld(true);
      let top = -Infinity,
        bottom = Infinity,
        penetration = -Infinity;
      const gaps: Record<string, number> = {
        Pelvis: Infinity,
        L_Thigh: Infinity,
        R_Thigh: Infinity,
      };
      const vertex = new Vector3();
      for (let i = 0; i < body.geometry.attributes.position.count; i += 4) {
        body.localToWorld(body.getVertexPosition(i, vertex));
        if (i % 8 === 0 && vertex.y < 0.3) {
          ray.ray.origin.set(vertex.x, 0.7, vertex.z);
          const hit = ray.intersectObject(seat)[0];
          const group =
            body.skeleton.bones[body.geometry.attributes.skinIndex.getX(i)]
              .name;
          if (hit && Object.hasOwn(gaps, group))
            gaps[group] = Math.min(gaps[group], vertex.y - hit.point.y);
          if (hit) penetration = Math.max(penetration, hit.point.y - vertex.y);
        }
        vertex.project(cam);
        top = Math.max(top, vertex.y);
        bottom = Math.min(bottom, vertex.y);
      }
      const height = (top - bottom) / 2;

      for (const side of ['L', 'R']) {
        const hip = root
          .getObjectByName(side + '_Thigh')!
          .getWorldPosition(new Vector3());
        const knee = root
          .getObjectByName(side + '_Calf')!
          .getWorldPosition(new Vector3());
        expect(knee.z - hip.z).toBeGreaterThan(0.029);
      }
      expect(gaps.Pelvis).toBeLessThan(0.004);
      expect(Math.max(gaps.L_Thigh, gaps.R_Thigh)).toBeLessThan(0.013);
      expect(height).toBeGreaterThan(0.44);
      expect(height).toBeLessThan(0.46);
      expect(penetration).toBeLessThanOrEqual(0);
    }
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
      expect(baby.reactionPath).toBe('clip');
      baby.update(16, 500, createBaby(0), cam.position, false);
      expect(root.getObjectByName('player_finger_' + side)!.visible).toBe(true);
      const other = side === 'L' ? 'R' : 'L';
      expect(root.getObjectByName('player_finger_' + other)!.visible).toBe(
        false,
      );
      baby.update(16, 1100, createBaby(0), cam.position, false);
    }
    referenceMixer.stopAllAction();
    const fallbackAsset = reference;
    fallbackAsset.animations = [];
    const fallbackBaby = new BabyController(fallbackAsset, 0);
    fallbackBaby.react('grasp', 0, { zone: 'hand_L', point: null });
    fallbackBaby.update(16, 500, createBaby(0), cam.position, false);
    expect(fallbackBaby.reactionPath).toBe('procedural');
    expect(
      fallbackAsset.scene.getObjectByName('player_finger_L')!.visible,
    ).toBe(true);
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
}, 15000);
