// Size experiment: densify chosen clips to 30 fps (every key kept) and run the project optimizer.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { optimizeDocument } from '/root/babylove/scripts/assets3d.ts';
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const [src, re, fps, bodyOnly] = process.argv.slice(2);
const doc = await io.read(src);
const buf = doc.getRoot().listBuffers()[0];
const rx = new RegExp(re);
for (const a of doc.getRoot().listAnimations()) {
  if (!rx.test(a.getName())) continue;
  for (const ch of a.listChannels()) {
    if (ch.getTargetPath() !== 'rotation') continue;
    if (bodyOnly === '1' && /(Thumb|Index|Mid|Ring|Pinky)/.test(ch.getTargetNode().getName())) continue;
    const s = ch.getSampler(), t = Array.from(s.getInput().getArray()), o = s.getOutput(), arr = o.getArray(), nm = o.getNormalized();
    const v = t.map((_, i) => Array.from(arr.slice(i*4, i*4+4)).map(x => nm ? x/32767 : x));
    const dur = t[t.length-1], N = Math.round(dur * Number(fps));
    const nt = [], nv = [];
    for (let f = 0; f <= N; f++) { const x = f / Number(fps); let i = 0; while (i < t.length - 2 && t[i+1] < x) i++;
      const u = Math.min(1, Math.max(0, (x - t[i]) / (t[i+1] - t[i] || 1)));
      const p0 = v[Math.max(0, i-1)], p1 = v[i], p2 = v[i+1] ?? v[i], p3 = v[Math.min(v.length-1, i+2)];
      const q = [0,1,2,3].map(k => 0.5*((2*p1[k]) + (-p0[k]+p2[k])*u + (2*p0[k]-5*p1[k]+4*p2[k]-p3[k])*u*u + (-p0[k]+3*p1[k]-3*p2[k]+p3[k])*u*u*u));
      const n = Math.hypot(...q); nt.push(x); nv.push(...q.map(z => Math.round(z/n*32767))); }
    const inp = doc.createAccessor().setType('SCALAR').setBuffer(buf).setArray(new Float32Array(nt));
    const out = doc.createAccessor().setType('VEC4').setBuffer(buf).setArray(Int16Array.from(nv)).setNormalized(true);
    s.setInput(inp).setOutput(out);
  }
}
await optimizeDocument(doc);
const b = await io.writeBinary(doc);
console.log(b.byteLength);
