import { tripoAnimationContract, tripoContract } from '../../src/config/assets';
import { CHARACTER } from '../../src/config/character';
import { faceTextures as genderFaceTextures } from '../../src/config/face';
import { readFile } from 'node:fs/promises';
import { expect, test, vi } from 'vitest';
import {
  Bone,
  Quaternion,
  QuaternionKeyframeTrack,
  Texture,
  AnimationMixer,
  AnimationClip,
  NumberKeyframeTrack,
  CapsuleGeometry,
  MathUtils,
  MeshStandardMaterial,
  Mesh,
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
import { createRoomManager } from '../../src/game/RoomManager';
import { screenConfig, screens } from '../../src/config/screens';
import { clipFades } from '../../src/config/clipSets';
import { Object3D, type WebGLRenderer } from 'three';
import { createTripoReview } from '../../src/game/baby/TripoReview';

vi.mock('../../src/game/fx/Particles', () => ({
  Particles: class {
    mesh = new Object3D();
  },
}));

import {
  sanitizeAnimationClip,
  TripoClips,
} from '../../src/game/baby/TripoClips';
import { MeshyClips } from '../../src/game/baby/MeshyClips';

test('Blender clips warn without rewriting tracks and Meshy still clamps head excursion', () => {
  const turn = new Quaternion().setFromAxisAngle(
    new Vector3(0, 1, 0),
    Math.PI / 2,
  );
  const track = new QuaternionKeyframeTrack(
    'Head.quaternion',
    [0, 0.1],
    [0, 0, 0, 1, ...turn.toArray()],
  );
  const source = new AnimationClip('react_refuse', -1, [track]);
  const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
  try {
    expect(sanitizeAnimationClip(source)).toBe(source);
    expect(warn).toHaveBeenCalledWith(
      expect.stringContaining('react_refuse Head.quaternion'),
    );
    const meshy = sanitizeAnimationClip(
      new AnimationClip('meshy_refuse_stand', -1, [track]),
    );
    expect(meshy.tracks[0].values).not.toEqual(track.values);
    expect(
      new Quaternion().fromArray(track.values, 4).angleTo(turn),
    ).toBeLessThan(0.001);
    const values = meshy.tracks[0].values;
    expect(
      MathUtils.radToDeg(
        new Quaternion()
          .fromArray(values, values.length - 4)
          .normalize()
          .angleTo(new Quaternion()),
      ),
    ).toBeLessThanOrEqual(26.01);
  } finally {
    warn.mockRestore();
  }
});

test('uses available all-mode roles and loads the sleep fallback only on demand', async () => {
  const { allKey, sleepKey, sleepClips } = tripoAnimationContract;
  const takes = ['meshy_stand_idle', 'meshy_stand_wave', 'meshy_cry_stand'];
  const load = vi.fn(async (key: string) => ({
    animations: [...(key === allKey ? takes : sleepClips)].map(
      (name) =>
        new AnimationClip(name, 1, [
          new NumberKeyframeTrack('Pelvis.position[y]', [0, 1], [3, 4]),
        ]),
    ),
  }));
  const loader = { has: () => true, load } as unknown as AssetLoader;
  const meshy = new MeshyClips('all', loader);
  await meshy.prepare(false);
  expect(load.mock.calls).toEqual([[allKey]]);
  expect(meshy.clipSet).toBe('all');
  expect(meshy.idlePool('stand_idle')).toEqual([takes[0], takes[1]]);
  expect(meshy.idlePool('tub_idle')).toBeUndefined();
  expect(meshy.idlePool('bassinet_idle')).toBeUndefined();
  const reaction = meshy.reaction('cry', 'stand', false);
  expect(reaction).toEqual({ name: takes[2], fullBody: true, loop: false });
  expect(meshy.reaction('cry', 'tub', false)).toBeUndefined();

  const root = new Object3D();
  for (const side of ['L', 'R']) {
    const prop = new Object3D();
    prop.name = 'player_finger_' + side;
    root.add(prop);
  }
  const pelvis = new Bone();
  pelvis.name = 'Pelvis';
  root.add(pelvis);
  const base = meshy.get(takes[0])!;
  base.tracks[0].values.fill(2);
  const mixer = new TripoClips(root, new Map(), Math.random, (name) =>
    meshy.get(name),
  );
  mixer.setBase(base);
  const overlay = { ...reaction!, startedAt: 0, endsAt: Infinity };
  const halfway = clipFades.fullBodyReactionMs / 2;
  mixer.update(halfway / 1000, halfway, overlay);
  expect(pelvis.position.y).toBeCloseTo(2.5 + halfway / 2000);
  mixer.update((500 - halfway) / 1000, 500, overlay);
  expect(pelvis.position.y).toBeCloseTo(3.5);
  const release = 1000 - halfway;
  mixer.update((release - 500) / 1000, release, overlay);
  expect(pelvis.position.y).toBeCloseTo(2.5 + release / 2000);
  mixer.update(0.6, 1500, overlay);
  expect(pelvis.position.y).toBeCloseTo(2);
  const held = { ...overlay, hold: true, startedAt: 1500, endsAt: 5000 };
  mixer.update(1.5, 3000, held);
  expect(pelvis.position.y).toBeCloseTo(4);
  mixer.update((2000 - halfway) / 1000, 5000 - halfway, held);
  expect(pelvis.position.y).toBeCloseTo(3);

  await meshy.prepare(true);
  expect(load.mock.calls).toEqual([[allKey], [sleepKey]]);
  expect(meshy.idlePool('bassinet_idle')).toEqual(['meshy_bassinet_idle']);
});

test('falls back to Blender when the optional sleep asset cannot load', async () => {
  const load = vi.fn().mockRejectedValue(new Error('Unavailable'));
  const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
  try {
    const loader = { has: () => true, load } as unknown as AssetLoader;
    const meshy = new MeshyClips('true', loader);
    await meshy.prepare(false);
    expect(load).not.toHaveBeenCalled();
    await meshy.prepare(true);
    expect(meshy.clipSet).toBe('false');
    expect(meshy.bassinet('fall')).toBeUndefined();
  } finally {
    warn.mockRestore();
  }
});

test('bassinet transitions are one-shots and interrupt a pool crossfade smoothly', () => {
  const root = new Object3D();
  for (const side of ['L', 'R']) {
    const prop = new Object3D();
    prop.name = 'player_finger_' + side;
    root.add(prop);
  }
  const pose = (name: string, from: number, to = from) =>
    new AnimationClip(name, 1, [
      new NumberKeyframeTrack('.position[x]', [0, 1], [from, to]),
    ]);
  const awake = pose('bassinet_idle', 0);
  const variant = pose('bassinet_idle_b', 0.2);
  const sleeping = pose('sleep_idle', 1);
  const fall = pose('fall_asleep', 0, 1);
  const wake = pose('wake_up', 1, 0);
  const clips = new TripoClips(
    root,
    new Map(
      [awake, variant, sleeping, fall, wake].map((clip) => [clip.name, clip]),
    ),
    () => 0.99,
  );
  clips.setBase(awake);
  clips.update(1, 1000);
  clips.update(0.275, 1275);
  expect(root.position.x).toBeCloseTo(0.1);
  clips.playTransition(fall, sleeping, 1275);
  clips.update(0, 1275);
  expect(clips.idleClip).toBe(fall.name);
  expect(root.position.x).toBeCloseTo(0.1);
  clips.update(0.5, 1775);
  expect(root.position.x).toBeCloseTo(0.5);
  clips.playTransition(wake, awake, 1775);
  clips.update(0, 1775);
  expect(root.position.x).toBeCloseTo(0.5);
  clips.update(0.25, 2025);
  expect(clips.idleClip).toBe(wake.name);
  expect(root.position.x).toBeCloseTo(0.75);
  clips.update(0.75, 2775);
  expect(clips.idleClip).toBe(awake.name);
  expect(root.position.x).toBeCloseTo(0);
  clips.playTransition(fall, sleeping, 2775);
  clips.update(1.5, 4275);
  expect(clips.idleClip).toBe(sleeping.name);
  expect(root.position.x).toBeCloseTo(1);
});

test('reaction overlays keep translations and fade held deltas into and out of the base', () => {
  const root = new Object3D();
  for (const side of ['L', 'R']) {
    const prop = new Object3D();
    prop.name = 'player_finger_' + side;
    root.add(prop);
  }
  const pelvis = new Bone();
  pelvis.name = 'Pelvis';
  root.add(pelvis);
  const clip = (name: string, values: number[]) =>
    new AnimationClip(name, 1, [
      new NumberKeyframeTrack('Pelvis.position[y]', [0, 0.5, 1], values),
    ]);
  const base = clip('stand_idle', [2, 2, 2]);
  const kick = clip('react_kick_stand', [0, -1, 0]);
  const cry = clip('react_cry', [1, 2, 1]);
  const clips = new TripoClips(
    root,
    new Map([base, kick, cry].map((take) => [take.name, take])),
  );
  clips.setBase(base);
  const kicking = { name: kick.name, startedAt: 0, endsAt: 1000 };
  clips.update(0.5, 500, kicking);
  expect(pelvis.position.y).toBeCloseTo(1);
  clips.update(0.5, 1000, kicking);
  clips.update(0.15, 1150);
  expect(pelvis.position.y).toBeCloseTo(2, 4);

  const crying = {
    name: cry.name,
    startedAt: 1200,
    endsAt: 2700,
    loop: true,
  };
  clips.update(0.05, 1200, crying);
  expect(pelvis.position.y).toBeCloseTo(2);
  clips.update(0.375, 1575, crying);
  expect(pelvis.position.y).toBeCloseTo(2 + 0.5 * 1.75);
  clips.update(0.625, 2200, crying);
  // The clip has looped back to its authored nonzero initial delta (smoothstep(2/3) = 20/27).
  expect(pelvis.position.y).toBeCloseTo(2 + 20 / 27);
  clips.update(0.5, 2700, crying);
  expect(pelvis.position.y).toBeCloseTo(2);
  clips.update(0.016, 2716);
  expect(pelvis.position.y).toBeCloseTo(2);
});

function checkWorldGrip(root: Object3D, side: string) {
  const grip = root.getObjectByName(`hand_${side}_grip`)!;
  const prop = root.getObjectByName('player_finger_' + side) as Mesh;
  expect(grip.parent?.name).toBe(side + '_Hand');
  expect(grip.type).toBe('Object3D');
  expect(prop.parent).toBe(grip);
  expect(prop.geometry).toBeInstanceOf(CapsuleGeometry);

  prop.geometry.computeBoundingBox();
  const { min, max } = prop.geometry.boundingBox!;
  const world = (x: number, y: number, z: number) =>
    prop.localToWorld(new Vector3(x, y, z));
  const tip = world(0, min.y, 0);
  const wrist = world(0, max.y, 0);
  const center = grip.getWorldPosition(new Vector3());
  const axis = wrist.clone().sub(tip);
  const gripAxis = new Vector3(0, 1, 0).transformDirection(grip.matrixWorld);
  const scale = grip.getWorldScale(new Vector3());
  expect(MathUtils.radToDeg(axis.angleTo(gripAxis))).toBeLessThan(1e-5);
  expect(tip.clone().sub(center).dot(gripAxis)).toBeCloseTo(
    -0.032 * scale.y,
    7,
  );
  expect(wrist.clone().sub(center).dot(gripAxis)).toBeCloseTo(
    0.14 * scale.y,
    7,
  );

  // Intersect the actual capsule surface in the plane through the empty.
  for (const radial of [new Vector3(1, 0, 0), new Vector3(0, 0, 1)]) {
    const diameter = 0.016 * scale.dot(radial);
    // Offset the ray from the capsule's longitudinal triangle seam.
    radial.applyAxisAngle(new Vector3(0, 1, 0), 1e-6);
    radial.transformDirection(grip.matrixWorld);
    expect(radial.dot(gripAxis)).toBeCloseTo(0, 5);
    const surface = (sign: number) => {
      const ray = new Raycaster(
        center.clone().addScaledVector(radial, sign),
        radial.clone().multiplyScalar(-sign),
      );
      return ray.intersectObject(prop)[0].point;
    };
    const a = surface(1),
      b = surface(-1);
    expect(a.distanceTo(b)).toBeCloseTo(diameter, 7);
    expect(a.lerp(b, 0.5).distanceTo(center)).toBeLessThan(1e-8);
  }
  return { tip, wrist, scale };
}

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
    const room = await createRoomManager({} as WebGLRenderer, 32, false);
    (await room.resolve('home', 'tub', true))();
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
    for (const side of ['L', 'R'] as const) {
      const { tip, wrist, scale } = checkWorldGrip(root, side);
      expect(scale.x).toBeCloseTo(0.86, 5);
      const prop = root.getObjectByName('player_finger_' + side) as Mesh;
      const material = prop.material as MeshStandardMaterial;
      expect(prop.visible).toBe(true);
      expect(material.color.getHex()).toBe(0xf3cbb5);
      expect(material.customProgramCacheKey()).toMatch(/^soft:character:/);

      review.controls.setCamera(`hand_${side}`);
      const close = review.camera;
      close.aspect = 9 / 16;
      close.updateProjectionMatrix();
      close.updateWorldMatrix(true, false);
      const tipNdc = tip.clone().project(close);
      expect(Math.max(Math.abs(tipNdc.x), Math.abs(tipNdc.y))).toBeLessThan(1);
      const wristNdc = wrist.project(close);
      expect(
        Math.max(Math.abs(wristNdc.x), Math.abs(wristNdc.y)),
      ).toBeGreaterThan(1);

      const center = prop.getWorldPosition(new Vector3());
      const axis = new Vector3(0, 1, 0).transformDirection(prop.matrixWorld);
      const inward = new Vector3(
        0,
        0,
        side === 'L' ? -1 : 1,
      ).transformDirection(prop.parent!.matrixWorld);
      const centralPalm = new Raycaster(center, inward).intersectObject(
        body,
      )[0];
      expect(centralPalm.distance).toBeLessThan(0.016);
      // The grip crosses the distal palm at the metacarpophalangeal joints.
      let closest = Infinity,
        pinkyEdge = Infinity;
      for (let i = 0; i < body.geometry.attributes.position.count; i++) {
        const joint =
          body.skeleton.bones[body.geometry.attributes.skinIndex.getX(i)].name;
        const isPinky = joint.startsWith(side + '_Pinky');
        if (!(
          isPinky ||
          joint === side + '_Hand' ||
          (joint.startsWith(side + '_') &&
            /(Index|Mid|Ring|Pinky)1$/.test(joint))
        ))
          continue;
        const rel = body
          .localToWorld(body.getVertexPosition(i, new Vector3()))
          .sub(center);
        const along = rel.dot(axis);
        if (isPinky) pinkyEdge = Math.min(pinkyEdge, along);
        if (Math.abs(along) < 0.02)
          closest = Math.min(
            closest,
            rel.addScaledVector(axis, -along).length(),
          );
      }
      const overhang = pinkyEdge - tip.clone().sub(center).dot(axis);
      expect(overhang).toBeGreaterThan(0.005);
      expect(overhang).toBeLessThan(0.007);
      expect(closest).toBeLessThanOrEqual(0.008 * scale.x);
      const toCamera = cam.getWorldPosition(new Vector3()).sub(center);
      expect(MathUtils.radToDeg(axis.angleTo(toCamera))).toBeLessThan(30);
      const ndc = center.clone().project(cam);
      expect(
        Math.max(Math.abs(ndc.x), Math.abs(ndc.y), Math.abs(ndc.z)),
      ).toBeLessThan(1);
    }
    // Prop dimensions follow a change of model scale after attachment.
    const seatedScale = root.scale.clone();
    root.scale.multiplyScalar(0.9);
    for (const side of ['L', 'R']) checkWorldGrip(root, side);
    root.scale.copy(seatedScale);
    // Compare both arm chains against ART's absolute keys at frame 15.
    const reference = await load('char_baby_boy_newborn_tripo_v1');
    const referenceMixer = new AnimationMixer(reference.scene);
    referenceMixer
      .clipAction(reference.animations.find((clip) => clip.name === 'grasp')!)
      .play();
    referenceMixer.setTime(15 / 30);
    // At idle frame zero the clavicles have no breathing offset.
    baby.reviewPose({
      now: 0,
      wave: 0,
      grip: 1,
      lookPhase: 0,
      sway: 0,
      key: 'grasp',
      clipTime: 15 / 30,
      weight: 1,
    });
    for (const side of ['L', 'R']) {
      for (const joint of [
        'Clavicle',
        'Upperarm',
        'Forearm',
        'Hand',
        'Index3',
      ]) {
        const name = side + '_' + joint;
        const expected = reference.scene.getObjectByName(name)!.quaternion;
        expect(
          root.getObjectByName(name)!.quaternion.angleTo(expected),
          name,
        ).toBeLessThan(0.001);
      }
    }
    review.controls.pause(500);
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
    for (const side of ['L', 'R']) {
      for (const joint of ['Upperarm', 'Forearm', 'Hand']) {
        const name = side + '_' + joint;
        const expected = reference.scene.getObjectByName(name)!.quaternion;
        expect(
          root.getObjectByName(name)!.quaternion.angleTo(expected),
          name,
        ).toBeLessThan(0.002);
      }
    }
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
    ).toBe(false);
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
}, 90_000);

