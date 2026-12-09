import assert from 'node:assert/strict';

// Copy beside review3/run.mjs and select this suite to use its fixed clock.
export async function main({
  set,
  run,
  save,
  snap,
  path,
  page,
  go: navigate,
  point,
  item,
}) {
  await page.evaluate(async () => {
    const base = '/playwright-report/review3/';
    for (const file of ['extend.js', 'gaze.js', 'trace-secondary.js']) {
      (await import(base + file)).setup();
    }
  });
  const baseline = process.env.T5M1_BASELINE === '1';
  const onlyBottle = process.env.T5M1_BOTTLE_ONLY === '1';
  const go = async (room) => {
    await page.evaluate(() => window.reviewAccess().active.baby.playIdle(null));
    await navigate(room);
  };
  const step = (n) => run('step', n, true);
  const reaction = (key) =>
    page.evaluate((reaction) => {
      const { baby } = window.reviewAccess().active;
      baby.react(reaction, performance.now(), undefined, 100);
      if (reaction === 'cry') baby.state.endsAt = performance.now() + 1100;
    }, key);
  const views = async (name) => {
    for (const [i, [azimuth, elevation]] of [
      [0, 8],
      [45, 18],
      [85, 12],
      [270, 12],
      [315, 18],
      [10, 55],
    ].entries()) {
      await snap(
        path + '/' + name + '-' + i + '.png',
        azimuth,
        elevation,
        0.93,
        0.08,
        false,
        0.46,
      );
    }
  };
  for (const room of onlyBottle ? [] : ['kitchen', 'bathroom', 'home']) {
    for (const stop of ['expire', 'soothe', 'navigate']) {
      const traces = [];
      for (const off of [false, true]) {
        await go(room);
        await page.evaluate(
          async ({ room, off }) => {
            const { screens } = await import('/src/config/screens.ts');
            const { baby } = window.reviewAccess().active;
            window.review.secondary(off);
            baby.setScreenClip(
              screens[room].clip,
              false,
              performance.now(),
              baby.useRestLegs,
              baby.reactionPose,
            );
            // Match the idle phase between the ordinary and A/B runs.
            baby.playIdle(baby.idleClip);
          },
          { room, off },
        );
        const frames = await step(20);
        assert.ok(
          frames[0].idle?.endsWith(
            {
              kitchen: 'highchair_idle',
              bathroom: 'tub_idle',
              home: 'stand_idle',
            }[room],
          ),
        );
        await reaction('cry');
        frames.push(...(await step(35)));
        assert.equal(frames.at(-1).reaction, 'cry');
        if (!baseline && !off && stop === 'expire') await views('cry-' + room);
        if (stop === 'soothe') await reaction('soothe');
        if (stop === 'navigate') {
          const navigation = go(room === 'home' ? 'kitchen' : 'home');
          let done = false;
          void navigation.then(
            () => (done = true),
            () => (done = true),
          );
          for (let frame = 0; frame < 150 && !done; frame++) {
            frames.push(
              await page.evaluate(() => {
                window.reviewStep();
                return {
                  ...window.review.snapshot(),
                  opacity: Number(
                    getComputedStyle(document.querySelector('#scene')).opacity,
                  ),
                };
              }),
            );
            await new Promise((resolve) => setTimeout(resolve, 15));
          }
          await navigation;
        }
        frames.push(...(await step(62)));
        traces.push({ off, frames });
      }
      await save('cry-' + room + '-' + stop, traces);
    }
  }

  await page.evaluate(() => window.review.secondary(false));
  await go('home');
  await go('kitchen');
  await step(20);
  await item('milk_bottle');
  const feed = await step(35);
  assert.equal(feed.at(-1).flight?.phase, 'hold');
  for (const frame of [19, 55]) {
    const elapsed = feed.at(-1).flight.elapsed;
    feed.push(...(await step(frame - Math.round((elapsed * 60) / 1000))));
    if (!baseline) {
      const { dir, flight } = feed.at(-1);
      const intoFace = -dir.reduce(
        (dot, value, axis) => dot + value * flight.axis[axis],
        0,
      );
      assert.ok(
        intoFace >= Math.cos((22 * Math.PI) / 180) - 1e-5,
        'Bottle axis follows the head',
      );
      await views('bottle-' + Math.round(flight.elapsed));
    }
  }
  await save('bottle', feed);
  if (onlyBottle) return;

  await go('home');
  await step(18);
  const p = await point('hit_head');
  const { mouse } = page;
  await mouse.move(p.x, p.y);
  await mouse.down();
  const pet = [];
  for (let i = 0; i < 100; i++) {
    await mouse.move(
      p.x + 15 * Math.sin(i * 0.55),
      p.y + 7 * Math.cos(i * 0.55),
    );
    pet.push(
      ...(await page.evaluate(() => {
        const rows = [];
        for (let j = 0; j < 3; j++) {
          window.reviewStep();
          const action =
            window.reviewAccess().active.baby.tripoClips.active?.action;
          rows.push({
            ...window.review.summary(),
            weight: action?.getEffectiveWeight(),
          });
        }
        return rows;
      })),
    );
  }
  await mouse.up();
  assert.ok(pet.some((f) => f.pet));
  await save('pet', pet);

  const gaze = [];
  for (const room of ['home', 'kitchen', 'bathroom', 'changing', 'sleep']) {
    await go(room);
    await step(15);
    const head = await point('hit_head');
    await mouse.move(head.x, head.y);
    await mouse.down();
    const segments = [];
    for (const [dx, dy] of [
      [-100, 0],
      [100, 0],
      [0, -86],
      [0, 90],
    ]) {
      await mouse.move(head.x + dx, head.y + dy, { steps: 4 });
      segments.push(await step(32));
    }
    await mouse.up();
    gaze.push({ room, segments });
  }
  await save('gaze', gaze);

  await go('home');
  await go('sleep');
  for (const key of ['cry', 'soothe', 'laugh']) {
    await go('home');
    await go('sleep');
    const bassinet = await step(20);
    await reaction(key);
    bassinet.push(...(await step(156)));
    await save('bassinet-' + key, bassinet);
  }

  if (!baseline) {
    await go('kitchen');
    await step(10);
    for (const [width, height] of [
      [360, 640],
      [390, 844],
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
        // Let the observer's render wrapper pass through this one frame.
        const property = Object.getOwnPropertyDescriptor(rooms, 'scene');
        Object.defineProperty(rooms, 'scene', { value: null });
        try {
          renderer.render(scene, camera);
        } finally {
          Object.defineProperty(rooms, 'scene', property);
        }
      });
      await page.screenshot({
        path: path + '/viewport-' + width + 'x' + height + '.png',
      });
    }
  }
  console.log(set, 'T5.M1');
}
