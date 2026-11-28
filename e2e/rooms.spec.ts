import { seedGame, continueGame } from './helpers';
import { test, expect, type Page } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await seedGame(page);
});
const waitRoom = (page: Page, name: string) =>
  page.waitForFunction(
    (room) =>
      (
        window as unknown as { __babylove?: { room(): string } }
      ).__babylove?.room() === room,
    name,
  );

test('feeds, refuses, washes and changes rooms without resetting progress', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  const anim = () =>
    page.evaluate(() =>
      (
        window as unknown as { __babylove: { anim(): string } }
      ).__babylove.anim(),
    );
  const state = async () => {
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    return page.evaluate(() =>
      JSON.parse(localStorage.getItem('babylove.save')!),
    );
  };
  const drag = async (x: number, y: number, toX: number, toY: number) => {
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(toX, toY, { steps: 10 });
    await page.mouse.up();
  };
  await page.mouse.click(135, 596);
  await waitRoom(page, 'Kitchen');
  await drag(45, 520, 100, 370);
  expect(await anim()).toMatch(/_eat$/);
  const fed = await state();
  expect(fed.baby.fullness).toBeGreaterThan(80);
  expect(fed.progress.exp).toBe(5);
  await drag(45, 520, 100, 370);
  expect(await anim()).toMatch(/_refuse$/);
  const refused = await state();
  expect(refused.baby.fullness).toBeCloseTo(fed.baby.fullness, 1);
  await drag(320, 300, 240, 300);
  await waitRoom(page, 'Bathroom');
  await page.mouse.move(135, 520);
  await page.mouse.down();
  await page.mouse.move(180, 420, { steps: 10 });
  for (let i = 0; i < 18; i++) {
    await page.waitForTimeout(100);
    await page.mouse.move(180 + (i % 2) * 10, 420);
  }
  await page.mouse.up();
  const washed = await state();
  expect(washed.baby.hygiene).toBeGreaterThan(80);
  expect(washed.progress.exp).toBe(13);
  await drag(45, 520, 180, 460);
  const diapered = await state();
  expect(diapered.baby.hygiene).toBe(100);
  expect(diapered.progress.exp).toBe(13);
});
for (const size of [
  { width: 360, height: 640 },
  { width: 390, height: 844 },
  { width: 1920, height: 1080 },
]) {
  test(`room screenshots ${size.width}x${size.height}`, async ({ page }) => {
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
    const click = async (x: number, y: number) =>
      page.mouse.click(
        box.x + (x * box.width) / 360,
        box.y + (y * box.height) / 640,
      );
    await click(135, 596);
    await waitRoom(page, 'Kitchen');
    await page.screenshot({
      path: `screenshots/kitchen-${size.width}x${size.height}.png`,
    });
    await click(225, 596);
    await waitRoom(page, 'Bathroom');
    await page.screenshot({
      path: `screenshots/bathroom-${size.width}x${size.height}.png`,
    });
    expect(errors).toEqual([]);
  });
}

test('diaper increases hygiene', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  await page.addInitScript(() => {
    const data = JSON.parse(localStorage.getItem('babylove.save')!);
    data.baby.hygiene = 40;
    localStorage.setItem('babylove.save', JSON.stringify(data));
  });
  await page.reload();
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.mouse.click(225, 596);
  await waitRoom(page, 'Bathroom');
  await page.mouse.move(45, 520);
  await page.mouse.down();
  await page.mouse.move(180, 460, { steps: 10 });
  await page.mouse.up();
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  const data = await page.evaluate(() =>
    JSON.parse(localStorage.getItem('babylove.save')!),
  );
  expect(data.baby.hygiene).toBeGreaterThan(74);
  expect(data.progress.exp).toBe(4);
});

test('refuses feeding at fullness 95 and blocks leaving while asleep', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  await page.addInitScript(() => {
    const data = JSON.parse(localStorage.getItem('babylove.save')!);
    data.baby.fullness = 95;
    localStorage.setItem('babylove.save', JSON.stringify(data));
  });
  await page.reload();
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.mouse.click(135, 596);
  await waitRoom(page, 'Kitchen');
  await page.mouse.move(45, 520);
  await page.mouse.down();
  await page.mouse.move(100, 370, { steps: 10 });
  await page.mouse.up();
  const anim = await page.evaluate(() =>
    (window as unknown as { __babylove: { anim(): string } }).__babylove.anim(),
  );
  expect(anim).toMatch(/_refuse$/);
  await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
  const data = await page.evaluate(() =>
    JSON.parse(localStorage.getItem('babylove.save')!),
  );
  expect(data.baby.fullness).toBeCloseTo(95, 1);
  expect(data.progress.exp).toBe(0);
  await page.mouse.click(45, 596);
  await waitRoom(page, 'Bedroom');
  await page.mouse.click(325, 112);
  await page.mouse.click(135, 596);
  const sleeping = await page.evaluate(() =>
    (window as unknown as { __babylove: { anim(): string } }).__babylove.anim(),
  );
  expect(sleeping).toMatch(/_sleep$/);
});

test('light input during room transition is preserved', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto('/');
  await continueGame(page);
  await waitRoom(page, 'Bedroom');
  await page.mouse.click(135, 596);
  await waitRoom(page, 'Kitchen');
  await page.mouse.click(45, 596);
  await page.mouse.click(325, 112);
  await waitRoom(page, 'Bedroom');
  await expect
    .poll(() =>
      page.evaluate(() =>
        (
          window as unknown as { __babylove: { anim(): string } }
        ).__babylove.anim(),
      ),
    )
    .toMatch(/_sleep$/);
});
