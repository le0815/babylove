
// Swing vs twist split for arm bones + head, game (sanitised) and raw clips, 60 fps.
import { NodeIO, type Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import * as THREE from 'three';
import { writeFileSync } from 'node:fs';
import { sanitizeAnimationClip } from '/root/babylove/src/game/baby/TripoClips';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const P = '/root/babylove/public/assets/3d/';
const docs = { tripo: await io.read(P + 'char_baby_boy_newborn_tripo_v1.glb'), all: await io.read(P + 'char_baby_boy_newborn_tripo_v1_meshy_all.glb'), meshy: await io.read(P + 'char_baby_boy_newborn_tripo_v1_meshy.glb') };
const rest = new Map<string, any>(); for (const n of docs.tripo.getRoot().listNodes()) rest.set(n.getName(), n);
const childOf: Record<string, string> = { L_Upperarm: 'L_Forearm', L_Forearm: 'L_Hand', R_Upperarm: 'R_Forearm', R_Forearm: 'R_Hand', L_Thigh: 'L_Calf', R_Thigh: 'R_Calf', L_Calf: 'L_Foot', R_Calf: 'R_Foot' };
const axis = (b: string) => new THREE.Vector3(...rest.get(childOf[b]).getTranslation()).normalize();
function clipsOf(doc: Document) {
  const m = new Map<string, THREE.AnimationClip>();
  for (const a of doc.getRoot().listAnimations()) {
    const tracks: THREE.KeyframeTrack[] = [];
    for (const c of a.listChannels()) {
      const s = c.getSampler()!, path = c.getTargetPath(); if (path === 'weights') continue;
      const name = c.getTargetNode()!.getName() + '.' + ({ rotation: 'quaternion', translation: 'position', scale: 'scale' } as any)[path!];
      const acc = s.getOutput()!; const arr = acc.getArray()! as any;
      const vals = acc.getNormalized() ? Array.from(arr, (x: number) => THREE.MathUtils.denormalize(x, arr)) : Array.from(arr as ArrayLike<number>);
      const T = path === 'rotation' ? THREE.QuaternionKeyframeTrack : THREE.VectorKeyframeTrack;
      tracks.push(new T(name, Array.from(s.getInput()!.getArray()!), vals, s.getInterpolation() === 'STEP' ? THREE.InterpolateDiscrete : THREE.InterpolateLinear));
    }
    m.set(a.getName(), new THREE.AnimationClip(a.getName(), -1, tracks));
  }
  return m;
}
const R2D = 180 / Math.PI, FPS = 60;
function evalTrack(clip: THREE.AnimationClip, bone: string) {
  const tr = clip.tracks.find(t => t.name === bone + '.quaternion'); if (!tr) return null;
  const it = tr.createInterpolant(); const out: THREE.Quaternion[] = [];
  for (let i = 0; i <= Math.round(clip.duration * FPS); i++) { const v = it.evaluate(Math.min(clip.duration, i / FPS)); out.push(new THREE.Quaternion(v[0], v[1], v[2], v[3]).normalize()); }
  return out;
}
function split(qs: THREE.Quaternion[], ax: THREE.Vector3) {
  // swing rate = change of bone direction; twist rate = rotation about the bone axis
  let sw = 0, tw = 0, swT = 0, twT = 0;
  for (let i = 0; i + 1 < qs.length; i++) {
    const d = qs[i].clone().invert().multiply(qs[i + 1]); if (d.w < 0) d.set(-d.x, -d.y, -d.z, -d.w);
    const p = new THREE.Vector3(d.x, d.y, d.z).projectOnVector(ax);
    const twist = new THREE.Quaternion(p.x, p.y, p.z, d.w).normalize();
    const twistAng = 2 * Math.acos(Math.min(1, Math.abs(twist.w))) * R2D * FPS;
    const a0 = ax.clone().applyQuaternion(qs[i]), a1 = ax.clone().applyQuaternion(qs[i + 1]);
    const swingAng = a0.angleTo(a1) * R2D * FPS;
    if (swingAng > sw) { sw = swingAng; swT = i / FPS; } if (twistAng > tw) { tw = twistAng; twT = i / FPS; }
  }
  return { swing: Math.round(sw), swingT: +swT.toFixed(2), twist: Math.round(tw), twistT: +twT.toFixed(2) };
}

const T = new Map([...clipsOf(docs.tripo)].map(([k, c]) => [k, sanitizeAnimationClip(c)]));
const out: string[] = [];
for (const [n, c] of T) { if (!/react_(pet|cry|bottle)/.test(n)) continue;
  let mx = 0, wb = '', vmx = 0, vb = '';
  for (const tr of c.tracks) { if (!tr.name.endsWith('quaternion')) continue; const it = tr.createInterpolant();
    const q0 = new THREE.Quaternion().fromArray(it.evaluate(0) as any), q1 = new THREE.Quaternion().fromArray(it.evaluate(c.duration) as any);
    const d = q0.angleTo(q1) * R2D; if (d > mx) { mx = d; wb = tr.name; }
    // velocity mismatch across the wrap
    const a = new THREE.Quaternion().fromArray(it.evaluate(c.duration - 1/60) as any), b = new THREE.Quaternion().fromArray(it.evaluate(1/60) as any);
    const ve = a.angleTo(q1) * R2D * 60, vs = q0.angleTo(b) * R2D * 60; if (Math.abs(ve - vs) > vmx) { vmx = Math.abs(ve - vs); vb = tr.name + ' end ' + ve.toFixed(0) + ' start ' + vs.toFixed(0); } }
  out.push(n + ' dur ' + c.duration + ' seam ' + mx.toFixed(1) + '° ' + wb + ' | vel jump ' + vmx.toFixed(0) + '°/s ' + vb); }
console.log(out.join('\n'));
