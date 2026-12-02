"""A3.T5 (approved by LEAD): weight fixes on a processed Tripo baby (boy-v1-tex).

1. Thumb. Tripo put the three thumb bones along the index finger (Thumb1 head -> Thumb3 tail runs
   +X at the index knuckles), so the thumb stub only follows Thumb1, the left index tip carries
   Thumb3 weight (it went flat with a sharp edge in the fist) and R_Thumb3 has no weight at all.
   The chain is moved onto the stub's own axis (line fit through cross-section centroids from
   the tip down to where the stub meets the palm): Thumb1 head THUMB_CMC below the stub base,
   Thumb2 head THUMB_MCP above it, Thumb3 head THUMB_IP above it, Thumb3 tail at the tip. Thumb
   weight on vertices that belong to the index finger (closer to the Index chain than to the
   new thumb axis) goes to the nearest Index bone; on the stub the summed thumb weight is spread
   over Thumb1/2/3 by the position along the new chain (smoothstep blends THUMB_BLEND wide at
   each joint).
2. Torso (stretch driven). The bouncer / arms-up test poses are evaluated with numpy skinning;
   vertices on edges stretched more than STRETCH_T (plus RINGS rings) in the lower back, the
   flanks under the armpits and the inner upper arms get their weights Laplacian-smoothed
   over the welded graph (hands, fingers, head and feet are locked), repeated until no pose
   improves any more. Prune / 4 influences / normalize at the end.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_fix_weights.py -- --in <processed.glb> --out <fixed.glb>
Shape keys are dropped (the corrective keys depend on the weights: re-run tripo_fix_hip.py).
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import tripo_clips  # noqa: E402,F401  (registers the A3.T7 clip poses in PT.POSE_FN)
import tripo_pose_test as PT  # noqa: E402
import tripo_skin as SK  # noqa: E402

THUMB_CMC, THUMB_MCP, THUMB_IP = -0.012, 0.004, 0.010  # along the stub axis from its base (m, 0.5 m baby)
THUMB_BLEND = 0.004
HAND_SMOOTH = 4
BELLY_BAND = 0.06  # x H, fade-in of the belly thigh penalty above the thigh heads (front only)
BELLY_HALF_W = 0.09  # x H: penalty only on the central belly (fades to 0 here)
BELLY_PEN = 30.0  # 2.0 left 5-10 % thigh weight up to the navel (belly still creased)
STUB_R = 0.022  # stub = within this of the tip (beyond it the slices merge into the palm)
PRUNE, MAX_INF = 0.01, 4
# A3.T7: the arms-up test pose went too close to the head; the clip extremes replace it
# (wave_arms at 35 deg with the forearm in, at 45 deg with it out; idle_bounce at the bottom)
TORSO_POSES = ["a_bouncer", "i_bounce_low", "w_wave_in", "w_wave_out", "d_head"]
POSE_W = {"w_wave_in": 2.0, "w_wave_out": 1.0, "i_bounce_low": 1.0, "a_bouncer": 1.0, "b_arms_up": 2.0}
TARGET = {"a_bouncer": 0.004, "b_arms_up": 0.001, "w_wave_in": 0.001, "w_wave_out": 0.001}  # fraction of edges over 1.5x (boy-v1-img level)
STRETCH_T, SQUASH_T = 1.25, 0.7  # free band of the edge-length ratio (hinge outside)
REG, SMOOTH = 0.02, 0.05
ALLOW_RINGS = 1  # tried 2 / 3 / 5: more bones per vertex, but the 4-influence prune undoes it
ARMS_W = 2.0  # weight of the arms-up pose in the loss; 5.0 gave arms-up 76 but bouncer 283 edges > 1.5x
OPT_ITERS, OPT_STEP, PRUNE_AT = 1600, 0.02, 0.3  # step = largest weight change per iteration
LOCK = ("Hand", "Thumb", "Index", "Mid", "Ring", "Pinky", "Head", "Foot", "Toe")


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    for i, k in enumerate(a):  # --set NAME=value (tuning runs)
        if k == "--set":
            n, v = a[i + 1].split("=")
            globals()[n] = type(globals()[n])(v)
    return a[a.index("--in") + 1], a[a.index("--out") + 1]


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def seg_dist(p, a, b):
    d = b - a
    u = np.clip(((p - a) @ d) / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(p - (a + u[:, None] * d), axis=1)


def thumb_axis(rest, tw, hand, mid):
    """Tip = thumb-weighted vertex farthest from the hand axis; centroids of the distance
    shells around the tip give the stub axis."""
    ax = (mid - hand) / np.linalg.norm(mid - hand)
    cand = np.nonzero(tw > 0.5)[0]
    rel = rest[cand] - hand
    perp = rel - np.outer(rel @ ax, ax)
    tip = rest[cand[np.argmax(np.linalg.norm(perp, axis=1))]]
    ds = np.linalg.norm(rest - tip, axis=1)
    cs = []
    for r in np.arange(0.005, STUB_R - 0.002, 0.002):
        sl = (np.abs(ds - r) < 0.001) & (tw > 0.2)
        if sl.sum() >= 3:
            cs.append(rest[sl].mean(0))
    cs = np.array(cs)
    mu = cs.mean(0)
    a = np.linalg.svd(cs - mu)[2][0]
    if (tip - mu) @ a < 0:
        a = -a
    base = mu + a * ((cs - mu) @ a).min()
    return tip, base, a


def fix_thumbs(arm, body, names, W, rest):
    info = {}
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for s in "LR":
        th = [names.index(s + "_Thumb%d" % i) for i in (1, 2, 3)]
        ix = [names.index(s + "_Index%d" % i) for i in (1, 2, 3)]
        tw = W[:, th].sum(1)
        hand, mid = np.array(eb[s + "_Hand"].head), np.array(eb[s + "_Mid1"].head)
        tip, base, a = thumb_axis(rest, tw, hand, mid)
        j1, j2, j3 = base + a * THUMB_CMC, base + a * THUMB_MCP, base + a * THUMB_IP
        palm = np.cross(mid - hand, np.array(eb[s + "_Pinky1"].head) - np.array(eb[s + "_Index1"].head))
        for b, h, t in ((1, j1, j2), (2, j2, j3), (3, j3, tip)):
            e = eb[s + "_Thumb%d" % b]
            e.use_connect = False
            e.head, e.tail = Vector(h), Vector(t)
            e.align_roll(Vector(palm))
        # index vertices carrying thumb weight -> nearest Index bone
        isegs = [(np.array(eb[s + "_Index%d" % i].head), np.array(eb[s + "_Index%d" % i].tail)) for i in (1, 2, 3)]
        di = np.stack([seg_dist(rest, h, t) for h, t in isegs], 1)
        dt = seg_dist(rest, j2, tip)
        on_index = (tw > 0) & (di.min(1) < dt) & (W[:, ix].sum(1) > 0.05)
        moved = 0.0
        for v in np.nonzero(on_index)[0]:
            iw = W[v, ix]
            moved += tw[v]
            W[v, ix] += tw[v] * iw / iw.sum()  # keeps the vertex's own Index1/2/3 gradation
            W[v, th] = 0
        # stub: spread the summed thumb weight along the new chain
        tw = W[:, th].sum(1)
        u = (rest - base) @ a
        w2 = smooth((u - (THUMB_MCP - THUMB_BLEND / 2)) / THUMB_BLEND)
        w3 = smooth((u - (THUMB_IP - THUMB_BLEND / 2)) / THUMB_BLEND)
        on = tw > 0
        W[on, th[0]] = tw[on] * (1 - w2[on])
        W[on, th[1]] = tw[on] * (w2[on] - w3[on])
        W[on, th[2]] = tw[on] * w3[on]
        # soften the new borders (thumb joints, thumb / index split) on the welded graph
        region = (W[:, th].sum(1) + W[:, ix].sum(1)) > 0
        W = smooth_rows(W, region, HAND_SMOOTH)
        info[s] = {"stub_len_mm": round(float((tip - base) @ a) * 1000, 1),
                   "index_verts_cleaned": int(on_index.sum()), "weight_moved_to_index": round(moved, 2),
                   "verts_thumb2": int((W[:, th[1]] > 0.05).sum()), "verts_thumb3": int((W[:, th[2]] > 0.05).sum())}
    bpy.ops.object.mode_set(mode="OBJECT")
    return W, info


def smooth_rows(W, mask, iters, k=0.5):
    Wn = W[G["first"]]
    m = mask[G["first"]].astype(float)[:, None]
    ew, deg = G["ew"], G["deg"]
    for _ in range(iters):
        avg = np.zeros_like(Wn)
        np.add.at(avg, ew[:, 0], Wn[ew[:, 1]])
        np.add.at(avg, ew[:, 1], Wn[ew[:, 0]])
        avg /= np.maximum(deg, 1)[:, None]
        Wn = Wn + k * m * (avg - Wn)
    return Wn[G["wid"]]


G = {}


def build_graph(body, rest):
    e = np.empty(len(body.data.edges) * 2, dtype=np.int64)
    body.data.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    first, wid, ew = SK.graph(rest, e)
    G.update(edges=e, first=first, wid=wid, ew=ew, deg=np.bincount(ew.ravel(), minlength=len(first)).astype(float))


def finish(W):
    W = np.where(W < PRUNE, 0, W)
    if MAX_INF:
        order = np.argsort(-W, 1)
        drop = order[:, MAX_INF:]
        np.put_along_axis(W, drop, 0, 1)
    s = W.sum(1, keepdims=True)
    return W / np.maximum(s, 1e-12)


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
    names, W = SK.weights(body)
    rest = SK.rest_coords(body)
    rep = {}
    build_graph(body, rest)
    W, rep["thumb"] = fix_thumbs(arm, body, names, W, rest)
    W, rep["belly_thigh_cut"], no_thigh = belly_cut(arm, names, W, rest)
    G["no_thigh"] = no_thigh
    if "--no-torso" not in sys.argv:
        W, rep["torso"] = fix_torso(arm, body, names, W, rest)
    W = finish(W)
    SK.set_weights(body, names, W)
    export(arm, body, dst)
    print("FIXW_JSON", json.dumps(rep))


def export(arm, body, dst):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_yup=True)


def belly_cut(arm, names, W, rest):
    """The front of the belly above the thigh heads carried 3-12 % thigh weight: when the hips
    flex, that sliver drags the lower belly up over the upper belly and the sitting onesie shows
    a jagged crease (the 'star'). Returns a soft per-vertex factor (0 below the thigh heads and at
    the back, 1 a BELLY_BAND above them at the front); the optimizer penalizes thigh weight
    there (BELLY_PEN) instead of cutting it, so the hand-off stays smooth."""
    H = float(np.ptp(rest[:, 2]))
    heads = [np.array(arm.data.bones[s + "_Thigh"].head_local) for s in "LR"]
    zt = max(h[2] for h in heads)
    yf = min(h[1] for h in heads)
    f = smooth((rest[:, 2] - zt) / (BELLY_BAND * H)) * smooth((yf - rest[:, 1]) / (0.04 * H))
    # the onesie leg openings (sides) must keep following the thighs, or the thighs poke through
    f *= smooth((BELLY_HALF_W * H - np.abs(rest[:, 0])) / (0.03 * H))
    th = [names.index(s + "_Thigh") for s in "LR"]
    return W, {"verts": int((f > 0.5).sum()), "thigh_weight_there": round(float((W[:, th].sum(1) * f).sum()), 2)}, f


def pose_mats(arm, names, pose):
    PT.clear(arm)
    PT.POSE_FN[pose](arm)
    PT.upd()
    M = SK.bone_mats(arm, names)
    PT.clear(arm)
    return M


def counts(rest, W, mats, e):
    out = {}
    for p, M in mats.items():
        r, _ = SK.ratio(rest, SK.lbs(rest, W, M), e)
        out[p] = {"over_1_5x": int((r > 1.5).sum()), "over_2x": int((r > 2).sum()), "max": round(float(r.max()), 2),
                  "under_0_5x": int((r < 0.5).sum())}
    return out


def fix_torso(arm, body, names, W, rest):
    """Projected gradient descent on the weights of the unlocked vertices: posed edge lengths of
    the test poses pulled back toward the rest lengths (hinge outside [SQUASH_T, STRETCH_T]),
    plus a pull toward the original weights (REG) and a light graph smoothness term (SMOOTH).
    A vertex may only use the bones already on it or on its 1-ring; the last quarter runs with
    the 4 biggest influences only, so the final prune changes nothing."""
    PT.set_axes(arm, float(np.ptp(rest[:, 2])))
    mats = {p: pose_mats(arm, names, p) for p in TORSO_POSES}
    first, wid, ew = G["first"], G["wid"], G["ew"]
    X = rest[first]
    Wn = W[first].copy()
    W0 = Wn.copy()
    lock = np.zeros(len(X), bool)
    dom = Wn.argmax(1)
    for j, n in enumerate(names):
        if any(k in n for k in LOCK):
            lock |= (dom == j) & (Wn[:, j] > 0.5)
    free = ~lock
    A = Wn > 0
    nbA = A.copy()
    for _ in range(ALLOW_RINGS):  # bones of the vertex and of its ALLOW_RINGS-ring
        grow = nbA.copy()
        np.logical_or.at(grow, ew[:, 0], nbA[ew[:, 1]])
        np.logical_or.at(grow, ew[:, 1], nbA[ew[:, 0]])
        nbA = grow
    A = nbA & free[:, None] | (W0 > 0)
    fb = G["no_thigh"][first][:, None] * np.isin(np.arange(len(names)), [names.index(s + "_Thigh") for s in "LR"])[None, :]
    h = np.c_[X, np.ones(len(X))]
    Q = {p: np.einsum("bij,vj->vbi", M[:, :3, :], h) for p, M in mats.items()}
    L0 = np.linalg.norm(X[ew[:, 0]] - X[ew[:, 1]], axis=1)
    use = free[ew[:, 0]] | free[ew[:, 1]]
    E, L = ew[use], L0[use]

    def loss_grad(Wn):
        g = np.zeros_like(Wn)
        tot = 0.0
        for p in Q:
            P = np.einsum("vb,vbi->vi", Wn, Q[p])
            d = P[E[:, 0]] - P[E[:, 1]]
            ln = np.maximum(np.linalg.norm(d, axis=1), 1e-12)
            r = ln / L
            ex = np.where(r > STRETCH_T, r - STRETCH_T, np.where(r < SQUASH_T, r - SQUASH_T, 0.0))
            pw = POSE_W.get(p, 1.0)
            tot += pw * float((ex ** 2).sum())
            c = (2 * pw * ex / (L * ln))[:, None] * d  # dLoss/dP_a ; -c for P_b
            gp = np.zeros_like(P)
            np.add.at(gp, E[:, 0], c)
            np.add.at(gp, E[:, 1], -c)
            g += np.einsum("vi,vbi->vb", gp, Q[p])
        g += 2 * REG * (Wn - W0) + 2 * BELLY_PEN * fb * Wn
        tot += BELLY_PEN * float((fb * Wn ** 2).sum())
        dw = Wn[ew[:, 0]] - Wn[ew[:, 1]]
        tot += REG * float(((Wn - W0) ** 2).sum()) + SMOOTH * float((dw ** 2).sum())
        gs = np.zeros_like(Wn)
        np.add.at(gs, ew[:, 0], dw)
        np.add.at(gs, ew[:, 1], -dw)
        g += 2 * SMOOTH * gs
        return tot, g

    def project(Wn):
        Wn = np.where(A, np.clip(Wn, 0, None), 0)
        Wn[lock] = W0[lock]
        return Wn / np.maximum(Wn.sum(1, keepdims=True), 1e-12)

    if "--fdcheck" in sys.argv:
        t0, g0 = loss_grad(Wn)
        vs = np.unique(E[:, 0])
        cand = [(v, j) for v in vs[::97][:40] for j in np.nonzero(A[v])[0][:2]]
        for v, j in cand[:12]:
            W2 = Wn.copy()
            W2[v, j] += 1e-5
            t1, _ = loss_grad(W2)
            print("FD", v, j, round((t1 - t0) / 1e-5, 4), round(g0[v, j], 4))
        print("FREE", int(free.sum()), "A per row", float(A[free].sum(1).mean()), "gn", float(np.abs(g0[free]).max()))
    before = counts(rest, W, mats, G["edges"])
    hist = []
    step = OPT_STEP
    Wn = project(Wn)
    tot, g = loss_grad(Wn)
    for it in range(OPT_ITERS):
        if it == int(OPT_ITERS * PRUNE_AT):
            top = np.argsort(-Wn, 1)[:, :MAX_INF]
            keep = np.zeros_like(A)
            np.put_along_axis(keep, top, True, 1)
            A = A & keep
            Wn = project(Wn)
            tot, g = loss_grad(Wn)
        # keep each row's sum: only the part of the gradient that moves weight between bones
        g = np.where(A, g - (g * A).sum(1, keepdims=True) / np.maximum(A.sum(1, keepdims=True), 1), 0)
        g[lock] = 0
        gn = max(np.abs(g[free]).max(), 1e-12)
        for _ in range(8):  # backtracking: accept only a lower total
            Wt = project(Wn - step * g / gn)
            tt, gt = loss_grad(Wt)
            if tt < tot:
                Wn, tot, g = Wt, tt, gt
                step *= 1.3
                break
            step *= 0.5
        if it % 50 == 0:
            hist.append(round(tot, 3))
    Wout = Wn[wid]
    after = counts(rest, finish(Wout.copy()), mats, G["edges"])
    return Wout, {"iterations": OPT_ITERS, "loss_every_50": hist, "before_numpy": before, "after_numpy": after}

if __name__ == "__main__":
    main()
