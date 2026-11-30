export type ParticleCadence = { nextAt: number; emitted: number };

// Late frames or sparse stroke samples emit one pulse, with no catch-up burst.
export function takeParticlePulse(
  cadence: ParticleCadence,
  now: number,
  { intervalMs, limit = Infinity }: { intervalMs: number; limit?: number },
): ParticleCadence {
  if (now < cadence.nextAt || cadence.emitted >= limit) return cadence;
  return { nextAt: now + intervalMs, emitted: cadence.emitted + 1 };
}
