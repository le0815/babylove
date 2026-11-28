import { seedGame, continueGame } from './helpers';
import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await seedGame(page);
});
for (const size of [
  { width: 360, height: 640 },
  { width: 390, height: 844 },
  { width: 1920, height: 1080 },
]) {
  test(`game renders ${size.width}x${size.height}`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(msg.text());
    });
    await page.setViewportSize(size);
    await page.goto('/');
    await continueGame(page);
    const canvas = page.locator('canvas');
    await expect(canvas).toBeVisible();
    await expect
      .poll(async () =>
        page.evaluate(() => document.querySelector('canvas')?.width),
      )
      .toBe(360);
    await page.screenshot({
      path: `screenshots/${size.width}x${size.height}-day.png`,
    });
    const box = (await canvas.boundingBox())!;
    const click = async (x: number, y: number) =>
      page.mouse.click(
        box.x + (x * box.width) / 360,
        box.y + (y * box.height) / 640,
      );
    await click(180, 390);
    await click(180, 460);
    await page.mouse.move(
      box.x + (180 * box.width) / 360,
      box.y + (400 * box.height) / 640,
    );
    await page.mouse.down();
    await page.waitForFunction(
      () =>
        (window as unknown as { __babylove: { anim(): string } }).__babylove
          .anim()
          .includes('_idle_'),
      { timeout: 5000 },
    );
    await page.mouse.up();
    await click(325, 112);
    await page.waitForFunction(() =>
      (window as unknown as { __babylove: { anim(): string } }).__babylove
        .anim()
        .endsWith('_sleep'),
    );
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    const saved = await page.evaluate(() =>
      JSON.parse(localStorage.getItem('babylove.save')!),
    );
    expect(saved.baby.asleep).toBe(true);
    expect(saved.progress.exp).toBeGreaterThan(0);
    await page.screenshot({
      path: `screenshots/${size.width}x${size.height}-night.png`,
    });
    expect(errors).toEqual([]);
  });
}

test('resizes the canvas by an integer factor', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  const canvas = page.locator('canvas');
  await expect(canvas).toHaveCSS('width', '360px');
  await page.setViewportSize({ width: 1080, height: 1920 });
  await expect(canvas).toHaveCSS('width', '1080px');
  await expect(canvas).toHaveCSS('height', '1920px');
});

test('touch animations and rewards', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  await page.waitForFunction(() => '__babylove' in window);
  const anim = () =>
    page.evaluate(() =>
      (
        window as unknown as { __babylove: { anim(): string } }
      ).__babylove.anim(),
    );
  const exp = async () => {
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    return page.evaluate(
      () =>
        JSON.parse(localStorage.getItem('babylove.save')!).progress
          .exp as number,
    );
  };
  await page.mouse.click(180, 390);
  expect(await anim()).toMatch(/_laugh$/);
  expect(await exp()).toBe(0);
  await page.mouse.click(180, 460);
  expect(await anim()).toMatch(/_giggle$/);
  expect(await exp()).toBe(1);
  for (let i = 0; i < 5; i++) await page.mouse.click(180, 390);
  expect(await anim()).toMatch(/_cry$/);
  await page.mouse.move(180, 390);
  await page.mouse.down();
  await page.waitForFunction(
    () =>
      !(window as unknown as { __babylove: { anim(): string } }).__babylove
        .anim()
        .endsWith('_cry'),
    { timeout: 5000 },
  );
  await page.mouse.up();
  expect(await anim()).not.toMatch(/_cry$/);
  expect(await exp()).toBe(1);
  await page.mouse.click(325, 112);
  expect(await anim()).toMatch(/_sleep$/);
  await page.mouse.click(180, 460);
  expect(await anim()).toMatch(/_sleep$/);
  expect(await exp()).toBe(1);
});
