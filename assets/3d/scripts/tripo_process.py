"""A3.T2: process one (or every) Tripo auto-rigged baby for the game. No modelling: the mesh
shape is untouched (only a uniform scale / turn / move to the game's units and origin).

Per baby (assets/3d/source/tripo/<baby>.glb -> assets/3d/build/tripo/<baby>.glb, no meshopt;
npm run assets:3d compresses later):
  1. (optional, --finger-src) copy hand + finger weights from another baby by position in a
     hand-local frame (wrist origin, knuckle axes, hand length) - used for boy-h4 <- girl-h1;
  2. weights, computed on the welded mesh (coincident UV-seam vertices share one weight row, so
     seams cannot split open):
     - Laplacian smoothing around the hips, the crotch and the armpits;
     - torso above the Waist bone loses its thigh weight (smooth fade from the Waist tail over
       one more Waist length; cutting at the Waist head instead stretched the belly more in the
       bouncer test: 370 vs 279 edges > 1.5x on boy-v1);
     - every vertex above the Head joint goes 100 % to Head (short blend band just below);
     - prune < 0.01, keep the 4 biggest influences, normalize;
  3. delete the 27 bones that carry no weight in any Tripo rig (78 -> 51). Head is re-parented
     to Spine02 and Waist to Pelvis (Pelvis becomes the single root);
  4. scale to --height (default 0.50 m, ART_3D section 2 newborn), turn the face from +X to -Y
     (Blender; +Z glTF), origin at the bottom centre: feet on z = 0 (glTF y = 0).

Run (Blender 5.3 flatpak, absolute paths, one Blender at a time):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_process.py -- --repo <repo> [--babies boy-v1,...] \
      [--height 0.5] [--finger-src boy-h4=girl-h1] [--in <prepared.glb> --name <baby>] [--smooth-iters N] [--sym 1]
--sym 1: mirror-average the skin weights and the L_ / R_ joints (symmetrize(), A7.G girl-v1-tex).
Default: all 10 babies, boy-h4 with fingers from girl-h1.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector, kdtree  # noqa: E402

ALL = ["boy-v1", "boy-h1", "boy-h2", "boy-h3", "boy-h4",
       "girl-v1", "girl-h1", "girl-h2", "girl-h3", "girl-h4"]
SIDES = "LR"
FINGERS = ["Thumb", "Index", "Mid", "Ring", "Pinky"]
DEAD = (["BoneRoot", "Hip", "FacialBone", "L_Eye", "R_Eye", "NeckTwist01", "NeckTwist02"] +
        ["%s_%s" % (s, b) for s in SIDES for b in (
            "UpperarmTwist01", "UpperarmTwist02", "ForearmTwist01", "ForearmTwist02",
            "ThighTwist01", "ThighTwist02", "CalfTwist01", "CalfTwist02",
            "ElbowShareBone", "KneeShareBone")])
REPARENT = {"Pelvis": None, "Head": "Spine02", "Waist": "Pelvis"}
assert len(DEAD) == 27

# region sizes as a fraction of the source bbox height (Tripo exports 1.0)
HIP_R, CROTCH_R, PIT_R = 0.09, 0.07, 0.065
SMOOTH_ITERS, SMOOTH_K = 8, 0.5
HEAD_BAND = 0.015
TORSO_FADE = (1.0, 2.0)  # thigh weight fades out from the Waist tail over one more Waist length
PRUNE, MAX_INF = 0.01, 4
HAND_BLEND = (-0.15, 0.05)  # hand-local x (in hand lengths): original -> transferred weights


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"repo": None, "babies": None, "height": "0.5", "finger-src": "boy-h4=girl-h1", "in": None,
         "name": None, "smooth-iters": None, "sym": None}
    for i in range(0, len(a), 2):
        o[a[i][2:]] = a[i + 1]
    if not o["repo"]:
        o["repo"] = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
    o["babies"] = o["babies"].split(",") if o["babies"] else ALL
    o["height"] = float(o["height"])
    if o["smooth-iters"]:  # A3.T5: a denser mesh needs more passes for the same smoothing radius
        global SMOOTH_ITERS
        SMOOTH_ITERS = int(o["smooth-iters"])
    o["finger"] = dict(p.split("=") for p in o["finger-src"].split(",") if "=" in p)
    return o


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    for o in list(bpy.data.objects):  # importer's bone-shape icosphere
        if o not in (arm, body):
            bpy.data.objects.remove(o)
    assert arm.matrix_world == Matrix() and body.matrix_world == Matrix(), "expected identity transforms"
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    return arm, body


def coords(body):
    co = np.empty(len(body.data.vertices) * 3)
    body.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def get_weights(body):
    names = [g.name for g in body.vertex_groups]
    W = np.zeros((len(body.data.vertices), len(names)))
    for v in body.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return names, W


def set_weights(body, names, W):
    body.vertex_groups.clear()
    for j, n in enumerate(names):
        vg = body.vertex_groups.new(name=n)
        for i in np.nonzero(W[:, j] > 0)[0]:
            vg.add([int(i)], float(W[i, j]), "REPLACE")


def bone_head(arm, n):
    return np.array(arm.data.bones[n].head_local)


def bone_tail(arm, n):
    return np.array(arm.data.bones[n].tail_local)


def col(names, n):
    return names.index(n)


# ---------------------------------------------------------------- finger transfer
def hand_frame(arm, s):
    o = bone_head(arm, s + "_Hand")
    d = bone_head(arm, s + "_Mid1") - o
    d /= np.linalg.norm(d)
    a = bone_head(arm, s + "_Pinky1") - bone_head(arm, s + "_Index1")
    a -= d * a.dot(d)
    a /= np.linalg.norm(a)
    n = np.cross(d, a)
    L = np.linalg.norm(bone_tail(arm, s + "_Mid3") - o)
    return o, np.stack([d, a, n]), L


def hand_bones(s):
    return [s + "_Forearm", s + "_Hand"] + ["%s_%s%d" % (s, f, j) for f in FINGERS for j in (1, 2, 3)]


def arm_side_mask(names, W, s):
    side = [j for j, n in enumerate(names) if n.startswith(s + "_") and
            any(k in n for k in ("Forearm", "Hand", "Upperarm") + tuple(FINGERS))]
    return W[:, side].sum(1) > 0.5


def hand_sample(arm, body):
    """Hand vertices of a donor rig in hand-local coordinates with their hand weights."""
    names, W = get_weights(body)
    co = coords(body)
    out = {}
    for s in SIDES:
        o, R, L = hand_frame(arm, s)
        loc = (co - o) @ R.T / L
        m = arm_side_mask(names, W, s) & (loc[:, 0] > HAND_BLEND[0] - 0.2)
        hb = hand_bones(s)
        sw = np.stack([W[:, col(names, b)] if b in names else np.zeros(len(co)) for b in hb], 1)[m]
        sw /= np.maximum(sw.sum(1, keepdims=True), 1e-9)
        out[s] = (loc[m], sw)
    return out


def finger_spread(arm, s):
    """Spread of the finger roots around the wrist, in hand lengths of the bone chain."""
    o = bone_head(arm, s + "_Hand")
    tips = [bone_tail(arm, "%s_%s3" % (s, f)) for f in FINGERS]
    roots = [bone_head(arm, "%s_%s1" % (s, f)) for f in FINGERS]
    reach = max(np.linalg.norm(t - o) for t in tips)
    fan = max(np.linalg.norm(a - b) for a in roots for b in roots)
    return reach, fan


def transfer_fingers(arm, body, names, W, donor):
    co = coords(body)
    info = {}
    for s in SIDES:
        reach, fan = finger_spread(arm, s)
        # a usable hand: fingertips reach past the wrist and the knuckles fan out
        if reach < 0.01 or fan < 0.004:
            return names, W, {"status": "skipped", "reason":
                              "degenerate finger bones on %s: tips reach %.1f mm, knuckle fan %.1f mm "
                              "(all finger bones sit on the wrist)" % (s, reach * 1000, fan * 1000)}
    for s in SIDES:
        dloc, dw = donor[s]
        kd = kdtree.KDTree(len(dloc))
        for i, p in enumerate(dloc):
            kd.insert(p, i)
        kd.balance()
        o, R, L = hand_frame(arm, s)
        loc = (co - o) @ R.T / L
        m = arm_side_mask(names, W, s) & (loc[:, 0] > HAND_BLEND[0])
        hb = hand_bones(s)
        for b in hb:
            if b not in names:
                names.append(b)
                W = np.hstack([W, np.zeros((len(W), 1))])
        cols = [col(names, b) for b in hb]
        n = 0
        for i in np.nonzero(m)[0]:
            near = kd.find_n(loc[i], 4)
            wsum = 0.0
            acc = np.zeros(len(hb))
            for _, j, dist in near:
                k = 1.0 / max(dist, 1e-4)
                acc += k * dw[j]
                wsum += k
            acc /= wsum
            t = np.clip((loc[i, 0] - HAND_BLEND[0]) / (HAND_BLEND[1] - HAND_BLEND[0]), 0, 1)
            row = W[i] * (1 - t)
            row[cols] += acc * t * W[i, cols].sum() / max(W[i, cols].sum(), 1e-9) if W[i, cols].sum() > 0 else acc * t
            W[i] = row / max(row.sum(), 1e-9)
            n += 1
        info[s] = n
    info["status"] = "applied"
    return names, W, info


# ---------------------------------------------------------------- weight fixes
def weld(co, tol=1e-5):
    key = np.round(co / tol).astype(np.int64)
    _, wid, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    return wid.ravel(), len(cnt)


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def fix_weights(arm, body, names, W, H0):
    co = coords(body)
    wid, nw = weld(co)
    cnt = np.bincount(wid, minlength=nw).astype(float)
    Ww = np.zeros((nw, W.shape[1]))
    np.add.at(Ww, wid, W)
    Ww /= cnt[:, None]
    seam_split = int(np.abs(W - Ww[wid]).max(1).__gt__(0.05).sum())
    P = np.zeros((nw, 3))
    np.add.at(P, wid, co)
    P /= cnt[:, None]
    e = np.empty(len(body.data.edges) * 2, dtype=np.int64)
    body.data.edges.foreach_get("vertices", e)
    e = wid[e.reshape(-1, 2)]
    e = e[e[:, 0] != e[:, 1]]
    e = np.unique(np.sort(e, 1), axis=0)
    deg = np.bincount(e.ravel(), minlength=nw).astype(float)

    # 1. smoothing around hips, crotch, armpits
    lt, rt = bone_head(arm, "L_Thigh"), bone_head(arm, "R_Thigh")
    centres = [(lt, HIP_R), (rt, HIP_R), ((lt + rt) / 2 - np.array([0, 0, 0.03 * H0]), CROTCH_R)]
    for s in SIDES:
        centres.append((bone_head(arm, s + "_Upperarm") - np.array([0, 0, 0.02 * H0]), PIT_R))
    f = np.zeros(nw)
    for c, r in centres:
        f = np.maximum(f, smoothstep(1 - np.linalg.norm(P - c, axis=1) / (r * H0)))
    k = SMOOTH_K * f[:, None]
    for _ in range(SMOOTH_ITERS):
        avg = np.zeros_like(Ww)
        np.add.at(avg, e[:, 0], Ww[e[:, 1]])
        np.add.at(avg, e[:, 1], Ww[e[:, 0]])
        avg /= np.maximum(deg, 1)[:, None]
        Ww = Ww * (1 - k) + avg * k
    smoothed = int((f > 0).sum())

    # 2. torso above the Waist joint: no thigh weight
    z0, z1 = bone_head(arm, "Waist")[2], bone_tail(arm, "Waist")[2]
    a = z0 + TORSO_FADE[0] * (z1 - z0)
    keep = 1 - smoothstep((P[:, 2] - a) / ((TORSO_FADE[1] - TORSO_FADE[0]) * (z1 - z0)))
    thighs = [col(names, s + "_Thigh") for s in SIDES]
    before = Ww[:, thighs].sum(1)
    Ww[:, thighs] *= keep[:, None]
    torso_fixed = int(((before > 0.01) & (keep < 0.999)).sum())

    # 3. above the Head joint: Head only
    hz = bone_head(arm, "Head")[2]
    t = smoothstep((P[:, 2] - (hz - HEAD_BAND * H0)) / (HEAD_BAND * H0))
    hc = col(names, "Head")
    # hands / thumbs of babies whose arms reach the Head joint height keep their arm weights
    armcols = [j for j, n in enumerate(names) if n[:2] in ("L_", "R_") and
               any(k in n for k in ("Upperarm", "Forearm", "Hand") + tuple(FINGERS))]
    t = t * (Ww[:, armcols].sum(1) < 0.5)
    head_fixed = int(((t > 0) & (Ww[:, hc] < 0.999)).sum())
    Ww *= (1 - t)[:, None]
    Ww[:, hc] += t

    # 4. prune, 4 influences, normalize
    Ww[Ww < PRUNE] = 0
    order = np.argsort(-Ww, axis=1)
    Ww[np.arange(nw)[:, None], order[:, MAX_INF:]] = 0
    tot = Ww.sum(1)
    empty = tot <= 0
    if empty.any():  # thigh-only torso vertices: give them to Pelvis
        Ww[empty, col(names, "Pelvis")] = 1
        tot = Ww.sum(1)
    Ww /= tot[:, None]
    return Ww[wid], {"weld_vertices": nw, "seam_rows_split_before": seam_split,
                     "smoothed": smoothed, "torso_thigh_removed": torso_fixed,
                     "head_forced": head_fixed, "empty_to_pelvis": int(empty.sum())}


# ---------------------------------------------------------------- skeleton + transform
def delete_dead(arm, body, names, W):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for child, parent in REPARENT.items():
        eb[child].parent = eb[parent] if parent else None
    for n in sorted(DEAD, key=lambda n: -len(eb[n].parent_recursive) if n in eb else 0):
        b = eb.get(n)
        if b is None:
            continue
        live = [c.name for c in b.children if c.name not in DEAD]
        if live:
            raise RuntimeError("dead bone %s still has live children %s" % (n, live))
        eb.remove(b)
    bpy.ops.object.mode_set(mode="OBJECT")
    lost = {n: float(W[:, j].max()) for j, n in enumerate(names) if n in DEAD and W[:, j].max() > 0}
    assert not lost, "dead bones still carry weight: %s" % lost
    keep = [j for j, n in enumerate(names) if n not in DEAD]
    return [names[j] for j in keep], W[:, keep]


def normalize_transform(arm, body, height):
    co = coords(body)
    lo, hi = co.min(0), co.max(0)
    s = height / (hi[2] - lo[2])
    foot = co[co[:, 2] < lo[2] + 0.02 * (hi[2] - lo[2])]
    cx, cy = (foot[:, 0].min() + foot[:, 0].max()) / 2, (foot[:, 1].min() + foot[:, 1].max()) / 2
    M = (Matrix.Rotation(math.radians(-90), 4, "Z") @ Matrix.Scale(s, 4) @
         Matrix.Translation((-cx, -cy, -lo[2])))
    body.data.transform(M)
    arm.data.transform(M)
    body.data.update()
    return s


SYM_TOL = 0.006  # m: a vertex whose mirror point has no vertex this close keeps its own weights
SYM_K = 4  # mirror weights: inverse-distance blend of this many vertices nearest the mirror point (the decimated
           # mesh is not vertex-symmetric)


def symmetrize(arm, body, names, W):
    """A7.G (--sym 1, girl-v1-tex): Tripo's rig put the left wrist joint 5 mm behind the right one and gave
    the left hand skin weight further up the forearm (same rig from a second rig task), so the two arms bent
    differently. The mesh itself is symmetric: every vertex takes the mean of its own weights and its mirror
    vertex's weights with left / right groups swapped (pruned, 4 influences, normalized), and every L_ / R_
    bone pair gets the mirror-averaged head and tail. Mirror plane: x = Pelvis head x."""
    c = float(arm.data.bones["Pelvis"].head_local[0])
    co = coords(body)
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()
    swap = []
    for j, n in enumerate(names):
        m = ("R_" + n[2:]) if n.startswith("L_") else ("L_" + n[2:]) if n.startswith("R_") else n
        swap.append(names.index(m) if m in names else j)
    W2 = W.copy()
    matched, dmax = 0, 0.0
    for i, p in enumerate(co):
        near = kd.find_n((2 * c - p[0], p[1], p[2]), SYM_K)
        if not near or near[0][2] > SYM_TOL:
            continue
        w = np.array([1.0 / max(d, 1e-5) for _, _, d in near])
        Wm = sum(wk * W[j] for wk, (_, j, _) in zip(w, near)) / w.sum()
        W2[i] = 0.5 * (W[i] + Wm[swap])
        matched += 1
        dmax = max(dmax, near[0][2])
    W2[W2 < 0.01] = 0
    for i in np.nonzero((W2 > 0).sum(1) > 4)[0]:
        W2[i, np.argsort(W2[i])[:-4]] = 0
    W2 /= np.maximum(W2.sum(1, keepdims=True), 1e-9)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    moved = {}
    for b in sorted([b for b in eb if b.name.startswith("L_")], key=lambda b: len(b.parent_recursive)):
        r = eb.get("R_" + b.name[2:])
        if r is None:
            continue
        for attr in ("head", "tail"):
            hl, hr = getattr(b, attr).copy(), getattr(r, attr).copy()
            hx, hy, hz = (hl.x - hr.x) / 2, (hl.y + hr.y) / 2, (hl.z + hr.z) / 2
            setattr(b, attr, Vector((c + hx, hy, hz)))
            setattr(r, attr, Vector((c - hx, hy, hz)))
            moved[b.name[2:]] = max(moved.get(b.name[2:], 0.0), round((hl - getattr(b, attr)).length * 1000, 2))
    bpy.ops.object.mode_set(mode="OBJECT")
    return W2, {"verts_mirrored": matched, "of": len(co), "max_mirror_gap_mm": round(dmax * 1000, 2),
                "joint_moved_mm": {k: v for k, v in moved.items() if v >= 0.5}}


def export(arm, body, path):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = arm
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_animations=False, export_skins=True, export_morph=False,
                              export_yup=True, export_apply=False)


def summary(arm, body, names, W):
    co = coords(body)
    body.data.calc_loop_triangles()
    inf = (W > 0).sum(1)
    return {"triangles": len(body.data.loop_triangles), "bones": len(arm.data.bones),
            "roots": [b.name for b in arm.data.bones if b.parent is None],
            "bones_weighted": int((W.max(0) > 0).sum()),
            "unweighted": [n for j, n in enumerate(names) if W[:, j].max() <= 0],
            "max_influences": int(inf.max()), "verts_over_4": int((inf > 4).sum()),
            "height": round(float(co[:, 2].max() - co[:, 2].min()), 4), "min_z": round(float(co[:, 2].min()), 6),
            "facing": "-Y"}


def main():
    o = args()
    src = os.path.join(o["repo"], "assets", "3d", "source", "tripo")
    dst = os.path.join(o["repo"], "assets", "3d", "build", "tripo")
    single = {}
    if o["in"]:  # one prepared file (A3.T4: cleaned + decimated) -> build/tripo/<name>.glb
        o["babies"] = [o["name"]]
        single[o["name"]] = o["in"]
    report = {}
    for baby in o["babies"]:
        donor = None
        if baby in o["finger"]:
            arm, body = load(os.path.join(src, o["finger"][baby] + ".glb"))
            donor = hand_sample(arm, body)
        arm, body = load(single.get(baby) or os.path.join(src, baby + ".glb"))
        H0 = float(np.ptp(coords(body)[:, 2]))
        names, W = get_weights(body)
        info = {}
        if donor:
            names, W, info["finger_transfer"] = transfer_fingers(arm, body, names, W, donor)
            info["finger_donor"] = o["finger"][baby]
        W, info["fix"] = fix_weights(arm, body, names, W, H0)
        names, W = delete_dead(arm, body, names, W)
        set_weights(body, names, W)
        info["scale"] = round(normalize_transform(arm, body, o["height"]), 5)
        if o["sym"] == "1":
            W, info["sym"] = symmetrize(arm, body, names, W)
            set_weights(body, names, W)
        info.update(summary(arm, body, names, W))
        export(arm, body, os.path.join(dst, baby + ".glb"))
        report[baby] = info
        print("PROCESSED", baby, json.dumps(info))
    print("REPORT_JSON", json.dumps(report))


main()
