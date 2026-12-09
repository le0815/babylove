
// Quantitative motion review (three.js AnimationMixer = exact runtime evaluation, 60 fps).
// Run: cd /root/babylove && npx vite-node assets/previews/3d/motion-review-3/art/scripts/analyze.ts
import { NodeIO, type Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import * as THREE from 'three';
import { writeFileSync } from 'node:fs';
import { sanitizeAnimationClip } from '/root/babylove/src/game/baby/TripoClips';

const OUT = '/root/babylove/assets/previews/3d/motion-review-3/art/data/';
const FPS = 60, DT = 1 / FPS, R2D = 180 / Math.PI;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });

const B = '/root/babylove/assets/3d/build/', P = '/root/babylove/public/assets/3d/';
const docs: Record<string, Document> = {};
for (const [k, f] of Object.entries({
  src_tripo: B + 'tripo/boy-v1-tex.glb', pub_tripo: P + 'char_baby_boy_newborn_tripo_v1.glb',
  src_meshy: B + 'char_baby_boy_newborn_tripo_v1_meshy.glb', pub_meshy: P + 'char_baby_boy_newborn_tripo_v1_meshy.glb',
  src_all: B + 'char_baby_boy_newborn_tripo_v1_meshy_all.glb', pub_all: P + 'char_baby_boy_newborn_tripo_v1_meshy_all.glb',
})) docs[k] = await io.read(f);

// ---------- rig (game rig = public tripo GLB) ----------
function buildRig(doc: Document) {
  const root = new THREE.Group(); root.name = '__root';
  const nodes = new Map<string, THREE.Object3D>();
  const make = (n: any): THREE.Object3D => {
    const o = new THREE.Object3D(); o.name = n.getName();
    o.position.fromArray(n.getTranslation()); o.quaternion.fromArray(n.getRotation()); o.scale.fromArray(n.getScale());
    nodes.set(o.name, o);
    for (const c of n.listChildren()) o.add(make(c));
    return o;
  };
  for (const n of doc.getRoot().listScenes()[0].listChildren()) root.add(make(n));
  const rest = new Map<string, [THREE.Vector3, THREE.Quaternion, THREE.Vector3]>();
  for (const [k, o] of nodes) rest.set(k, [o.position.clone(), o.quaternion.clone(), o.scale.clone()]);
  return { root, nodes, rest };
}
const rig = buildRig(docs.pub_tripo);
const resetRig = () => { for (const [k, [p, q, s]] of rig.rest) { const o = rig.nodes.get(k)!; o.position.copy(p); o.quaternion.copy(q); o.scale.copy(s); } };
resetRig(); rig.root.updateMatrixWorld(true);
const bindModelQ = new Map<string, THREE.Quaternion>();
for (const [k, o] of rig.nodes) bindModelQ.set(k, o.getWorldQuaternion(new THREE.Quaternion()));

function clipsOf(doc: Document) {
  const m = new Map<string, THREE.AnimationClip>();
  for (const a of doc.getRoot().listAnimations()) {
    const tracks: THREE.KeyframeTrack[] = [];
    for (const c of a.listChannels()) {
      const s = c.getSampler()!, path = c.getTargetPath();
      if (path === 'weights') continue;
      const name = c.getTargetNode()!.getName() + '.' + ({ rotation: 'quaternion', translation: 'position', scale: 'scale' } as any)[path!];
      const T = path === 'rotation' ? THREE.QuaternionKeyframeTrack : THREE.VectorKeyframeTrack;
      if (s.getInterpolation() === 'CUBICSPLINE') throw new Error('cubic ' + a.getName());
      const acc = s.getOutput()!; let vals = Array.from(acc.getArray()!);
      if (acc.getNormalized()) { const arr = acc.getArray()!; vals = Array.from(arr as any, (x: number) => THREE.MathUtils.denormalize(x, arr as any)); }
      tracks.push(new T(name, Array.from(s.getInput()!.getArray()!), vals, s.getInterpolation() === 'STEP' ? THREE.InterpolateDiscrete : THREE.InterpolateLinear));
    }
    m.set(a.getName(), new THREE.AnimationClip(a.getName(), -1, tracks));
  }
  return m;
}
const raw: Record<string, Map<string, THREE.AnimationClip>> = {};
for (const k in docs) raw[k] = clipsOf(docs[k]);
const san = (m: Map<string, THREE.AnimationClip>) => new Map([...m].map(([k, c]) => [k, sanitizeAnimationClip(c)]));
const game: Record<string, Map<string, THREE.AnimationClip>> = { tripo: san(raw.pub_tripo), meshy: san(raw.pub_meshy), all: san(raw.pub_all) };

