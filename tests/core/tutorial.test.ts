import { expect, it } from 'vitest';
import { newGame, validName } from '../../src/core/newGame';
import { advanceTutorial } from '../../src/core/tutorial';

it('requires the first three actions and grants coins only after acknowledging the rule', () => {
  const first = newGame('girl', '  An  ', 0);
  expect(first.profile).toMatchObject({ name: 'An', gender: 'girl' });
  let save = first;
  for (const step of ['touch', 'food', 'milk'] as const) {
    expect(advanceTutorial(save, 'skip')).toBe(save);
    expect(advanceTutorial(save, 'rules')).toBe(save);
    save = advanceTutorial(save, step);
  }
  expect(save.tutorial).toBe('bath');
  const sleep = advanceTutorial(save, 'bath');
  expect(sleep.tutorial).toBe('sleep');
  for (const rules of [
    advanceTutorial(save, 'skip'),
    advanceTutorial(sleep, 'skip'),
    advanceTutorial(sleep, 'sleep'),
  ]) {
    expect(rules.tutorial).toBe('rules');
    expect(rules.progress.coins).toBe(first.progress.coins);
    const done = advanceTutorial(rules, 'rules');
    expect(done.tutorial).toBe('done');
    expect(done.progress.coins).toBe(first.progress.coins + 10);
    expect(advanceTutorial(done, 'rules')).toBe(done);
  }
});

it('validates names after trimming', () => {
  expect(validName('  ')).toBe(false);
  expect(validName(' Á ')).toBe(true);
  expect(validName('abcdefghijkl')).toBe(true);
  expect(validName('abcdefghijklm')).toBe(false);
});
