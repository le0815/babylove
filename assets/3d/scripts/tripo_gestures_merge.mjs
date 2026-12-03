// A4.G1: merges the gesture clips baked by tripo_gestures.py into the Tripo baby GLB and thins them.
// The Blender export keys every frame and re-exports the older clips too (one frame can get lost on
// that round trip), so only the named clips are taken from the baked file; the target file keeps its
// own older clips. For each named clip:
//   * translation channels of every bone except Pelvis and all scale channels are left out (they hold
//     the rest value in every clip of this file),
//   * every channel is sampled on the clip's frame grid, then the rotation channels are grouped (left
//     fingers, right fingers, left arm, right arm, head, legs, torso + Pelvis); a group shares one key
//     time list, chosen greedily so that every frame between two kept keys stays within the tolerance
//     of the slerped value on every channel of the group: TOL_DEG body, TOL_FINGER_DEG fingers,
//     TOL_M for the Pelvis translation,
//   * rotation outputs are stored as normalized int16 (allowed by glTF for rotations; three.js
//     GLTFLoader rescales them).
// Then, in every clip (older ones too), translation / scale channels holding the node's rest value on
// every key are dropped, and in the new clips rotation channels resting on every key: they move
// nothing, and three.js blends a property no running clip animates toward its rest value.
// Run from a checkout with node_modules:
//   node assets/3d/scripts/tripo_gestures_merge.mjs <target.glb> <baked.glb> <out.glb> clipA,clipB,...
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';

const TOL_DEG = Number(process.env.TOL_DEG ?? 0.3);
const TOL_FINGER_DEG = Number(process.env.TOL_FINGER_DEG ?? 0.8);
const TOL_M = 0.00005;
const [targetPath, bakedPath, outPath, list] = process.argv.slice(2);
const names = list.split(',');
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(targetPath);
const baked = await io.read(bakedPath);
const root = doc.getRoot();
const buffer = root.listBuffers()[0];
const nodes = new Map(root.listNodes().map((n) => [n.getName(), n]));

function group(bone) {
  const m = bone.match(/^([LR])_(\w+?)\d?$/);
  if (!m) return bone === 'Head' ? 'head' : 'torso';
  const [, s, part] = m;
  if (/^(Thumb|Index|Mid|Ring|Pinky)/.test(part)) return s + '_fingers';
  if (/^(Clavicle|Upperarm|Forearm|Hand)/.test(part)) return s + '_arm';
  return 'legs';
}
function slerp(a, b, t) {
  let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
  const s = d < 0 ? -1 : 1;
  d = Math.abs(d);
  if (d > 0.9995) {
    const r = a.map((v, i) => v + (s * b[i] - v) * t);
    const n = Math.hypot(...r);
    return r.map((v) => v / n);
  }
  const th = Math.acos(Math.min(1, d));
  const w0 = Math.sin((1 - t) * th) / Math.sin(th);
  const w1 = (Math.sin(t * th) / Math.sin(th)) * s;
  return a.map((v, i) => v * w0 + b[i] * w1);
}
const lerp = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
const angle = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3])));
function sampleAt(times, values, t, rot) {
  if (t <= times[0]) return values[0];
  const n = times.length;
  if (t >= times[n - 1]) return values[n - 1];
  let i = 0;
  while (times[i + 1] < t) i++;
  const u = (t - times[i]) / (times[i + 1] - times[i]);
  return rot ? slerp(values[i], values[i + 1], u) : lerp(values[i], values[i + 1], u);
}