// ---------- placement / camera per pose ----------
const SCALE = 0.86;
const VIEW: Record<string, { anchor: number[]; cam: number[] }> = {
  stand: { anchor: [-0.66, 0.01, 0.06], cam: [-0.66, 0.457, 1.427] },
  seat: { anchor: [0, 0.56, -0.42], cam: [0, 1.11, 0.753] },
  tub: { anchor: [0, 0.69, -0.895], cam: [0, 1.228, 0.31] },
  lie: { anchor: [-1.45, 0.91, -0.82], cam: [-1.45, 2.274, -0.157] },
  bed: { anchor: [0, 0.52, -0.6], cam: [0, 2.352, -0.247] },
};
const camModel = (pose: string) => { const v = VIEW[pose]; return new THREE.Vector3(...v.cam).sub(new THREE.Vector3(...v.anchor)).divideScalar(SCALE); };

// ---------- timeline sampling ----------
type Layer = { clip: THREE.AnimationClip; time: (t: number) => number; weight: (t: number) => number; additive?: boolean };
const smooth = (x: number) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
const BONES = ['Pelvis', 'Waist', 'Spine01', 'Spine02', 'Head', 'L_Clavicle', 'L_Upperarm', 'L_Forearm', 'L_Hand', 'R_Clavicle', 'R_Upperarm', 'R_Forearm', 'R_Hand', 'L_Thigh', 'L_Calf', 'L_Foot', 'R_Thigh', 'R_Calf', 'R_Foot'];
type Sample = { q: Record<string, number[][]>; headF: number[][]; chestF: number[][]; pelvisF: number[][]; pelvisP: number[][]; headP: number[][]; handP: number[][][] };
function sampleTimeline(layers: Layer[], dur: number, includeEnd = true): Sample {
  resetRig();
  const mixer = new THREE.AnimationMixer(rig.root);
  const acts = layers.map(l => { const a = mixer.clipAction(l.clip); a.play(); a.paused = true; return a; });
  const out: Sample = { q: {}, headF: [], chestF: [], pelvisF: [], pelvisP: [], headP: [], handP: [[], []] };
  for (const b of BONES) out.q[b] = [];
  const n = Math.round(dur * FPS);
  const qa = new THREE.Quaternion(), v = new THREE.Vector3();
  for (let i = 0; i <= (includeEnd ? n : n - 1); i++) {
    const t = Math.min(dur - 1e-4, i * DT);
    layers.forEach((l, j) => { acts[j].time = l.time(t); acts[j].setEffectiveWeight(l.weight(t)); acts[j].enabled = true; });
    mixer.update(0);
    rig.root.updateMatrixWorld(true);
    for (const b of BONES) out.q[b].push(rig.nodes.get(b)!.quaternion.toArray());
    const fw = (name: string) => { const o = rig.nodes.get(name)!; o.getWorldQuaternion(qa); qa.multiply(bindModelQ.get(name)!.clone().invert()); return new THREE.Vector3(0, 0, 1).applyQuaternion(qa).toArray(); };
    out.headF.push(fw('Head')); out.chestF.push(fw('Spine02')); out.pelvisF.push(fw('Pelvis'));
    out.pelvisP.push(rig.nodes.get('Pelvis')!.getWorldPosition(v).toArray());
    out.headP.push(rig.nodes.get('Head')!.getWorldPosition(v).toArray());
    out.handP[0].push(rig.nodes.get('L_Hand')!.getWorldPosition(v).toArray());
    out.handP[1].push(rig.nodes.get('R_Hand')!.getWorldPosition(v).toArray());
  }
  mixer.stopAllAction(); mixer.uncacheRoot(rig.root);
  return out;
}

