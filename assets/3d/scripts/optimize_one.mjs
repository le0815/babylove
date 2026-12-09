// Optimizes one build GLB into public/ with the project pipeline (scripts/assets3d.ts optimizeDocument:
// dedup, prune, resample, meshopt; never Draco), without touching the other public assets.
//   node assets/3d/scripts/optimize_one.mjs <build.glb> <public.glb>
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { writeFileSync, statSync } from 'node:fs';
import { optimizeDocument } from '../../../scripts/assets3d.ts';

const [src, dst] = process.argv.slice(2);
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(src);
await optimizeDocument(doc);
const out = await io.writeBinary(doc);
writeFileSync(dst, out);
console.log(`${src}: ${statSync(src).size} B -> ${dst}: ${out.byteLength} B`);
