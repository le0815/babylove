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
// A5.M1: idle loops (name ending in _idle or _idle_<letter>) keep their body channels within TOL_IDLE_DEG of
// the 30 fps bake (0.3 deg thinned a 2 deg breath into 3-4 straight segments: stepped velocity that read
// as mechanical; 0.08 deg keeps ~8 keys per breath and is what fits the 1.7 MB budget with all A5.M1 clips:
// 1.685 MB, 0.05 gave 1.715 MB); fingers keep TOL_FINGER_DEG.
const TOL_IDLE_DEG = Number(process.env.TOL_IDLE_DEG ?? 0.08);
const isIdle = (n) => /_idle(_[a-z])?$/.test(n);
// A5.M1: FINGERS_FROM=<glb>:<clip> replaces the finger rotation channels of the merged clip(s) by those of
// <clip> in <glb>, time-scaled to the merged clip's length (the Meshy rig has no fingers: highchair_idle
// retargeted from Meshy keeps the finger fidget of the Blender highchair_idle).
const FINGERS_FROM = process.env.FINGERS_FROM ?? '';
const FINGER_RX = /_(Thumb|Index|Mid|Ring|Pinky)\d$/;
// A4.G2: DELTA=1 stores the named clips as additive deltas (react_* overlays): per channel,
// rotation q(0)^-1 * q(t) and translation t(t) - t(0) (glTF local; frame 0 is identity / zero), taken
// from a take baked on a frozen base pose, so three.js gives base * delta once the clip is additive
// (AnimationUtils.makeClipAdditive(clip) leaves the values as they are and sets the blend mode).
// Held loops (react_pet / react_cry / react_bottle) start in their hold: the baked file then carries a
// _ref_<name> take (the frozen base pose) used as the reference instead of frame 0, so their frame 0
// is not identity; play them with a fade-in / fade-out.
// Channels moving less than DELTA_MIN_DEG (rotation) / 0.2 mm (translation) are left out.
// NODES=a,b copies those empties (local TRS, same parent name) from the baked file into the target.
const DELTA = process.env.DELTA === '1';
const DELTA_MIN_DEG = Number(process.env.DELTA_MIN_DEG ?? 0.5);
const NODES = (process.env.NODES ?? '').split(',').filter(Boolean);
const qmul = (a, b) => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
];
const qconj = (a) => [-a[0], -a[1], -a[2], a[3]];
const [targetPath, bakedPath, outPath, list] = process.argv.slice(2);
const names = list.split(',');
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(targetPath);
const baked = await io.read(bakedPath);
let fingerSrc = null;
if (FINGERS_FROM) {
  const i = FINGERS_FROM.lastIndexOf(':');
  const fdoc = await io.read(FINGERS_FROM.slice(0, i));
  fingerSrc = fdoc.getRoot().listAnimations().find((a) => a.getName() === FINGERS_FROM.slice(i + 1));
  if (!fingerSrc) throw new Error('FINGERS_FROM clip missing: ' + FINGERS_FROM);
}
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
  if (fingerSrc) {
    for (let i = chans.length - 1; i >= 0; i--) if (FINGER_RX.test(chans[i].bone)) chans.splice(i, 1);
    let fdur = 0;
    for (const ch of fingerSrc.listChannels()) fdur = Math.max(fdur, ch.getSampler().getInput().getMax([0])[0]);
    const dur = grid[grid.length - 1];
    for (const ch of fingerSrc.listChannels()) {
      const bone = ch.getTargetNode().getName();
      if (ch.getTargetPath() !== 'rotation' || !FINGER_RX.test(bone)) continue;
      const smp = ch.getSampler(), acc = smp.getOutput(), arr = acc.getArray(), nrm = acc.getNormalized();
      const ft = Array.from(smp.getInput().getArray());
      const fv = ft.map((_, k) => Array.from(arr.slice(k * 4, k * 4 + 4)).map((x) => (nrm ? Math.max(-1, x / 32767) : x)));
      const t = grid.slice(), v = grid.map((g) => sampleAt(ft, fv, (g * fdur) / dur, true));
      chans.push({ bone, path: 'rotation', k: 4, t, v });
    }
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
  if (DELTA) {
    // held loops (frame 0 already in the hold) come with a _ref_<name> take: the frozen base pose
    const ref = baked.getRoot().listAnimations().find((a) => a.getName() === '_ref_' + name);
    const refOf = new Map();
    for (const ch of ref?.listChannels() ?? []) refOf.set(ch.getTargetNode().getName() + '|' + ch.getTargetPath(), ch.getSampler().getOutput().getElement(0, new Array(ch.getTargetPath() === 'rotation' ? 4 : 3)));
    for (const c of chans) {
      const rot = c.path === 'rotation';
      const d0 = refOf.get(c.bone + '|' + c.path) ?? c.d[0];
      c.d = c.d.map((v) => (rot ? qmul(qconj(d0), v) : v.map((x, i) => x - d0[i])));
      if (rot) for (const q of c.d) if (q[3] < 0) q.forEach((x, i) => (q[i] = -x));
      c.move = Math.max(...c.d.map((v) => (rot ? (angle(v, [0, 0, 0, 1]) * 180) / Math.PI : Math.hypot(...v) * 1000)));
    }
    for (let i = chans.length - 1; i >= 0; i--) {
      const c = chans[i];
      if (c.move < (c.path === 'rotation' ? DELTA_MIN_DEG : 0.2)) chans.splice(i, 1);
    }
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
        const tol = rot ? ((g.endsWith('fingers') ? TOL_FINGER_DEG : isIdle(name) ? TOL_IDLE_DEG : TOL_DEG) * Math.PI) / 180 : TOL_M;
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
    if (DELTA && names.includes(anim.getName())) continue;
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
for (const nm of NODES) {
  const src = baked.getRoot().listNodes().find((n) => n.getName() === nm);
  if (!src) throw new Error('node missing in the baked file: ' + nm);
  const parent = nodes.get(src.getParentNode()?.getName());
  if (!parent) throw new Error('parent missing in the target file for ' + nm);
  nodes.get(nm)?.dispose();
  const n = doc.createNode(nm).setTranslation(src.getTranslation()).setRotation(src.getRotation()).setScale(src.getScale());
  parent.addChild(n);
  stats[nm] = { parent: parent.getName(), translation: n.getTranslation(), rotation: n.getRotation() };
}
for (const a of root.listAccessors()) if (a.listParents().length === 1) a.dispose();
await io.write(outPath, doc);
console.log(JSON.stringify({ ...stats, dropped_rest_channels: dropped }));
