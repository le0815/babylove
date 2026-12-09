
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

const BON = ['Pelvis','Waist','Spine01','Spine02','Head','L_Clavicle','L_Upperarm','L_Forearm','L_Hand','R_Clavicle','R_Upperarm','R_Forearm','R_Hand','L_Thigh','L_Calf','R_Thigh','R_Calf'];
const at = (clip: THREE.AnimationClip, b: string, t: number) => { const tr = clip.tracks.find(x => x.name === b + '.quaternion'); if (!tr) return null; const v = tr.createInterpolant().evaluate(t); return new THREE.Quaternion(v[0], v[1], v[2], v[3]).normalize(); };
const poseDist = (a: THREE.AnimationClip, ta: number, b: THREE.AnimationClip, tb: number) => { let mx = 0, wb = ''; for (const bn of BON) { const qa = at(a, bn, ta), qb = at(b, bn, tb); if (!qa || !qb) continue; const d = qa.angleTo(qb) * R2D; if (d > mx) { mx = d; wb = bn; } } return Math.round(mx) + '° ' + wb; };
const A = new Map([...clipsOf(docs.all)].map(([k, c]) => [k, sanitizeAnimationClip(c)]));
const idleFor = (n: string) => n.includes('stand') ? 'meshy_stand_idle' : (n.includes('highchair') || n.includes('seat')) ? 'meshy_highchair_idle' : n.includes('tub') ? 'meshy_tub_idle' : 'meshy_lie_idle';
const out: string[] = [];
for (const [n, c] of A) { if (/idle|_look|_wave|_var/.test(n)) { const pool = n; out.push(n + ' loopSeam ' + poseDist(c, 0, c, c.duration)); continue; }
  const idle = A.get(idleFor(n))!; out.push(n + ' start-vs-idle(t=1s) ' + poseDist(c, 0, idle, 1) + ' | end-vs-idle(t=1+D) ' + poseDist(c, c.duration, idle, (1 + c.duration) % idle.duration)); }
// pool members vs each other at t=0 (meshy pool crossfade 0.55 s at loop)
for (const [a, b] of [['meshy_stand_idle','meshy_stand_look'],['meshy_stand_idle','meshy_stand_wave'],['meshy_highchair_idle','meshy_highchair_var'],['meshy_lie_idle','meshy_lie_var']]) out.push('pool ' + a + ' vs ' + b + ' @0: ' + poseDist(A.get(a)!, 0, A.get(b)!, 0) + ' ; end(a) vs start(b): ' + poseDist(A.get(a)!, A.get(a)!.duration, A.get(b)!, 0));
writeFileSync('/root/babylove/assets/previews/3d/motion-review-3/art/data/meshy_pose_joins.txt', out.join('\n'));
console.log(out.join('\n'));
