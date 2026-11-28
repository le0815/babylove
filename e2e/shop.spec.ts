import { seedGame, continueGame } from './helpers';
import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await seedGame(page);
});
const waitRoom = (page: import('@playwright/test').Page, room: string) =>
  page.waitForFunction(
    (name) =>
      (
        window as unknown as { __babylove?: { room(): string } }
      ).__babylove?.room() === name,
    room,
  );
test('buys and uses rattle, preserves inventory and opens empty tray', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.mouse.click(315, 596);
  await page.waitForFunction(
    () => (window as unknown as { __shopTab?: string }).__shopTab === 'food',
  );
  await page.mouse.click(200, 115);
  await page.waitForFunction(
    () => (window as unknown as { __shopTab?: string }).__shopTab === 'toy',
  );
  await page.mouse.click(245, 148);
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
  await page.mouse.click(305, 500);
  await page.waitForFunction(
    () => !(window as unknown as { __shopTab?: string }).__shopTab,
  );
  const state = async () => {
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    return page.evaluate(() =>
      JSON.parse(localStorage.getItem('babylove.save')!),
    );
  };
  const before = await state();
  expect(before.inventory.owned.rattle).toBe(true);
  expect(before.progress.coins).toBe(40);
  await page.mouse.move(45, 520);
  await page.mouse.down();
  await page.mouse.move(180, 420, { steps: 10 });
  await page.mouse.up();
  const used = await state();
  expect(used.baby.mood).toBeGreaterThan(before.baby.mood);
  expect(used.inventory.cooldowns.rattle).toBeGreaterThan(Date.now());
  await page.mouse.move(45, 520);
  await page.mouse.down();
  await page.mouse.move(180, 420, { steps: 10 });
  await page.mouse.up();
  const again = await state();
  expect(again.progress.exp).toBe(used.progress.exp);
  await page.reload();
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  expect((await state()).inventory.owned.rattle).toBe(true);
  await page.mouse.click(315, 596);
  await page.waitForFunction(
    () => (window as unknown as { __shopTab?: string }).__shopTab === 'food',
  );
  await page.mouse.click(285, 115);
  await page.waitForFunction(
    () =>
      (window as unknown as { __shopTab?: string }).__shopTab === 'medicine',
  );
  await page.mouse.click(245, 148);
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
  expect((await state()).inventory.counts.vitamin_d ?? 0).toBe(0);
  await page.mouse.click(305, 500);
  await page.addInitScript(() => {
    const save = JSON.parse(localStorage.getItem('babylove.save')!);
    save.inventory.counts.milk_bottle = 0;
    localStorage.setItem('babylove.save', JSON.stringify(save));
  });
  await page.reload();
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.mouse.click(135, 596);
  await waitRoom(page, 'Kitchen');
  await page.mouse.click(180, 520);
  await page.waitForFunction(
    () => (window as unknown as { __shopTab?: string }).__shopTab === 'food',
  );
  await page.screenshot({ path: 'screenshots/shop-empty.png' });
});
for (const size of [
  { width: 360, height: 640 },
  { width: 390, height: 844 },
  { width: 1920, height: 1080 },
])
  test(`shop screenshots ${size.width}x${size.height}`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text());
    });
    await page.setViewportSize(size);
    await page.goto('/');
    await continueGame(page);
    await waitRoom(page, 'Bedroom');
    const box = (await page.locator('canvas').boundingBox())!;
    const click = (x: number, y: number) =>
      page.mouse.click(
        box.x + (x * box.width) / 360,
        box.y + (y * box.height) / 640,
      );
    await page.screenshot({
      path: `screenshots/tray-${size.width}x${size.height}.png`,
    });
    await click(315, 596);
    await page.waitForFunction(
      () => (window as unknown as { __shopTab?: string }).__shopTab === 'food',
    );
    for (const [i, tab] of ['food', 'hygiene', 'toy', 'medicine'].entries()) {
      await click(35 + i * 85, 115);
      await page.screenshot({
        path: `screenshots/shop-${tab}-${size.width}x${size.height}.png`,
      });
    }
    expect(errors).toEqual([]);
  });

test('full bedroom tray fits and pacifier soothes crying', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  await page.addInitScript(() => {
    const save = JSON.parse(localStorage.getItem('babylove.save')!);
    save.progress.level = 6;
    Object.assign(save.inventory.counts, { vitamin_d: 1, fever_syrup: 1 });
    Object.assign(save.inventory.owned, {
      rattle: true,
      pacifier: true,
      vaccine_hepb: true,
      vaccine_bcg: true,
      warm_blanket: true,
      music_mobile: true,
    });
    localStorage.setItem('babylove.save', JSON.stringify(save));
  });
  await page.reload();
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.screenshot({ path: 'screenshots/tray-full-360x640.png' });
  const anim = () =>
    page.evaluate(() =>
      (
        window as unknown as { __babylove: { anim(): string } }
      ).__babylove.anim(),
    );
  for (let i = 0; i < 7; i++) await page.mouse.click(180, 390);
  expect(await anim()).toMatch(/_cry$/);
  await page.mouse.move(113, 520);
  await page.mouse.down();
  await page.mouse.move(180, 420, { steps: 10 });
  await page.mouse.up();
  expect(await anim()).not.toMatch(/_cry$/);
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  const save = await page.evaluate(() =>
    JSON.parse(localStorage.getItem('babylove.save')!),
  );
  expect(save.inventory.cooldowns.pacifier).toBeGreaterThan(Date.now());
});
