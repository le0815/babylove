import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';

const frameMs = 1000 / 60;
const views = [
  [0, 15],
  [45, 25],
  [85, 33],
  [270, 35],
  [315, 24],
  [10, 66],
];
const arms = /^(shoulder|upperarm|forearm|hand)_[LR]$/;

function peak(frames, filter, count = frames.length) {
  let result = { deg: 0 };
  for (let i = 1; i < Math.min(frames.length, count + 1); i++) {
    for (const [bone, q] of Object.entries(frames[i].q)) {
      if (!filter.test(bone)) continue;
      const p = frames[i - 1].q[bone];
      const dot = q.slice(0, 4).reduce((sum, v, j) => sum + v * p[j], 0);
      const length =
        Math.hypot(...q.slice(0, 4)) * Math.hypot(...p.slice(0, 4));
      const deg =
        (2 * Math.acos(Math.min(1, Math.abs(dot) / length)) * 180) / Math.PI;
      if (deg > result.deg) result = { deg, bone, frame: i };
    }
  }
  return result;
}

function clipPlan(name) {
  const room = /sleep|bassinet|wake/.test(name)
    ? 'sleep'
    : /highchair|seat|bottle/.test(name)
      ? 'kitchen'
      : /tub/.test(name)
        ? 'bathroom'
        : /lie|^react_kick(?:_[LR])?$/.test(name)
          ? 'changing'
          : 'home';
  const key = name.startsWith('react_') ? name.split('_')[1] : name;
  const kind = ['fall_asleep', 'wake_up'].includes(name)
    ? 'transition'
    : name.startsWith('react_') || ['grasp', 'wave_arms'].includes(name)
      ? 'overlay'
      : 'base';
  return {
    name,
    room,
    kind,
    key: key === 'bottle' ? 'eat' : key,
    loop: /^react_(pet|cry|bottle)/.test(name),
  };
}

async function skin(page, path, go) {
  // Compare both meshes under exactly the same animation and camera.
  await page.evaluate(async () => {
    const { AssetLoader } = await import('/src/game/assets/AssetLoader.ts');
    const {
      AnimationMixer,
      AnimationUtils,
      PerspectiveCamera,
      Quaternion,
      Vector3,
    } = await import('/node_modules/three/build/three.module.js');
    const reference = await new AssetLoader({
      assets: [
        {
          key: 'reference',
          type: 'glb',
          file: '/playwright-report/review3/t5m2-skin-reference.glb',
        },
      ],
    }).load('reference');
    window.review.skin = (base, overlay, bone, az, el, time) => {
      const {
        renderer,
        active: { rooms },
      } = window.reviewAccess();
      const { scene } = rooms;
      const root = rooms.baby.scene;
      const mixer = new AnimationMixer(root);
      mixer
        .clipAction(reference.animations.find(({ name }) => name === base))
        .play();
      mixer.update(time);
      if (overlay) {
        const raised = reference.animations.find(
          ({ name }) => name === overlay,
        );
        const clip = raised.clone();
        clip.tracks = clip.tracks.filter(({ name }) =>
          /^[LR]_(Clavicle|Upperarm|Forearm|Hand)\.quaternion$/.test(name),
        );
        AnimationUtils.makeClipAdditive(clip, 0, raised);
        const action = mixer.clipAction(clip).play();
        action.time = time;
        mixer.update(0);
      }
      scene.updateMatrixWorld(true);
      const target = root.getObjectByName(bone).getWorldPosition(new Vector3());
      const basis = root.getWorldQuaternion(new Quaternion());
      const camera = new PerspectiveCamera(39, 1.15, 0.025, 30);
      const radians = Math.PI / 180;
      camera.position
        .set(
          Math.sin(az * radians) * Math.cos(el * radians),
          Math.sin(el * radians),
          Math.cos(az * radians) * Math.cos(el * radians),
        )
        .applyQuaternion(basis)
        .multiplyScalar(0.28)
        .add(target);
      camera.lookAt(target);
      const size = renderer.getSize(new Vector3());
      const dpr = renderer.getPixelRatio();
      const room = scene.getObjectByName('room_static');
      const visible = room.visible;
      const property = Object.getOwnPropertyDescriptor(rooms, 'scene');
      room.visible = false;
      Object.defineProperty(rooms, 'scene', { value: null });
      try {
        renderer.setDrawingBufferSize(368, 320, 1);
        renderer.render(scene, camera);
        return renderer.domElement.toDataURL('image/jpeg', 0.93);
      } finally {
        renderer.setDrawingBufferSize(size.x, size.y, dpr);
        Object.defineProperty(rooms, 'scene', property);
        room.visible = visible;
        mixer.stopAllAction();
      }
    };
  });
  for (const [name, room, base, overlay, time] of [
    ['stand', 'home', 'stand_idle', null, 0.3],
    ['seat', 'kitchen', 'highchair_idle', null, 0.3],
    ['lie', 'changing', 'lie_idle', null, 0.3],
    ['raised', 'home', 'stand_idle', 'wave_arms', 0.8],
  ]) {
    await go(room);
    for (const [part, bone, angles] of [
      [
        'shoulder',
        'L_Upperarm',
        [
          [25, 24],
          [70, 38],
        ],
      ],
      [
        'elbow',
        'L_Forearm',
        [
          [55, 25],
          [100, 24],
        ],
      ],
      [
        'hip',
        'Pelvis',
        [
          [-25, 25],
          [62, 35],
        ],
      ],
      [
        'wrist',
        'L_Hand',
        [
          [50, 32],
          [100, 25],
        ],
      ],
      [
        'thigh',
        'L_Thigh',
        [
          [30, 25],
          [90, 25],
        ],
      ],
    ]) {
      for (const [index, [az, el]] of angles.entries()) {
        const image = await page.evaluate(
          (args) => window.review.skin(...args),
          [base, overlay, bone, az, el, time],
        );
        await writeFile(
          `${path}/skin-${name}-${part}-${index}.jpg`,
          Buffer.from(image.split(',')[1], 'base64'),
        );
      }
    }
  }
}

