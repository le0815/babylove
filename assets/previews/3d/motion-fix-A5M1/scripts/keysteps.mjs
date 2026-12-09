// Per clip / bone: largest rotation step between consecutive samples at 30 fps (raw keys, slerp like three.js).
// node keysteps.mjs <glb> [clipFilter]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const [path, filt] = process.argv.slice(2);
const doc = await io.read(path);
const R2D = 180 / Math.PI;
const ang = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3]))) * R2D;
function slerp(a, b, t) { let d = a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3]; const s = d < 0 ? -1 : 1; d = Math.abs(d);
  if (d > 0.9995) { const r = a.map((v, i) => v + (s*b[i]-v)*t); const n = Math.hypot(...r); return r.map(v => v/n); }
  const th = Math.acos(d), w0 = Math.sin((1-t)*th)/Math.sin(th), w1 = Math.sin(t*th)/Math.sin(th)*s; return a.map((v, i) => v*w0 + b[i]*w1); }
function sample(t, v, x) { if (x <= t[0]) return v[0]; const n = t.length; if (x >= t[n-1]) return v[n-1]; let i = 0; while (t[i+1] < x) i++; return slerp(v[i], v[i+1], (x-t[i])/(t[i+1]-t[i])); }
const out = {};
for (const a of doc.getRoot().listAnimations()) {
  const nm = a.getName(); if (filt && !new RegExp(filt).test(nm)) continue;
  const rec = { dur: 0, bones: {} };
  for (const c of a.listChannels()) {
    if (c.getTargetPath() !== 'rotation') continue;
    const s = c.getSampler(), inp = Array.from(s.getInput().getArray()), acc = s.getOutput();
    const arr = acc.getArray(), norm = acc.getNormalized();
    const v = []; for (let i = 0; i < inp.length; i++) { const q = Array.from(arr.slice(i*4, i*4+4)); v.push(norm ? q.map(x => Math.max(-1, x/32767)) : q); }
    const dur = inp[inp.length-1]; rec.dur = Math.max(rec.dur, dur);
    const N = Math.round(dur*30); let mx = 0, at = 0;
    let prev = sample(inp, v, 0);
    for (let f = 1; f <= N; f++) { const q = sample(inp, v, f/30); const d = ang(prev, q); if (d > mx) { mx = d; at = f/30; } prev = q; }
    rec.bones[c.getTargetNode().getName()] = { maxStepDeg: +mx.toFixed(1), at: +at.toFixed(3), keys: inp.length };
  }
  out[nm] = rec;
}
console.log(JSON.stringify(out));
