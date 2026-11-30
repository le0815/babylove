import { CHARACTER } from '../config/character';

export type Vec3 = readonly [number, number, number];
export type SpringState<T = number> = { value: T; velocity: T };
export type SpringSettings = { stiffness: number; damping: number };

// Implicit Euler for a unit-mass spring. Positive stiffness and damping remain
// stable even with stiff parameters. Cap catch-up after a long suspension.
export function stepSpring(
  state: SpringState,
  target: number,
  dtSeconds: number,
  { stiffness, damping }: SpringSettings,
): SpringState {
  const seconds = Math.min(dtSeconds, CHARACTER.spring.maxSeconds);
  if (!(seconds > 0)) return state;
  const steps = Math.ceil(seconds / CHARACTER.spring.stepSeconds);
  const dt = seconds / steps;
  const denominator = 1 + damping * dt + stiffness * dt * dt;
  let { value, velocity } = state;
  for (let step = 0; step < steps; step++) {
    velocity = (velocity + stiffness * dt * (target - value)) / denominator;
    value += velocity * dt;
  }
  return { value, velocity };
}

export function stepSpringVec3(
  state: SpringState<Vec3>,
  target: Vec3,
  dtSeconds: number,
  settings: SpringSettings,
): SpringState<Vec3> {
  const axis = (i: 0 | 1 | 2) =>
    stepSpring(
      { value: state.value[i], velocity: state.velocity[i] },
      target[i],
      dtSeconds,
      settings,
    );
  const x = axis(0);
  const y = axis(1);
  const z = axis(2);
  return {
    value: [x.value, y.value, z.value],
    velocity: [x.velocity, y.velocity, z.velocity],
  };
}

export function volumeScale(stretch: number): Vec3 {
  const axial = Math.exp(stretch);
  const radial = 1 / Math.sqrt(axial);
  return [radial, axial, radial];
}
