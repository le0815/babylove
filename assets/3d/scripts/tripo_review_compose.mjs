// A7.G review helper: bakes additive react_* clips onto their base idle as absolute clips, so Blender (which has no
// three.js-style additive layer) can render what the game shows. For each spec <react>:<base> a clip rv_<react> is
// added: per bone, base(t mod base length) * delta(t) for rotations, base + delta for translations (the delta clips
// are q(0)^-1 * q(t) / t(t) - t(0), see tripo_gestures_merge.mjs DELTA=1), 30 fps over the reaction's length.
//   node assets/3d/scripts/tripo_review_compose.mjs <in.glb> <out.glb> react_laugh:stand_idle,react_cry:stand_idle,...
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';

const [src, dst, specs] = process.argv.slice(2);
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(src);
const root = doc.getRoot();
const buf = root.listBuffers()[0];
const anim = (n) => root.listAnimations().find((a) => a.getName() === n);
const qmul = (a, b) => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
];
function slerp(a, b, t) {
  let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
  const bb = d < 0 ? b.map((x) => -x) : b;
  d = Math.abs(d);
  if (d > 0.9995) {
    const r = a.map((x, i) => x + (bb[i] - x) * t);
    const n = Math.hypot(...r);
    return r.map((x) => x / n);
  }
  const th = Math.acos(d), s = Math.sin(th);
  return a.map((x, i) => (Math.sin((1 - t) * th) * x + Math.sin(t * th) * bb[i]) / s);
}
function sample(ch, t) {
  const s = ch.getSampler();
  const T = s.getInput(), V = s.getOutput();
  const n = T.getCount(), k = V.getElementSize();
  const get = (i) => V.getElement(i, new Array(k).fill(0));
  if (t <= T.getScalar(0)) return get(0);
  if (t >= T.getScalar(n - 1)) return get(n - 1);
  let i = 0;
  while (T.getScalar(i + 1) < t) i++;
  const t0 = T.getScalar(i), t1 = T.getScalar(i + 1), u = (t - t0) / (t1 - t0 || 1);
  if (s.getInterpolation() === 'STEP') return get(i);
  const a = get(i), b = get(i + 1);
  return k === 4 ? slerp(a, b, u) : a.map((x, j) => x + (b[j] - x) * u);
}
const len = (a) => Math.max(...a.listSamplers().map((s) => s.getInput().getMax([])[0]));
for (const spec of specs.split(',')) {
  const [rn, bn] = spec.split(':');
  const R = anim(rn), B = anim(bn);
  if (!R || !B) throw new Error('missing clip ' + spec);
  const TR = len(R), TB = len(B);
  const out = doc.createAnimation('rv_' + rn);
  const key = (c) => c.getTargetNode().getName() + '/' + c.getTargetPath();
  const bm = new Map(B.listChannels().map((c) => [key(c), c]));
  const rm = new Map(R.listChannels().map((c) => [key(c), c]));
  const nodes = new Map([...B.listChannels(), ...R.listChannels()].map((c) => [key(c), c]));
  const N = Math.round(TR * 30) + 1;
  const times = Float32Array.from({ length: N }, (_, i) => Math.min(TR, i / 30));
  const tin = doc.createAccessor().setType('SCALAR').setArray(times).setBuffer(buf);
  for (const [k, c] of nodes) {
    const node = c.getTargetNode(), path = c.getTargetPath();
    if (path !== 'rotation' && path !== 'translation') continue;
    const rest = path === 'rotation' ? node.getRotation() : node.getTranslation();
    const vals = [];
    for (const t of times) {
      const b = bm.has(k) ? sample(bm.get(k), t % TB) : rest;
      const d = rm.has(k) ? sample(rm.get(k), t) : path === 'rotation' ? [0, 0, 0, 1] : [0, 0, 0];
      vals.push(...(path === 'rotation' ? qmul(b, d) : b.map((x, j) => x + d[j])));
    }
    const vout = doc.createAccessor().setType(path === 'rotation' ? 'VEC4' : 'VEC3').setArray(Float32Array.from(vals)).setBuffer(buf);
    const smp = doc.createAnimationSampler().setInput(tin).setOutput(vout).setInterpolation('LINEAR');
    out.addSampler(smp).addChannel(doc.createAnimationChannel().setTargetNode(node).setTargetPath(path).setSampler(smp));
  }
}
await io.write(dst, doc);
console.log('composed', specs, '->', dst);
