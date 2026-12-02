import { PerspectiveCamera, Vector3, type Object3D } from 'three';
import { CHARACTER } from '../../config/character';
import { tripoRig } from '../../config/rigTripo';
import type { BabyController } from './BabyController';

const durations = CHARACTER.tripo.reviewMs;
type Step = keyof typeof durations;
const steps = Object.keys(durations) as Step[];
const cameras = ['main', 'hand_L', 'hand_R', 'face'] as const;
type Camera = (typeof cameras)[number];
export interface ReviewControls {
  step(name: Step): void;
  setCamera(name: Camera): void;
  /** Freeze at milliseconds from the selected step. step() resumes playback. */
  pause(t: number): void;
}
export function createTripoReview(
  root: Object3D,
  main: PerspectiveCamera,
  baby: BabyController,
  select: (camera: PerspectiveCamera) => void,
) {
  const close = main.clone();
  let camera: Camera = 'main',
    start = 0,
    time = 0,
    paused = false;
  const cycle = Object.values(durations).reduce<number>((a, b) => a + b, 0);
  const target = new Vector3();
  const controls: ReviewControls = {
    step(name) {
      if (!Object.hasOwn(durations, name))
        throw new Error('Unknown review step');
      start = steps
        .slice(0, steps.indexOf(name))
        .reduce((n, k) => n + durations[k], 0);
      time = start;
      paused = false;
      sample();
    },
    pause(t) {
      if (!Number.isFinite(t) || t < 0)
        throw new Error('Expected nonnegative milliseconds');
      time = start + t;
      paused = true;
      sample();
    },
    setCamera(name) {
      if (!cameras.includes(name)) throw new Error('Unknown review camera');
      camera = name;
      close.name = name;
      select(name === 'main' ? main : close);
      sample();
    },
  };
  function sample() {
    let offset = time % cycle;
    for (const key of steps) {
      if (offset >= durations[key]) {
        offset -= durations[key];
        continue;
      }
      const p = offset / durations[key];
      const wave =
        key === 'wave_arms'
          ? Math.min(
              1,
              offset / CHARACTER.blendMs,
              (durations[key] - offset) / CHARACTER.blendMs,
            )
          : 0;
      baby.reviewPose(
        time,
        wave,
        key === 'hold'
          ? 1
          : key === 'grasp'
            ? p
            : key === 'release'
              ? 1 - p
              : 0,
        key === 'look_around' ? Math.sin(2 * Math.PI * p) : 0,
        Math.sin(2 * Math.PI * CHARACTER.reactions.wave_arms.cycles * p),
      );
      break;
    }
    if (camera !== 'main') {
      const face = camera === 'face',
        side = camera === 'hand_R' ? 'R' : 'L';
      root
        .getObjectByName(tripoRig[face ? 'head' : 'finger_middle1_' + side])!
        .getWorldPosition(target);
      if (face) target.y += 0.08;
      close.position.copy(target);
      close.position.x += face ? 0 : side === 'L' ? 0.08 : -0.08;
      close.position.y += face ? 0.04 : 0.035;
      close.position.z += face ? 0.5 : 0.15;
      close.lookAt(target);
    }
  }
  window.addEventListener('keydown', (e) => {
    if (e.code === 'KeyC' && !e.repeat)
      controls.setCamera(
        cameras[(cameras.indexOf(camera) + 1) % cameras.length],
      );
  });
  return {
    controls,
    get camera() {
      return camera === 'main' ? main : close;
    },
    update(ms: number) {
      if (!paused) time += ms;
      sample();
    },
  };
}
