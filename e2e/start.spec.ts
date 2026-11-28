import { test, expect } from '@playwright/test';
async function click(
  page: import('@playwright/test').Page,
  x: number,
  y: number,
) {
  const box = (await page.locator('canvas').boundingBox())!;
  await page.mouse.click(
    box.x + (x * box.width) / 360,
    box.y + (y * box.height) / 640,
  );
}
test('creates, resumes, confirms replacement and handles game over', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await page.locator('canvas').waitFor();
  await page.waitForFunction(
    () => (window as unknown as { __opening?: string }).__opening === 'Title',
  );
  await click(page, 180, 300);
  expect(await page.locator('input').count()).toBe(0);
  await click(page, 180, 370);
  await page.locator('input').waitFor();
  await click(page, 265, 275);
  await page.locator('input').fill('Mai');
  await click(page, 180, 470);
  await page.waitForFunction(() => '__babylove' in window);
  const data = await page.evaluate(() =>
    JSON.parse(localStorage.getItem('babylove.save')!),
  );
  expect(data.profile.name).toBe('Mai');
  expect(data.profile.gender).toBe('girl');
  expect(
    await page.evaluate(() =>
      (window as unknown as { __hudName: () => string }).__hudName(),
    ),
  ).toBe('Mai');
  expect(
    await page.evaluate(() =>
      (
        window as unknown as { __babylove: { anim(): string } }
      ).__babylove.anim(),
    ),
  ).toContain('_girl_');
  await page.reload();
  await page.locator('canvas').waitFor();
  await page.waitForFunction(
    () => (window as unknown as { __opening?: string }).__opening === 'Title',
  );
  await click(page, 180, 370);
  await page.waitForFunction(
    () =>
      (window as unknown as { __confirmNew?: boolean }).__confirmNew === true,
  );
  await click(page, 250, 410);
  await page.waitForFunction(
    () =>
      (window as unknown as { __confirmNew?: boolean }).__confirmNew === false,
  );
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
  await click(page, 180, 300);
  await page.waitForFunction(() => '__babylove' in window);
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  await page.addInitScript(() => {
    const data = JSON.parse(localStorage.getItem('babylove.save')!);
    if (data) {
      data.baby.health = 0.5;
      localStorage.setItem('babylove.save', JSON.stringify(data));
    }
  });
  await page.reload();
  await page.locator('canvas').waitFor();
  await page.waitForFunction(
    () => (window as unknown as { __opening?: string }).__opening === 'Title',
  );
  await click(page, 180, 300);
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem('babylove.save')))
    .toBeNull();
  expect(
    await page.evaluate(() => localStorage.getItem('babylove.records')),
  ).not.toBeNull();
  expect(
    await page.evaluate(() => localStorage.getItem('babylove.save.bak')),
  ).toBeNull();
  await click(page, 180, 470);
  await expect(page.locator('input')).toBeVisible();
});
for (const size of [
  { width: 360, height: 640 },
  { width: 390, height: 844 },
  { width: 1920, height: 1080 },
])
  test(`opening screenshots ${size.width}x${size.height}`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text());
    });
    await page.setViewportSize(size);
    await page.goto('/');
    await page.locator('canvas').waitFor();
    await page.waitForFunction(
      () => (window as unknown as { __opening?: string }).__opening === 'Title',
    );
    await page.screenshot({
      path: `screenshots/title-${size.width}x${size.height}.png`,
    });
    await click(page, 180, 370);
    await page.locator('input').waitFor();
    await page.screenshot({
      path: `screenshots/create-${size.width}x${size.height}.png`,
    });
    await click(page, 265, 275);
    await page.locator('input').fill('Mai');
    await click(page, 180, 470);
    await page.waitForFunction(() => '__babylove' in window);
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    await page.addInitScript(() => {
      const s = JSON.parse(localStorage.getItem('babylove.save')!);
      if (s) {
        s.baby.health = 0.5;
        localStorage.setItem('babylove.save', JSON.stringify(s));
      }
    });
    await page.reload();
    await page.locator('canvas').waitFor();
    await page.waitForFunction(
      () => (window as unknown as { __opening?: string }).__opening === 'Title',
    );
    await click(page, 180, 300);
    await expect
      .poll(() => page.evaluate(() => localStorage.getItem('babylove.save')))
      .toBeNull();
    await page.screenshot({
      path: `screenshots/gameover-${size.width}x${size.height}.png`,
    });
    expect(errors).toEqual([]);
  });