// ---------- baking for Blender (game-evaluated local TRS at 30 fps) ----------
const BAKE_FPS = 30;
const skelNodes = [...rig.nodes.values()].filter(o => { let p = o.parent; while (p) { if (p.name === 'Armature') return true; p = p.parent; } return false; });
const BAKES: Record<string, { label: string; dur: number; data: Record<string, { t: number[]; r: number[]; s: number[] }> }> = {};
function bakeTimeline(layers: Layer[], dur: number, label: string) {
  resetRig();
  const mixer = new THREE.AnimationMixer(rig.root);
  const acts = layers.map(l => { const a = mixer.clipAction(l.clip); a.play(); a.paused = true; return a; });
  const data: Record<string, { t: number[]; r: number[]; s: number[] }> = {};
  for (const o of skelNodes) data[o.name] = { t: [], r: [], s: [] };
  const n = Math.round(dur * BAKE_FPS);
  for (let i = 0; i <= n; i++) {
    const t = Math.min(dur - 1e-4, i / BAKE_FPS);
    layers.forEach((l, j) => { acts[j].time = l.time(t); acts[j].setEffectiveWeight(l.weight(t)); });
    mixer.update(0);
    for (const o of skelNodes) { const d = data[o.name]; d.t.push(...o.position.toArray()); d.r.push(...o.quaternion.toArray()); d.s.push(...o.scale.toArray()); }
  }
  mixer.stopAllAction(); mixer.uncacheRoot(rig.root);
  BAKES[label] = { label, dur: n / BAKE_FPS, data };
}

// ---------- metrics ----------
const Q = (a: number[]) => new THREE.Quaternion(a[0], a[1], a[2], a[3]);
function rotvec(a: number[], b: number[]) { // log(a^-1 b) in a's frame, radians
  const d = Q(a).invert().multiply(Q(b)); if (d.w < 0) { d.x = -d.x; d.y = -d.y; d.z = -d.z; d.w = -d.w; }
  const s = Math.hypot(d.x, d.y, d.z); const ang = 2 * Math.atan2(s, d.w);
  return s < 1e-9 ? [0, 0, 0] : [d.x / s * ang, d.y / s * ang, d.z / s * ang];
}
const angDeg = (a: number[], b: number[]) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]))) * R2D;
const vAng = (a: number[], b: number[]) => Math.acos(Math.max(-1, Math.min(1, (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) / (Math.hypot(...a) * Math.hypot(...b))))) * R2D;
const pct = (arr: number[], p: number) => { const s = [...arr].sort((x, y) => x - y); return s.length ? s[Math.min(s.length - 1, Math.floor(p * s.length))] : 0; };
const r1 = (x: number) => Math.round(x * 10) / 10;
function boneMetrics(qs: number[][], loop: boolean) {
  const w: number[][] = [];
  for (let i = 0; i + 1 < qs.length; i++) w.push(rotvec(qs[i], qs[i + 1]).map(x => x * FPS * R2D));
  if (loop && qs.length > 2) w.push(rotvec(qs[qs.length - 1], qs[1]).map(x => x * FPS * R2D)); // wrap (last==dur, first==0)
  const speed = w.map(x => Math.hypot(...x));
  const dW: number[] = [];
  for (let i = 0; i + 1 < w.length; i++) dW.push(Math.hypot(w[i + 1][0] - w[i][0], w[i + 1][1] - w[i][1], w[i + 1][2] - w[i][2]));
  let iMax = 0; dW.forEach((x, i) => { if (x > dW[iMax]) iMax = i; });
  let iSp = 0; speed.forEach((x, i) => { if (x > speed[iSp]) iSp = i; });
  const range = Math.max(...qs.map(q => angDeg(q, qs[0])));
  return { range: r1(range), wPeak: r1(speed[iSp] ?? 0), wPeakT: r1((iSp) * DT * 100) / 100, wMed: r1(pct(speed, 0.5)), dWmax: r1(dW[iMax] ?? 0), dWmaxT: +((iMax + 1) * DT).toFixed(3), dWp95: r1(pct(dW, 0.95)), dWmed: r1(pct(dW, 0.5)), breaks: dW.filter(x => x > 8).length, speed, dW };
}
function analyze(s: Sample, pose: string, loop: boolean) {
  const bones: Record<string, any> = {};
  for (const b of BONES) bones[b] = boneMetrics(s.q[b], loop);
  const cm = camModel(pose);
  const toCam = s.headF.map((f, i) => vAng(f, cm.clone().sub(new THREE.Vector3(...s.headP[i])).toArray()));
  const yaw = s.headF.map(f => Math.atan2(f[0], f[2]) * R2D), pitch = s.headF.map(f => Math.asin(Math.max(-1, Math.min(1, f[1]))) * R2D);
  const chestYaw = s.chestF.map(f => Math.atan2(f[0], f[2]) * R2D);
  const pel = s.pelvisP; const n = pel.length;
  const pelRange = [0, 1, 2].map(k => Math.max(...pel.map(p => p[k])) - Math.min(...pel.map(p => p[k])));
  const seam = loop ? { maxDeg: r1(Math.max(...BONES.map(b => angDeg(s.q[b][0], s.q[b][n - 1])))), worst: BONES.reduce((a, b) => angDeg(s.q[b][0], s.q[b][n - 1]) > angDeg(s.q[a][0], s.q[a][n - 1]) ? b : a), pelvisMm: r1(Math.hypot(...[0, 1, 2].map(k => pel[0][k] - pel[n - 1][k])) * 1000 * SCALE) } : null;
  const head = bones.Head;
  let worstBone = BONES[0]; for (const b of BONES) if (bones[b].dWmax > bones[worstBone].dWmax) worstBone = b;
  return {
    seam, worstBone, worstDW: bones[worstBone].dWmax, worstDWt: bones[worstBone].dWmaxT,
    breaksTotal: BONES.reduce((a, b) => a + bones[b].breaks, 0),
    head: { range: head.range, wPeak: head.wPeak, dWmax: head.dWmax, dWmaxT: head.dWmaxT, dWp95: head.dWp95, yaw: [r1(Math.min(...yaw)), r1(Math.max(...yaw))], pitch: [r1(Math.min(...pitch)), r1(Math.max(...pitch))], toCam: [r1(Math.min(...toCam)), r1(pct(toCam, 0.5)), r1(Math.max(...toCam))] },
    chestYaw: [r1(Math.min(...chestYaw)), r1(Math.max(...chestYaw))],
    pelvisRangeMm: pelRange.map(x => r1(x * 1000 * SCALE)),
    bones: Object.fromEntries(BONES.map(b => { const { speed, dW, ...rest } = bones[b]; return [b, rest]; })),
    curves: { headYaw: yaw.map(r1), headPitch: pitch.map(r1), toCam: toCam.map(r1), ...Object.fromEntries(BONES.map(b => ['w_' + b, bones[b].speed.map(r1)])), ...Object.fromEntries(BONES.map(b => ['dw_' + b, bones[b].dW.map(r1)])) },
  };
}

