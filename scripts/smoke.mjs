import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { chromium } from 'playwright';
import { createServer } from 'vite';

const fixture = JSON.parse(
  await readFile(
    new URL('../tests/fixtures/save-v4.json', import.meta.url),
    'utf8',
  ),
);
const previewDir = new URL('../assets/previews/3d/t49/', import.meta.url);
const faceDir = new URL('../playwright-report/t411/', import.meta.url);
const server = await createServer({ server: { host: '127.0.0.1' } });
const timeout = 25_000;
let browser;

try {
  await mkdir(faceDir, { recursive: true });
  await server.listen();
  const [url] = server.resolvedUrls.local;
  browser = await chromium.launch({
    channel: 'chrome',
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });

  async function checkPage(viewport, run) {
    const page = await browser.newPage({ viewport, deviceScaleFactor: 1 });
    page.setDefaultTimeout(timeout);
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text());
    });
    try {
      await run(page);
    } finally {
      await page.close();
      assert.deepEqual(errors, [], 'Browser console and uncaught errors');
    }
  }

  async function open(page) {
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__babylove?.ready);
  }

  function button(page, name) {
    return page.getByRole('button', { name, exact: true });
  }

  function screen(page, name) {
    return page.waitForFunction(
      (key) =>
        window.__babylove?.screen === key &&
        document.querySelector('#scene').style.opacity === '1',
      name,
    );
  }

  function save(page) {
    return page.evaluate(() =>
      JSON.parse(localStorage.getItem('babylove.save')),
    );
  }

  async function claimGift(page) {
    await button(page, 'Nhận quà').click();
    await page.locator('dialog[open]').waitFor({ state: 'hidden' });
  }

  function screenshotFace(page, name) {
    return page.screenshot({ path: new URL(name + '.png', faceDir).pathname });
  }

  async function tapHead(page, reaction = 'laugh') {
    const { head, lastTap } = await page.evaluate(() => ({
      head: window.__babylove.screenPointOf('hit_head'),
      lastTap: window.__babylove.lastGesture?.gesture.t ?? -1,
    }));
    assert.ok(head, 'Head collider is present');
    await page.mouse.click(head.x, head.y);
    await page.waitForFunction(
      ({ reaction, lastTap }) => {
        const game = window.__babylove;
        const event = game.lastGesture;
        if (
          event?.target !== 'hit_head' ||
          event.gesture.type !== 'tap' ||
          event.gesture.t <= lastTap ||
          game.reaction !== reaction
        )
          return false;
        return (
          reaction !== 'laugh' ||
          ((game.face === 'surprise' || game.face === 'happy') &&
            performance.now() - event.gesture.t <= 400)
        );
      },
      { reaction, lastTap },
      reaction === 'laugh' ? { timeout: 400 } : undefined,
    );
  }

  // A real pointer interaction is required for Web Audio and for the hit test.
  await checkPage({ width: 390, height: 844 }, async (page) => {
    const audioRequests = [];
    page.on('response', (response) => {
      if (response.ok() && response.url().includes('/assets/audio/'))
        audioRequests.push(response.url().split('/').pop().split('.')[0]);
    });
    const heard = async (clip) => {
      await page.waitForResponse(
        (response) =>
          response.ok() &&
          new RegExp('/' + clip + '\\.(ogg|m4a)$').test(response.url()),
      );
    };

    await open(page);
    assert.deepEqual(audioRequests, [], 'Audio is untouched before user input');
    await button(page, 'Bé mới').click();
    await page.locator('input[name="babyName"]').fill('Bé Kem');
    await Promise.all([heard('day'), button(page, 'Bắt đầu').click()]);
    await screen(page, 'home');
    await page.getByText('Chạm vào bé nhé!').waitFor();
    await Promise.all([heard('laugh'), tapHead(page)]);
    await page.getByText('Bé đói rồi', { exact: true }).waitFor();
    assert.equal((await save(page)).tutorial, 'food');

    await page.locator('[data-screen="kitchen"]').click();
    await screen(page, 'kitchen');
    await tapHead(page);
    await page.getByText('Chạm bình sữa cho bé bú').waitFor();
    const stock = (await save(page)).inventory.counts.milk_bottle;
    await Promise.all([
      heard('suckle'),
      page.locator('.item-tray [data-item="milk_bottle"]').click(),
    ]);
    await page.waitForFunction(() => window.__babylove.face === 'suck');
    await screenshotFace(page, 'kitchen-suck');
    await page.getByText('Đến phòng Tắm').waitFor();
    const fed = await save(page);
    assert.equal(fed.tutorial, 'bath');
    assert.equal(fed.inventory.counts.milk_bottle, stock - 1);
    assert.ok(fed.baby.fullness > 95);

    await button(page, 'Bỏ qua').click();
    await button(page, 'Đã hiểu').click();
    await claimGift(page);
    const before = await save(page);
    await button(page, 'Cửa hàng').click();
    await page.locator('.shop [data-item="milk_bottle"]').click();
    await Promise.all([
      heard('buy'),
      page.locator('.shop-detail button').click(),
    ]);
    const bought = await save(page);
    assert.equal(
      bought.inventory.counts.milk_bottle,
      before.inventory.counts.milk_bottle + 1,
    );
    assert.equal(bought.progress.coins, before.progress.coins - 5);
    await button(page, 'Đóng').click();

    await page.locator('[data-screen="bathroom"]').click();
    await screen(page, 'bathroom');
    await tapHead(page);
    await button(page, 'Thay tã').click();
    await page.waitForFunction(() => window.__babylove.mode === 'changing');
    await screen(page, 'bathroom');
    await tapHead(page);

    await page.locator('[data-screen="sleep"]').click();
    await screen(page, 'sleep');
    await tapHead(page);
    await Promise.all([heard('lullaby'), button(page, 'Tắt đèn').click()]);
    await page.waitForFunction(
      () => window.__babylove.asleep && !window.__babylove.lampOn,
    );
    // Let the bassinet pose settle, then use the posed collider in the dark.
    await page.waitForFunction(
      () =>
        window.__babylove.face === 'eyes_closed' &&
        window.__babylove.idleClip?.startsWith('sleep_idle'),
    );
    await tapHead(page, 'sleep_stir');
    await tapHead(page, 'sleep_stir');
    await page.waitForFunction(() => window.__babylove.reaction === 'sleep');
    assert.equal(await page.evaluate(() => window.__babylove.asleep), true);
    assert.equal((await save(page)).baby.asleep, true);
    for (const room of ['home', 'kitchen', 'bathroom', 'sleep']) {
      await page.locator('[data-screen="' + room + '"]').click();
      await screen(page, room);
    }
    assert.equal((await save(page)).baby.asleep, true);
    console.log(
      'PASS fresh game, tutorial 1–3, milk purchase, head taps in all poses, sleep stir and audio requests',
    );
  });

  async function loadFixture(page, mockTimers = false) {
    const time = fixture.savedAt + 60_000;
    if (mockTimers) await page.clock.install({ time });
    else await page.clock.setFixedTime(time);
    await page.addInitScript((old) => {
      if (!localStorage.getItem('babylove.save'))
        localStorage.setItem('babylove.save', JSON.stringify(old));
    }, fixture);
    await open(page);
    await button(page, 'Tiếp tục').click();
    await screen(page, 'home');
    await claimGift(page);
    await page.locator('.tutorial-guide').waitFor({ state: 'hidden' });
    const migrated = await save(page);
    assert.equal(migrated.version, 5);
    assert.equal(migrated.tutorial, 'done');
    assert.deepEqual(migrated.profile, fixture.profile);
    assert.equal(
      migrated.inventory.counts.milk_bottle,
      fixture.inventory.counts.milk_bottle,
    );
  }

  await checkPage({ width: 360, height: 640 }, async (page) => {
    await page.route('**/assets/audio/day.ogg', (route) =>
      route.fulfill({ status: 200, body: 'unsupported audio' }),
    );
    await Promise.all([
      page.waitForResponse(
        (response) => response.ok() && response.url().endsWith('/day.m4a'),
      ),
      loadFixture(page),
    ]);
    await button(page, 'Cài đặt').click();
    for (const name of ['Nhạc', 'Âm thanh', 'Rung'])
      await page.getByRole('switch', { name, exact: true }).uncheck();
    assert.deepEqual(
      await page.evaluate(() =>
        JSON.parse(localStorage.getItem('babylove.settings')),
      ),
      { music: false, effects: false, vibration: false },
    );
    assert.equal((await save(page)).tutorial, 'done');
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__babylove?.ready);
    await button(page, 'Tiếp tục').click();
    await screen(page, 'home');
    await button(page, 'Cài đặt').click();
    for (const name of ['Nhạc', 'Âm thanh', 'Rung'])
      assert.equal(
        await page.getByRole('switch', { name, exact: true }).isChecked(),
        false,
      );
    console.log(
      'PASS v4 save, no tutorial, AAC fallback and preferences survive reload',
    );
  });

  async function pauseClock(page) {
    await page.clock.pauseAt((await page.evaluate(() => Date.now())) + 500);
  }

  for (const [width, height] of [
    [360, 640],
    [390, 844],
    [1920, 1080],
  ]) {
    await checkPage({ width, height }, async (page) => {
      await loadFixture(page, true);
      // The suck atlas is last in the preload queue.
      await page.evaluate(() => window.__babylove.forceFace('suck'));
      await page.waitForFunction(() => window.__babylove.face === 'suck');
      await pauseClock(page);
      const mobileProof = width === 390;
      const faces = mobileProof
        ? [
            'neutral',
            'eyes_closed',
            'happy',
            'cry',
            'pout',
            'sleepy',
            'yawn',
            'surprise',
          ]
        : ['happy'];
      for (const face of faces) {
        await page.evaluate((key) => window.__babylove.forceFace(key), face);
        await page.clock.runFor(32);
        assert.equal(await page.evaluate(() => window.__babylove.face), face);
        await screenshotFace(
          page,
          mobileProof
            ? 'home-' + face
            : 'home-' + face + '-' + width + 'x' + height,
        );
      }
      await page.evaluate(() => window.__babylove.forceFace(null));
      if (!mobileProof) return;
      await page.clock.resume();
      await page.waitForFunction(() => window.__babylove.face === 'neutral');

      await page.locator('[data-screen="sleep"]').click();
      await screen(page, 'sleep');
      // Pause the in-page clock so screenshots cannot run past a face phase.
      await pauseClock(page);
      await page.evaluate(() => window.__babylove.setLamp(false));
      async function captureFace(advanceMs, face, file) {
        await page.clock.fastForward(advanceMs);
        assert.equal(await page.evaluate(() => window.__babylove.face), face);
        await screenshotFace(page, file);
      }

      await captureFace(300, 'sleepy', 'sleep-1-sleepy');
      await captureFace(600, 'yawn', 'sleep-2-yawn');
      assert.equal(
        await page.evaluate(() => window.__babylove.reaction),
        'yawn',
      );
      await captureFace(1050, 'sleepy', 'sleep-3-settle');
      await captureFace(750, 'eyes_closed', 'sleep-4-closed');
      assert.match(
        await page.evaluate(() => window.__babylove.idleClip),
        /^sleep_idle/,
      );

      await page.evaluate(() => window.__babylove.setLamp(true));
      await captureFace(60, 'eyes_closed', 'wake-1-closed');
      await captureFace(340, 'sleepy', 'wake-2-sleepy');
      await captureFace(370, 'eyes_closed', 'wake-3-blink');
      await captureFace(230, 'neutral', 'wake-4-neutral');
      assert.equal(await page.evaluate(() => window.__babylove.asleep), false);
      console.log(
        'PASS head-tap expressions, feeding, sleep and wake faces, and 390×844 face screenshots',
      );
    });
  }

  if (process.argv.includes('--previews')) {
    await mkdir(previewDir, { recursive: true });
    for (const [width, height] of [
      [360, 640],
      [390, 844],
      [1920, 1080],
    ]) {
      await checkPage({ width, height }, async (page) => {
        await loadFixture(page, true);
        await button(page, 'Cài đặt').click();
        await page.screenshot({
          path: new URL('settings-' + width + 'x' + height + '.png', previewDir)
            .pathname,
        });
        await button(page, 'Đóng').click();
        await page.evaluate(() => {
          window.__babylove.setStat('health', 18);
          window.__babylove.setStat('fullness', 18);
        });
        await page.locator('.health-warning').waitFor();
        const kitchen = page.locator('[data-screen="kitchen"].low');
        await kitchen.waitFor();
        assert.equal(
          await kitchen.evaluate(
            (node) => getComputedStyle(node).animationDuration,
          ),
          '3s',
        );
        assert.notEqual(
          await page.evaluate(() => window.__babylove.reaction),
          'cry',
        );
        // Advance beyond the latest possible first cry without rendering 40 seconds of frames.
        await page.clock.fastForward(41_000);
        await page.waitForFunction(() => window.__babylove.reaction === 'cry');
        await page.clock.runFor(510);
        assert.ok(
          await page.evaluate(() => window.__babylove.particleCount > 0),
          'Cry emits tears',
        );
        await page.screenshot({
          path: new URL('needs-' + width + 'x' + height + '.png', previewDir)
            .pathname,
        });
        await page.clock.fastForward(3500);
        assert.notEqual(
          await page.evaluate(() => window.__babylove.reaction),
          'cry',
        );
      });
      console.log(
        'PASS settings and crying/health/room previews at ' +
          width +
          '×' +
          height,
      );
    }
  }
} finally {
  await browser?.close();
  await server.close();
}
