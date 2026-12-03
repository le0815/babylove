"""A4.P1: lifestyle idle clips for the demo rooms, added to the finished Tripo baby GLB
(boy-v1-tex.glb). Bone rotations (and a constant Pelvis placement per clip) only, 30 fps, every
frame keyed, seamless loops (last key = first key). The clips already in the GLB (wave_arms,
grasp, idle_bounce), the hand grip empties, the mesh and the 51 bones are kept as imported.

  stand_idle      120 f (4 s)  standing, feet flat on the floor, arms hanging softly, 3 breaths,
                               one weight shift left / right (feet stay planted)
  highchair_idle  120 f (4 s)  sitting upright in a high chair, thighs level, shins hanging, both
                               forearms forward on the tray (palms down, a gap above it), 3 breaths
  tub_idle         90 f (3 s)  sitting in a bath tub, legs forward and a little bent, hands paddle
                               the water surface in turn, 2 breaths
  lie_idle        120 f (4 s)  lying on the back, arms and legs softly bent (frog legs), 3 belly
                               breaths (bassinet and changing table)
  sleep_idle      120 f (4 s)  like lie_idle, looser, head turned to one side, 2 slow breaths

Origin conventions (Blender Z-up, face -Y; glTF: up +Y, face +Z), constant within each clip:
  stand_idle           armature origin on the floor between the feet (soles at z = 0)
  highchair / tub      origin at the centre of the buttock contact patch on the seat / tub floor
                       (lowest skin of the bottom at z = 0)
  lie / sleep          origin on the mattress (z = 0) under the mid back, head toward Blender +Y
                       (glTF -Z), face up
Per frame: edges stretched > 1.5x / > 2x (all edges), skin overlaps between body parts (BVH,
minus the pairs that already touch at rest) and, per clip, contact numbers (floor / seat /
mattress penetration, tray gap). Report printed as POSES_JSON and written next to the sheets.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_poses.py -- --in <boy-v1-tex.glb> [--out <glb>] \
      [--sheet <dir>] [--clips stand_idle,lie_idle] [--keys-only]
--keys-only renders frame 0 / the extreme frame of each clip without exporting (fast look).
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import tripo_grasp as GR  # noqa: E402
import tripo_pose_test as PT  # noqa: E402
import tripo_skin as SK  # noqa: E402
from tripo_clips import capture, make_sheet as _unused_sheet, quat_sign_fix  # noqa: E402,F401

FPS = 30
TAU = 2 * math.pi
P = PT.P
V = PT.V


def L_ax():
    return V(0, 1, 0)


def F_ax():
    return V(1, 0, 0)


def U_ax():
    return V(0, 0, 1)


# ------------------------------------------------------------------ shared pieces
ROLLS = {}
def fingers(arm, amount):
    """Relaxed baby fingers: part of the solved grasp (tripo_grasp)."""
    GR.grasp(arm, amount)


def roll_palm(arm, s, want, split=0.5, amount=1.0):
    """Roll forearm + hand about the forearm axis so the palm normal turns toward want
    (amount of the full roll; split of it on the forearm, the rest on the hand)."""
    fb, hb = P(arm, s + "_Forearm"), P(arm, s + "_Hand")
    ax = (fb.tail - fb.head).normalized()
    n, _, _ = PT.palm_normal(arm, s)
    a = n - ax * n.dot(ax)
    b = Vector(want) - ax * Vector(want).dot(ax)
    if a.length < 1e-6 or b.length < 1e-6:
        return
    ang = math.degrees(a.angle(b))
    if a.cross(b).dot(ax) < 0:
        ang = -ang
    ang *= amount
    ROLLS[s] = ang
    PT.rot_about(fb, ax, ang * split)
    PT.rot_about(hb, ax, ang * (1 - split))


def breathe(arm, b, s1, s2, clav, head_keep=1.0):
    """Breath in at b = 1: chest opens (Spine01/02 extend), shoulders lift; the head keeps
    its orientation (head_keep of the spine angle given back)."""
    PT.rot_about(P(arm, "Spine01"), L_ax(), -s1 * b)
    PT.rot_about(P(arm, "Spine02"), L_ax(), -s2 * b)
    for s in "LR":
        PT.rot_about(P(arm, s + "_Clavicle"), F_ax(), clav * b * PT.side_sign(s))
    PT.rot_about(P(arm, "Head"), L_ax(), (s1 + s2) * b * head_keep)


def belly_breath(arm, a, clav):
    """Lying breath: the belly (Waist) rises by a deg, the chest gives it back (Spine01 -2a,
    Spine02 +a) so the head neither turns nor moves more than a fraction of a mm."""
    PT.rot_about(P(arm, "Waist"), L_ax(), a)
    PT.rot_about(P(arm, "Spine01"), L_ax(), -2 * a)
    PT.rot_about(P(arm, "Spine02"), L_ax(), a)
    for s in "LR":
        PT.rot_about(P(arm, s + "_Clavicle"), F_ax(), clav * PT.side_sign(s))


def place(arm, G):
    pel = arm.pose.bones["Pelvis"]
    pel.matrix = G @ pel.matrix
    PT.upd()


def arm_chain(arm, s, clav=None, upper=None, fore=None, hand=None):
    sg = PT.side_sign(s)
    for bone, d in (("Clavicle", clav), ("Upperarm", upper), ("Forearm", fore), ("Hand", hand)):
        if d is not None:
            PT.aim(P(arm, s + "_" + bone), V(d[0], d[1] * sg, d[2]))


def leg(arm, s, hip_flex=0.0, abduct=0.0, ext_rot=0.0, knee=0.0, foot=0.0):
    """Hip flexion (+ = knee forward), abduction (+ = knee out), external rotation about the
    thigh (+ = knee turns out), knee bend (+), foot (+ = toes down)."""
    sg = PT.side_sign(s)
    th = P(arm, s + "_Thigh")
    PT.rot_about(th, L_ax(), -hip_flex)
    PT.rot_about(th, F_ax(), abduct * sg)
    ax = (th.tail - th.head).normalized()
    PT.rot_about(th, ax, ext_rot * sg)
    ca = P(arm, s + "_Calf")
    # knee hinge axis: thigh's own lateral axis (keeps the shin in the leg plane)
    hinge = (th.tail - th.head).cross(F_ax()).normalized() if abs((th.tail - th.head).normalized().dot(F_ax())) < 0.95 \
        else L_ax()
    hinge = Vector(hinge)
    if hinge.dot(L_ax()) < 0:
        hinge = -hinge
    # knee bend: shin swings backward relative to the thigh (rotate about +L in the standing frame)
    knee_axis = th.matrix.to_3x3() @ arm.data.bones[s + "_Thigh"].matrix_local.to_3x3().inverted() @ L_ax()
    PT.rot_about(ca, knee_axis, knee)
    fo = P(arm, s + "_Foot")
    foot_axis = ca.matrix.to_3x3() @ arm.data.bones[s + "_Calf"].matrix_local.to_3x3().inverted() @ L_ax()
    PT.rot_about(fo, foot_axis, foot)


# ------------------------------------------------------------------ poses
ST = dict(upper=(0.28, 0.62, -0.89), fore=(0.68, 0.47, -0.86), hand=(0.68, 0.37, -0.89), clav=(0.0, 0.95, -0.15),
          roll=0.5, split=0.3, fingers=0.35, sway_mm=2.5, sway_tilt=1.2, arm_swing=3.0,
          breath=(1.5, 0.8, 1.0), head_nod=1.5)


def stand_neutral(arm):
    PT.clear(arm)
    for s in "LR":
        arm_chain(arm, s, ST["clav"], ST["upper"], ST["fore"], ST["hand"])
        sg = PT.side_sign(s)
        roll_palm(arm, s, V(0.25, -1.0 * sg, 0.0), ST.get("split", 0.6), ST.get("roll", 1.0))  # palms toward the thighs
    fingers(arm, ST["fingers"])


def stand_frame(arm, f, cache, N=120):
    t = f / N
    stand_neutral(arm)
    br = 0.5 - 0.5 * math.cos(TAU * 3 * t)
    sw = math.sin(TAU * t)
    # arms swing a little with the weight shift (opposite), then the breath
    for s in "LR":
        PT.rot_about(P(arm, s + "_Upperarm"), L_ax(), ST["arm_swing"] * sw * PT.side_sign(s) * 0.5)
        PT.rot_about(P(arm, s + "_Upperarm"), F_ax(), -ST["arm_swing"] * 0.5 * br * PT.side_sign(s))
    breathe(arm, br, *ST["breath"])
    PT.rot_about(P(arm, "Head"), L_ax(), ST["head_nod"] * math.sin(TAU * 2 * t + 0.7))
    PT.rot_about(P(arm, "Head"), F_ax(), -ST["sway_tilt"] * 0.8 * math.sin(TAU * t - 0.5))
    plant_shift(arm, ST["sway_mm"] / 1000.0 * sw, ST["sway_tilt"] * sw)


def plant_shift(arm, dx, tilt):
    """Shift the pelvis sideways by dx (m, + = baby's left) and roll it tilt deg, with the feet
    kept where they are (thighs re-aimed at the foot joints, feet keep their orientation)."""
    pb = arm.pose.bones
    feet = {s: pb[s + "_Foot"].matrix.copy() for s in "LR"}
    pel = pb["Pelvis"]
    pel.matrix = Matrix.Translation(V(0, dx, 0)) @ pel.matrix
    PT.upd()
    PT.rot_about(pel, F_ax(), -tilt)
    for s in "LR":
        for _ in range(2):
            th = pb[s + "_Thigh"]
            cur = pb[s + "_Foot"].head - th.head
            want = feet[s].translation - th.head
            PT.aim_vec(th, cur, want)
        fo = pb[s + "_Foot"]
        m = feet[s].copy()
        m.translation = fo.head.copy()
        fo.matrix = m
        PT.upd()
    # torso stays upright over the shifted pelvis
    PT.rot_about(pb["Waist"], F_ax(), tilt * 0.8)


HC = dict(hip=90.0, abduct=6.0, ext=4.0, knee=88.0, foot=8.0, recline=10.0, upright=0.6,
          upper=(0.55, 0.6, -0.45), fore=(1.0, 0.1, -0.05), hand=(1.0, 0.06, -0.1), clav=None, roll=0.3, split=0.5,
          fingers=0.3, breath=(1.3, 0.7, 0.8), head_nod=1.2)


def recline(arm, C):
    """Seated: the pelvis tips back C["recline"] deg (the thighs keep their world angle, so the
    hip flexes less), the chest and head give back C["upright"] of it (upright look)."""
    r = C["recline"]
    PT.rot_about(P(arm, "Pelvis"), L_ax(), -r)
    PT.rot_about(P(arm, "Spine02"), L_ax(), r * C["upright"] * 0.6)
    PT.rot_about(P(arm, "Head"), L_ax(), r * C["upright"] * 0.4)


def highchair_neutral(arm):
    PT.clear(arm)
    for s in "LR":
        leg(arm, s, HC["hip"] - HC["recline"], HC["abduct"], HC["ext"], HC["knee"], HC["foot"])
    recline(arm, HC)
    for s in "LR":
        arm_chain(arm, s, HC.get("clav"), HC["upper"], HC["fore"], HC["hand"])
        roll_palm(arm, s, V(0, 0, -1), HC.get("split", 0.6), HC.get("roll", 1.0))
    fingers(arm, HC["fingers"])


def highchair_frame(arm, f, cache, N=120):
    t = f / N
    highchair_neutral(arm)
    br = 0.5 - 0.5 * math.cos(TAU * 3 * t)
    breathe(arm, br, *HC["breath"])
    PT.rot_about(P(arm, "Head"), L_ax(), HC["head_nod"] * math.sin(TAU * 2 * t + 0.4))
    PT.rot_about(P(arm, "Head"), U_ax(), 2.0 * math.sin(TAU * t))
    # the hands stay on the tray: the forearms give back the breath lift of the shoulders
    place(arm, cache["G"])


TB = dict(hip=75.0, abduct=9.0, ext=10.0, knee=25.0, foot=-8.0, recline=20.0, upright=0.6,
          upper=(0.2, 0.6, -0.5), fore=(0.6, 0.3, -0.4), hand=(0.6, 0.24, -0.48), roll=0.0, split=0.5,
          fingers=0.2, paddle_fore=9.0, paddle_hand=16.0, breath=(1.4, 0.8, 0.8))


def tub_neutral(arm):
    PT.clear(arm)
    for s in "LR":
        leg(arm, s, TB["hip"] - TB["recline"], TB["abduct"], TB["ext"], TB["knee"], TB["foot"])
    recline(arm, TB)
    for s in "LR":
        arm_chain(arm, s, None, TB["upper"], TB["fore"], TB["hand"])
        roll_palm(arm, s, V(0, 0, -1), TB.get("split", 0.6), TB.get("roll", 1.0))
    fingers(arm, TB["fingers"])


def tub_frame(arm, f, cache, N=90):
    t = f / N
    tub_neutral(arm)
    for s in "LR":
        ph = TAU * 2 * t + (0 if s == "L" else math.pi)  # two paddles per hand, in turn
        fb, hb = P(arm, s + "_Forearm"), P(arm, s + "_Hand")
        lift = math.sin(ph)
        axis = (fb.tail - fb.head).normalized().cross(U_ax()).normalized()
        PT.rot_about(fb, axis, TB["paddle_fore"] * lift)
        PT.rot_about(hb, axis, TB["paddle_hand"] * math.sin(ph - 0.9))
    br = 0.5 - 0.5 * math.cos(TAU * 2 * t)
    breathe(arm, br, *TB["breath"])
    PT.rot_about(P(arm, "Head"), U_ax(), 3.0 * math.sin(TAU * t))
    place(arm, cache["G"])


LI = dict(hip=50.0, abduct=12.0, ext=8.0, knee=60.0, foot=5.0,
          upper=(0.1, 0.9, 0.0), fore=(0.5, 0.45, 0.5), hand=(0.5, 0.36, 0.5), roll=0.5, split=0.5,
          fingers=0.45, head_flex=6.0, head_turn=0.0, head_tilt=0.0,
          belly=1.6, clav=0.6, breaths=3)
SL = dict(LI, hip=40.0, abduct=16.0, ext=10.0, knee=50.0, foot=10.0,
          upper=(0.6, 0.5, -0.6), fore=(1.0, -0.3, -0.3), hand=(1.0, -0.24, -0.4), roll=0.0, arm_raise=4.5,
          breath_raise=1.5, fingers=0.8, head_turn=22.0, head_tilt=6.0, belly=2.0, clav=0.4, breaths=2)


def lie_neutral(arm, C):
    PT.clear(arm)
    for s in "LR":
        leg(arm, s, C["hip"], C["abduct"], C["ext"], C["knee"], C["foot"])
        arm_chain(arm, s, None, C["upper"], C["fore"], C["hand"])
        # sleep: hands resting on the belly, the upper arm lifted just enough to clear it
        PT.rot_about(P(arm, s + "_Upperarm"), L_ax(), -C.get("arm_raise", 0.0))
        roll_palm(arm, s, V(0.6, 0, 0.8), C.get("split", 0.6), C.get("roll", 1.0))  # palms up / toward the head
    fingers(arm, C["fingers"])
    PT.rot_about(P(arm, "Head"), L_ax(), C["head_flex"])
    PT.rot_about(P(arm, "Head"), U_ax(), C["head_turn"])
    PT.rot_about(P(arm, "Head"), F_ax(), C["head_tilt"])


def lie_frame_cfg(C, N=120):
    def fn(arm, f, cache):
        t = f / N
        lie_neutral(arm, C)
        br = 0.5 - 0.5 * math.cos(TAU * C["breaths"] * t)
        for s in "LR":  # the hands ride the rising belly
            PT.rot_about(P(arm, s + "_Upperarm"), L_ax(), -C.get("breath_raise", 0.0) * br)
        belly_breath(arm, br * C["belly"], C["clav"] * br)
        place(arm, cache["G"])
    return fn


# ------------------------------------------------------------------ placement (per clip, constant)
class Ctx:
    def __init__(self, arm, body):
        self.arm, self.body = arm, body
        self.names, self.W = SK.weights(body)
        self.rest = SK.rest_coords(body)
        self.H = float(np.ptp(self.rest[:, 2]))
        self.dom = np.array(self.names)[self.W.argmax(1)]
        me = body.data
        e = np.empty(len(me.edges) * 2, dtype=np.int64)
        me.edges.foreach_get("vertices", e)
        self.e = e.reshape(-1, 2)
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
        me.loop_triangles.foreach_get("vertices", t)
        self.tris = t.reshape(-1, 3)
        g = lambda *pre: np.array([any(d.startswith(p) for p in pre) for d in self.dom])
        fing = ("Hand", "Thumb", "Index", "Mid", "Ring", "Pinky")
        self.grp = {
            "armL": g("L_Upperarm", "L_Forearm", *("L_" + x for x in fing)),
            "armR": g("R_Upperarm", "R_Forearm", *("R_" + x for x in fing)),
            "torso": g("Waist", "Spine01", "Spine02"),
            "pelvis": g("Pelvis"),
            "head": g("Head"),
            "shoulder": g("L_Clavicle", "R_Clavicle", "L_Upperarm", "R_Upperarm"),
            "legL": g("L_Thigh", "L_Calf", "L_Foot", "L_ToeBase"),
            "legR": g("R_Thigh", "R_Calf", "R_Foot", "R_ToeBase"),
        }
        self.gt = {k: self.tris[m[self.tris].all(1)] for k, m in self.grp.items()}
        self.pairs = [("armL", "torso"), ("armR", "torso"), ("armL", "head"), ("armR", "head"),
                      ("shoulder", "head"), ("legL", "torso"), ("legR", "torso"), ("legL", "legR"),
                      ("armL", "legL"), ("armR", "legR"), ("armL", "pelvis"), ("armR", "pelvis")]
        self.rest_pairs = self.overlaps(self.rest, rest=True)

    def posed(self):
        return SK.lbs(self.rest, self.W, SK.bone_mats(self.arm, self.names))

    def overlaps(self, X, rest=False):
        verts = [tuple(p) for p in X]
        bvh = {k: BVHTree.FromPolygons(verts, [tuple(t) for t in tt]) for k, tt in self.gt.items() if len(tt)}
        out = {}
        for a, b in self.pairs:
            ta, tb = self.gt[a], self.gt[b]
            prs = {(i, j) for i, j in bvh[a].overlap(bvh[b]) if not set(ta[i]) & set(tb[j])}
            if not rest:
                prs -= self.rest_pairs.get((a, b), set())
            out[(a, b)] = prs
        return out

    def stretch(self, X):
        r, _ = SK.ratio(self.rest, X, self.e)
        return int((r > 1.5).sum()), int((r > 2).sum()), round(float(r.max()), 2)


def seat_G(ctx, X):
    """Translation that puts the lowest bottom skin (Pelvis / thigh backs) at z = 0, the centre
    of that contact patch at y = 0 (x = 0 is the body midline)."""
    m = ctx.grp["pelvis"] | ctx.grp["torso"] | np.isin(ctx.dom, ["L_Thigh", "R_Thigh"])
    z0 = X[m, 2].min()
    patch = m & (X[:, 2] < z0 + 0.004)
    c = X[patch].mean(0)
    return Matrix.Translation(Vector((0.0, -c[1], -z0)))  # x stays on the body midline


def lie_G(ctx, X):
    """Rotation about the baby's left axis (face up) plus the tilt that makes the back of the
    head and the back of the torso touch the mattress together, then translation to z = 0
    under the mid back."""
    sup = ctx.grp["torso"] | ctx.grp["pelvis"]
    hd = ctx.grp["head"]
    best = None
    for a10 in range(-1300, -499):
        a = a10 / 10.0
        R = Matrix.Rotation(math.radians(a), 4, "X")
        Rn = np.array(R)[:3, :3]
        Y = X @ Rn.T
        d = abs(Y[hd, 2].min() - Y[sup, 2].min())
        if best is None or d < best[0]:
            best = (d, a, Y)
    _, a, Y = best
    z0 = min(Y[hd, 2].min(), Y[sup, 2].min())
    sp = np.array(ctx.arm.pose.bones["Spine01"].head) @ np.array(Matrix.Rotation(math.radians(a), 3, "X")).T
    G = Matrix.Translation(Vector((-sp[0], -sp[1], -z0))) @ Matrix.Rotation(math.radians(a), 4, "X")
    return G, a


# ------------------------------------------------------------------ clips
LIE_CFG = {"lie_idle": LI, "sleep_idle": SL}
CLIPS = {
    "stand_idle": (120, stand_frame, stand_neutral, None),
    "highchair_idle": (120, highchair_frame, highchair_neutral, "seat"),
    "tub_idle": (90, tub_frame, tub_neutral, "seat"),
    "lie_idle": (120, lie_frame_cfg(LI), lambda arm: lie_neutral(arm, LI), "lie"),
    "sleep_idle": (120, lie_frame_cfg(SL), lambda arm: lie_neutral(arm, SL), "lie"),
}
EXTREME = {"stand_idle": 30, "highchair_idle": 20, "tub_idle": 11, "lie_idle": 20, "sleep_idle": 30}
OLD = ("wave_arms", "grasp", "idle_bounce")
SYM_PAIRS = ["Clavicle", "Upperarm", "Forearm", "Hand", "Thigh", "Calf", "Foot", "ToeBase"]
FINGER_PAIRS = ["Mid3", "Thumb3", "Index3", "Pinky3"]


def symmetry_mm(arm, skip=(), pairs=None):
    """Largest distance between a left joint mirrored (x -> -x) and its right twin (mm), where,
    and the head tip's x (mm)."""
    pb = arm.pose.bones
    worst = 0.0
    where = None
    for b in pairs or SYM_PAIRS:
        if b in skip:
            continue
        for part in ("head", "tail"):
            a = getattr(pb["L_" + b], part)
            c = getattr(pb["R_" + b], part)
            d = (Vector((-a.x, a.y, a.z)) - c).length * 1000
            if d > worst:
                worst, where = d, b + "." + part
    hd = (pb["Head"].tail.x) * 1000
    return round(worst, 2), where, round(hd, 2)


def setup_clip(ctx, name, cache):
    arm = ctx.arm
    N, fn, neutral, kind = CLIPS[name]
    cache.clear()
    if kind:
        neutral(arm)
        breathe(arm, 0.0, 0, 0, 0)
        X = ctx.posed()
        if kind == "seat":
            cache["G"] = seat_G(ctx, X)
        else:
            cache["G"], cache["tilt"] = lie_G(ctx, X)

    return N, fn


def measure_clip(ctx, name, frames_every=1):
    arm = ctx.arm
    cache = {}
    N, fn = setup_clip(ctx, name, cache)
    rows = []
    poses = []
    for f in range(N + 1):
        fn(arm, f, cache) if name != "stand_idle" else fn(arm, f, cache, N)
        X = ctx.posed()
        o15, o2, mx = ctx.stretch(X)
        row = {"f": f, "over_1_5x": o15, "over_2x": o2, "max": mx, "zmin_mm": round(float(X[:, 2].min()) * 1000, 2)}
        if f % frames_every == 0 or f == N:
            ov = ctx.overlaps(X)
            row["overlap"] = {"%s/%s" % k: len(v) for k, v in ov.items() if v}
        row.update(contact(ctx, name, X))
        rows.append(row)
        poses.append(capture(arm))
    # loop check: last pose == first pose
    q0, qn = poses[0], poses[-1]
    loop_err = max(min(q0[b][0].rotation_difference(qn[b][0]).angle, 7) for b in q0)
    worst = max(rows, key=lambda r: (r["over_1_5x"], r["max"]))
    ovsum = {}
    for r in rows:
        for k, v in r.get("overlap", {}).items():
            ovsum[k] = max(ovsum.get(k, 0), v)
    rep = {"frames": N + 1, "seconds": N / FPS, "worst_stretch_frame": worst["f"],
           "over_1_5x_worst": worst["over_1_5x"], "pct_over_1_5x_worst": round(100.0 * worst["over_1_5x"] / len(ctx.e), 3),
           "over_2x_worst": max(r["over_2x"] for r in rows), "max_ratio": max(r["max"] for r in rows),
           "overlap_max_tris": ovsum, "loop_err_deg": round(math.degrees(loop_err), 4)}
    for k in rows[0]:
        if k.endswith("_mm") and k != "zmin_mm":
            vals = [r[k] for r in rows]
            rep[k] = [min(vals), max(vals)]
    rep["zmin_mm"] = [min(r["zmin_mm"] for r in rows), max(r["zmin_mm"] for r in rows)]
    # symmetry of the neutral pose (no breath, sway or paddle; placed like the clip)
    CLIPS[name][2](arm)
    if "G" in cache:
        place(arm, cache["G"])
    rep["sym_neutral_mm"] = {"limbs": symmetry_mm(arm), "fingertips": symmetry_mm(arm, pairs=FINGER_PAIRS)[:2]}
    if "tilt" in cache:
        rep["body_rot_about_X_deg"] = cache["tilt"]

    if "G" in cache:
        rep["G_translation_m"] = [round(v, 4) for v in cache["G"].translation]
    rep["landmarks_f0_m"] = landmarks(ctx, name)
    return rep, poses


def contact(ctx, name, X):
    """Clip specific contact numbers (mm)."""
    g = ctx.grp
    out = {}
    if name == "stand_idle":
        feet = g["legL"] | g["legR"]
        out["feet_zmin_mm"] = round(float(X[feet, 2].min()) * 1000, 2)
        sole = feet & (X[:, 2] < 0.004)
        out["sole_verts_on_floor"] = int(sole.sum())
    elif name in ("highchair_idle", "tub_idle"):
        hands = g["armL"] | g["armR"]
        dom = ctx.dom
        hand = hands & np.array([d[2:].startswith(("Hand", "Thumb", "Index", "Mid", "Ring", "Pinky")) for d in dom])
        out["hand_zmin_mm"] = round(float(X[hand, 2].min()) * 1000, 2)
        fore = np.array([d[2:] == "Forearm" for d in dom])
        out["forearm_zmin_mm"] = round(float(X[fore, 2].min()) * 1000, 2)
        out["hand_ymin_mm"] = round(float(X[hand, 1].min()) * 1000, 2)
        out["belly_ymin_mm"] = round(float(X[g["torso"], 1].min()) * 1000, 2)
        shin = np.isin(dom, ["L_Calf", "R_Calf", "L_Foot", "R_Foot", "L_ToeBase", "R_ToeBase"])
        out["shin_feet_zmin_mm"] = round(float(X[shin, 2].min()) * 1000, 2)
        seat = g["pelvis"] | g["torso"] | np.isin(dom, ["L_Thigh", "R_Thigh"])
        out["seat_zmin_mm"] = round(float(X[seat, 2].min()) * 1000, 2)
        out["front_ymin_mm"] = round(float(X[:, 1].min()) * 1000, 2)
        out["back_ymax_mm"] = round(float(X[g["torso"] | g["pelvis"], 1].max()) * 1000, 2)
        hz = float(X[fore, 2].min())
        band = g["torso"] & (np.abs(X[:, 2] - hz) < 0.005)
        out["torso_front_at_forearm_height_mm"] = round(float(X[band, 1].min()) * 1000, 2) if band.any() else None
    else:
        arms = g["armL"] | g["armR"]
        legs = g["legL"] | g["legR"]
        out["arms_zmin_mm"] = round(float(X[arms, 2].min()) * 1000, 2)
        out["legs_zmin_mm"] = round(float(X[legs, 2].min()) * 1000, 2)
        out["head_zmin_mm"] = round(float(X[g["head"], 2].min()) * 1000, 2)
        out["back_zmin_mm"] = round(float(X[g["torso"] | g["pelvis"], 2].min()) * 1000, 2)
    return out


def landmarks(ctx, name):
    X = ctx.posed()
    lo, hi = X.min(0), X.max(0)
    pb = ctx.arm.pose.bones
    w = lambda n: [round(v, 4) for v in pb[n].head]
    return {"bbox_min": [round(v, 4) for v in lo], "bbox_max": [round(v, 4) for v in hi],
            "Head": w("Head"), "Pelvis": w("Pelvis"), "L_Hand": w("L_Hand"), "R_Hand": w("R_Hand"),
            "L_Foot": w("L_Foot"), "R_Foot": w("R_Foot")}


# ------------------------------------------------------------------ renders
def scene_setup(sc):
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = 512
    sc.view_settings.view_transform = "Standard"
    sc.eevee.taa_render_samples = 24
    w = bpy.data.worlds.new("bg")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.93, 0.93, 0.95, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sc.world = w
    for nm, rot, e in (("key", (math.radians(50), 0, math.radians(30)), 2.6), ("fill", (math.radians(60), 0, math.radians(200)), 1.0)):
        ld = bpy.data.lights.new(nm, "SUN")
        ld.energy = e
        ld.use_shadow = False
        ob = bpy.data.objects.new(nm, ld)
        ob.rotation_euler = rot
        sc.collection.objects.link(ob)
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    bpy.ops.mesh.primitive_plane_add(size=0.9)
    pl = bpy.context.active_object
    pl.name = "ground"
    mat = bpy.data.materials.new("ground")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.30, 0.33, 0.40, 1)
    pl.data.materials.append(mat)
    return cam, pl


