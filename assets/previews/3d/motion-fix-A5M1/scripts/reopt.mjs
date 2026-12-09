import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { optimizeDocument } from '/root/babylove/scripts/assets3d.ts';
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(process.argv[2]);
await optimizeDocument(doc);
const b = await io.writeBinary(doc);
if (process.argv[3]) { const fs = await import('node:fs'); fs.writeFileSync(process.argv[3], b); }
console.log(b.byteLength);
