import { hygiene } from '../config/hygiene';

const colliderRegions = {
  hit_head: 'head',
  hit_cheek_L: 'face',
  hit_cheek_R: 'face',
  hit_face: 'face',
  hit_chest: 'chest',
  hit_belly: 'belly',
  hit_hand_L: 'leftArm',
  hit_hand_R: 'rightArm',
  hit_arm_L: 'leftArm',
  hit_arm_R: 'rightArm',
  hit_foot_L: 'leftLeg',
  hit_foot_R: 'rightLeg',
  hit_leg_L: 'leftLeg',
  hit_leg_R: 'rightLeg',
} as const;
export type BathRegion = (typeof colliderRegions)[keyof typeof colliderRegions];
export const bathRegion = (collider: string) =>
  Object.hasOwn(colliderRegions, collider)
    ? colliderRegions[collider as keyof typeof colliderRegions]
    : null;
const regionCount = new Set(Object.values(colliderRegions)).size;

type Foam = { id: number; region: BathRegion; amount: number };
export type Bath = {
  foam: readonly Foam[];
  regions: readonly BathRegion[];
  placed: number;
  rinseMs: number;
};

export const startBath = (): Bath => ({
  foam: [],
  regions: [],
  placed: 0,
  rinseMs: 0,
});

export const bathCoverage = (bath: Bath) => bath.regions.length / regionCount;
export const canRinse = (bath: Bath) =>
  bathCoverage(bath) >= hygiene.rinseCoverage;

export function addFoam(bath: Bath, region: BathRegion): Bath {
  if (
    bath.rinseMs ||
    bath.foam.filter((foam) => foam.region === region).length >=
      hygiene.foamCap / regionCount
  )
    return bath;
  return {
    ...bath,
    placed: bath.placed + 1,
    foam: [...bath.foam, { id: bath.placed, region, amount: 1 }],
    regions: bath.regions.includes(region)
      ? bath.regions
      : [...bath.regions, region],
  };
}

export function rinseBath(
  bath: Bath,
  hit: ReadonlySet<number>,
  elapsedMs: number,
) {
  if (!canRinse(bath) || elapsedMs <= 0) return { bath, finished: false };
  const delta = Math.min(elapsedMs, hygiene.rinseLimitMs - bath.rinseMs);
  const next = {
    ...bath,
    rinseMs: bath.rinseMs + delta,
    foam: bath.foam
      .map((foam) =>
        hit.has(foam.id)
          ? {
              ...foam,
              amount: Math.max(0, foam.amount - delta / hygiene.foamDissolveMs),
            }
          : foam,
      )
      .filter((foam) => foam.amount > 0),
  };
  return {
    bath: next,
    finished: !next.foam.length || next.rinseMs >= hygiene.rinseLimitMs,
  };
}

export function bathHygiene(bath: Bath, finished: boolean): number {
  const gain = Math.max(
    hygiene.bathMinimum,
    hygiene.bathGain * bathCoverage(bath),
  );
  if (finished) return gain;
  if (!bath.placed) return 0;
  const remaining = bath.foam.reduce((total, foam) => total + foam.amount, 0);
  return gain * ((bath.placed - remaining) / bath.placed);
}