VIEWS = {"front": (0, -1, 0.12), "side": (1, 0, 0.1), "q34": (0.75, -0.75, 0.35), "top": (0.0, -0.15, 1.0),
         "low": (0, -1, -0.02)}


def render_clip(ctx, name, poses, out, cam, frames):
    arm = ctx.arm
    sc = bpy.context.scene
    tiles = []
    views = ["front", "side", "q34", "top"]
    if name in ("highchair_idle", "tub_idle"):
        views = ["front", "side", "q34", "low"]
    for f in frames:
        for pb in arm.pose.bones:
            pb.rotation_quaternion, pb.location = poses[f][pb.name]
        PT.upd()
        X = ctx.posed()
        lo, hi = X.min(0), X.max(0)
        c = Vector(((lo + hi) / 2).tolist())
        ext = float(max(hi - lo)) * 1.15
        for v in views:
            PT.look(cam, c, VIEWS[v], ext)
            p = os.path.join(out, "_%s_f%03d_%s.png" % (name, f, v))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tiles.append(p)
    sheet(tiles, os.path.join(out, name + "_sheet.png"), cols=len(views))
    for p in tiles:
        os.remove(p)


def sheet(tiles, path, cols=4, T=512):
    rows = (len(tiles) + cols - 1) // cols
    big = np.ones((rows * T, cols * T, 4), dtype=np.float32)
    for k, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(T, T, 4)
        r, c = divmod(k, cols)
        big[(rows - 1 - r) * T:(rows - r) * T, c * T:(c + 1) * T] = px
        bpy.data.images.remove(img)
    im = bpy.data.images.new("sheet", cols * T, rows * T, alpha=True)
    im.pixels[:] = big.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


