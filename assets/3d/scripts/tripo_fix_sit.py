"""A3.T5: corrective shape keys for the bouncer sit, recomputed on the fixed weights (approved).

  fix_hip_sit    skin around the hip joints (sphere HIP_R around each thigh head)
  fix_belly_sit  lower belly / onesie seat: around every vertex of a folded (normal flipped
                 against its skinned rest normal) or squashed (< SQUASH) triangle above the thigh
                 heads, BELLY_R wide
Both are full strength (1.0) at the A3.T1 bouncer legs (hips flexed HIP_DEG, knees KNEE_DEG,
feet -10) and should be driven together, linearly from 0 at 0 deg to 1 at HIP_DEG of hip flexion
(average of both thighs), clamped. Each key: the posed region is relaxed (springs toward the rest
edge lengths + Laplacian smoothing that unfolds creases, soft mask), the number of passes is the
one with the best score (edges > 1.5x + edges < 0.5x + folded triangles, legs-only and full
bouncer), the offset is carried back to rest space through each vertex's skinning matrix. A key
that does not improve the score is not written.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_fix_sit.py -- --in <weights-fixed.glb> --out <final.glb>
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import tripo_pose_test as PT  # noqa: E402
import tripo_skin as SK  # noqa: E402

HIP_DEG, KNEE_DEG = 80, 75
HIP_R, BELLY_R = 0.13, 0.05  # x H
SQUASH = 0.5
PASSES = (0, 5, 10, 20, 40, 60)
LAM, RELAX = 0.3, 1.0


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    return a[a.index("--in") + 1], a[a.index("--out") + 1]


def pose_legs(arm):
    for s in "LR":
        PT.rot_about(PT.P(arm, s + "_Thigh"), PT.V(0, 1, 0), -HIP_DEG)
        PT.rot_about(PT.P(arm, s + "_Calf"), PT.V(0, 1, 0), KNEE_DEG)
        PT.rot_about(PT.P(arm, s + "_Foot"), PT.V(0, 1, 0), -10)


def tri_normals(X, tris):
    n = np.cross(X[tris[:, 1]] - X[tris[:, 0]], X[tris[:, 2]] - X[tris[:, 0]])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)


class Sit:
    def __init__(self, arm, body):
        self.arm, self.body = arm, body
        me = body.data
        self.rest = SK.rest_coords(body)
        self.H = float(np.ptp(self.rest[:, 2]))
        e = np.empty(len(me.edges) * 2, dtype=np.int64)
        me.edges.foreach_get("vertices", e)
        self.e = e.reshape(-1, 2)
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
        me.loop_triangles.foreach_get("vertices", t)
        self.tris = t.reshape(-1, 3)
        self.first, self.wid, self.ew = SK.graph(self.rest, self.e)
        self.deg = np.bincount(self.ew.ravel(), minlength=len(self.first)).astype(float)
        self.names, self.W = SK.weights(body)
        Wn = self.W / np.maximum(self.W.sum(1, keepdims=True), 1e-12)
        PT.set_axes(arm, self.H)
        self.M = {}
        for p, fn in (("legs", pose_legs), ("bouncer", PT.pose_bouncer)):
            PT.clear(arm)
            fn(arm)
            PT.upd()
            self.M[p] = SK.bone_mats(arm, self.names)
        PT.clear(arm)
        # per-vertex blended linear part (legs pose): rest <-> posed offsets, skinned normals
        self.B = {p: np.einsum("vb,bij->vij", Wn, M[:, :3, :3]) for p, M in self.M.items()}
        self.n_rest = tri_normals(self.rest, self.tris)

    def posed(self, p, key=None):
        X = self.rest if key is None else self.rest + key
        return SK.lbs(X, self.W, self.M[p])

    def score(self, p, key=None):
        X = self.posed(p, key)
        r, _ = SK.ratio(self.rest, X, self.e)
        Bt = self.B[p][self.tris[:, 0]]
        ref = np.einsum("tij,tj->ti", Bt, self.n_rest)
        folded = (np.einsum("ti,ti->t", tri_normals(X, self.tris), ref) < 0)
        return {"over_1_5x": int((r > 1.5).sum()), "under_0_5x": int((r < SQUASH).sum()),
                "folded_tris": int(folded.sum()), "max": round(float(r.max()), 2)}, folded, r

    def total(self, key):
        return sum(sum(v for k, v in self.score(p, key)[0].items() if k != "max") for p in ("legs", "bouncer"))

    def relax(self, mask, passes, key0):
        """Relax the legs-posed mesh (with the keys found so far) inside the soft mask."""
        first, ew, deg = self.first, self.ew, self.deg
        P0 = self.posed("legs", key0)[first]
        X = P0.copy()
        k = mask[first][:, None]
        L0 = np.linalg.norm(self.rest[first][ew[:, 0]] - self.rest[first][ew[:, 1]], axis=1)
        for _ in range(passes):
            dv = X[ew[:, 1]] - X[ew[:, 0]]
            ln = np.maximum(np.linalg.norm(dv, axis=1), 1e-12)
            c = ((ln - L0) / ln)[:, None] * dv * 0.5
            acc = np.zeros_like(X)
            np.add.at(acc, ew[:, 0], c)
            np.add.at(acc, ew[:, 1], -c)
            X = X + RELAX * k * acc / np.maximum(deg, 1)[:, None]
            avg = np.zeros_like(X)
            np.add.at(avg, ew[:, 0], X[ew[:, 1]])
            np.add.at(avg, ew[:, 1], X[ew[:, 0]])
            avg /= np.maximum(deg, 1)[:, None]
            X = X + LAM * k * (avg - X)
        dpose = (X - P0)[self.wid]
        return np.linalg.solve(self.B["legs"], dpose[:, :, None])[:, :, 0]  # back to rest space

    def best_key(self, mask, key0):
        res = []
        for n in PASSES:
            k = self.relax(mask, n, key0) if n else np.zeros_like(self.rest)
            res.append((self.total(key0 + k), n, k))
        res.sort(key=lambda t: t[0])
        return res[0]


def smooth_mask(d, r):
    f = np.clip(1 - d / r, 0, 1)
    return f * f * (3 - 2 * f)


def main():
    src, dst = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    for o in list(bpy.data.objects):
        if o not in (arm, body):
            bpy.data.objects.remove(o)
    if body.data.shape_keys:
        body.shape_key_clear()
    S = Sit(arm, body)
    rep = {"before": {p: S.score(p)[0] for p in ("legs", "bouncer")}}
    zero = np.zeros_like(S.rest)
    hips = [np.array(arm.data.bones[s + "_Thigh"].head_local) for s in "LR"]
    m_hip = np.max([smooth_mask(np.linalg.norm(S.rest - h, axis=1), HIP_R * S.H) for h in hips], 0)
    t_hip, n_hip, k_hip = S.best_key(m_hip, zero)
    # belly: folded / squashed triangles above the thigh heads (either test pose)
    zt = max(h[2] for h in hips)
    bad = np.zeros(len(S.rest), bool)
    for p in ("legs", "bouncer"):
        _, folded, r = S.score(p, k_hip)
        bad[S.tris[folded].ravel()] = True
        bad[S.e[r < SQUASH].ravel()] = True
    bad &= S.rest[:, 2] > zt
    if bad.any():
        from mathutils.kdtree import KDTree
        kd = KDTree(int(bad.sum()))
        for i, v in enumerate(S.rest[bad]):
            kd.insert(v, i)
        kd.balance()
        d = np.array([kd.find(v)[2] for v in S.rest])
        m_belly = smooth_mask(d, BELLY_R * S.H)
        t_b, n_b, k_belly = S.best_key(m_belly, k_hip)
    else:
        n_b, k_belly = 0, zero
    rep["passes"] = {"fix_hip_sit": n_hip, "fix_belly_sit": n_b}
    rep["seed_verts_belly"] = int(bad.sum())
    rep["after"] = {p: S.score(p, k_hip + k_belly)[0] for p in ("legs", "bouncer")}
    rep["hip_only"] = {p: S.score(p, k_hip)[0] for p in ("legs", "bouncer")}
    for name, k in (("fix_hip_sit", k_hip), ("fix_belly_sit", k_belly)):
        if not np.abs(k).max() > 1e-7:
            rep[name] = "not written: no pass count beat the unrelaxed mesh"
            continue
        if not body.data.shape_keys:
            body.shape_key_add(name="Basis")
        sk = body.shape_key_add(name=name)
        sk.data.foreach_set("co", (S.rest + k).ravel())
        sk.value = 0.0
        rep[name + "_max_mm"] = round(float(np.linalg.norm(k, axis=1).max()) * 1000, 2)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_morph=True, export_morph_normal=True, export_yup=True)
    print("SIT_JSON", json.dumps(rep))


if __name__ == "__main__":
    main()
