import { readFile } from 'node:fs/promises';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { AnimationClip, Bone, Mesh, Vector3, VectorKeyframeTrack } from 'three';
import type { Camera } from 'three';
import { describe, expect, it } from 'vitest';
import { CHARACTER } from '../../src/config/character';
import { createBaby } from '../../src/core/babyState';
import { InputRouter, type RoutedGesture } from '../../src/game/InputRouter';
import { BabyController } from '../../src/game/baby/BabyController';

async function load(file: string) {
  const bytes = await readFile(
    new URL('../../public/assets/3d/' + file, import.meta.url),
  );
  // Keep rig and geometry intact. The Node test runner has no image decoder.
  return new GLTFLoader()
    .setMeshoptDecoder(MeshoptDecoder)
    .register((parser) => {
      parser.json.materials = [];
      for (const mesh of parser.json.meshes) {
        for (const primitive of mesh.primitives) delete primitive.material;
      }
      return { name: 'test_geometry_only' };
    })
    .parseAsync(Uint8Array.from(bytes).buffer, '');
}

describe('newborn character with the bedroom camera', () => {
  it.each([
    ['clip', 'L', 'R'],
    ['clip', 'R', 'L'],
    ['procedural', 'L', 'R'],
    ['procedural', 'R', 'L'],
  ] as const)(
    'grasps with the %s path on side %s',
    async (path, side, opposite) => {
      const asset = await load('char_baby_boy_newborn.glb');
      if (path === 'procedural')
        asset.animations = asset.animations.filter(
          ({ name }) => name !== 'grasp',
        );
      const baby = new BabyController(asset, 0, () => 0.5);
      const stats = createBaby(0);
      const point = new Vector3(0, 1, 1);
      const update = (delta: number, now: number) =>
        baby.update(delta, now, stats, point, false);
      const digits = [
        'finger_index',
        'finger_middle',
        'finger_ring',
        'finger_pinky',
        'thumb_tip',
      ];
      update(300, 300);
      const rotations = (hand: 'L' | 'R') =>
        digits.map(
          (digit) =>
            asset.scene.getObjectByName(`${digit}_${hand}`)!.quaternion,
        );
      const initial = rotations(side).map((rotation) => rotation.clone());
      const otherInitial = rotations(opposite).map((rotation) =>
        rotation.clone(),
      );

      expect(baby.react('grasp', 300, { zone: `hand_${side}`, point })).toBe(
        true,
      );
      expect(baby.reactionPath).toBe(path);
      update(0, 300);
      update(300, 600);
      for (const [index, rotation] of rotations(side).entries())
        expect(rotation.angleTo(initial[index])).toBeGreaterThan(0.1);
      for (const [index, rotation] of rotations(opposite).entries())
        expect(rotation.angleTo(otherInitial[index])).toBeLessThan(0.01);
      update(699, 1299);
      expect(baby.reaction).toBe('grasp');
      update(1, 1300);
      expect(baby.reaction).toBeNull();
    },
  );

  it('exposes the procedural path, applies a spring, and emits world-space contacts', async () => {
    const asset = await load('char_baby_boy_newborn.glb');
    const baby = new BabyController(
      {
        ...asset,
        animations: asset.animations.filter(({ name }) => name === 'idle'),
      },
      0,
      () => 0.5,
    );
    const head = asset.scene.getObjectByName('head')!;
    const initial = head.scale.clone();
    const stats = createBaby(0);
    const point = new Vector3(0, 1, 1);
    const events: string[] = [];
    const unsubscribe = baby.events.on('reactionStarted', (event) => {
      events.push(event.key);
      expect(event).toMatchObject({
        key: 'giggle',
        path: 'procedural',
        zone: 'cheek_L',
        point: [0, 1, 1],
        time: 0,
      });
    });
    expect(baby.react('giggle', 0, { zone: 'cheek_L', point })).toBe(true);
    expect(baby.reactionPath).toBe('procedural');
    for (let now = 16; now < 75; now += 16)
      baby.update(16, now, stats, point, true);
    expect(head.scale.y).toBeLessThan(initial.y);
    expect(head.scale.x * head.scale.y * head.scale.z).toBeCloseTo(
      initial.x * initial.y * initial.z,
    );
    unsubscribe();
    baby.react('cry', 100);
    expect(baby.react('laugh', 200)).toBe(false);
    expect(baby.react('soothe', 300)).toBe(true);
    expect(events).toEqual(['giggle']);
  });

  it('uses an available named clip and keeps live strokes looping', async () => {
    const asset = await load('char_baby_boy_newborn.glb');
    const idle = asset.animations.find(({ name }) => name === 'idle')!;
    const pet = new AnimationClip('pet', 1.5, idle.tracks);
    const baby = new BabyController(
      { ...asset, animations: [idle, pet] },
      0,
      () => 0.5,
    );
    const stats = createBaby(0);
    const point = new Vector3(0, 1, 1);
    const contact = { zone: 'head' as const, point };
    let starts = 0;
    baby.events.on('reactionStarted', () => {
      starts++;
    });
    baby.update(16, 16, stats, point, false);
    for (let now = 32; now <= 1200; now += 16) {
      baby.stroke(now, contact, 1);
      baby.update(16, now, stats, point, true);
    }
    expect(starts).toBe(1);
    expect(baby.reaction).toBe('pet');
    expect(baby.reactionPath).toBe('clip');
    expect(baby.petting).toBe(true);
    baby.releasePet(1200);
    expect(baby.petting).toBe(false);
    const afterRelease = 1200 + CHARACTER.reactions.pet.durationMs;
    baby.update(afterRelease - 1200, afterRelease, stats, point, false);
    expect(baby.reaction).toBeNull();
  });

  it('keeps petting through brief misses and releases after the contact grace period', async () => {
    const asset = await load('char_baby_boy_newborn.glb');
    const baby = new BabyController(asset, 0, () => 0.5);
    const stats = createBaby(0);
    const point = new Vector3();
    const grace = CHARACTER.stroke.leaveGraceMs;
    baby.stroke(0, { zone: 'chest', point }, 1);
    baby.trackPetContact(100, false);
    baby.trackPetContact(100 + grace, true);
    expect(baby.petting).toBe(true);
    baby.trackPetContact(300, false);
    baby.trackPetContact(300 + grace, false);
    expect(baby.petting).toBe(true);
    baby.trackPetContact(301 + grace, false);
    expect(baby.petting).toBe(false);
    expect(baby.reaction).toBe('pet');
    const reopenedAt = 300 + grace + CHARACTER.reactions.pet.durationMs;
    baby.update(16, reopenedAt, stats, point, true);
    expect(baby.reaction).toBeNull();
    baby.stroke(reopenedAt + 1, { zone: 'belly', point }, -1);
    expect(baby.petting).toBe(true);
  });

  it('preserves the mixer pose through rapid clip interruptions', async () => {
    const asset = await load('char_baby_boy_newborn.glb');
    const marker = new Bone();
    marker.name = 'blend_probe';
    asset.scene.add(marker);
    const clip = (name: string, x: number) =>
      new AnimationClip(name, 2, [
        new VectorKeyframeTrack(
          'blend_probe.position',
          [0, 2],
          [x, 0, 0, x, 0, 0],
        ),
      ]);
    const baby = new BabyController(
      {
        ...asset,
        animations: [clip('idle', 0), clip('laugh', 1), clip('giggle', 2)],
      },
      0,
      () => 0.5,
    );
    const stats = createBaby(0);
    const point = new Vector3(0, 1, 0);
    const update = (delta: number, now: number) =>
      baby.update(delta, now, stats, point, false);
    update(0, 0);
    baby.react('laugh', 0);
    update(0, 0);
    update(75, 75);
    expect(marker.position.x).toBeCloseTo(0.5);
    baby.react('giggle', 75);
    update(0, 75);
    expect(marker.position.x).toBeCloseTo(0.5);
    update(75, 150);
    expect(marker.position.x).toBeCloseTo(1.25);
    update(75, 225);
    expect(marker.position.x).toBeCloseTo(2);
  });

  it('uses optional eye bones and deforms only the touched cheek', async () => {
    const asset = await load('char_baby_boy_newborn.glb');
    const head = asset.scene.getObjectByName('head')!;
    for (const side of ['L', 'R']) {
      if (asset.scene.getObjectByName('eye_' + side)) continue;
      const eye = new Bone();
      eye.name = 'eye_' + side;
      head.add(eye);
    }
    const eye = asset.scene.getObjectByName('eye_L')!;
    const restingEye = eye.quaternion.clone();
    const face = new Mesh();
    face.morphTargetDictionary = { cheek_squish_L: 0, cheek_squish_R: 1 };
    face.morphTargetInfluences = [0, 0];
    asset.scene.add(face);

    const baby = new BabyController({ ...asset, animations: [] }, 0, () => 0.5);
    const stats = createBaby(0);
    const point = baby.gazeOrigin(new Vector3()).add(new Vector3(1, 1, 0));
    baby.react('giggle', 0, { zone: 'cheek_R', point });
    baby.update(45, 45, stats, point, true);
    expect(eye.quaternion.angleTo(restingEye)).toBeGreaterThan(0);
    expect(face.morphTargetInfluences[0]).toBe(0);
    expect(face.morphTargetInfluences[1]).toBeGreaterThan(0);
  });

  it('checks the current colliders from the bedroom camera', async () => {
    const [asset, room] = await Promise.all([
      load('char_baby_boy_newborn.glb'),
      load('room_bedroom.glb'),
    ]);
    const camera = room.scene.getObjectByName('cam_main') as Camera;
    const anchor = room.scene.getObjectByName('anchor_baby')!;
    anchor.updateWorldMatrix(true, false);
    anchor.matrixWorld.decompose(
      asset.scene.position,
      asset.scene.quaternion,
      asset.scene.scale,
    );
    const baby = new BabyController(asset, 0);
    baby.update(
      16,
      16,
      createBaby(0),
      camera.getWorldPosition(new Vector3()),
      false,
    );
    asset.scene.updateMatrixWorld(true);
    camera.updateWorldMatrix(true, false);
    const canvas = Object.assign(new EventTarget(), {
      style: {},
      setPointerCapture() {},
      getBoundingClientRect: () => ({
        width: 360,
        height: 640,
        left: 0,
        top: 0,
      }),
    });
    const router = new InputRouter(
      canvas as unknown as HTMLCanvasElement,
      camera,
    );
    const routed: RoutedGesture[] = [];
    router.subscribe((event) => routed.push(event));

    let time = 0;
    const pointer = (type: string, x: number, y: number, delay = 15) => {
      time += delay;
      const event = new Event('pointer' + type);
      Object.defineProperty(event, 'timeStamp', { value: time });
      canvas.dispatchEvent(
        Object.assign(event, {
          pointerId: 1,
          isPrimary: true,
          button: 0,
          clientX: x,
          clientY: y,
        }),
      );
    };
    const screen = (name: string) => {
      const projected = asset.scene
        .getObjectByName(name)!
        .getWorldPosition(new Vector3())
        .project(camera);
      return {
        x: ((projected.x + 1) / 2) * 360,
        y: ((1 - projected.y) / 2) * 640,
      };
    };
    asset.scene.traverse((node) => {
      if (node.name.startsWith('hit_')) router.registerTarget(node);
    });
    for (const zone of [
      'head',
      'cheek_L',
      'cheek_R',
      'chest',
      'belly',
      'hand_L',
      'hand_R',
      'foot_L',
      'foot_R',
    ]) {
      const name = 'hit_' + zone;
      const { x, y } = screen(name);
      pointer('down', x, y);
      expect(
        router.pointerWorldPoint(new Vector3(), 0.13, new Vector3()),
      ).not.toBeNull();
      pointer('up', x, y);
      expect(
        routed.filter(({ gesture }) => gesture.type === 'tap').at(-1)?.target,
      ).toBe(name);
    }

    const { x, y } = screen('hit_head');
    pointer('down', x, y);
    router.advanceTime(time + 2000);
    expect(routed.at(-1)).toMatchObject({
      target: 'hit_head',
      gesture: { type: 'hold' },
    });
    pointer('up', x, y, 2001);
    pointer('down', x + 125, y);
    pointer('move', x, y, 160);
    expect(routed.at(-1)).toMatchObject({
      target: 'hit_head',
      directionX: -125,
      gesture: { type: 'stroke-start' },
    });
    pointer('move', x - 125, y, 160);
    expect(routed.at(-1)).toMatchObject({
      target: null,
      directionX: -125,
      gesture: { type: 'stroke-move' },
    });
    expect(
      router.pointerWorldPoint(
        baby.gazeOrigin(new Vector3()),
        0.13,
        new Vector3(),
      ),
    ).not.toBeNull();
    pointer('cancel', x - 125, y);
    expect(routed.at(-1)?.gesture.type).toBe('stroke-end');
    expect(
      router.pointerWorldPoint(new Vector3(), 0.13, new Vector3()),
    ).toBeNull();
  });
});