function mockRoomAssets() {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  return vi
    .spyOn(AssetLoader.prototype, 'load')
    .mockImplementation(async (key) => {
      const bytes = await readFile(
        new URL('../../public/assets/3d/' + key + '.glb', import.meta.url),
      );
      return loader.parseAsync(Uint8Array.from(bytes).buffer, '');
    });
}

test.each([screens.sleep.clip, screens.sleep.asleepClip])(
  'lamp with %s missing handles fallback and switches to the authored pose',
  async (missing) => {
    vi.stubGlobal('self', globalThis);
    vi.stubGlobal('createImageBitmap', async () => ({
      width: 2048,
      height: 2048,
    }));
    try {
      mockRoomAssets();
      vi.spyOn(AssetLoader.prototype, 'has').mockReturnValue(true);
      const loadTexture = vi.spyOn(AssetLoader.prototype, 'loadTexture');
      const room = await createRoomManager({} as WebGLRenderer, 32, false);
      room.baby.animations = room.baby.animations.filter(
        (clip) => clip.name !== missing,
      );
      const root = room.baby.scene;
      const controller = new BabyController(room.baby, 0);
      const enter = async (key: keyof typeof screens) => {
        const pose = (await room.resolve(key, 'tub'))();
        controller.setScreenClip(pose.clip, room.asleep, 0, pose.restLegs);
        return pose.clip;
      };
      const toggle = () =>
        controller.setLampClip(room.toggleLamp()!, room.asleep, 0);
      await enter('sleep');
      toggle();
      await enter('home');
      expect(await enter('sleep')).toBe(
        missing === screens.sleep.clip
          ? screens.sleep.asleepClip
          : screenConfig.fallbackClip,
      );
      expect(loadTexture).not.toHaveBeenCalled();

      if (missing === screens.sleep.clip) {
        toggle();
        await enter('sleep');
      }
      expect(root.position.toArray()).toEqual(
        screenConfig.fallbackPose.lie_idle.offset,
      );
      toggle();
      const target = room.asleep
        ? screens.sleep.asleepClip
        : screens.sleep.clip;
      controller.update(16, 16, createBaby(0), new Vector3(), false);
      expect(root.position.toArray()).toEqual(screens.sleep.offset);
      expect(root.rotation.toArray().slice(0, 3)).toEqual(
        screens.sleep.rotation,
      );
      const pelvis = root.getObjectByName('Pelvis')!;
      const actual = pelvis.getWorldPosition(new Vector3());
      const mixer = new AnimationMixer(root);
      mixer
        .clipAction(room.baby.animations.find((clip) => clip.name === target)!)
        .play();
      mixer.update(0.016);
      expect(
        actual.distanceTo(pelvis.getWorldPosition(new Vector3())),
      ).toBeLessThan(1e-5);
    } finally {
      vi.restoreAllMocks();
      vi.unstubAllGlobals();
    }
  },
);