// ---------- key-level checks ----------
function keyChecks(clip: THREE.AnimationClip) {
  let flips = 0, bigJumps: string[] = [], maxStep = 0, maxStepTrack = '';
  for (const tr of clip.tracks) {
    if (!(tr instanceof THREE.QuaternionKeyframeTrack)) continue;
    const v = tr.values, t = tr.times;
    for (let i = 1; i < t.length; i++) {
      const a = Array.from(v.slice((i - 1) * 4, i * 4)), b = Array.from(v.slice(i * 4, i * 4 + 4));
      const dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
      if (dot < 0) flips++;
      const ang = angDeg(a, b) / Math.max(1e-6, t[i] - t[i - 1]);
      if (ang > maxStep) { maxStep = ang; maxStepTrack = tr.name + '@' + t[i].toFixed(2); }
      if (angDeg(a, b) > 45) bigJumps.push(tr.name + '@' + t[i].toFixed(2) + ':' + r1(angDeg(a, b)));
    }
  }
  const headTr = clip.tracks.find(t => t.name === 'Head.quaternion');
  return { flips, bigJumps: bigJumps.slice(0, 8), maxKeyDegPerSec: r1(maxStep), maxStepTrack, headKeys: headTr ? headTr.times.length : 0, headKps: headTr ? r1((headTr.times.length - 1) / clip.duration) : 0 };
}
function diffClips(a: THREE.AnimationClip, b: THREE.AnimationClip) {
  const sa = sampleTimeline([{ clip: a, time: t => t, weight: () => 1 }], a.duration);
  const sb = sampleTimeline([{ clip: b, time: t => t, weight: () => 1 }], a.duration);
  let mx = 0, where = '';
  for (const bn of BONES) sa.q[bn].forEach((q, i) => { const d = angDeg(q, sb.q[bn][i]); if (d > mx) { mx = d; where = bn + '@' + (i * DT).toFixed(2); } });
  const pm = Math.max(...sa.pelvisP.map((p, i) => Math.hypot(p[0] - sb.pelvisP[i][0], p[1] - sb.pelvisP[i][1], p[2] - sb.pelvisP[i][2])));
  return { maxDeg: +mx.toFixed(2), where, pelvisMm: r1(pm * 1000) };
}

