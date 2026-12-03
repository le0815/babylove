import { idleBlend } from '../config/idlePools';

export function nextIdleClip(
  pool: readonly string[],
  current: string,
  baseLoops: number,
  rng: () => number,
) {
  const [base] = pool;
  const choices = pool.filter((name) =>
    name === base ? baseLoops < idleBlend.maxBaseLoops : name !== current,
  );
  const weight = (name: string) =>
    name === base ? idleBlend.baseWeight : idleBlend.variantWeight;
  let pick = rng() * choices.reduce((sum, name) => sum + weight(name), 0);
  for (const name of choices) {
    pick -= weight(name);
    if (pick < 0) return name;
  }
  return base;
}
