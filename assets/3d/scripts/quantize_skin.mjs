// A5.M1: stores the baby's skin weights and UVs as normalized unsigned shorts (core glTF 2.0, no
// extension; three.js reads them as is) instead of floats, so the meshopt GLB keeps room for the
// denser A5.M1 clips under the 1.7 MB budget. Weights are re-normalized in integer space (each
// vertex sums to exactly the maximum); UVs are only quantized when they all lie in [0, 1].
// Precision: weights 1 / 65535 (or 1 / 255), UV 1 / 65535 (0.03 texel at 2048 px). Positions / normals untouched.
//   node assets/3d/scripts/quantize_skin.mjs <in.glb> <out.glb>
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';

const [src, dst] = process.argv.slice(2);
// WEIGHT_BITS=8 stores the weights as normalized bytes (1 / 255, what gltfpack does); default 16.
const W8 = process.env.WEIGHT_BITS === '8';
const WMAX = W8 ? 255 : 65535;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(src);
const done = new Set();
const stats = {};
for (const mesh of doc.getRoot().listMeshes()) {
  for (const prim of mesh.listPrimitives()) {
    for (const sem of prim.listSemantics()) {
      const acc = prim.getAttribute(sem);
      if (done.has(acc) || !(acc.getArray() instanceof Float32Array)) continue;
      const a = acc.getArray();
      if (/^WEIGHTS_/.test(sem)) {
        const n = acc.getCount(), k = acc.getElementSize();
        const out = W8 ? new Uint8Array(n * k) : new Uint16Array(n * k);
        for (let i = 0; i < n; i++) {
          let s = 0;
          for (let j = 0; j < k; j++) s += Math.max(0, a[i * k + j]);
          const q = [];
          let t = 0;
          for (let j = 0; j < k; j++) { q.push(Math.round((Math.max(0, a[i * k + j]) / (s || 1)) * WMAX)); t += q[j]; }
          let m = 0;
          for (let j = 1; j < k; j++) if (q[j] > q[m]) m = j;
          q[m] += WMAX - t;
          for (let j = 0; j < k; j++) out[i * k + j] = q[j];
        }
        acc.setArray(out).setNormalized(true);
        done.add(acc);
        stats[sem] = n;
      } else if (/^TEXCOORD_/.test(sem)) {
        let lo = Infinity, hi = -Infinity;
        for (const v of a) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
        if (lo < 0 || hi > 1) { stats[sem] = 'kept (range ' + lo + '..' + hi + ')'; continue; }
        acc.setArray(Uint16Array.from(a, (v) => Math.round(v * 65535))).setNormalized(true);
        done.add(acc);
        stats[sem] = acc.getCount();
      }
    }
  }
}
await io.write(dst, doc);
console.log(JSON.stringify(stats));