test('loads rooms on demand and keeps one rig across fallback and delivered assets', async () => {
  const faceTextures = genderFaceTextures.boy;
  vi.stubGlobal('self', globalThis);
  vi.stubGlobal('createImageBitmap', async () => ({
    width: 2048,
    height: 2048,
  }));
  try {
    const delivered = new Set<string>([screens.home.room]);
    vi.spyOn(AssetLoader.prototype, 'has').mockImplementation((key) =>
      delivered.has(key),
    );
    const load = mockRoomAssets();
    const initTexture = vi.fn();
    const room = await createRoomManager(
      { initTexture } as unknown as WebGLRenderer,
      32,
      false,
    );
    expect(load.mock.calls.map(([key]) => key).sort()).toEqual(
      [tripoContract.key, 'items_newborn'].sort(),
    );
    const root = room.baby.scene;
    const baby = new BabyController(room.baby, 0);
    const body = root.getObjectByProperty('isSkinnedMesh', true) as SkinnedMesh;
    const enter = async (
      screen: keyof typeof screens,
      mode: 'tub' | 'changing' = 'tub',
    ) => {
      const pose = (await room.resolve(screen, mode))();
      baby.setScreenClip(pose.clip, room.asleep, 0, pose.restLegs);
      expect(room.screen).toBe(screen);
      expect(room.baby.scene).toBe(root);
      return pose;
    };
    const material = body.material as MeshStandardMaterial;
    const openEyes = material.map!;
    const maps = new Map<string, Texture>();
    const loadTexture = vi.spyOn(AssetLoader.prototype, 'loadTexture');
    loadTexture.mockImplementation(async (key) => {
      if (key === faceTextures.cry) throw new Error('Missing face');
      const map = new Texture({
        width: 2048,
        height: 2048,
        decode: async () => {},
      });
      maps.set(key, map);
      return map;
    });
    expect((await enter('home')).clip).toBe('stand_idle');
    expect(root.parent?.name).toBe('anchor_stand');
    room.camera.aspect = 9 / 16;
    room.camera.updateProjectionMatrix();
    baby.update(
      16,
      16,
      createBaby(0),
      room.camera.getWorldPosition(new Vector3()),
      false,
    );
    room.scene.updateMatrixWorld(true);
    body.computeBoundingBox();
    const bounds = body.boundingBox!.clone().applyMatrix4(body.matrixWorld);
    expect(bounds.min.y).toBeCloseTo(
      root.parent!.getWorldPosition(new Vector3()).y,
      3,
    );
    expect(bounds.min.clone().project(room.camera).y).toBeGreaterThan(-0.75);
    expect(bounds.max.clone().project(room.camera).y).toBeLessThan(0.8);

    const seat = room.scene.getObjectByName('bouncer')!;
    expect(seat.visible).toBe(true);
    expect((await enter('kitchen')).clip).toBe(screens.kitchen.clip);
    expect(seat.visible).toBe(true);
    expect(root.parent?.name).toBe('anchor_baby');
    await enter('bathroom');
    await enter('bathroom', 'changing');
    expect(room.mode).toBe('changing');
    expect(room.camera.name).toBe('cam_sleep');
    expect(root.parent?.name).toBe('anchor_bassinet');
    await enter('sleep');
    expect(room.toggleLamp()).toBe('sleep_idle');
    expect(room.asleep).toBe(true);
    expect(loadTexture).not.toHaveBeenCalled();
    const faces = room.faces!;
    faces.set('eyes_closed');
    expect(faces.face).toBe('neutral');
    expect(material.map).toBe(openEyes);

    vi.stubGlobal('document', {
      createElement: () => ({ getContext: () => ({ drawImage: vi.fn() }) }),
    });
    vi.stubGlobal('requestAnimationFrame', (frame: FrameRequestCallback) =>
      queueMicrotask(() => frame(0)),
    );
    const warn = vi.spyOn(console, 'warn');
    faces.preload();
    faces.preload();
    const count = Object.keys(faceTextures).length;
    await vi.waitFor(() =>
      expect(initTexture).toHaveBeenCalledTimes(count - 1),
    );
    expect(loadTexture).toHaveBeenCalledTimes(count);
    faces.set('eyes_closed');
    expect(faces.face).toBe('eyes_closed');
    expect(material.map).toBe(maps.get(faceTextures.eyes_closed));
    expect(material.map).toMatchObject({
      flipY: openEyes.flipY,
      colorSpace: openEyes.colorSpace,
      wrapS: openEyes.wrapS,
      wrapT: openEyes.wrapT,
      minFilter: openEyes.minFilter,
      magFilter: openEyes.magFilter,
    });
    await enter('home');
    faces.set('happy');
    expect(material.map).toBe(maps.get(faceTextures.happy));
    for (const face of ['cry', 'cry'] as const) {
      faces.set(face);
      expect(faces.face).toBe('neutral');
      expect(material.map).toBe(openEyes);
    }
    expect(
      warn.mock.calls.filter(
        ([message]) =>
          message === 'Optional face texture unavailable: ' + faceTextures.cry,
      ),
    ).toHaveLength(1);
    await enter('sleep');
    expect(room.asleep).toBe(true);
    expect(room.toggleLamp()).toBe('bassinet_idle');
    expect(
      vi
        .mocked(AssetLoader.prototype.load)
        .mock.calls.filter(([key]) => key === screenConfig.fallbackRoom),
    ).toHaveLength(1);

    delivered.add(screens.kitchen.room);
    const bedroom = room.scene;
    expect((await enter('kitchen')).clip).toBe(screens.kitchen.clip);
    expect(room.scene).not.toBe(bedroom);
    expect(bedroom.getObjectById(root.id)).toBeUndefined();
    const kitchen = room.scene;
    delivered.add(screens.bathroom.room);
    delivered.add(screens.sleep.room);
    for (const [screen, mode] of [
      ['home', 'tub'],
      ['kitchen', 'tub'],
      ['bathroom', 'tub'],
      ['bathroom', 'changing'],
      ['sleep', 'tub'],
    ] as const) {
      await enter(screen, mode);
      expect(root.scale.x).toBe(0.86);
      expect(root.position.toArray()).toEqual([0, 0, 0]);
      expect(root.quaternion.toArray()).toEqual([0, 0, 0, 1]);
      expect(room.camera.name).toBe(
        screen === 'home'
          ? 'cam_stand'
          : mode === 'changing'
            ? 'cam_changing'
            : 'cam_main',
      );
      room.scene.updateMatrixWorld(true);
      baby.update(
        16,
        16,
        createBaby(0),
        room.camera.getWorldPosition(new Vector3()),
        false,
      );
      room.scene.updateMatrixWorld(true);
      room.camera.aspect = 9 / 16;
      room.camera.updateProjectionMatrix();
      const ray = new Raycaster();
      body.computeBoundingSphere();
      body.computeBoundingBox();
      for (const collider of room.babyColliders.values()) {
        const point = collider
          .getWorldPosition(new Vector3())
          .project(room.camera);
        const sample = `${screen}/${mode}: ${collider.name}`;
        expect(
          Math.max(Math.abs(point.x), Math.abs(point.y)),
          sample,
        ).toBeLessThan(1);
        ray.setFromCamera(new Vector2(point.x, point.y), room.camera);
        expect(ray.intersectObject(body), sample).not.toHaveLength(0);
        if (collider.name === 'hit_head')
          expect(
            ray.intersectObjects([...room.babyColliders.values()])[0]?.object,
          ).toBe(collider);
      }
      const anchor = root.parent!.getWorldPosition(new Vector3());
      if (mode === 'changing' || screen === 'sleep' || screen === 'kitchen') {
        const bone = root
          .getObjectByName(screen === 'kitchen' ? 'Pelvis' : 'Spine01')!
          .getWorldPosition(new Vector3());
        const furniture = room.scene.getObjectByName('room_static')!;
        const down = new Raycaster(bone, new Vector3(0, -1, 0));
        const support = down.intersectObject(furniture)[0].point;
        const below = support.clone();
        below.y -= 0.3;
        body.computeBoundingSphere();
        // Sample the underside of the skinned back or bottom directly below the joint.
        const skin = new Raycaster(below, new Vector3(0, 1, 0)).intersectObject(
          body,
        )[0].point;
        expect(Math.abs(skin.y - support.y)).toBeLessThan(0.012);
      }
      if (mode === 'changing' || screen === 'sleep') {
        const head = root
          .getObjectByName('hit_head')!
          .getWorldPosition(new Vector3());
        expect(head.z).toBeLessThan(anchor.z);
        expect(root.parent!.name).toBe(
          mode === 'changing' ? 'anchor_changing' : 'anchor_bed',
        );
      }
      if (screen === 'bathroom') {
        const water = room.scene.getObjectByName('tub_water') as Mesh;
        const surface = water.material as MeshStandardMaterial;
        expect(surface.transparent).toBe(true);
        expect(surface.opacity).toBe(0.55);
        expect(surface.vertexColors).toBe(true);
      }
    }
    const shade = room.scene.getObjectByName('lamp_shade') as Mesh;
    room.camera.aspect = 9 / 16;
    room.camera.updateProjectionMatrix();
    const lamp = room.roomColliders.get('hit_lamp')!;
    const point = lamp.getWorldPosition(new Vector3()).project(room.camera);
    expect(Math.max(Math.abs(point.x), Math.abs(point.y))).toBeLessThan(1);
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2(point.x, point.y), room.camera);
    expect(
      ray.intersectObjects([...room.babyColliders.values(), lamp], false)[0]
        ?.object,
    ).toBe(lamp);
    expect(shade.geometry.getAttribute('color_1').count).toBe(
      shade.geometry.getAttribute('color').count,
    );
    const glow = shade.material as MeshStandardMaterial;
    const on = glow.emissiveIntensity;
    expect(on).toBeGreaterThan(0);
    room.lighting.toggle();
    room.lighting.update(500);
    expect(glow.emissiveIntensity).toBeCloseTo(on / 2);
    room.lighting.update(500);
    expect(glow.emissiveIntensity).toBe(0);

    await enter('sleep');
    await enter('kitchen');
    expect(room.scene).toBe(kitchen);
    expect(
      load.mock.calls.filter(([key]) => key === screens.kitchen.room),
    ).toHaveLength(1);
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
}, 60_000);