// ---------- scenarios ----------
const poseOfIdle = (n: string) => n.startsWith('stand') ? 'stand' : n.startsWith('highchair') ? 'seat' : n.startsWith('tub') ? 'tub' : n.startsWith('lie') ? 'lie' : (n.startsWith('bassinet') || n.startsWith('sleep') || n.includes('fall') || n.includes('wake_up')) ? 'bed' : 'stand';
const results: any[] = [];
const curves: Record<string, any> = {};
function plain(set: string, name: string, clip: THREE.AnimationClip, pose: string, loop: boolean, extra: any = {}) {
  const s = sampleTimeline([{ clip, time: t => t, weight: () => 1 }], clip.duration);
  bakeTimeline([{ clip, time: t => t, weight: () => 1 }], clip.duration, set + '__' + name);
  const a = analyze(s, pose, loop);
  curves[set + ':' + name] = a.curves; delete (a as any).curves;
  results.push({ set, name, kind: loop ? 'loop' : 'once', pose, dur: +clip.duration.toFixed(3), ...a, keys: keyChecks(clip), ...extra });
}
const identity = new THREE.AnimationClip('identity', 0, []);
function reactOnIdle(set: string, name: string, idleName: string, pose: string, held: boolean) {
  const G = game.tripo; const src = G.get(name)!; const idle = G.get(idleName)!;
  const add = src.clone(); THREE.AnimationUtils.makeClipAdditive(add, 0, held ? identity : add);
  const D = src.duration, fade = held ? 0.3 : 0.15, start = 0.5, win = held ? 2 * D : D, total = start + win + 0.5;
  const w = (t: number) => { const e = t - start; if (e < 0 || e > win) return 0; return smooth(e / fade) * smooth((win - e) / fade); };
  const layers: Layer[] = [];
  let special: string | null = null;
  const baseName = name === 'react_bottle' ? 'highchair_idle' : ((idleName.startsWith('bassinet') || idleName.startsWith('sleep')) && name.endsWith('_lie')) ? 'lie_idle' : null;
  if (baseName) special = baseName + '@0';
  layers.push({ clip: idle, time: t => (t + 1.0) % idle.duration, weight: t => baseName ? 1 - Math.min(1, w(t)) : 1 });
  if (baseName) { const bc = G.get(baseName)!.clone(); layers.push({ clip: bc, time: () => 0, weight: t => Math.min(1, w(t)) }); }
  layers.push({ clip: add, time: t => { const e = Math.max(0, t - start); return held ? e % D : Math.min(D, e); }, weight: w, additive: true });
  const s = sampleTimeline(layers, total);
  bakeTimeline(layers, total, set + '__' + name + '@' + idleName);
  const a = analyze(s, pose, false);
  curves[set + ':' + name + '@' + idleName] = a.curves; delete (a as any).curves;
  // isolated additive overshoot: max angle of additive delta per bone
  results.push({ set, name, kind: held ? 'react-held' : 'react', on: idleName, special, pose, dur: +D.toFixed(3), window: [start, start + win], ...a, keys: keyChecks(raw.pub_tripo.get(name)!) });
}
function meshyReact(name: string, idleName: string, pose: string) {
  const G = game.all; const c = G.get(name)!; const idle = G.get(idleName)!;
  const D = c.duration, fade = 0.22, start = 0.5, total = start + D + 0.6;
  const w = (t: number) => { const e = t - start; if (e < 0 || e > D) return 0; return smooth(e / fade) * smooth((D - e) / fade); };
  const ml: Layer[] = [{ clip: idle, time: t => (t + 1) % idle.duration, weight: t => 1 - w(t) }, { clip: c, time: t => Math.min(D, Math.max(0, t - start)), weight: w }];
  const s = sampleTimeline(ml, total); bakeTimeline(ml, total, 'all__' + name + '@' + idleName);
  const a = analyze(s, pose, false);
  curves['all:' + name + '@' + idleName] = a.curves; delete (a as any).curves;
  results.push({ set: 'all', name, kind: 'fullbody-react', on: idleName, pose, dur: +D.toFixed(3), ...a, keys: keyChecks(raw.pub_all.get(name)!) });
}
function chain(set: string, G: Map<string, THREE.AnimationClip>, idleA: string, trans: string, idleB: string, label: string) {
  const A = G.get(idleA)!, T = G.get(trans)!, Bc = G.get(idleB)!; const f = 0.25, t0 = 1.0, t1 = t0 + T.duration, total = t1 + 1.5;
  const cl: Layer[] = [
    { clip: A, time: t => (t + 2) % A.duration, weight: t => t < t0 ? 1 : 1 - smooth((t - t0) / f) },
    { clip: T, time: t => Math.min(T.duration, Math.max(0, t - t0)), weight: t => t < t0 ? 0 : t < t1 ? smooth((t - t0) / f) : 1 - smooth((t - t1) / f) },
    { clip: Bc, time: t => Math.max(0, t - t1) % Bc.duration, weight: t => t < t1 ? 0 : smooth((t - t1) / f) },
  ];
  const s = sampleTimeline(cl, total); bakeTimeline(cl, total, set + '__' + label);
  // three normalises weights only if total<1 -> it does: accumulate with weights; emulate game
  const a = analyze(s, 'bed', false);
  curves[set + ':' + label] = a.curves; delete (a as any).curves;
  results.push({ set, name: label, kind: 'chain', pose: 'bed', dur: +total.toFixed(2), window: [t0, t1], ...a });
}

