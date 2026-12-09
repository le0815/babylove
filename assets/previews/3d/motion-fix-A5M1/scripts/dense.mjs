// Dump per-frame local rotation angle (vs frame 0) and frame-to-frame step for chosen bones of a clip.
// node dense.mjs <glb> <clip> <bone,bone>
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const [path, clip, bones] = process.argv.slice(2);
const doc = await io.read(path);
const R2D = 180 / Math.PI;
const ang = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3]))) * R2D;
const a = doc.getRoot().listAnimations().find(x => x.getName() === clip);
const out = {};
for (const c of a.listChannels()) {
  const b = c.getTargetNode().getName(); if (c.getTargetPath() !== 'rotation' || !bones.split(',').includes(b)) continue;
  const s = c.getSampler(), t = Array.from(s.getInput().getArray()), acc = s.getOutput(), arr = acc.getArray(), nm = acc.getNormalized();
  const v = t.map((_, i) => Array.from(arr.slice(i*4, i*4+4)).map(x => nm ? x/32767 : x));
  out[b] = t.map((tt, i) => [+tt.toFixed(3), +ang(v[0], v[i]).toFixed(1), i ? +ang(v[i-1], v[i]).toFixed(1) : 0, v[i].map(x=>+x.toFixed(3)).join(' ')]);
}
console.log(JSON.stringify(out));