const stats = {};
for (const name of names) {
  const src = baked.getRoot().listAnimations().find((a) => a.getName() === name);
  if (!src) throw new Error('clip missing in the baked file: ' + name);
  for (const a of root.listAnimations()) if (a.getName() === name) a.dispose();
  // channels -> dense values on the frame grid
  const chans = [];
  let grid = [];
  for (const ch of src.listChannels()) {
    const bone = ch.getTargetNode().getName();
    const path = ch.getTargetPath();
    if (path === 'scale' || path === 'weights' || (path === 'translation' && bone !== 'Pelvis')) continue;
    const smp = ch.getSampler();
    const k = path === 'rotation' ? 4 : 3;
    const t = Array.from(smp.getInput().getArray());
    const v = [];
    for (let i = 0; i < t.length; i++) v.push(smp.getOutput().getElement(i, new Array(k)));
    if (t.length > grid.length) grid = t;
    chans.push({ bone, path, k, t, v });
  }
  for (const c of chans) {
    const rot = c.path === 'rotation';
    let prev = null;
    c.d = grid.map((t) => {
      let q = sampleAt(c.t, c.v, t, rot);
      if (rot && prev && q[0] * prev[0] + q[1] * prev[1] + q[2] * prev[2] + q[3] * prev[3] < 0) q = q.map((x) => -x);
      prev = q;
      return q;
    });
  }
  const anim = doc.createAnimation(name);
  const groups = new Map();
  for (const c of chans) {
    const g = c.path === 'translation' ? 'torso' : group(c.bone);
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push(c);
  }
  const n = grid.length;
  let keys = 0;
  for (const [g, cs] of groups) {
    const fits = (i0, j) =>
      cs.every(({ path, d }) => {
        const rot = path === 'rotation';
        const tol = rot ? ((g.endsWith('fingers') ? TOL_FINGER_DEG : TOL_DEG) * Math.PI) / 180 : TOL_M;
        for (let m = i0 + 1; m < j; m++) {
          const u = (grid[m] - grid[i0]) / (grid[j] - grid[i0]);
          const P = rot ? slerp(d[i0], d[j], u) : lerp(d[i0], d[j], u);
          const e = rot ? angle(P, d[m]) : Math.hypot(...P.map((v, q) => v - d[m][q]));
          if (e > tol) return false;
        }
        return true;
      });
    const keep = [0];
    let i0 = 0;
    for (let j = 2; j < n; j++) {
      if (!fits(i0, j)) {
        keep.push(j - 1);
        i0 = j - 1;
      }
    }
    keep.push(n - 1);
    keys += keep.length;
    const input = doc.createAccessor().setType('SCALAR').setBuffer(buffer).setArray(new Float32Array(keep.map((i) => grid[i])));
    for (const c of cs) {
      const flat = keep.flatMap((i) => c.d[i]);
      const output = doc.createAccessor().setType(c.k === 4 ? 'VEC4' : 'VEC3').setBuffer(buffer);
      if (c.k === 4) output.setArray(Int16Array.from(flat, (v) => Math.round(Math.max(-1, Math.min(1, v)) * 32767))).setNormalized(true);
      else output.setArray(new Float32Array(flat));
      const smp = doc.createAnimationSampler().setInput(input).setOutput(output).setInterpolation('LINEAR');
      const node = nodes.get(c.bone);
      if (!node) throw new Error('node missing in the target file: ' + c.bone);
      anim.addSampler(smp).addChannel(doc.createAnimationChannel().setSampler(smp).setTargetNode(node).setTargetPath(c.path));
    }
  }
  stats[name] = { frames: n, seconds: grid[n - 1], channels: anim.listChannels().length, group_keys: keys };
}

const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < 1e-4);
let dropped = 0;
for (const anim of root.listAnimations()) {
  for (const ch of anim.listChannels()) {
    const path = ch.getTargetPath();
    if (path === 'rotation' && !names.includes(anim.getName())) continue;
    const node = ch.getTargetNode();
    const rest = path === 'translation' ? node.getTranslation() : path === 'scale' ? node.getScale() : node.getRotation();
    const out = ch.getSampler().getOutput();
    let still = true;
    for (let i = 0; i < out.getCount() && still; i++) {
      const v = out.getElement(i, new Array(rest.length));
      still = near(v, rest) || (path === 'rotation' && near(v.map((x) => -x), rest));
    }
    if (still) {
      const smp = ch.getSampler();
      ch.dispose();
      if (!smp.listParents().some((p) => p.propertyType === 'AnimationChannel')) smp.dispose();
      dropped++;
    }
  }
}
for (const a of root.listAccessors()) if (a.listParents().length === 1) a.dispose();
await io.write(outPath, doc);
console.log(JSON.stringify({ ...stats, dropped_rest_channels: dropped }));
