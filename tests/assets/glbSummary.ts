import { NodeIO, Primitive, type Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { getGLPrimitiveCount } from '@gltf-transform/functions';
import { MeshoptDecoder } from 'meshoptimizer';
import type { AssetSummary } from '../../src/core/assetCheck';

export async function createGlbIO(): Promise<NodeIO> {
  await MeshoptDecoder.ready;
  return new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
    'meshopt.decoder': MeshoptDecoder,
  });
}

const triangleModes: readonly number[] = [
  Primitive.Mode.TRIANGLES,
  Primitive.Mode.TRIANGLE_STRIP,
  Primitive.Mode.TRIANGLE_FAN,
];

export function summarizeGlb(document: Document, bytes: number): AssetSummary {
  const root = document.getRoot();
  const nodes = new Set(
    root.listScenes().flatMap((scene) => {
      const descendants: ReturnType<typeof root.listNodes> = [];
      scene.traverse((node) => descendants.push(node));
      return descendants;
    }),
  );
  const joints = new Set(
    [...nodes].flatMap((node) => node.getSkin()?.listJoints() ?? []),
  );
  const morphs = new Set<string>();
  const meshes: AssetSummary['meshes'][number][] = [];

  for (const node of nodes) {
    const mesh = node.getMesh();
    if (!mesh) continue;

    let triangles = 0;
    let vertices = 0;
    for (const primitive of mesh.listPrimitives()) {
      vertices += primitive.getAttribute('POSITION')?.getCount() ?? 0;
      if (triangleModes.includes(primitive.getMode())) {
        triangles += Math.max(0, getGLPrimitiveCount(primitive));
      }
      for (const target of primitive.listTargets())
        morphs.add(target.getName());
    }
    meshes.push({ name: node.getName(), triangles, vertices });
  }

  return {
    nodes: [...nodes].map((node) => node.getName()),
    bones: [...joints].map((joint) => joint.getName()),
    morphs: [...morphs],
    clips: root.listAnimations().map((clip) => clip.getName()),
    meshes,
    bytes,
  };
}