# ------------------------------------------------------------------ main
def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    src, dst, sheet_dir = opt("--in"), opt("--out"), opt("--sheet")
    only = opt("--clips")
    names = only.split(",") if only else list(CLIPS)
    keys_only = "--keys-only" in a
    for k, v in json.loads(opt("--set", "{}")).items():  # tuning: --set '{"HC": {"recline": 8}}'
        globals()[k].update({kk: tuple(vv) if isinstance(vv, list) else vv for kk, vv in v.items()})
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=src)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    grips = [o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith("hand_")]
    for o in list(bpy.data.objects):
        if o not in [arm, body] + grips:
            bpy.data.objects.remove(o)
    ad = arm.animation_data
    old = {t.name: t for t in ad.nla_tracks}
    missing = [n for n in OLD if n not in old]
    if missing:
        raise SystemExit("old clips missing: %s" % missing)
    for n in list(CLIPS):  # a re-run replaces the new clips only
        if n in old:
            ad.nla_tracks.remove(old[n])
        if n in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[n])
    ad.action = None
    for t in ad.nla_tracks:
        t.mute = True
    PT.clear(arm)
    ctx = Ctx(arm, body)
    PT.set_axes(arm, ctx.H)
    GR.solve(arm, body)
    PT.clear(arm)
    rep = {"tris": len(ctx.tris), "bones": len(arm.data.bones), "edges": int(len(ctx.e)),
           "old_ranges": {n: list(bpy.data.actions[n].frame_range) for n in OLD}}
    baked = {}
    for n in names:
        if keys_only:
            cache = {}
            N, fn = setup_clip(ctx, n, cache)
            poses = []
            for f in (0, EXTREME[n]):
                fn(arm, f, cache) if n != "stand_idle" else fn(arm, f, cache, N)
                X = ctx.posed()
                poses.append(capture(arm))
                rep[n + "_f%d" % f] = {"stretch": ctx.stretch(X), **contact(ctx, n, X),
                                       "overlap": {"%s/%s" % k: len(v) for k, v in ctx.overlaps(X).items() if v},
                                       "sym": symmetry_mm(arm), "tilt": cache.get("tilt")}
            baked[n] = poses
        else:
            r, poses = measure_clip(ctx, n)
            rep[n] = r
            baked[n] = poses
        PT.clear(arm)
    print("POSES_JSON", json.dumps(rep))
    if sheet_dir:
        os.makedirs(sheet_dir, exist_ok=True)
        cam, plane = scene_setup(sc)
        for n in names:
            fr = [0, 1] if keys_only else [0, EXTREME[n]]
            render_clip(ctx, n, baked[n], sheet_dir, cam, fr)
        bpy.data.objects.remove(plane)
        bpy.data.objects.remove(cam)
        with open(os.path.join(sheet_dir, "poses_report.json"), "w") as fh:
            json.dump(rep, fh, indent=1)
    if keys_only or not dst:
        return
    for n in names:
        act = bpy.data.actions.new(n)
        ad.action = act
        prev = {}
        for f, st in enumerate(baked[n]):
            for pb in arm.pose.bones:
                q, loc = st[pb.name]
                q = q.copy()
                if pb.name in prev and prev[pb.name].dot(q) < 0:
                    q.negate()
                prev[pb.name] = q
                pb.rotation_quaternion = q
                pb.location = loc
                pb.keyframe_insert("rotation_quaternion", frame=f)
                pb.keyframe_insert("location", frame=f)
        ad.action = None
        tr = ad.nla_tracks.new()
        tr.name = n
        tr.strips.new(n, 0, act)
    for t in ad.nla_tracks:
        t.mute = False
    PT.clear(arm)
    sc.frame_start, sc.frame_end = 0, 120
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm, body] + grips:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_skins=True,
                              export_morph=True, export_yup=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                              export_frame_range=False)
    print("QUAT_SIGN_FIXES", quat_sign_fix(dst))
    print("TIME_ZERO_FIX", time_zero_fix(dst))