// Blender clips
for (const [name, clip] of game.tripo) {
  if (name.startsWith('react_')) continue;
  const loop = !['fall_asleep', 'wake_up', 'grasp'].includes(name);
  plain('tripo', name, clip, poseOfIdle(name), loop, { rawVsGame: diffClips(raw.pub_tripo.get(name)!, clip), pubVsSrc: diffClips(raw.src_tripo.get(name)!, raw.pub_tripo.get(name)!) });
}
const reactPose = (n: string): [string, string][] => {
  if (n.endsWith('_seat')) return [['highchair_idle', 'seat'], ...(n.startsWith('react_kick') ? [['tub_idle', 'tub'] as [string, string]] : [])];
  if (n.endsWith('_tub')) return [['tub_idle', 'tub']];
  if (n.endsWith('_lie')) return [['lie_idle', 'lie'], ['bassinet_idle', 'bed']];
  if (n.endsWith('_sleep')) return [['sleep_idle', 'bed']];
  if (n === 'react_bottle') return [['highchair_idle', 'seat']];
  if (n === 'react_wake') return [['bassinet_idle', 'bed']];
  if (n === 'react_kick') return [['lie_idle', 'lie']];
  if (n === 'react_kick_stand') return [['stand_idle', 'stand']];
  return [['stand_idle', 'stand']];
};
const heldKeys = ['pet', 'cry', 'bottle'];
for (const name of game.tripo.keys()) {
  if (!name.startsWith('react_')) continue;
  const key = name.slice(6).split('_')[0];
  for (const [idle, pose] of reactPose(name)) reactOnIdle('tripo', name, idle, pose, heldKeys.includes(key));
  const r = results[results.length - 1]; r.rawVsGame = diffClips(raw.pub_tripo.get(name)!, game.tripo.get(name)!); r.pubVsSrc = diffClips(raw.src_tripo.get(name)!, raw.pub_tripo.get(name)!);
}
chain('tripo', game.tripo, 'bassinet_idle', 'fall_asleep', 'sleep_idle', 'chain_fall_asleep');
chain('tripo', game.tripo, 'sleep_idle', 'wake_up', 'bassinet_idle', 'chain_wake_up');
// Meshy
const meshyPose = (n: string) => n.includes('stand') ? 'stand' : (n.includes('highchair') || n.includes('seat')) ? 'seat' : n.includes('tub') ? 'tub' : n.includes('lie') ? 'lie' : 'bed';
for (const [name, clip] of game.all) {
  const loop = /idle|_look|_wave|_var/.test(name);
  plain('all', name, clip, meshyPose(name), loop, { rawVsGame: diffClips(raw.pub_all.get(name)!, clip), pubVsSrc: diffClips(raw.src_all.get(name)!, raw.pub_all.get(name)!) });
}
for (const [name, clip] of game.meshy) {
  const loop = /idle/.test(name);
  plain('meshy', name, clip, 'bed', loop, { rawVsGame: diffClips(raw.pub_meshy.get(name)!, clip), pubVsSrc: diffClips(raw.src_meshy.get(name)!, raw.pub_meshy.get(name)!) });
}
const meshyIdleFor: Record<string, string> = { stand: 'meshy_stand_idle', seat: 'meshy_highchair_idle', tub: 'meshy_tub_idle', lie: 'meshy_lie_idle' };
for (const name of game.all.keys()) if (!/idle|_look|_wave|_var/.test(name)) meshyReact(name, meshyIdleFor[meshyPose(name)], meshyPose(name));
chain('meshy', game.meshy, 'meshy_bassinet_idle', 'meshy_fall_asleep', 'meshy_sleep_idle', 'chain_meshy_fall_asleep');
chain('meshy', game.meshy, 'meshy_sleep_idle', 'meshy_wake_up', 'meshy_bassinet_idle', 'chain_meshy_wake_up');

