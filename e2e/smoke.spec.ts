import { test, expect } from '@playwright/test';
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
    const canvas = page.locator('canvas');
    await expect(canvas).toBeVisible();
    await expect
      .poll(async () =>
        page.evaluate(() => document.querySelector('canvas')?.width),
      )
      .toBe(360);
    await page.waitForTimeout(1000);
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
    await page.waitForTimeout(2100);
    await page.mouse.up();
    await click(325, 112);
    await page.waitForTimeout(500);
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
  const canvas = page.locator('canvas');
  await expect(canvas).toHaveCSS('width', '360px');
  await page.setViewportSize({ width: 1080, height: 1920 });
  await expect(canvas).toHaveCSS('width', '1080px');
  await expect(canvas).toHaveCSS('height', '1920px');
});