def time_zero_fix(path):
    """Re-imported clips come back one frame late (their NLA strips start at frame 1), so every
    animation is shifted to start at t = 0 (each unique input accessor once; min / max kept in
    step; JSON chunk rewritten, BIN chunk untouched). Returns {animation: shift in s}."""
    import struct
    with open(path, "rb") as fh:
        b = bytearray(fh.read())
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(bytes(b[20:20 + jl]))
    base = 20 + jl + 8
    done, shifts = set(), {}
    for an in j.get("animations", []):
        ins = sorted({s["input"] for s in an["samplers"]})
        t0 = min(j["accessors"][i]["min"][0] for i in ins)
        shifts[an["name"]] = round(t0, 6)
        if abs(t0) < 1e-6:
            continue
        for i in ins:
            if i in done:
                raise SystemExit("input accessor %d shared between animations" % i)
            done.add(i)
            a = j["accessors"][i]
            bv = j["bufferViews"][a["bufferView"]]
            o = base + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
            v = np.frombuffer(bytes(b[o:o + a["count"] * 4]), dtype="<f4").copy() - np.float32(t0)
            v[np.abs(v) < 1e-6] = 0.0
            b[o:o + a["count"] * 4] = v.astype("<f4").tobytes()
            a["min"], a["max"] = [float(v.min())], [float(v.max())]
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    binchunk = bytes(b[20 + jl:])
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + len(binchunk)) + struct.pack("<II", len(js), 0x4E4F534A) + js + binchunk
    with open(path, "wb") as fh:
        fh.write(out)
    return shifts


if __name__ == "__main__":
    main()