test('Tripo base poses preserve the authored skeleton and gaze follows anatomical axes', async () => {
  vi.stubGlobal('self', globalThis);
  vi.stubGlobal('createImageBitmap', async () => ({ width: 1, height: 1 }));
  try {
    mockRoomAssets();
    const loader = new AssetLoader();
    const asset = await loader.load(tripoContract.key);
    const reference = await loader.load(tripoContract.key);
    const controller = new BabyController(asset, 0, () => 0);
    const head = reference.scene.getObjectByName('Head')!;
    const bindFrame = head.getWorldQuaternion(new Quaternion()).invert();
    const mixer = new AnimationMixer(reference.scene);
    for (const clip of [
      'stand_idle',
      'highchair_idle',
      'tub_idle',
      'lie_idle',
      'sleep_idle',
      'stand_idle',
    ]) {
      const sleeping = clip === 'sleep_idle';
      const stats = { ...createBaby(0), asleep: sleeping };
      controller.setScreenClip(clip, sleeping, 0, false);
      const action = mixer.clipAction(
        reference.animations.find((c) => c.name === clip)!,
      );
      action.reset().play();
      for (const sign of [-1, 1]) {
        mixer.update(0.35);
        const frame = head
          .getWorldQuaternion(new Quaternion())
          .multiply(bindFrame);
        const forward = new Vector3(0, 0, 1);
        const target = new Vector3(sign, sign, 1)
          .applyQuaternion(frame)
          .add(head.getWorldPosition(new Vector3()));
        controller.update(350, action.time * 1000, stats, target, true);
        asset.scene.traverse((node) => {
          if (!(node instanceof Bone)) return;
          const expected = reference.scene.getObjectByName(node.name)!;
          const sample = `${clip} at ${action.time}s: ${node.name}`;
          expect(
            node.position.distanceTo(expected.position),
            sample,
          ).toBeLessThan(1e-6);
          expect(node.scale.distanceTo(expected.scale)).toBeLessThan(1e-6);
          // Sampled GLB quaternions can be slightly off unit length.
          const angle = node.quaternion
            .clone()
            .normalize()
            .angleTo(expected.quaternion.clone().normalize());
          if (node.name === 'Head' && !sleeping) {
            const actual = node
              .getWorldQuaternion(new Quaternion())
              .multiply(bindFrame);
            const direction = forward
              .applyQuaternion(actual)
              .applyQuaternion(frame.invert());
            expect(direction.x * sign).toBeGreaterThan(0.25);
            expect(direction.y * sign).toBeGreaterThan(0.15);
            const { yawDegrees, pitchDegrees } = CHARACTER.look.tripo;
            expect(angle, sample).toBeLessThan(
              MathUtils.degToRad(Math.hypot(yawDegrees, pitchDegrees)),
            );
          } else if (
            ['Spine01', 'Spine02', 'L_Clavicle', 'R_Clavicle', 'Head'].includes(
              node.name,
            )
          ) {
            // 3D kinetic gaze chain & breathing stay strictly within natural anatomical bounds.
            expect(angle, sample).toBeLessThan(MathUtils.degToRad(12));
          } else {
            expect(angle, sample).toBeLessThan(0.001);
          }
        });
      }
      action.stop();
    }
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});

test('bassinet reactions select their sleep clips and keep both hands clear of the chest', async () => {
  vi.stubGlobal('self', globalThis);
  vi.stubGlobal('createImageBitmap', async () => ({ width: 1, height: 1 }));
  try {
    mockRoomAssets();
    const loader = new AssetLoader();
    const asset = await loader.load(tripoContract.key);
    const controller = new BabyController(asset, 0, () => 0);
    const stats = createBaby(0);
    const point = new Vector3(0, 1, 1);
    const spine = asset.scene.getObjectByName('Spine02')!;
    const handL = asset.scene.getObjectByName('L_Hand')!;
    const handR = asset.scene.getObjectByName('R_Hand')!;

    for (const key of ['cry', 'laugh', 'giggle', 'refuse', 'yawn'] as const) {
      controller.setScreenClip('bassinet_idle', false, 0, false, 'sleep');
      expect(controller.react(key, 0)).toBe(true);
      expect(controller.reactionClip).toBe(`react_${key}_sleep`);
      // Sample the blended pose 500 ms into the reaction.
      controller.update(500, 500, stats, point, false);
      asset.scene.updateMatrixWorld(true);
      const chestPos = spine.getWorldPosition(new Vector3());
      const distL = handL.getWorldPosition(new Vector3()).distanceTo(chestPos);
      const distR = handR.getWorldPosition(new Vector3()).distanceTo(chestPos);
      expect(distL, `${key} L_Hand`).toBeGreaterThan(0.075);
      expect(distR, `${key} R_Hand`).toBeGreaterThan(0.075);
    }
    for (const [key, clip] of [
      ['pet', 'react_pet_sleep'],
      ['soothe', 'react_soothe_sleep'],
      ['wave_arms', 'react_giggle_sleep'],
    ] as const) {
      controller.setScreenClip('bassinet_idle', false, 0, false, 'sleep');
      expect(controller.react(key, 0)).toBe(true);
      expect(controller.reactionClip).toBe(clip);
    }
    for (const side of ['L', 'R'] as const) {
      controller.setScreenClip('bassinet_idle', false, 0, false, 'sleep');
      expect(
        controller.react('kick', 0, { zone: `foot_${side}`, point: null }),
      ).toBe(true);
      expect(controller.reactionClip).toBe(`react_kick_${side}_sleep`);
    }
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  }
});
