import { expect, it } from 'vitest';
import { newGame } from '../../src/core/newGame';
import { changeSleep, updateSleep } from '../../src/core/sleep';

const data = newGame('boy', 'An', 0);
function asleepAt(energy: number) {
  return changeSleep({ ...data, baby: { ...data.baby, energy } }, true).save;
}

it('only penalizes manual waking below 30 and clamps mood', () => {
  const low = asleepAt(29);
  expect(changeSleep(low, false)).toMatchObject({
    cry: true,
    save: { baby: { asleep: false, mood: 70 }, sleepRewardPending: false },
  });
  expect(
    changeSleep({ ...low, baby: { ...low.baby, mood: 3 } }, false).save.baby
      .mood,
  ).toBe(0);
  expect(changeSleep(asleepAt(30), false)).toMatchObject({
    cry: false,
    save: { baby: { asleep: false, mood: 80 } },
  });
  expect(changeSleep(low, true).save).toBe(low);
});

it('awards exactly 10 EXP once per uninterrupted sleep from below 50 to 90', () => {
  const low = asleepAt(49);
  const interim = { ...low, baby: { ...low.baby, energy: 89.9 } };
  expect(updateSleep(interim, null, 0).reward).toBeNull();
  const finished = { ...low, baby: { ...low.baby, energy: 90 } };
  const result = updateSleep(finished, null, 0);
  expect(result.reward?.expGained).toBe(10);
  expect(result.save.progress.exp).toBe(10);
  expect(result.save.progress.coins).toBe(data.progress.coins);
  expect(updateSleep(result.save, null, 0).reward).toBeNull();
  for (const short of [asleepAt(50), changeSleep(low, false).save]) {
    expect(
      updateSleep({ ...short, baby: { ...short.baby, energy: 90 } }, null, 0)
        .reward,
    ).toBeNull();
  }
});

it('wakes after a full online minute at 100 energy and resets the timer below 100', () => {
  const full = asleepAt(100);
  expect(updateSleep(data, 0, 60_000)).toMatchObject({
    wake: false,
    fullSince: null,
  });
  expect(updateSleep(full, null, 900_000)).toMatchObject({
    wake: false,
    fullSince: 900_000,
  });
  expect(updateSleep(full, 0, 59_999).wake).toBe(false);
  expect(updateSleep(full, 0, 60_000)).toMatchObject({
    wake: true,
    fullSince: null,
    save: { baby: { asleep: false, mood: 80 } },
  });
  expect(updateSleep(asleepAt(99), 0, 60_000).fullSince).toBeNull();
});
