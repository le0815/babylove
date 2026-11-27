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
      path: `screenshots/${size.width}x${size.height}.png`,
    });
    const message = page.waitForEvent('console', {
      predicate: (msg) => msg.text() === 'Baby touched',
    });
    await canvas.click({ position: { x: 180, y: 352 } });
    await message;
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
