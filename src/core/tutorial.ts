import { lifecycle } from '../config/lifecycle';
import type { SaveData } from './save';

const steps = [
  'touch',
  'food',
  'milk',
  'bath',
  'sleep',
  'rules',
  'done',
] as const;
export type TutorialStep = (typeof steps)[number];
export const isTutorialStep = (value: unknown): value is TutorialStep =>
  steps.some((step) => step === value);

export function advanceTutorial(
  save: SaveData,
  event: Exclude<TutorialStep, 'done'> | 'skip',
): SaveData {
  const step = save.tutorial;
  if (event === 'skip') {
    return step === 'bath' || step === 'sleep'
      ? { ...save, tutorial: 'rules' }
      : save;
  }
  if (event !== step) return save;
  const tutorial = steps[steps.indexOf(step) + 1];
  return {
    ...save,
    tutorial,
    progress:
      tutorial === 'done'
        ? {
            ...save.progress,
            coins: save.progress.coins + lifecycle.tutorialCoins,
          }
        : save.progress,
  };
}
