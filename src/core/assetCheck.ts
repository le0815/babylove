import {
  tripoContract,
  tripoAnimationContract,
  adultHandBudget,
  assetBudgets,
  assetFilePatterns,
  assetNodes,
  babyModelKeys,
  babyBones,
  babyClips,
  babyColliderTriangleBudget,
  babyMorphs,
  meshVertexBudget,
  roomNodes,
  type AssetType,
} from '../config/assets';

export interface AssetSummary {
  nodes: readonly string[];
  bones: readonly string[];
  morphs: readonly string[];
  clips: readonly string[];
  meshes: readonly { name: string; triangles: number; vertices: number }[];
  bytes: number;
}

const filePatterns = Object.entries(assetFilePatterns) as [AssetType, RegExp][];

export function checkAsset(fileName: string, summary: AssetSummary): string[] {
  const type = filePatterns.find(([, pattern]) => pattern.test(fileName))?.[0];
  if (!type) return [`Unrecognized GLB filename: ${fileName}`];

  const issues: string[] = [];

  function requireNames(
    label: string,
    required: readonly string[],
    actual: readonly string[],
  ) {
    const missing = required.filter((name) => !actual.includes(name));
    if (missing.length) issues.push(`Missing ${label}: ${missing.join(', ')}`);
  }

  function checkBudget(label: string, actual: number, limit: number) {
    if (actual > limit) issues.push(`${label}: ${actual} exceeds ${limit}`);
  }

  const { sleepKey, allKey, sleepClips, prefix, bytes } =
    tripoAnimationContract;
  if (fileName === sleepKey + '.glb' || fileName === allKey + '.glb') {
    const unknownBones = summary.bones.filter(
      (name) => !tripoContract.bones.includes(name),
    );
    if (unknownBones.length)
      issues.push('Unknown bones: ' + unknownBones.join(', '));
    if (fileName === sleepKey + '.glb') {
      requireNames('clips', sleepClips, summary.clips);
    } else {
      const invalidClips = summary.clips.filter(
        (name) => !name.startsWith(prefix),
      );
      if (invalidClips.length)
        issues.push('Invalid clip names: ' + invalidClips.join(', '));
    }
    checkBudget('GLB bytes', summary.bytes, bytes);
    return issues;
  }

  const tripo = Object.values(babyModelKeys).some(
    (key) => fileName === key + '.glb',
  );
  const budget = tripo ? tripoContract : assetBudgets[type];
  const triangles = summary.meshes.reduce(
    (total, mesh) => total + mesh.triangles,
    0,
  );

  requireNames(
    'nodes',
    tripo ? Object.values(tripoContract.grips) : assetNodes[type].required,
    summary.nodes,
  );
  if (type === 'room') {
    const room = fileName.slice('room_'.length, -'.glb'.length);
    requireNames(
      'room nodes',
      roomNodes.get(room)?.required ?? [],
      summary.nodes,
    );
  }

  if (tripo) {
    requireNames('clips', tripoContract.clips, summary.clips);
    requireNames('bones', tripoContract.bones, summary.bones);
    checkBudget('Bones', summary.bones.length, tripoContract.bones.length);
  } else if (type === 'baby') {
    requireNames('bones', babyBones, summary.bones);
    requireNames('morphs', babyMorphs.required, summary.morphs);
    requireNames('clips', babyClips.required, summary.clips);
    checkBudget('Bones', summary.bones.length, assetBudgets.baby.bones);
    checkBudget('Morphs', summary.morphs.length, assetBudgets.baby.morphs);
  }

  if ('bytes' in budget) checkBudget('GLB bytes', summary.bytes, budget.bytes);
  if ('triangles' in budget)
    checkBudget('Triangles', triangles, budget.triangles);

  if (fileName === 'props_adult_hand.glb') {
    checkBudget('Triangles', triangles, adultHandBudget.triangles);
    checkBudget('Bones', summary.bones.length, adultHandBudget.bones);
  }

  for (const mesh of summary.meshes) {
    checkBudget(`${mesh.name} vertices`, mesh.vertices, meshVertexBudget);

    if ('trianglesPerObject' in budget) {
      checkBudget(
        `${mesh.name} triangles`,
        mesh.triangles,
        budget.trianglesPerObject,
      );
    }
    if (type === 'baby' && mesh.name.startsWith('hit_')) {
      checkBudget(
        `${mesh.name} triangles`,
        mesh.triangles,
        babyColliderTriangleBudget,
      );
    }
  }

  return issues;
}
