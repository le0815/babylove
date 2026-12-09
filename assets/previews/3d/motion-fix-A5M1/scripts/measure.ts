// A5.M1 acceptance metrics: every clip of the Blender GLB, evaluated with THREE.AnimationMixer at 60 fps,
// raw (as stored) and after the runtime sanitizer (sanitizeAnimationClip of src/game/baby/TripoClips).
// Reactions are additive: measured on their base idle at full weight (base(t) * delta(t)) and alone (delta).
// Run: cd /root/babylove && npx vite-node assets/previews/3d/motion-fix-A5M1/scripts/measure.ts <glb> <out.json>
import { NodeIO, type Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import * as THREE from 'three';
import { writeFileSync } from 'node:fs';
import { sanitizeAnimationClip } from '/root/babylove/src/game/baby/TripoClips';

const [glb, outPath] = process.argv.slice(2);
const FPS = 60, R2D = 180 / Math.PI;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const doc: Document = await io.read(glb);

const root = new THREE.Group();
const nodes = new Map<string, THREE.Object3D>();
const make = (n: any): THREE.Object3D => {
  const o = new THREE.Object3D(); o.name = n.getName();
  o.position.fromArray(n.getTranslation()); o.quaternion.fromArray(n.getRotation()); o.scale.fromArray(n.getScale());
  nodes.set(o.name, o); for (const c of n.listChildren()) o.add(make(c)); return o;
};
for (const n of doc.getRoot().listScenes()[0].listChildren()) root.add(make(n));
const rest = new Map([...nodes].map(([k, o]) => [k, [o.position.clone(), o.quaternion.clone(), o.scale.clone()] as const]));
const reset = () => { for (const [k, [p, q, s]] of rest) { const o = nodes.get(k)!; o.position.copy(p); o.quaternion.copy(q); o.scale.copy(s); } };

const clips = new Map<string, THREE.AnimationClip>();
for (const a of doc.getRoot().listAnimations()) {
  const tracks: THREE.KeyframeTrack[] = [];
  for (const c of a.listChannels()) {
    const s = c.getSampler()!, path = c.getTargetPath()!;
    if (path === 'weights') continue;
    const name = c.getTargetNode()!.getName() + '.' + ({ rotation: 'quaternion', translation: 'position', scale: 'scale' } as any)[path];
    const acc = s.getOutput()!; const arr = acc.getArray()!;
    const vals = acc.getNormalized() ? Array.from(arr as any, (x: number) => THREE.MathUtils.denormalize(x, arr as any)) : Array.from(arr as any as number[]);
    const T = path === 'rotation' ? THREE.QuaternionKeyframeTrack : THREE.VectorKeyframeTrack;
    tracks.push(new T(name, Array.from(s.getInput()!.getArray()!), vals, s.getInterpolation() === 'STEP' ? THREE.InterpolateDiscrete : THREE.InterpolateLinear));
  }
  clips.set(a.getName(), new THREE.AnimationClip(a.getName(), -1, tracks));
}
const BODY = ['Pelvis', 'Waist', 'Spine01', 'Spine02', 'Head', 'L_Clavicle', 'L_Upperarm', 'L_Forearm', 'L_Hand', 'R_Clavicle', 'R_Upperarm', 'R_Forearm', 'R_Hand', 'L_Thigh', 'L_Calf', 'L_Foot', 'R_Thigh', 'R_Calf', 'R_Foot'];
const ARMS = BODY.filter((b) => /(Clavicle|Upperarm|Forearm|Hand)/.test(b));
const isIdle = (n: string) => /_idle(_[a-z])?$/.test(n) || n === 'idle_bounce';
const held = (n: string) => /^react_(pet|cry|bottle)/.test(n);
function baseOf(n: string) {
  if (n === 'react_bottle') return 'highchair_idle';
  if (n === 'react_wake') return 'sleep_idle';
  if (n.endsWith('_sleep')) return 'bassinet_idle';
  if (n.endsWith('_lie') || /^react_kick(_[LR])?$/.test(n)) return 'lie_idle';
  if (n.endsWith('_seat')) return 'highchair_idle';
  if (n.endsWith('_tub')) return 'tub_idle';
  return 'stand_idle';
}
const ang = (a: THREE.Quaternion, b: THREE.Quaternion) => 2 * Math.acos(Math.min(1, Math.abs(a.dot(b)))) * R2D;
function run(layers: { clip: THREE.AnimationClip; additive?: boolean }[], dur: number, loop: boolean) {
  reset();
  const mixer = new THREE.AnimationMixer(root);
  const acts = layers.map((l) => { const c = l.clip; const a = mixer.clipAction(c); if (l.additive) a.blendMode = THREE.AdditiveAnimationBlendMode; a.play(); a.paused = true; return a; });
  const n = Math.round(dur * FPS);
  const q: Record<string, THREE.Quaternion[]> = {}; for (const b of BODY) q[b] = [];
  for (let i = 0; i <= n; i++) {
    const t = Math.min(dur, i / FPS) - (i === n ? 1e-6 : 0);
    layers.forEach((l, j) => { acts[j].time = l.clip === layers[0].clip ? t % l.clip.duration : Math.min(t, l.clip.duration - 1e-6); });
    mixer.update(0);
    for (const b of BODY) q[b].push(nodes.get(b)!.quaternion.clone());
  }
  mixer.stopAllAction(); mixer.uncacheRoot(root);
  const w: Record<string, number[]> = {};
  let jerk = 0, jerkAt = '';
  for (const b of BODY) {
    w[b] = []; const wv: THREE.Vector3[] = [];
    for (let i = 1; i < q[b].length; i++) {
      w[b].push(ang(q[b][i - 1], q[b][i]) * FPS);
      const d = q[b][i - 1].clone().invert().multiply(q[b][i]); if (d.w < 0) { d.x = -d.x; d.y = -d.y; d.z = -d.z; d.w = -d.w; }
      const s = Math.hypot(d.x, d.y, d.z), a = 2 * Math.atan2(s, d.w) * R2D * FPS;
      wv.push(s < 1e-9 ? new THREE.Vector3() : new THREE.Vector3(d.x / s * a, d.y / s * a, d.z / s * a));
    }
    for (let i = 1; i < wv.length; i++) { const j = wv[i].distanceTo(wv[i - 1]); if (j > jerk) { jerk = j; jerkAt = b + '@' + (i / FPS).toFixed(2); } }
  }
  const peak = (bs: string[]) => { let m = 0, at = '', t = 0; for (const b of bs) w[b].forEach((x, i) => { if (x > m) { m = x; at = b; t = i / FPS; } }); return { v: Math.round(m), bone: at, t: +t.toFixed(2) }; };
  const r: any = { arms: peak(ARMS), head: peak(['Head']), body: peak(BODY), legs: peak(BODY.filter((b) => /(Thigh|Calf|Foot)/.test(b))), dW: Math.round(jerk), dWat: jerkAt };
  if (loop) {
    let s = 0, sb = ''; let vj = 0;
    for (const b of BODY) { const d = ang(q[b][0], q[b][q[b].length - 1]); if (d > s) { s = d; sb = b; }
      const v0 = w[b][0], v1 = w[b][w[b].length - 1]; vj = Math.max(vj, Math.abs(v0 - v1)); }
    r.seam = { deg: +s.toFixed(2), bone: sb, velJump: Math.round(vj) };
  }
  return r;
}
const identity = new THREE.AnimationClip('identity', 0, []);
const out: any = {};
for (const [name, raw] of clips) {
  if (name.startsWith('_ref_')) continue;
  const res: any = { dur: +raw.duration.toFixed(2) };
  for (const [tag, conv] of [['raw', (c: THREE.AnimationClip) => c], ['san', (c: THREE.AnimationClip) => sanitizeAnimationClip(c)]] as const) {
    const c = conv(raw);
    if (name.startsWith('react_')) {
      const base = clips.get(baseOf(name)); if (!base) continue;
      const add = c.clone(); THREE.AnimationUtils.makeClipAdditive(add, 0, held(name) ? identity : add);
      res[tag] = run([{ clip: conv(base) }, { clip: add, additive: true }], c.duration, false);
      res[tag].onBase = baseOf(name);
      if (held(name)) res[tag].seam = run([{ clip: add, additive: true }], c.duration, true).seam;
    } else {
      res[tag] = run([{ clip: c }], c.duration, isIdle(name));
    }
  }
  res.kind = name.startsWith('react_') ? 'react' : isIdle(name) ? 'idle' : 'clip';
  const r = res.raw; const lim = res.kind === 'idle' ? 120 : 400;
  res.pass = r.arms.v <= 400 && r.head.v <= 250 && (res.kind !== 'idle' || r.body.v <= 120) && (!r.seam || r.seam.deg <= 1);
  out[name] = res;
}
writeFileSync(outPath, JSON.stringify(out, null, 1));
console.log('clips', Object.keys(out).length, 'pass', Object.values(out).filter((x: any) => x.pass).length);
