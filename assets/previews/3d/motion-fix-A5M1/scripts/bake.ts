// Bakes game-like evaluations of clips (three.js AnimationMixer, 30 fps) into one GLB per pose group for
// render_review.py: plain clips as they are, reactions additive on their base idle (0.3 s of idle, fade in
// 0.15 s, the reaction, fade out, 0.3 s of idle; held loops play twice).
// Run: cd /root/babylove && npx vite-node assets/previews/3d/motion-fix-A5M1/scripts/bake.ts <clips.glb> <mesh.glb> <outdir> <jobs.txt>
// jobs.txt: "<group> <pose> name[@base]:pose,..." per line (render_review.py items)
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
import * as THREE from 'three';
import { readFileSync } from 'node:fs';

const [clipsGlb, meshGlb, outDir, jobsPath] = process.argv.slice(2);
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const src = await io.read(clipsGlb);
const root = new THREE.Group();
const nodes = new Map<string, THREE.Object3D>();
const make = (n: any): THREE.Object3D => { const o = new THREE.Object3D(); o.name = n.getName(); o.position.fromArray(n.getTranslation()); o.quaternion.fromArray(n.getRotation()); o.scale.fromArray(n.getScale()); nodes.set(o.name, o); for (const c of n.listChildren()) o.add(make(c)); return o; };
for (const n of src.getRoot().listScenes()[0].listChildren()) root.add(make(n));
const rest = new Map([...nodes].map(([k, o]) => [k, [o.position.clone(), o.quaternion.clone(), o.scale.clone()] as const]));
const reset = () => { for (const [k, [p, q, s]] of rest) { const o = nodes.get(k)!; o.position.copy(p); o.quaternion.copy(q); o.scale.copy(s); } };
const clips = new Map<string, THREE.AnimationClip>();
for (const a of src.getRoot().listAnimations()) {
  const tracks: THREE.KeyframeTrack[] = [];
  for (const c of a.listChannels()) {
    const s = c.getSampler()!, path = c.getTargetPath()!; if (path === 'weights') continue;
    const name = c.getTargetNode()!.getName() + '.' + ({ rotation: 'quaternion', translation: 'position', scale: 'scale' } as any)[path];
    const acc = s.getOutput()!; const arr = acc.getArray()!;
    const vals = acc.getNormalized() ? Array.from(arr as any, (x: number) => THREE.MathUtils.denormalize(x, arr as any)) : Array.from(arr as any as number[]);
    const T = path === 'rotation' ? THREE.QuaternionKeyframeTrack : THREE.VectorKeyframeTrack;
    tracks.push(new T(name, Array.from(s.getInput()!.getArray()!), vals));
  }
  clips.set(a.getName(), new THREE.AnimationClip(a.getName(), -1, tracks));
}
const skel = [...nodes.values()].filter((o) => { let p = o.parent; while (p) { if (p.name === 'Armature') return true; p = p.parent; } return false; });
const smooth = (x: number) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
const identity = new THREE.AnimationClip('identity', 0, []);
function bake(label: string) {
  const [name, baseName] = label.split('@');
  const clip = clips.get(name); if (!clip) throw new Error('missing ' + name);
  reset();
  const mixer = new THREE.AnimationMixer(root);
  type L = { a: THREE.AnimationAction; time: (t: number) => number; w: (t: number) => number };
  const layers: L[] = []; let dur = clip.duration;
  if (baseName) {
    const base = clips.get(baseName)!; const isHeld = /^react_(pet|cry|bottle)/.test(name);
    const add = clip.clone(); THREE.AnimationUtils.makeClipAdditive(add, 0, isHeld ? identity : add);
    const D = clip.duration, fade = isHeld ? 0.3 : 0.15, pre = 0.3, win = isHeld ? 2 * D : D; dur = pre + win + 0.3;
    const ab = mixer.clipAction(base); const aa = mixer.clipAction(add); aa.blendMode = THREE.AdditiveAnimationBlendMode;
    layers.push({ a: ab, time: (t) => t % base.duration, w: () => 1 });
    layers.push({ a: aa, time: (t) => { const e = Math.max(0, t - pre); return isHeld ? e % D : Math.min(D - 1e-4, e); }, w: (t) => { const e = t - pre; if (e < 0 || e > win) return 0; return smooth(e / fade) * smooth((win - e) / fade); } });
  } else {
    layers.push({ a: mixer.clipAction(clip), time: (t) => Math.min(t, clip.duration - 1e-4), w: () => 1 });
  }
  for (const l of layers) { l.a.play(); l.a.paused = true; }
  const n = Math.round(dur * 30);
  const data: Record<string, { t: number[]; r: number[]; s: number[] }> = {};
  for (const o of skel) data[o.name] = { t: [], r: [], s: [] };
  for (let i = 0; i <= n; i++) {
    const t = i / 30;
    for (const l of layers) { l.a.time = l.time(t); l.a.setEffectiveWeight(l.w(t)); }
    mixer.update(0);
    for (const o of skel) { const d = data[o.name]; d.t.push(...o.position.toArray()); d.r.push(...o.quaternion.toArray()); d.s.push(...o.scale.toArray()); }
  }
  mixer.stopAllAction(); mixer.uncacheRoot(root);
  return { n: n + 1, data };
}
const jobs = readFileSync(jobsPath, 'utf8').split('\n').map((l) => l.trim()).filter(Boolean).map((l) => l.split(/\s+/));
for (const [group, , items] of jobs) {
  const doc = await io.read(meshGlb);
  for (const a of doc.getRoot().listAnimations()) a.dispose();
  const byName = new Map(doc.getRoot().listNodes().map((n) => [n.getName(), n]));
  const buf = doc.getRoot().listBuffers()[0];
  for (const it of items.split(',')) {
    const label = it.split(':')[0];
    const bk = bake(label);
    const anim = doc.createAnimation(label);
    const times = doc.createAccessor().setType('SCALAR').setArray(new Float32Array(Array.from({ length: bk.n }, (_, i) => i / 30))).setBuffer(buf);
    for (const [node, d] of Object.entries(bk.data)) {
      const target = byName.get(node); if (!target) continue;
      for (const [path, arr, type] of [['rotation', d.r, 'VEC4'], ['translation', d.t, 'VEC3'], ['scale', d.s, 'VEC3']] as const) {
        const out = doc.createAccessor().setType(type).setArray(new Float32Array(arr)).setBuffer(buf);
        const smp = doc.createAnimationSampler().setInput(times).setOutput(out).setInterpolation('LINEAR');
        anim.addSampler(smp).addChannel(doc.createAnimationChannel().setTargetNode(target).setTargetPath(path).setSampler(smp));
      }
    }
  }
  await io.write(outDir + '/bake_' + group + '.glb', doc);
  console.log('wrote', group);
}