// Run beside review3/run.mjs, with the pre-A5.M1 GLB as t5m2-skin-reference.glb.
export async function main({
  set,
  run,
  save,
  snap,
  path,
  page,
  go: navigate,
  point,
}) {
  const before = process.env.T5M2_BEFORE === '1';
  const capture = set === 'false';
  await page.evaluate(async () => {
    await (await import('/playwright-report/review3/extend.js')).setup();
    const snapshot = window.review.snapshot;
    window.review.snapshot = () => {
      const frame = snapshot();
      const { baby } = window.reviewAccess().active;
      for (const side of ['L', 'R']) {
        const key = 'shoulder_' + side;
        frame.q[key] = baby.bones.get(key).bone.quaternion.toArray();
      }
      return frame;
    };
  });
  const step = (n) => run('step', n, true);
  const go = async (room) => {
    await run('reset');
    await navigate(room);
    await page.evaluate(() => {
      const { baby } = window.reviewAccess().active;
      baby.playIdle(baby.idleClip);
    });
  };
  const images = async (name) => {
    if (!capture || before) return;
    for (const [index, [az, el]] of views.entries())
      await snap(
        `${path}/${name}-${index}.png`,
        az,
        el,
        0.84,
        0.06,
        false,
        0.5,
      );
  };
  const react = (key) =>
    page.evaluate((key) => {
      const { baby } = window.reviewAccess().active;
      baby.react(key, performance.now(), undefined, 100);
      if (key === 'cry') baby.state.endsAt = performance.now() + 1100;
    }, key);
  const metrics = {};
  await page.evaluate(async () => {
    await (
      await import('/playwright-report/review3/trace-secondary.js')
    ).setup();
  });
  for (const room of ['kitchen', 'bathroom', 'home', 'sleep']) {
    for (const key of room === 'sleep' ? ['cry', 'laugh', 'soothe'] : ['cry']) {
      for (const off of key === 'cry' && room !== 'sleep'
        ? [false, true]
        : [false]) {
        await go(room);
        await run('secondary', off);
        const intro = await step(20);
        await react(key);
        const name = `${room}-${key}${off ? '-no-secondary' : ''}`;
        const first = await step(33);
        if (room === 'sleep') await images('bassinet-' + key);
        const frames = [intro.at(-1), ...first, ...(await step(123))];
        metrics[name] = {
          clip: first[0].clip,
          arm380: peak(frames, arms, Math.floor(380 / frameMs)),
          arm550: peak(frames, arms, 33),
          armAll: peak(frames, arms),
        };
        await save(name, frames);
      }
    }
  }
  await run('secondary', false);
  for (const room of ['home', 'kitchen', 'bathroom', 'changing', 'sleep']) {
    for (const side of ['L', 'R']) {
      await go(room);
      const intro = await step(20);
      const target = 'hit_foot_' + side;
      const p = await point(target);
      await page.mouse.click(p.x, p.y);
      const first = await step(18);
      const name = `${room}-foot-${side}`;
      const started = first.find((f) => f.reaction === 'kick');
      assert.ok(p.exact && started?.hit?.[1] === target, name);
      if (started && (room === 'sleep' || room === 'changing'))
        await images(name);
      const frames = [intro.at(-1), ...first, ...(await step(78))];
      metrics[name] = {
        exact: p.exact,
        hit: frames.at(-1).hit,
        clip: started?.clip,
        arm380: peak(frames, arms, 22),
        armAll: peak(frames, arms),
        leftLeg: peak(frames, /^(thigh|shin|foot)_L$/),
        rightLeg: peak(frames, /^(thigh|shin|foot)_R$/),
      };
      await save(name, frames);
    }
  }
  await save('metrics', metrics);
  if (capture) {
    const names = await page.evaluate(() =>
      window
        .reviewAccess()
        .active.rooms.baby.animations.map(({ name }) => name),
    );
    const plans = names
      .filter((name) => before || name !== 'lie_idle_d')
      .map(clipPlan);
    for (const room of ['home', 'kitchen', 'bathroom', 'changing', 'sleep']) {
      await go(room);
      for (const plan of plans.filter((plan) => plan.room === room)) {
        await run('reset');
        if (
          room === 'sleep' &&
          (await page.evaluate(() => !window.__babylove.lampOn))
        ) {
          await page.evaluate(() => window.__babylove.setLamp(true));
          await run('step', 360);
        }
        if (plan.name === 'wake_up' || plan.name === 'react_wake') {
          await page.evaluate(() => window.__babylove.setLamp(false));
          await run('step', 360);
        }
        await page.evaluate(async (room) => {
          const { screens, changingView } =
            await import('/src/config/screens.ts');
          const { baby, rooms } = window.reviewAccess().active;
          const screen = room === 'changing' ? changingView : screens[room];
          const clip =
            room === 'sleep' && rooms.asleep ? screen.asleepClip : screen.clip;
          baby.setScreenClip(
            clip,
            rooms.asleep,
            performance.now(),
            baby.useRestLegs,
            screen.reactionPose,
          );
        }, room);
        const intro = await step(20);
        let duration;
        if (plan.kind === 'transition') {
          await run('reset');
          await page.evaluate(
            (on) => window.__babylove.setLamp(on),
            plan.name === 'wake_up',
          );
          duration = await page.evaluate(
            (name) =>
              window.reviewAccess().active.baby.clips.get(name).duration,
            plan.name,
          );
        } else {
          const prep = await run('clipPrep', plan);
          assert.ok(prep.loaded, plan.name);
          duration = prep.duration;
        }
        const frames = [
          intro.at(-1),
          ...(await step(Math.ceil((duration + 0.6) * 60))),
        ];
        assert.ok(
          frames.some((f) =>
            plan.kind === 'overlay'
              ? plan.name === 'grasp'
                ? f.clip === 'grasp_L'
                : f.clip === plan.name
              : f.idle === plan.name,
          ),
          plan.name,
        );
        metrics[plan.name] = {
          arm380: peak(frames, arms, 22),
          armAll: peak(plan.kind === 'base' ? frames.slice(1) : frames, arms),
          headAll: peak(
            plan.kind === 'base' ? frames.slice(1) : frames,
            /^head$/,
          ),
        };
      }
    }
    await save('metrics', metrics);
    await skin(page, path, go);
    if (!before) {
      await go('sleep');
      for (const [width, height] of [
        [360, 640],
        [1920, 1080],
      ]) {
        await page.setViewportSize({ width, height });
        await step(4);
        await page.evaluate(() => {
          const {
            renderer,
            active: { rooms },
          } = window.reviewAccess();
          const { scene, camera } = rooms;
          const property = Object.getOwnPropertyDescriptor(rooms, 'scene');
          Object.defineProperty(rooms, 'scene', { value: null });
          try {
            renderer.render(scene, camera);
          } finally {
            Object.defineProperty(rooms, 'scene', property);
          }
        });
        await page.screenshot({
          path: `${path}/viewport-${width}x${height}.png`,
        });
      }
    }
  }
  await save('metrics', metrics);
  console.log(set, Object.keys(metrics).length, 'T5.M2');
}