// idle pool start-pose distances (0.55 s crossfade at loop wrap)
const pools: Record<string, string[]> = { stand_idle: ['stand_idle', 'stand_idle_b', 'stand_idle_c', 'stand_idle_d'], highchair_idle: ['highchair_idle', 'highchair_idle_b', 'highchair_idle_c', 'highchair_idle_d'], tub_idle: ['tub_idle', 'tub_idle_b', 'tub_idle_c'], lie_idle: ['lie_idle', 'lie_idle_b', 'lie_idle_c', 'lie_idle_d'], bassinet_idle: ['bassinet_idle', 'bassinet_idle_b', 'bassinet_idle_c'], sleep_idle: ['sleep_idle', 'sleep_idle_b', 'sleep_idle_c'] };
const poolDist: any[] = [];
for (const [p, names] of Object.entries(pools)) {
  const firsts = names.map(n => sampleTimeline([{ clip: game.tripo.get(n)!, time: () => 0, weight: () => 1 }], 0));
  for (let i = 0; i < names.length; i++) for (let j = i + 1; j < names.length; j++) {
    let mx = 0, wb = ''; for (const b of BONES) { const d = angDeg(firsts[i].q[b][0], firsts[j].q[b][0]); if (d > mx) { mx = d; wb = b; } }
    poolDist.push({ pool: p, a: names[i], b: names[j], maxDeg: r1(mx), bone: wb });
  }
}
// first/last frame of transitions vs idles they join
const joins: any[] = [];
const firstLast = (G: Map<string, THREE.AnimationClip>, n: string, t: number) => sampleTimeline([{ clip: G.get(n)!, time: () => t, weight: () => 1 }], 0);
for (const [G, s, a, tr, b] of [[game.tripo, 'tripo', 'bassinet_idle', 'fall_asleep', 'sleep_idle'], [game.tripo, 'tripo', 'sleep_idle', 'wake_up', 'bassinet_idle'], [game.meshy, 'meshy', 'meshy_bassinet_idle', 'meshy_fall_asleep', 'meshy_sleep_idle'], [game.meshy, 'meshy', 'meshy_sleep_idle', 'meshy_wake_up', 'meshy_bassinet_idle']] as any) {
  const T = G.get(tr)!; const pa = firstLast(G, a, 0), pb = firstLast(G, b, 0), t0 = firstLast(G, tr, 0), t1 = firstLast(G, tr, T.duration);
  const md = (x: Sample, y: Sample) => { let mx = 0, wb = ''; for (const bn of BONES) { const d = angDeg(x.q[bn][0], y.q[bn][0]); if (d > mx) { mx = d; wb = bn; } } return r1(mx) + ' (' + wb + ')'; };
  joins.push({ set: s, transition: tr, idleStart_vs_transStart: md(pa, t0), transEnd_vs_nextIdleStart: md(t1, pb) });
}
// raw (unsanitised) passes for comparison
for (const [k, setName] of [['pub_tripo', 'raw_tripo'], ['pub_all', 'raw_all'], ['pub_meshy', 'raw_meshy']] as const) {
  for (const [name, clip] of raw[k]) {
    if (name.startsWith('react_')) continue;
    const loop = /idle|_look|_wave|_var|wave_arms|idle_bounce/.test(name);
    const pose = k === 'pub_tripo' ? poseOfIdle(name) : meshyPose(name);
    plain(setName, name, clip, pose, loop);
  }
}
for (const name of ['react_laugh', 'react_refuse_lie', 'react_yawn_sleep', 'react_wake']) {
  const keep = game.tripo; game.tripo = raw.pub_tripo; // temporarily evaluate raw
  for (const [idle, pose] of reactPose(name)) reactOnIdle('raw_tripo', name, idle, pose, false);
  game.tripo = keep;
}
// meshy constant tracks vs game rig rest
const restDiff: any[] = [];
for (const [k, clips] of [['all', raw.pub_all], ['meshy', raw.pub_meshy]] as const) {
  const c = [...clips.values()][0];
  for (const tr of c.tracks) {
    const [node, prop] = tr.name.split('.'); const r = rig.rest.get(node); if (!r) continue;
    if (prop === 'position') { const d = new THREE.Vector3(...tr.values.slice(0, 3)).distanceTo(r[0]); if (d > 1e-4) restDiff.push({ set: k, node, prop, mm: r1(d * 1000), restLen: r1(r[0].length() * 1000) }); }
    if (prop === 'scale') { const d = new THREE.Vector3(...tr.values.slice(0, 3)).distanceTo(r[2]); if (d > 1e-4) restDiff.push({ set: k, node, prop, d: +d.toFixed(4) }); }
  }
}
writeFileSync(OUT + 'rest_diff.json', JSON.stringify(restDiff, null, 1));

