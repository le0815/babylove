
// Inventory of animation data in a GLB (decodes meshopt). node inventory.mjs <glb> [--json out]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import { writeFileSync } from 'node:fs';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder': MeshoptDecoder});
const [file, ...rest] = process.argv.slice(2);
const doc = await io.read(file);
const anims = doc.getRoot().listAnimations();
const out = [];
for (const a of anims) {
  let dur = 0; const ch = [];
  for (const c of a.listChannels()) {
    const s = c.getSampler(); const t = s.getInput().getArray(); const v = s.getOutput().getArray();
    const n = s.getOutput().getElementSize();
    dur = Math.max(dur, t[t.length-1]);
    let constant = true;
    for (let i = 1; i < t.length && constant; i++) for (let k = 0; k < n; k++) if (Math.abs(v[i*n+k]-v[k]) > 1e-5) { constant = false; break; }
    ch.push({ node: c.getTargetNode()?.getName(), path: c.getTargetPath(), interp: s.getInterpolation(), keys: t.length, t0: t[0], t1: t[t.length-1], constant });
  }
  out.push({ name: a.getName(), dur, channels: ch.length, ch });
}
const summary = out.map(a => {
  const nc = a.ch.filter(c => !c.constant);
  const interp = {}; for (const c of a.ch) interp[c.interp + (c.constant ? '_const' : '')] = (interp[c.interp + (c.constant ? '_const' : '')]||0)+1;
  const rot = nc.filter(c => c.path === 'rotation');
  const kps = rot.map(c => (c.keys-1)/Math.max(1e-6, c.t1-c.t0));
  kps.sort((x,y)=>x-y);
  return { name: a.name, dur: +a.dur.toFixed(3), channels: a.channels, nonConst: nc.length, interp,
    rotKeysPerSec_med: kps.length ? +kps[kps.length>>1].toFixed(1) : null, rotKeysPerSec_min: kps.length ? +kps[0].toFixed(1) : null,
    transl: nc.filter(c => c.path==='translation').map(c=>c.node).join(' ') };
});
if (rest[0] === '--json') writeFileSync(rest[1], JSON.stringify(out));
console.log(JSON.stringify(summary));
