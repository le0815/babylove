// Byte breakdown of a GLB: images, mesh accessors, animation accessors per clip (uncompressed accessor bytes).
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(process.argv[2]);
const root = doc.getRoot();
const img = root.listTextures().reduce((a, t) => a + (t.getImage()?.byteLength ?? 0), 0);
let mesh = 0; for (const m of root.listMeshes()) for (const p of m.listPrimitives()) { for (const a of p.listAttributes()) mesh += a.getByteLength(); mesh += p.getIndices()?.getByteLength() ?? 0; }
const anims = {}; let anim = 0;
for (const a of root.listAnimations()) { const seen = new Set(); let b = 0; let ch = 0; for (const s of a.listSamplers()) { for (const x of [s.getInput(), s.getOutput()]) if (!seen.has(x)) { seen.add(x); b += x.getByteLength(); } } anims[a.getName()] = [b, a.listChannels().length]; anim += b; }
console.log(JSON.stringify({ img, mesh, anim, anims }));
