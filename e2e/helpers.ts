import type { Page } from '@playwright/test';
export async function seedGame(page: Page): Promise<void> {
  await page.addInitScript(() => {
    if (localStorage.getItem('babylove.save')) return;
    const now = Date.now();
    localStorage.setItem(
      'babylove.save',
      JSON.stringify({
        version: 4,
        savedAt: now,
        profile: { gender: 'boy', name: 'An', createdAt: now },
        baby: {
          health: 80,
          immunity: 50,
          mood: 80,
          fullness: 80,
          hygiene: 80,
          energy: 80,
          sick: null,
          asleep: false,
          lastTickAt: now,
        },
        progress: {
          level: 1,
          exp: 0,
          coins: 50,
          careCoinsWindow: { startedAt: 0, count: 0 },
          petExpWindow: { startedAt: 0, count: 0 },
          milestonesSeen: [],
        },
        inventory: {
          counts: { milk_bottle: 3, diaper_s: 3, wet_wipe: 5, baby_soap: 2 },
          owned: {},
          cooldowns: {},
          vaccinated: {},
        },
      }),
    );
  });
}
export async function continueGame(page: Page): Promise<void> {
  await page.waitForFunction(
    () => (window as unknown as { __opening?: string }).__opening === 'Title',
  );
  const canvas = page.locator('canvas');
  await canvas.waitFor();
  const box = (await canvas.boundingBox())!;
  await page.mouse.click(
    box.x + box.width / 2,
    box.y + (box.height * 300) / 640,
  );
  await page.waitForFunction(() => '__babylove' in window);
}