// write baked GLBs (source rig, float data)
const groups: Record<string, string[]> = {};
for (const label of Object.keys(BAKES)) { const set = label.split('__')[0]; const g = set === 'tripo' ? (label.includes('@') ? 'tripo_react' : 'tripo_base') : set; (groups[g] ??= []).push(label); }
for (const [g, labels] of Object.entries(groups)) {
  const doc = await io.read(B + 'tripo/boy-v1-tex.glb');
  for (const a of doc.getRoot().listAnimations()) a.dispose();
  const byName = new Map(doc.getRoot().listNodes().map(n => [n.getName(), n]));
  const buf = doc.getRoot().listBuffers()[0];
  for (const label of labels) {
    const bk = BAKES[label]; const anim = doc.createAnimation(label.split('__')[1]);
    const nFrames = bk.data[skelNodes[0].name].r.length / 4;
    const times = doc.createAccessor().setType('SCALAR').setArray(new Float32Array(Array.from({ length: nFrames }, (_, i) => i / BAKE_FPS))).setBuffer(buf);
    for (const [node, d] of Object.entries(bk.data)) {
      const target = byName.get(node); if (!target) continue;
      for (const [path, arr, type] of [['rotation', d.r, 'VEC4'], ['translation', d.t, 'VEC3'], ['scale', d.s, 'VEC3']] as const) {
        const out = doc.createAccessor().setType(type).setArray(new Float32Array(arr)).setBuffer(buf);
        const smp = doc.createAnimationSampler().setInput(times).setOutput(out).setInterpolation('LINEAR');
        anim.addSampler(smp).addChannel(doc.createAnimationChannel().setTargetNode(target).setTargetPath(path).setSampler(smp));
      }
    }
  }
  await io.write('/root/babylove/assets/previews/3d/motion-review-3/art/_tmp/bake_' + g + '.glb', doc);
  console.log('wrote', g, labels.length);
}
writeFileSync(OUT + 'bake_index.json', JSON.stringify(Object.fromEntries(Object.entries(groups).map(([g, ls]) => [g, ls.map(l => ({ label: l, name: l.split('__')[1], dur: BAKES[l].dur }))]))));
writeFileSync(OUT + 'metrics.json', JSON.stringify({ results, poolDist, joins }, null, 1));
writeFileSync(OUT + 'curves.json', JSON.stringify(curves));
console.log('done', results.length);
