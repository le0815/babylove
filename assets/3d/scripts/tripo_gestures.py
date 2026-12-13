"""A4.G1: lively idle variants (hands, arms, fingers, head, light torso) for each lifestyle pose
of the finished Tripo baby GLB (boy-v1-tex.glb). The base clips (stand_idle, highchair_idle,
tub_idle, lie_idle, sleep_idle from tripo_poses.py) and the older clips (wave_arms, grasp,
idle_bounce) are kept as imported; the clips below are added (a re-run replaces them only).

Every variant is the base clip (same contact placement: feet on the floor, bottom on the seat /
tub floor, back on the mattress; tripo_poses.setup_clip) with gesture channels layered on top:
  * arm targets solved with a two-bone IK that keeps the elbow a hinge on the side it already
    bends to (no reversed elbows), optional contact anchors (a point on the head or a foot that
    the knuckles or the wrist go to),
  * forearm roll / wrist flex / clavicle lift, per finger curl (slerp toward the solved grasp of
    tripo_grasp, a little past open for splayed fingers) plus a small finger flutter,
  * head yaw / pitch / roll and look-at (follow a hand), light spine twist / bend, leg
    additions for the lying clips, an extra planted weight shift for standing.
Channels are keyed at uneven times and interpolated with monotone cubic Hermite curves (eased,
no overshoot past the keys, so a hand never dips below the tray / rest level it starts at);
oscillations are faded in and out. Frame 0 and the last frame are the base clip's frame 0
(all channels 0, the base clip at a whole number of its own cycles), so a variant can follow
or precede its base clip without a pop.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_gestures.py -- --in <boy-v1-tex.glb> [--out <glb>] \
      [--sheet <dir>] [--clips stand_idle_b,...] [--every 1]
then, from a checkout with node_modules, merge the baked clips into the committed GLB and thin their
keys (every frame is keyed on export; the meshopt GLB must stay <= 1.5 MB):
  node assets/3d/scripts/tripo_gestures_merge.mjs <committed.glb> <baked.glb> <out.glb> <ORDER, comma separated>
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
import tripo_poses as TP  # noqa: E402
from tripo_clips import capture, quat_sign_fix  # noqa: E402

FPS = 30
P = PT.P
V = PT.V
FING = ("Thumb", "Index", "Mid", "Ring", "Pinky")
BASE_FING = {"stand_idle": TP.ST["fingers"], "highchair_idle": TP.HC["fingers"], "tub_idle": TP.TB["fingers"],
             "lie_idle": TP.LI["fingers"], "sleep_idle": TP.SL["fingers"], "bassinet_idle": TP.BI["fingers"]}


# ------------------------------------------------------------------ curves
def mono(keys, t):
    """Monotone cubic Hermite (Fritsch-Carlson) through keys [(t, v)], t in 0..1."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    xs = [k[0] for k in keys]
    ys = [k[1] for k in keys]
    n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0] * 0.0] + [0.0] * (n - 2) + [0.0]
    for i in range(1, n - 1):
        m[i] = 0.0 if d[i - 1] * d[i] <= 0 else (d[i - 1] + d[i]) / 2
    for i in range(n - 1):
        if d[i] == 0:
            m[i] = m[i + 1] = 0.0 if i + 1 < n - 1 else m[i + 1]
            continue
        a, b = m[i] / d[i], m[i + 1] / d[i]
        s = a * a + b * b
        if s > 9:
            tt = 3 / math.sqrt(s)
            m[i], m[i + 1] = tt * a * d[i], tt * b * d[i]
    i = max(j for j in range(n - 1) if xs[j] <= t)
    h = xs[i + 1] - xs[i]
    u = (t - xs[i]) / h
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1]


def window(t, a=0.12):
    """0 at both ends (zero slope), 1 in the middle; ramps a long."""
    if t <= 0 or t >= 1:
        return 0.0
    x = min(t / a, (1 - t) / a, 1.0)
    return x * x * (3 - 2 * x)


def osc(amp, cycles, phase=0.0, a=0.12):
    return lambda t: amp * math.sin(2 * math.pi * (cycles * t + phase)) * window(t, a)


def ch(spec, name, t):
    v = spec.get(name)
    if v is None:
        return 0.0
    if callable(v):
        return v(t)
    if isinstance(v, list):
        k = v
        if k[0][0] > 0:
            k = [(0.0, 0.0)] + k
        if k[-1][0] < 1:
            k = k + [(1.0, 0.0)]
        return mono(k, t)
    if isinstance(v, tuple):  # sum of parts
        return sum(ch({"x": p}, "x", t) for p in v)
    return float(v)


# ------------------------------------------------------------------ pose helpers
def F_ax():
    return V(1, 0, 0)


def L_ax():
    return V(0, 1, 0)


def U_ax():
    return V(0, 0, 1)


def leg_add(arm, s, hip=0.0, knee=0.0, foot=0.0, abd=0.0):
    sg = PT.side_sign(s)
    th = P(arm, s + "_Thigh")
    if hip:
        PT.rot_about(th, L_ax(), -hip)
    if abd:
        PT.rot_about(th, F_ax(), abd * sg)
    if knee:
        ca = P(arm, s + "_Calf")
        ax = th.matrix.to_3x3() @ arm.data.bones[s + "_Thigh"].matrix_local.to_3x3().inverted() @ L_ax()
        PT.rot_about(ca, ax, knee)
    if foot:
        ca = P(arm, s + "_Calf")
        ax = ca.matrix.to_3x3() @ arm.data.bones[s + "_Calf"].matrix_local.to_3x3().inverted() @ L_ax()
        PT.rot_about(P(arm, s + "_Foot"), ax, foot)


def rot_m(pb, R3, pivot):
    pb.matrix = Matrix.Translation(pivot) @ R3.to_4x4() @ Matrix.Translation(-pivot) @ pb.matrix
    PT.upd()


def frame3(x, y, fallback):
    x = x.normalized()
    z = x.cross(y)
    if z.length < 1e-6:
        z = x.cross(fallback)
    z.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def ik_arm(arm, s, T, pole_add=None):
    """Wrist (Hand head) to T; the elbow stays a hinge bending to the side it bends to now.
    Returns how far (mm) T was out of reach."""
    up, fo, ha = P(arm, s + "_Upperarm"), P(arm, s + "_Forearm"), P(arm, s + "_Hand")
    S, E, W = up.head.copy(), fo.head.copy(), ha.head.copy()
    a, b = (E - S).length, (W - E).length
    D = T - S
    d0 = D.length
    d = TP.soft_reach(max(d0, abs(a - b) + 0.002), a + b)
    dn = D.normalized()
    pn = TP.hinge_pole(S, E, W, dn)
    if pole_add is not None and pole_add.length > 1e-6:
        pn = pn + pole_add
        pn = (pn - dn * pn.dot(dn)).normalized()
    c = max(-1.0, min(1.0, (a * a + d * d - b * b) / (2 * a * d)))
    E2 = S + dn * (a * c) + pn * (a * math.sqrt(1 - c * c))
    T2 = S + dn * d
    M1 = frame3(E - S, W - S, pn)
    M2 = frame3(E2 - S, T2 - S, pn)
    rot_m(up, M2 @ M1.transposed(), S)
    E_, W_ = fo.head.copy(), ha.head.copy()
    PT.aim_vec(fo, W_ - E_, T2 - E_)
    return max(0.0, d0 - (a + b) * 0.985) * 1000


SHARE = 0.3  # part of a forward arm raise taken by the clavicle (shoulder rhythm; less armpit stretch)


def arm_direct(arm, s, sw=0.0, ab=0.0, rot=0.0, el=0.0):
    """Shoulder flexion sw (+ = arm forward / up; SHARE of a raise on the clavicle), abduction
    ab (+ = out), upper arm twist rot, elbow flexion el (+ = more bent; the total bend kept in
    3..140 deg, never reversed)."""
    sg = PT.side_sign(s)
    up, fo = P(arm, s + "_Upperarm"), P(arm, s + "_Forearm")
    if sw > 0:
        PT.rot_about(P(arm, s + "_Clavicle"), L_ax(), -sw * SHARE)
        sw = sw * (1 - SHARE)
    if ab:
        PT.rot_about(up, F_ax(), ab * sg)
    if sw:
        PT.rot_about(up, L_ax(), -sw)
    if rot:
        PT.rot_about(up, (up.tail - up.head).normalized(), rot * sg)
    if el:
        u = (up.tail - up.head).normalized()
        f = (fo.tail - fo.head).normalized()
        ax = u.cross(f)
        if ax.length < 0.05:
            ax = u.cross(F_ax()) * sg
        cur = math.degrees(u.angle(f))
        el = max(3.0 - cur, min(140.0 - cur, el))
        PT.rot_about(fo, ax.normalized(), el)


def palm_n(arm, s):
    return PT.palm_normal(arm, s)[0]


def wrist_extras(arm, s, roll, flex, dev, split=0.75):
    sg = PT.side_sign(s)
    fo, ha = P(arm, s + "_Forearm"), P(arm, s + "_Hand")
    if roll:
        ax = (fo.tail - fo.head).normalized()
        PT.rot_about(fo, ax, roll * sg * split)
        PT.rot_about(ha, (fo.tail - fo.head).normalized(), roll * sg * (1 - split))
    if flex or dev:
        d = (ha.tail - ha.head).normalized()
        n = palm_n(arm, s)
        if flex:
            PT.rot_about(ha, d.cross(n), flex)
        if dev:
            PT.rot_about(ha, n, dev * sg)


def set_fingers(arm, s, amounts):
    """amounts: {finger: curl}; curl 0 = rest (straight), 1 = solved grasp, < 0 splays back."""
    q = GR._SOLVED[arm.name][0]
    for f in FING:
        c = max(-0.25, min(1.0, amounts[f]))
        for j in (1, 2, 3):
            nm = "%s_%s%d" % (s, f, j)
            ax, ang = q[nm].to_axis_angle()
            k = c if (c >= 0 or f != "Thumb") else c * 0.5
            arm.pose.bones[nm].rotation_quaternion = Quaternion(ax, ang * k)
    PT.upd()


def anchor_pt(arm, bone, off):
    """Point given in rest space as an offset (mm, rig f/l/u) from a bone's rest head, carried by
    that bone's current deformation."""
    b = arm.data.bones[bone]
    p = b.head_local + V(*off) / 1000.0
    pb = arm.pose.bones[bone]
    return pb.matrix @ b.matrix_local.inverted() @ p


def contact_pt(arm, s, kind):
    pb = arm.pose.bones
    if kind == "wrist":
        return pb[s + "_Hand"].head.copy()
    if kind == "knuckle":
        k = (pb[s + "_Index1"].head + pb[s + "_Mid1"].head + pb[s + "_Ring1"].head) / 3
        return k
    if kind == "fist":  # front of the curled fist (middle phalanges)
        return (pb[s + "_Index2"].tail + pb[s + "_Mid2"].tail) / 2
    if kind == "palm":
        return (pb[s + "_Hand"].head * 0.4 + pb[s + "_Mid1"].head * 0.6) + palm_n(arm, s) * 0.006
    raise KeyError(kind)


def head_look(arm, target, w, max_yaw=28.0, max_pitch=22.0):
    hd = P(arm, "Head")
    eye = hd.head + U_ax() * 0.05
    v = target - eye
    yaw = math.degrees(math.atan2(v.dot(L_ax()), max(1e-4, v.dot(F_ax()))))
    pitch = math.degrees(math.atan2(-v.dot(U_ax()), max(1e-4, math.hypot(v.dot(F_ax()), v.dot(L_ax())))))
    yaw = max(-max_yaw, min(max_yaw, yaw))
    pitch = max(-max_pitch, min(max_pitch, pitch))
    PT.rot_about(hd, U_ax(), yaw * w)
    PT.rot_about(hd, L_ax(), pitch * w * 0.7)


# ------------------------------------------------------------------ the layered frame
BASES = {}  # base name -> (N, fn, neutral, kind)


def base_call(base, arm, fb, cache):
    """The base clip's pose at (fractional) frame fb, contacts solved with the clip's real placement
    G, but not placed yet (the gesture layers work in the unplaced rig frame; make_frame places)."""
    N, fn, _, kind = BASES[base]
    cache["noplace"] = True
    fn(arm, fb, cache)
    cache["noplace"] = False


GUARD_DEEP = {"stand_idle": -0.008}  # the standing forearm rests against the round flank (base: -5 mm)
GUARD_PLANE = {"highchair_idle": lambda: TP.REF["tray_z"], "lie_idle": lambda: 0.0, "sleep_idle": lambda: 0.0,
               "bassinet_idle": lambda: 0.0}


def make_frame(spec):
    base = spec["base"]
    Nb = BASES[base][0]
    N = spec["N"]
    k = max(1, round(N / Nb)) if "cycles" not in spec else spec["cycles"]
    fb0 = BASE_FING[base]

    def fn(arm, f, cache):
        t = f / N
        fb = (f * Nb * k / N) % Nb
        base_call(base, arm, fb, cache)
        pb = arm.pose.bones
        c = lambda n: ch(spec, n, t)
        if base == "stand_idle" and (c("sway") or c("swt")):
            TP.plant_shift(arm, c("sway") / 1000.0, c("swt"))
        for s in "LR":
            if any(c(s + x) for x in ("hip", "knee", "foot", "abd")):
                leg_add(arm, s, c(s + "hip"), c(s + "knee"), c(s + "foot"), c(s + "abd"))
        # torso
        for nm, w in (("Spine01", 0.45), ("Spine02", 0.55)):
            if c("ty"):
                PT.rot_about(pb[nm], U_ax(), c("ty") * w)
            if c("tr"):
                PT.rot_about(pb[nm], F_ax(), c("tr") * w)
            if c("tp"):
                PT.rot_about(pb[nm], L_ax(), c("tp") * w)
        # head (before the arms: anchors on the head must see its final orientation)
        for nm, ax in (("hy", U_ax()), ("hp", L_ax()), ("hr", F_ax())):
            if c(nm):
                PT.rot_about(pb["Head"], ax, c(nm))
        # fingers (before the arms: the fist / palm contact points depend on them)
        fl = spec.get("flutter", 0.06)
        for s in "LR":
            am = {}
            for i, fg in enumerate(FING):
                ph = (0.13 * i + (0.37 if s == "R" else 0.0))
                fr = fl * math.sin(2 * math.pi * (spec.get("flutter_cycles", 3.0) * t * (1 + 0.11 * i) + ph)) * window(t, 0.15)
                am[fg] = fb0 + c(s + "c") + c(s + "c" + fg[0]) + fr
            set_fingers(arm, s, am)
        # goal poses: the arm blends (local rotations, slerp by <s>g) from the base pose toward a resting
        # pose solved like a base clip (TP.solve_arm: wrist target, hand on a surface)
        for s in "LR":
            w = c(s + "g")
            if w > 1e-4 and spec.get("goal", {}).get(s):
                qb = TP.chain_keep(arm, s)
                off = (c(s + "gx"), c(s + "gy"), c(s + "gz"))
                TP.solve_arm(arm, s, spec["goal"][s], cache, stamp=TP.stamp_of(cache, f, "g" + s), T_off=off)
                qg = TP.chain_keep(arm, s)
                for nm in qb:
                    a_, b_ = qb[nm], qg[nm]
                    if a_.dot(b_) < 0:
                        b_ = -b_
                    pb[s + "_" + nm].rotation_quaternion = a_.slerp(b_, min(1.0, w))
                PT.upd()
        # arms
        cache.setdefault("reach", {})
        for s in "LR":
            sg = PT.side_sign(s)
            if c(s + "clav"):
                PT.rot_about(pb[s + "_Clavicle"], F_ax(), c(s + "clav") * sg)
            if c(s + "csh"):
                PT.rot_about(pb[s + "_Clavicle"], L_ax(), -c(s + "csh"))
            if c(s + "prot"):
                PT.rot_about(pb[s + "_Clavicle"], U_ax(), -c(s + "prot") * sg)
            if c(s + "pw"):
                for bn, key in (("Upperarm", "upper"), ("Forearm", "fore"), ("Hand", "hand")):
                    d = spec["pose"][s].get(key)
                    if d is not None:
                        PT.aim(pb[s + "_" + bn], V(d[0], d[1] * sg, d[2]), c(s + "pw"))
            if any(c(s + x) for x in ("sw", "ab", "rot", "el")):
                arm_direct(arm, s, c(s + "sw"), c(s + "ab"), c(s + "rot"), c(s + "el"))
            off = V(c(s + "f"), c(s + "l") * sg, c(s + "u")) / 1000.0
            tw = c(s + "tw")
            roll, flex, dev = c(s + "roll"), c(s + "flex"), c(s + "dev")
            if off.length < 1e-7 and tw < 1e-6:
                if roll or flex or dev:
                    wrist_extras(arm, s, roll, flex, dev)
                continue
            W0 = pb[s + "_Hand"].head.copy()
            T = W0 + off
            kind = "wrist"
            if tw > 1e-6:
                bone, aoff, kind = spec["anchor"][s]
                aoff = (aoff[0], aoff[1] * sg if s == "R" and spec.get("mirror_anchor", True) else aoff[1], aoff[2]) \
                    if bone == "Head" else aoff
                if bone == "World":
                    A = cache["G"].inverted() @ Vector((aoff[0] * sg / 1000.0, aoff[1] / 1000.0, aoff[2] / 1000.0))
                elif bone == "OFoot":
                    A = anchor_pt(arm, ("R" if s == "L" else "L") + "_Foot", aoff)
                else:
                    A = anchor_pt(arm, bone if bone != "Foot" else s + "_Foot", aoff)
            pole = V(c(s + "pf"), c(s + "pl") * sg, c(s + "pu"))
            chain = [s + "_Upperarm", s + "_Forearm", s + "_Hand"]
            keep = {n: pb[n].rotation_quaternion.copy() for n in chain}
            Tw = T
            short = 0.0
            for it in range(4 if tw > 1e-6 else 1):
                for n in chain:
                    pb[n].rotation_quaternion = keep[n]
                PT.upd()
                short = ik_arm(arm, s, Tw, pole)
                wrist_extras(arm, s, roll, flex, dev)
                if tw > 1e-6:
                    C = contact_pt(arm, s, kind)
                    full = A + (pb[s + "_Hand"].head - C) if kind != "wrist" else A
                    # A5.M1: blended about the shoulder (direction slerp + distance lerp), not on the straight line:
                    # the line from a lying hand beside the hip to the chest anchor passes next to the shoulder,
                    # where the IK direction swings round (react_laugh_lie / react_giggle_lie upper arm 90-135 deg
                    # in a frame)
                    goal = TP.sph_lerp(pb[s + "_Upperarm"].head, T, full, tw)
                    Tw = goal
            if tw > 1e-6 and "ctx" in cache:
                gap = spec.get("gap", 1.5) / 1000.0
                for it in range(6):
                    sd, nrm = cache["ctx"].clearance(s, spec.get("clear", ("head", "torso")))
                    if sd >= gap:
                        break
                    Tw = Tw + nrm * (gap - sd + 0.0007)
                    for n in chain:
                        pb[n].rotation_quaternion = keep[n]
                    PT.upd()
                    short = ik_arm(arm, s, Tw, pole)
                    wrist_extras(arm, s, roll, flex, dev)
                cache.setdefault("clear_mm", {})[s] = min(cache.get("clear_mm", {}).get(s, 99.0), round(sd * 1000, 2))
            cache["reach"][s] = max(cache["reach"].get(s, 0.0), short)
        # hands and forearms never end inside the trunk / thighs, the tray or the mattress
        if spec.get("guard", True) and "ctx" in cache:
            pl = GUARD_PLANE.get(base)
            for s in "LR":
                if c(s + "tw") > 1e-6:
                    continue  # hand anchored on the head: its own clearance test applies
                mv = TP.guard_arm(arm, s, cache, plane=pl() if pl else None, stamp=TP.stamp_of(cache, f, "guard"),
                                  deep=GUARD_DEEP.get(base, -0.0015))
                if mv:
                    cache.setdefault("guard_mm", {})[s] = max(cache.get("guard_mm", {}).get(s, 0.0), mv)
        if c("look"):
            side = spec.get("look_side", "R")
            PT.upd()
            tg = sum(((pb[x + "_Hand"].head + pb[x + "_Mid3"].tail) / 2 for x in side), Vector()) / len(side)
            head_look(arm, tg, c("look"))
        # A4.G3: free (not anchored) hands kept a skin gap off the given groups (spec["clear_free"], e.g. the
        # head: a hand lifted off the chest of the lying baby meets the overhanging jaw); the wrist moves out
        # along the surface normal (IK), the hand keeps its pose on the forearm
        if spec.get("clear_free") and "ctx" in cache:
            gap = spec.get("gap", 1.5) / 1000.0
            for s in "LR":
                if c(s + "tw") > 1e-6:
                    continue
                for it in range(6):
                    sd, nrm = cache["ctx"].clearance(s, spec["clear_free"])
                    if sd >= gap:
                        break
                    TP.ik_arm(arm, s, pb[s + "_Hand"].head + nrm * (gap - sd + 0.0007))
                cache.setdefault("clear_mm", {})[s] = min(cache.get("clear_mm", {}).get(s, 99.0), round(sd * 1000, 2))
        if "G" in cache:
            TP.place(arm, cache["G"])
    return fn


# ------------------------------------------------------------------ the gestures
def kseq(*pairs):
    return [(a, b) for a, b in pairs]


TP.apply_pose_set(globals(), "tripo_gestures")  # A7.G: per-baby overrides (see tripo_poses.pose_set)
GEST = {}


def wob(*parts, a=0.15):
    """Sum of sines [(amp, cycles, phase)], faded in / out."""
    return lambda t: sum(A * math.sin(2 * math.pi * (c * t + p)) for A, c, p in parts) * window(t, a)


def bias(v, f=None, a=0.15):
    """Constant v (plus optional f(t)), faded in / out."""
    return lambda t: (v + (f(t) if f else 0.0)) * window(t, a)


# ---- standing
_lsw = wob((26, 2, 0.0), (6, 5, 0.1), a=0.18)
_rsw = wob((-22, 2, 0.08), (5, 4, 0.3), a=0.2)
GEST["stand_idle_b"] = dict(  # arms swing at the sides, weight shifts
    base="stand_idle", N=180,
    sway=osc(5.0, 2, 0.0, 0.18), swt=osc(2.0, 2, 0.0, 0.18),
    Lsw=_lsw, Rsw=_rsw,
    Lab=lambda t: (3 + 0.35 * abs(_lsw(t) / max(window(t, 0.18), 1e-6))) * window(t, 0.18),
    Rab=lambda t: (3 + 0.35 * abs(_rsw(t) / max(window(t, 0.2), 1e-6))) * window(t, 0.2),
    Lel=wob((8, 2, 0.25), (4, 5, 0.0), a=0.18), Rel=wob((7, 2, 0.6), (3, 4, 0.2), a=0.2),
    Lroll=osc(16, 2, 0.1, 0.18), Rroll=osc(-14, 2, 0.2, 0.2),
    Lflex=osc(12, 2, 0.3), Rflex=osc(10, 2, 0.7),
    hy=osc(6, 1, 0.0, 0.2), hr=osc(-3, 2, 0.0, 0.18), ty=osc(4, 2, 0.05, 0.18),
    Lc=osc(0.2, 3, 0.0), Rc=osc(0.2, 3, 0.4), flutter=0.08,
)
GEST["stand_idle_c"] = dict(  # right fist up to the mouth corner / jaw, mouthing it, back down
    base="stand_idle", N=210,
    anchor={"R": ("Head", (92, 60, -8), "fist")}, gap=1.5,
    Rsw=kseq((0.08, 0), (0.25, 35), (0.75, 35), (0.9, 0)), Rel=kseq((0.08, 0), (0.25, 70), (0.75, 70), (0.9, 0)),
    Rtw=kseq((0.10, 0), (0.30, 1.0), (0.42, 1.0), (0.46, 0.92), (0.52, 1.0), (0.62, 0.94), (0.70, 1.0), (0.86, 0.0)),
    Rcsh=kseq((0.1, 0), (0.3, 16), (0.7, 16), (0.88, 0)), Rpl=kseq((0.1, 0), (0.3, 0.8), (0.7, 0.8), (0.88, 0)),
    Rroll=kseq((0.1, 0), (0.3, 25), (0.7, 25), (0.88, 0)),
    Rflex=kseq((0.1, 0), (0.3, 20), (0.5, 28), (0.7, 20), (0.88, 0)),
    Rc=kseq((0.12, 0), (0.28, 0.45), (0.7, 0.45), (0.86, 0)), RcT=kseq((0.12, 0), (0.3, 0.2), (0.7, 0.2), (0.86, 0)),
    hy=kseq((0.12, 0), (0.32, -16), (0.5, -13), (0.7, -16), (0.88, 0)),
    hp=kseq((0.12, 0), (0.32, 9), (0.45, 7), (0.6, 10), (0.72, 9), (0.88, 0)),
    Lsw=osc(8, 1.5, 0.0), Lel=bias(8, osc(6, 2, 0.1)), Lroll=osc(10, 1.5, 0.2), Lab=bias(3),
    Lc=osc(0.25, 2.5, 0.1), sway=osc(-3.0, 1, 0.0, 0.2), swt=osc(-1.5, 1, 0.0, 0.2), flutter=0.07,
)
GEST["stand_idle_d"] = dict(  # arms up, asking to be picked up, grabby hands
    base="stand_idle", N=180,
    Lsw=kseq((0.08, 0), (0.24, 55), (0.4, 49), (0.55, 57), (0.72, 51), (0.9, 0)),
    Rsw=kseq((0.12, 0), (0.28, 51), (0.45, 57), (0.6, 48), (0.74, 54), (0.9, 0)),
    Lab=kseq((0.08, 0), (0.24, 12), (0.72, 12), (0.9, 0)), Rab=kseq((0.12, 0), (0.28, 13), (0.74, 13), (0.9, 0)),
    Lel=kseq((0.08, 0), (0.24, 50), (0.4, 60), (0.55, 46), (0.72, 56), (0.9, 0)),
    Rel=kseq((0.12, 0), (0.28, 52), (0.45, 44), (0.6, 60), (0.74, 50), (0.9, 0)),
    Lroll=kseq((0.08, 0), (0.24, -20), (0.72, -20), (0.9, 0)), Rroll=kseq((0.12, 0), (0.28, -20), (0.74, -20), (0.9, 0)),
    Lflex=kseq((0.1, 0), (0.3, -12), (0.7, -12), (0.9, 0)), Rflex=kseq((0.1, 0), (0.3, -12), (0.7, -12), (0.9, 0)),
    Lc=kseq((0.24, 0), (0.3, -0.2), (0.36, 0.5), (0.44, -0.15), (0.5, 0.55), (0.58, -0.2), (0.65, 0.45), (0.74, 0)),
    Rc=kseq((0.27, 0), (0.33, -0.2), (0.4, 0.45), (0.47, -0.2), (0.55, 0.55), (0.62, -0.15), (0.7, 0.45), (0.78, 0)),
    hp=kseq((0.1, 0), (0.28, -12), (0.5, -9), (0.72, -12), (0.9, 0)), hy=osc(5, 1.5, 0.1),
    sway=osc(3.5, 3, 0.0, 0.25), swt=osc(1.5, 3, 0.0, 0.25), flutter=0.05,
)
# ---- high chair
_slapL = [(0.08, 0), (0.18, 1), (0.22, 0), (0.24, 0.1), (0.27, 0), (0.36, 0.85), (0.40, 0), (0.42, 0.08), (0.45, 0),
          (0.62, 0), (0.70, 0.8), (0.74, 0), (0.76, 0.08), (0.79, 0)]
_slapR = [(0.10, 0), (0.19, 0.95), (0.225, 0), (0.25, 0.08), (0.28, 0), (0.48, 0), (0.56, 1), (0.60, 0), (0.62, 0.1),
          (0.65, 0), (0.80, 0), (0.86, 0.85), (0.895, 0), (0.92, 0.06), (0.94, 0)]
sc_ = lambda k, s: [(t, v * s) for t, v in k]
GEST["highchair_idle_b"] = dict(  # slaps the tray, both hands then one by one
    base="highchair_idle", N=150,
    Lel=sc_(_slapL, 30), Rel=sc_(_slapR, 30), Lsw=sc_(_slapL, 12), Rsw=sc_(_slapR, 12), Lab=sc_(_slapL, 8), Rab=sc_(_slapR, 8),
    Lflex=sc_(_slapL, -30), Rflex=sc_(_slapR, -30),
    Lc=kseq((0.08, 0), (0.18, 0.3), (0.22, -0.2), (0.3, 0), (0.36, 0.25), (0.4, -0.2), (0.5, 0), (0.7, 0.3), (0.74, -0.2), (0.85, 0)),
    Rc=kseq((0.1, 0), (0.19, 0.3), (0.225, -0.2), (0.3, 0), (0.56, 0.3), (0.6, -0.2), (0.7, 0), (0.86, 0.25), (0.895, -0.2), (0.97, 0)),
    hp=kseq((0.1, 0), (0.2, 6), (0.24, 2), (0.4, 5), (0.6, 4), (0.9, 3), (1.0, 0)),
    hy=kseq((0.3, 0), (0.5, -6), (0.62, -8), (0.75, 5), (0.9, 4), (1.0, 0)),
    flutter=0.05,
)
GEST["highchair_idle_c"] = dict(  # reaches out to the side, looks at the hand, grabs, comes back
    base="highchair_idle", N=180,
    Rab=kseq((0.1, 0), (0.3, 30), (0.5, 40), (0.62, 38), (0.82, 0)),
    Rsw=kseq((0.1, 0), (0.3, 12), (0.5, 16), (0.62, 12), (0.82, 0)),
    Rel=kseq((0.1, 0), (0.3, -25), (0.5, -35), (0.62, -20), (0.82, 0)),
    Rclav=kseq((0.1, 0), (0.4, 8), (0.62, 8), (0.82, 0)),
    Rroll=kseq((0.1, 0), (0.35, -30), (0.62, -30), (0.82, 0)),
    Rflex=kseq((0.1, 0), (0.35, -15), (0.5, -8), (0.62, 10), (0.82, 0)),
    Rc=kseq((0.1, 0), (0.35, -0.25), (0.48, -0.2), (0.56, 0.75), (0.68, 0.7), (0.85, 0)),
    ty=kseq((0.1, 0), (0.35, -4), (0.55, -5), (0.65, -4), (0.85, 0)),
    look=kseq((0.08, 0), (0.28, 0.7), (0.62, 0.7), (0.85, 0.25), (1.0, 0)), look_side="R",
    hr=kseq((0.2, 0), (0.45, -6), (0.62, -6), (0.85, 0)),
    Lel=kseq((0.3, 0), (0.36, 12), (0.4, 0), (0.46, 10), (0.5, 0)), Lflex=kseq((0.3, 0), (0.36, -14), (0.4, 0), (0.46, -12), (0.5, 0)),
    Lc=osc(0.3, 3, 0.2), flutter=0.06,
)
GEST["highchair_idle_d"] = dict(  # hands into the lap, opens and closes the fingers
    base="highchair_idle", N=210,
    Lsw=kseq((0.08, 0), (0.25, -8), (0.75, -8), (0.92, 0)), Rsw=kseq((0.12, 0), (0.28, -6), (0.72, -6), (0.9, 0)),
    Lab=kseq((0.08, 0), (0.25, -16), (0.75, -16), (0.92, 0)), Rab=kseq((0.12, 0), (0.28, -14), (0.72, -14), (0.9, 0)),
    Lel=kseq((0.08, 0), (0.25, -30), (0.75, -30), (0.92, 0)), Rel=kseq((0.12, 0), (0.28, -28), (0.72, -28), (0.9, 0)),
    Lroll=kseq((0.08, 0), (0.25, 20), (0.75, 20), (0.92, 0)), Rroll=kseq((0.12, 0), (0.28, 15), (0.72, 15), (0.9, 0)),
    Lflex=kseq((0.1, 0), (0.25, 10), (0.75, 10), (0.92, 0)), Rflex=kseq((0.12, 0), (0.28, 8), (0.72, 8), (0.9, 0)),
    Lc=kseq((0.25, 0), (0.32, 0.5), (0.38, -0.2), (0.46, 0.55), (0.54, -0.15), (0.62, 0.45), (0.7, 0)),
    Rc=kseq((0.3, 0), (0.36, -0.2), (0.43, 0.45), (0.5, 0.5), (0.57, -0.2), (0.65, 0.45), (0.72, 0)),
    RcT=kseq((0.3, 0), (0.45, 0.15), (0.6, 0)), LcI=kseq((0.3, 0), (0.4, -0.2), (0.55, 0)),
    hp=kseq((0.1, 0), (0.3, 14), (0.5, 12), (0.7, 15), (0.9, 0)), hy=kseq((0.25, 0), (0.4, 7), (0.55, -6), (0.7, 3), (0.9, 0)),
    flutter=0.05,
)
# ---- bath tub
_spL = [(0.08, 0), (0.18, 1), (0.22, 0), (0.42, 0.85), (0.46, 0), (0.7, 0.9), (0.74, 0)]
_spR = [(0.10, 0), (0.19, 0.95), (0.225, 0), (0.54, 0), (0.6, 0.9), (0.64, 0), (0.84, 0.8), (0.88, 0)]
GEST["tub_idle_b"] = dict(  # splashes the water, both then alternating
    base="tub_idle", N=150,
    Lsw=sc_(_spL, 38), Rsw=sc_(_spR, 38), Lel=sc_(_spL, 30), Rel=sc_(_spR, 30), Lflex=sc_(_spL, -25), Rflex=sc_(_spR, -25),
    Lc=kseq((0.08, 0), (0.18, 0.2), (0.22, -0.25), (0.35, 0), (0.42, 0.2), (0.46, -0.25), (0.6, 0), (0.7, 0.2), (0.74, -0.25), (0.85, 0)),
    Rc=kseq((0.1, 0), (0.19, 0.2), (0.225, -0.25), (0.35, 0), (0.6, 0.2), (0.64, -0.25), (0.75, 0), (0.84, 0.2), (0.88, -0.25), (0.97, 0)),
    hp=kseq((0.1, 0), (0.2, -2), (0.23, -7), (0.32, -2), (0.46, -6), (0.55, -1), (0.64, -6), (0.75, -1), (0.88, -5), (1.0, 0)),
    tp=kseq((0.1, 0), (0.2, 4), (0.3, 1), (0.6, 3), (0.9, 2), (1.0, 0)),
    flutter=0.05,
)
GEST["tub_idle_c"] = dict(  # holds the hands up in front of the chest to look at them, sways
    base="tub_idle", N=180,
    Lsw=kseq((0.08, 0), (0.28, 42), (0.45, 48), (0.6, 40), (0.7, 45), (0.9, 0)),
    Rsw=kseq((0.12, 0), (0.3, 40), (0.5, 47), (0.68, 41), (0.88, 0)),
    Lab=kseq((0.08, 0), (0.28, 4), (0.7, 4), (0.9, 0)), Rab=kseq((0.12, 0), (0.3, 5), (0.68, 5), (0.88, 0)),
    Lel=kseq((0.08, 0), (0.28, 55), (0.5, 64), (0.7, 58), (0.9, 0)), Rel=kseq((0.12, 0), (0.3, 52), (0.55, 62), (0.88, 0)),
    Lroll=kseq((0.08, 0), (0.28, 35), (0.45, 25), (0.6, 40), (0.9, 0)), Rroll=kseq((0.12, 0), (0.3, 30), (0.55, 42), (0.88, 0)),
    Lflex=kseq((0.1, 0), (0.3, -15), (0.5, 0), (0.7, -12), (0.9, 0)), Rflex=kseq((0.12, 0), (0.35, -10), (0.6, -18), (0.88, 0)),
    Lc=osc(0.3, 3.5, 0.0), Rc=osc(0.3, 3, 0.3), LcI=osc(-0.2, 2, 0.1), RcP=osc(0.25, 2.5, 0.0),
    tr=osc(2.5, 1.5, 0.0, 0.2), hr=osc(-5, 1.5, 0.05, 0.2),
    look=kseq((0.1, 0), (0.3, 0.8), (0.7, 0.8), (0.9, 0)), look_side="LR",
    flutter=0.08,
)
# ---- lying awake (pre-placement frame: +f lifts toward the ceiling, +u is toward the head)
GEST["lie_idle_b"] = dict(  # kicks the legs, waves the arms
    base="lie_idle", N=180,
    Lhip=wob((10, 3, 0.0), (3, 7, 0.2)), Rhip=wob((-9, 3, 0.07), (2, 5, 0.0)),
    Lknee=wob((-18, 3, 0.1)), Rknee=wob((16, 3, 0.16)),
    Lfoot=osc(6, 3, 0.3, 0.15), Rfoot=osc(-6, 3, 0.5, 0.15),
    Lsw=wob((18, 2.5, 0.0), (6, 6, 0.3)), Rsw=wob((16, 2, 0.2), (5, 5, 0.0)),
    Lab=wob((12, 2, 0.1)), Rab=wob((-10, 2.5, 0.4)),
    Lel=wob((20, 3, 0.2)), Rel=wob((18, 2.5, 0.5)),
    Lroll=osc(20, 2.5, 0.1), Rroll=osc(18, 2, 0.5), Lflex=osc(15, 3, 0.0), Rflex=osc(15, 2.5, 0.3),
    Lc=osc(0.35, 3, 0.1), Rc=osc(0.35, 3.5, 0.5),
    hy=osc(10, 1.5, 0.0, 0.2), flutter=0.08,
)
GEST["lie_idle_c"] = dict(  # stretches the legs up and reaches toward the feet, grabbing at the air (the arms are too short to hold them)
    base="lie_idle", N=210,
    pose={"L": dict(upper=(0.55, 0.5, -0.67), fore=(0.75, 0.2, -0.63)), "R": dict(upper=(0.55, 0.5, -0.67), fore=(0.75, 0.2, -0.63))},
    Lhip=kseq((0.08, 0), (0.28, 22), (0.5, 26), (0.72, 20), (0.9, 0)), Rhip=kseq((0.1, 0), (0.3, 24), (0.55, 20), (0.75, 25), (0.92, 0)),
    Lknee=kseq((0.08, 0), (0.28, -24), (0.5, -18), (0.72, -26), (0.9, 0)), Rknee=kseq((0.1, 0), (0.3, -22), (0.55, -28), (0.75, -20), (0.92, 0)),
    Lfoot=kseq((0.1, 0), (0.3, -12), (0.45, -4), (0.6, -14), (0.9, 0)), Rfoot=kseq((0.1, 0), (0.35, -10), (0.5, -16), (0.7, -6), (0.92, 0)),
    Lpw=kseq((0.12, 0), (0.32, 0.85), (0.5, 0.95), (0.7, 0.85), (0.88, 0)), Rpw=kseq((0.15, 0), (0.36, 0.9), (0.55, 0.8), (0.72, 0.95), (0.9, 0)),
    Lel=kseq((0.3, 0), (0.4, 15), (0.5, 0), (0.6, 12), (0.7, 0)), Rel=kseq((0.35, 0), (0.45, 12), (0.55, 0), (0.65, 15), (0.75, 0)),
    Lc=kseq((0.25, 0), (0.33, -0.2), (0.4, 0.6), (0.48, -0.1), (0.56, 0.65), (0.64, -0.15), (0.72, 0.5), (0.82, 0)),
    Rc=kseq((0.28, 0), (0.37, 0.55), (0.45, -0.15), (0.53, 0.6), (0.61, -0.2), (0.7, 0.55), (0.85, 0)),
    hp=kseq((0.15, 0), (0.4, 8), (0.7, 8), (0.9, 0)), hy=osc(6, 1.5, 0.2),
    flutter=0.06,
)
GEST["lie_idle_d"] = dict(  # brings the left fist to the mouth corner / jaw
    base="lie_idle", N=180,
    anchor={"L": ("Head", (92, 60, -8), "fist")}, gap=1.5,
    Lsw=kseq((0.08, 0), (0.25, 20), (0.75, 20), (0.9, 0)), Lel=kseq((0.08, 0), (0.25, 30), (0.75, 30), (0.9, 0)),
    Lcsh=kseq((0.1, 0), (0.3, 12), (0.7, 12), (0.88, 0)), Lpl=kseq((0.1, 0), (0.3, 0.6), (0.7, 0.6), (0.88, 0)),
    Ltw=kseq((0.1, 0), (0.3, 1.0), (0.45, 0.94), (0.55, 1.0), (0.65, 0.95), (0.72, 1.0), (0.88, 0)),
    Lroll=kseq((0.1, 0), (0.3, 20), (0.72, 20), (0.88, 0)), Lflex=kseq((0.1, 0), (0.3, 20), (0.72, 20), (0.88, 0)),
    Lc=kseq((0.12, 0), (0.28, 0.45), (0.72, 0.45), (0.86, 0)),
    hy=kseq((0.12, 0), (0.32, 18), (0.72, 18), (0.9, 0)), hp=kseq((0.12, 0), (0.32, 6), (0.72, 6), (0.9, 0)),
    Rsw=osc(-8, 2, 0.1), Rel=osc(-10, 1.5, 0.3), Rab=bias(4), Rroll=osc(15, 2, 0.0), Rc=osc(0.3, 2.5, 0.2),
    Lhip=osc(6, 1.5, 0.0), Rhip=osc(-8, 2, 0.2), flutter=0.06,
)
# ---- sleeping
GEST["sleep_idle_b"] = dict(  # left hand drifts up beside the chin / cheek, slow breaths
    base="sleep_idle", N=240, cycles=1,
    Lsw=kseq((0.1, 0), (0.38, 22), (0.7, 22), (0.92, 0)), Lab=kseq((0.1, 0), (0.38, 6), (0.7, 6), (0.92, 0)),
    Lel=kseq((0.1, 0), (0.38, 40), (0.7, 40), (0.92, 0)),
    Lroll=kseq((0.12, 0), (0.38, 20), (0.7, 20), (0.92, 0)), Lflex=kseq((0.12, 0), (0.38, 15), (0.7, 15), (0.92, 0)),
    Lc=kseq((0.15, 0), (0.4, -0.3), (0.7, -0.3), (0.9, 0)),
    RcI=kseq((0.5, 0), (0.53, -0.3), (0.58, 0)), Rc=kseq((0.5, 0), (0.55, -0.15), (0.62, 0)),
    hy=kseq((0.2, 0), (0.45, 4), (0.7, 4), (0.9, 0)),
    flutter=0.03, flutter_cycles=1.5,
)
GEST["sleep_idle_c"] = dict(  # right arm thrown up beside the head (the head is too wide for a hand over it)
    base="sleep_idle", N=240, cycles=1,
    pose={"R": dict(upper=(-0.1, 0.92, 0.38), fore=(-0.15, 0.5, 0.85), hand=(-0.2, 0.45, 0.87))},
    Rpw=kseq((0.1, 0), (0.36, 1.0), (0.72, 1.0), (0.94, 0)),
    Rroll=kseq((0.1, 0), (0.36, -40), (0.72, -40), (0.94, 0)),
    Rclav=kseq((0.1, 0), (0.36, 8), (0.72, 8), (0.94, 0)),
    Rc=kseq((0.15, 0), (0.4, 0.15), (0.7, 0.15), (0.92, 0)), RcI=kseq((0.5, 0), (0.53, -0.3), (0.58, 0)),
    hy=kseq((0.15, 0), (0.4, 6), (0.7, 6), (0.92, 0)),
    LcM=kseq((0.45, 0), (0.48, 0.2), (0.55, 0)),
    flutter=0.03, flutter_cycles=1.5,
)
# ---- final tuning against the checks (shoulder raise kept <= ~55 deg, forearm roll / finger curl
# trimmed where the >1.5x edge count passed 0.2 %, hands moved off the head / chest where the
# overlap test found skin crossing); measured numbers in gestures_report.json
GEST["stand_idle_d"].update(Lel=kseq((0.08, 0), (0.24, 38), (0.4, 46), (0.55, 34), (0.72, 42), (0.9, 0)), Rel=kseq((0.12, 0), (0.28, 40), (0.45, 32), (0.6, 46), (0.74, 38), (0.9, 0)), Lab=kseq((0.08, 0), (0.24, 18), (0.72, 18), (0.9, 0)), Rab=kseq((0.12, 0), (0.28, 19), (0.74, 19), (0.9, 0)))
GEST["highchair_idle_b"].update(Lel=sc_(_slapL, 22), Rel=sc_(_slapR, 22), Lsw=0, Rsw=0, Lab=sc_(_slapL, 3), Rab=sc_(_slapR, 3), hp=kseq((0.1, 0), (0.2, -3), (0.24, 0), (0.4, -2), (0.6, -2), (0.9, -1), (1.0, 0)))
GEST["highchair_idle_c"].update(ty=0, hr=0, Rclav=0, Rab=kseq((0.1, 0), (0.3, 12), (0.5, 17), (0.62, 15), (0.82, 0)), Rsw=kseq((0.1, 0), (0.3, 18), (0.5, 24), (0.62, 18), (0.82, 0)), Rel=kseq((0.1, 0), (0.3, -20), (0.5, -28), (0.62, -16), (0.82, 0)), look=kseq((0.08, 0), (0.28, 0.35), (0.62, 0.35), (0.85, 0.15), (1.0, 0)))
GEST["highchair_idle_c"].update(Rroll=kseq((0.1, 0), (0.35, -15), (0.62, -15), (0.82, 0)), Rc=kseq((0.1, 0), (0.35, -0.25), (0.48, -0.2), (0.56, 0.55), (0.68, 0.5), (0.85, 0)))
GEST["highchair_idle_d"].update(Lab=0, Rab=0, Lsw=kseq((0.08, 0), (0.25, 4), (0.75, 4), (0.92, 0)), Rsw=kseq((0.12, 0), (0.28, 3), (0.72, 3), (0.9, 0)), Lel=kseq((0.08, 0), (0.25, -18), (0.75, -18), (0.92, 0)), Rel=kseq((0.12, 0), (0.28, -16), (0.72, -16), (0.9, 0)), Lc=kseq((0.25, 0), (0.32, 0.35), (0.38, -0.2), (0.46, 0.4), (0.54, -0.15), (0.62, 0.35), (0.7, 0)), Rc=kseq((0.3, 0), (0.36, -0.2), (0.43, 0.35), (0.5, 0.4), (0.57, -0.2), (0.65, 0.35), (0.72, 0)), RcT=0, Lroll=kseq((0.08, 0), (0.25, 10), (0.75, 10), (0.92, 0)), Rroll=kseq((0.12, 0), (0.28, 8), (0.72, 8), (0.9, 0)))
GEST["tub_idle_c"].update(Lsw=kseq((0.08, 0), (0.28, 34), (0.45, 38), (0.6, 32), (0.7, 36), (0.9, 0)), Rsw=kseq((0.12, 0), (0.3, 32), (0.5, 37), (0.68, 33), (0.88, 0)), Lel=kseq((0.08, 0), (0.28, 22), (0.5, 28), (0.7, 24), (0.9, 0)), Rel=kseq((0.12, 0), (0.3, 20), (0.55, 26), (0.88, 0)), Lab=kseq((0.08, 0), (0.28, 8), (0.7, 8), (0.9, 0)), Rab=kseq((0.12, 0), (0.3, 9), (0.68, 9), (0.88, 0)), Lroll=kseq((0.08, 0), (0.28, 45), (0.45, 35), (0.6, 50), (0.9, 0)), Rroll=kseq((0.12, 0), (0.3, 40), (0.55, 52), (0.88, 0)), look=0, hp=kseq((0.1, 0), (0.3, 5), (0.7, 5), (0.9, 0)))
GEST["tub_idle_c"].update(hp=0, hr=0, tr=osc(1.5, 1.5, 0.0, 0.2))
GEST["lie_idle_b"].update(Lel=bias(-8, wob((14, 3, 0.2))), Rel=bias(-8, wob((12, 2.5, 0.5))), Lab=bias(4, wob((8, 2, 0.1))), Rab=bias(4, wob((-7, 2.5, 0.4))), Lhip=wob((7, 3, 0.0), (2, 7, 0.2)), Rhip=wob((-6, 3, 0.07), (2, 5, 0.0)), Lknee=wob((-16, 3, 0.1)), Rknee=wob((14, 3, 0.16)))
GEST["lie_idle_d"].update(hy=kseq((0.12, 0), (0.32, 6), (0.72, 6), (0.9, 0)), Rab=0, Rel=0, Rsw=0, Rroll=0, Lcsh=kseq((0.1, 0), (0.3, 8), (0.7, 8), (0.88, 0)), Lpl=kseq((0.1, 0), (0.3, 0.9), (0.7, 0.9), (0.88, 0)), anchor={"L": ("Head", (66, 98, -2), "fist")})
GEST["sleep_idle_b"].update(Lsw=kseq((0.1, 0), (0.38, 10), (0.7, 10), (0.92, 0)), Lel=kseq((0.1, 0), (0.38, 20), (0.7, 20), (0.92, 0)), Lab=kseq((0.1, 0), (0.38, 12), (0.7, 12), (0.92, 0)))
GEST["sleep_idle_c"].update(pose={"R": dict(upper=(-0.1, 0.98, 0.14), fore=(-0.12, 0.72, 0.68), hand=(-0.18, 0.64, 0.74))})
GEST["stand_idle_c"].update(Rroll=kseq((0.1, 0), (0.3, 18), (0.7, 18), (0.88, 0)), Rab=kseq((0.08, 0), (0.25, 6), (0.75, 6), (0.9, 0)))
GEST["highchair_idle_b"].update(Lel=sc_(_slapL, 20), Rel=sc_(_slapR, 20))
GEST["lie_idle_c"].update(Lhip=kseq((0.08, 0), (0.28, 15), (0.5, 18), (0.72, 13), (0.9, 0)), Rhip=kseq((0.1, 0), (0.3, 16), (0.55, 13), (0.75, 17), (0.92, 0)))
GEST["lie_idle_c"].update(Lhip=0, Rhip=0)  # a hip lift folds the thighs into the belly (overlap); the knees extend instead
GEST["lie_idle_b"].update(Lhip=wob((5, 3, 0.0), (2, 7, 0.2)), Rhip=wob((-5, 3, 0.07), (2, 5, 0.0)))
def _kick(cyc, ph, a=0.15):
    return lambda t: max(0.0, math.sin(2 * math.pi * (cyc * t + ph))) ** 1.5 * window(t, a)
_kL, _kR = _kick(3, 0.0), _kick(3, 0.45)
GEST["lie_idle_b"].update(Lhip=lambda t: -9 * _kL(t), Rhip=lambda t: -8 * _kR(t), Lknee=lambda t: -24 * _kL(t), Rknee=lambda t: -22 * _kR(t), Lfoot=lambda t: 10 * _kL(t), Rfoot=lambda t: 10 * _kR(t))
# planted feet: the extra weight shift kept small (soles within ~1 mm of the base clip's contact)
GEST["stand_idle_b"].update(sway=osc(3.0, 2, 0.0, 0.18), swt=osc(1.0, 2, 0.0, 0.18))
GEST["stand_idle_c"].update(sway=osc(-2.0, 1, 0.0, 0.2), swt=osc(-0.8, 1, 0.0, 0.2))
GEST["stand_idle_d"].update(sway=osc(2.0, 3, 0.0, 0.25), swt=osc(0.8, 3, 0.0, 0.25))
# contact sheets sample the slaps / splashes at their top
# A5.PF: a clearly visible wind-up (hand ~3-4 cm above the tray) before each slap lands back on it
GEST["highchair_idle_b"].update(Lel=sc_(_slapL, 38), Rel=sc_(_slapR, 38), Lsw=sc_(_slapL, 10), Rsw=sc_(_slapR, 10),
                                Lflex=sc_(_slapL, -38), Rflex=sc_(_slapR, -38))
GEST["highchair_idle_b"]["shots"] = (0.18, 0.225, 0.36, 0.56, 0.86)
GEST["tub_idle_b"]["shots"] = (0.18, 0.225, 0.42, 0.6, 0.84)
# ---- A5.PF (pose fix): the bases now rest the hands on the tray / water / mattress / chest; the variants
# below are re-planned for that (they start and end on the base pose, holds in the air kept short)
GEST["highchair_idle_d"] = dict(  # pats / rubs the tray: the hands slide forward and back on it in turn, fingers open
    base="highchair_idle", N=210,  # and close, the head looks down at the hands
    Lf=kseq((0.08, 0), (0.2, 14), (0.32, 3), (0.44, 15), (0.56, 0)),
    Rf=kseq((0.3, 0), (0.42, 13), (0.54, 2), (0.66, 14), (0.8, 0)),
    Ll=kseq((0.16, 0), (0.3, -5), (0.46, 0)), Rl=kseq((0.4, 0), (0.54, -5), (0.7, 0)),
    Lc=kseq((0.1, 0), (0.2, -0.25), (0.3, 0.45), (0.42, -0.2), (0.54, 0.4), (0.62, 0)),
    Rc=kseq((0.32, 0), (0.42, -0.25), (0.52, 0.45), (0.64, -0.2), (0.76, 0.4), (0.86, 0)),
    hp=kseq((0.08, 0), (0.22, 12), (0.5, 9), (0.75, 13), (0.92, 0)),
    hy=kseq((0.1, 0), (0.25, 8), (0.45, 6), (0.55, -7), (0.75, -8), (0.9, 0)),
    flutter=0.05,
)
# splashes: the trunk tips forward at every slap so the hands hit the water
GEST["tub_idle_b"].update(tp=kseq((0.1, 0), (0.2, 6), (0.24, 8), (0.32, 2), (0.44, 7), (0.47, 8), (0.55, 2), (0.62, 7),
                                  (0.65, 8), (0.72, 7), (0.75, 8), (0.8, 2), (0.86, 7), (0.89, 8), (0.96, 0)))
GEST["tub_idle_c"].update(look=kseq((0.1, 0), (0.3, 0.5), (0.7, 0.5), (0.9, 0)), look_side="LR")
# lying: the reach toward the feet is held ~1 s, not 3, the right side ~0.5 s behind the left
GEST["lie_idle_c"].update(
    Lpw=kseq((0.12, 0), (0.28, 0.85), (0.4, 0.9), (0.56, 0)), Rpw=kseq((0.19, 0), (0.35, 0.9), (0.47, 0.85), (0.63, 0)),
    Lknee=kseq((0.1, 0), (0.26, -24), (0.4, -18), (0.58, 0)), Rknee=kseq((0.17, 0), (0.33, -22), (0.47, -26), (0.65, 0)),
    Lfoot=kseq((0.1, 0), (0.28, -12), (0.4, -6), (0.58, 0)), Rfoot=kseq((0.17, 0), (0.35, -10), (0.47, -14), (0.65, 0)),
    Lel=kseq((0.26, 0), (0.33, 12), (0.4, 0)), Rel=kseq((0.33, 0), (0.4, 12), (0.47, 0)),
    Lc=kseq((0.22, 0), (0.28, -0.2), (0.34, 0.6), (0.4, -0.1), (0.46, 0.6), (0.56, 0)),
    Rc=kseq((0.29, 0), (0.35, 0.55), (0.41, -0.15), (0.47, 0.6), (0.53, -0.1), (0.63, 0)),
    hp=kseq((0.12, 0), (0.3, 8), (0.5, 8), (0.66, 0)))
GEST["lie_idle_d"].update(Lpl=kseq((0.1, 0), (0.3, 0.9), (0.7, 0.9), (0.88, 0)))
_ARM_MATTRESS = dict(pre=dict(upper=(-0.3, 0.88, -0.38), fore=(-0.4, 0.78, -0.45), hand=(-0.6, 0.68, -0.45)),
                     T=(0.14, 0.04, 0.03), d=(0.2, -0.3, -0.93), n=None, wmax=75.0, surf=("plane", 0.0),
                     band=(0.0002, 0.0025))
GEST["sleep_idle_b"] = dict(  # the right hand slides off the belly and lies on the mattress beside the body (hand and
    base="sleep_idle", N=240, cycles=1,  # forearm end on the mattress), stays, comes back; the left stays on the belly
    goal={"R": _ARM_MATTRESS},
    Rg=kseq((0.12, 0), (0.34, 1.0), (0.72, 1.0), (0.92, 0)),
    Rc=kseq((0.3, 0), (0.4, -0.15), (0.7, -0.15), (0.85, 0)), RcI=kseq((0.5, 0), (0.53, -0.3), (0.58, 0)),
    LcM=kseq((0.6, 0), (0.63, 0.15), (0.68, 0)),
    hy=kseq((0.2, 0), (0.45, -3), (0.7, -3), (0.9, 0)),
    flutter=0.03, flutter_cycles=1.5,
)
GEST["sleep_idle_c"] = dict(  # the right arm goes up beside the head and lies on the mattress there (hand on the
    base="sleep_idle", N=240, cycles=1,  # mattress), the left hand stays on the chest
    goal={"R": dict(pre=dict(upper=(-0.2, 0.95, 0.25), fore=(-0.35, 0.8, 0.45), hand=(-0.45, 0.7, 0.5)),
                    T=(0.165, 0.075, 0.012), d=(0.35, 0.5, -0.8), n=None, wmax=70.0, surf=("plane", 0.0),
                    band=(0.0002, 0.0025))},
    Rg=kseq((0.1, 0), (0.3, 1.0), (0.74, 1.0), (0.94, 0)),
    Rc=kseq((0.15, 0), (0.35, 0.15), (0.72, 0.15), (0.92, 0)), RcI=kseq((0.5, 0), (0.53, -0.3), (0.58, 0)),
    hy=kseq((0.15, 0), (0.4, 6), (0.7, 6), (0.92, 0)),
    LcM=kseq((0.45, 0), (0.48, 0.2), (0.55, 0)),
    flutter=0.03, flutter_cycles=1.5,
)
# lie_idle_b: smaller arm waves (elbows kept soft, not snapped straight)
GEST["lie_idle_b"].update(Lsw=wob((12, 2.5, 0.0), (4, 6, 0.3)), Rsw=wob((11, 2, 0.2), (4, 5, 0.0)),
                          Lel=bias(4, wob((10, 3, 0.2))), Rel=bias(4, wob((9, 2.5, 0.5))),
                          Lab=bias(3, wob((6, 2, 0.1))), Rab=bias(3, wob((-5, 2.5, 0.4))),
                          Lroll=osc(12, 2.5, 0.1), Rroll=osc(11, 2, 0.5))
GEST["sleep_idle_b"]["shots"] = (0.2, 0.34, 0.5, 0.72, 0.85)


# ---- A4.G3: awake in the bassinet (base bassinet_idle: hands up on the chest, see tripo_poses.BI)
def bfid(s, k, base="bassinet_idle"):
    """The base clip's own finger fidget (tripo_poses.fingers_lr) at the variant's time t (the base runs
    k cycles), so set_fingers (absolute curls) keeps it and the variant meets the base at its ends."""
    C = TP.LIE_CFG[base]
    ph = 0.0 if s == "L" else 0.4
    return lambda t: C.get("fidget", 0.04) * math.sin(2 * math.pi * (2 * k * t + ph))


# sleep_idle_b / _c: the base finger fidget kept (set_fingers writes absolute curls; 0.9 deg seam at the ends before)
for _n in ("sleep_idle_b", "sleep_idle_c"):
    for _s in "LR":
        _k = GEST[_n].get(_s + "c")
        GEST[_n][_s + "c"] = (bfid(_s, 1, "sleep_idle"),) + ((_k,) if _k is not None else ())


GEST["bassinet_idle_b"] = dict(  # lifts the left hand up in front of the face and watches it open / close (the arms
    base="bassinet_idle", N=150,  # are too short to reach the mouth), the right hand pats the chest, feet wiggle
    Lsw=kseq((0.1, 0), (0.3, 24), (0.45, 21), (0.6, 26), (0.74, 22), (0.9, 0)),
    Lel=kseq((0.1, 0), (0.3, 16), (0.5, 22), (0.74, 14), (0.9, 0)), Lab=kseq((0.1, 0), (0.3, 6), (0.74, 6), (0.9, 0)),
    Lroll=kseq((0.12, 0), (0.32, 30), (0.5, 20), (0.7, 34), (0.9, 0)), Lflex=kseq((0.12, 0), (0.32, -10), (0.55, 5), (0.75, -8), (0.9, 0)),
    Lc=(bfid("L", 1), kseq((0.28, 0), (0.34, -0.2), (0.42, 0.5), (0.5, -0.15), (0.58, 0.55), (0.66, -0.2), (0.74, 0.4), (0.84, 0))),
    look=kseq((0.12, 0), (0.32, 0.4), (0.74, 0.4), (0.9, 0)), look_side="L",
    Rc=(bfid("R", 1), osc(0.2, 2.5, 0.2)), Rflex=kseq((0.4, 0), (0.46, -14), (0.52, 0), (0.58, -12), (0.64, 0)),
    Lhip=osc(4, 1.5, 0.0), Rhip=osc(-5, 2, 0.2), Lfoot=osc(6, 3, 0.1), Rfoot=osc(-6, 2.5, 0.3), flutter=0.05,
    clear_free=("head",), gap=2.0, shots=(0.2, 0.34, 0.5, 0.66, 0.8),
)
_bkL, _bkR = _kick(3, 0.05), _kick(3, 0.5)
GEST["bassinet_idle_c"] = dict(  # happy wiggle: hands lift off the chest toward the mobile, open / close, legs kick in turn
    base="bassinet_idle", N=150,
    Lsw=kseq((0.1, 0), (0.28, 16), (0.45, 12), (0.6, 18), (0.75, 14), (0.9, 0)),
    Rsw=kseq((0.14, 0), (0.32, 14), (0.5, 18), (0.66, 12), (0.8, 15), (0.92, 0)),
    Lel=kseq((0.1, 0), (0.3, 10), (0.6, 6), (0.9, 0)), Rel=kseq((0.14, 0), (0.34, 8), (0.66, 12), (0.92, 0)),
    Lroll=osc(10, 2, 0.1), Rroll=osc(-9, 2, 0.4), Lflex=osc(-12, 2.5, 0.0), Rflex=osc(-12, 2, 0.3),
    Lc=(bfid("L", 1), kseq((0.22, 0), (0.3, -0.2), (0.38, 0.45), (0.46, -0.15), (0.54, 0.5), (0.62, -0.2), (0.7, 0.4), (0.8, 0))),
    Rc=(bfid("R", 1), kseq((0.26, 0), (0.34, 0.4), (0.42, -0.2), (0.5, 0.5), (0.58, -0.15), (0.66, 0.45), (0.82, 0))),
    Lhip=lambda t: -6 * _bkL(t), Rhip=lambda t: -6 * _bkR(t), Lknee=lambda t: -18 * _bkL(t), Rknee=lambda t: -16 * _bkR(t),
    Lfoot=lambda t: 9 * _bkL(t), Rfoot=lambda t: 9 * _bkR(t),
    hp=kseq((0.15, 0), (0.35, 5), (0.7, 5), (0.9, 0)), hy=osc(6, 1.5, 0.1), flutter=0.07,
    clear_free=("head",), gap=2.0, shots=(0.2, 0.32, 0.46, 0.6, 0.76),
)
GEST["sleep_idle_c"]["shots"] = (0.18, 0.3, 0.5, 0.74, 0.86)
ORDER = list(GEST)


# ------------------------------------------------------------------ measuring
class GCtx(TP.Ctx):
    def __init__(self, arm, body):
        super().__init__(arm, body)
        dom = self.dom
        hand = np.array([d[2:].startswith(GR.HAND_BONES) for d in dom])
        self.handv = {s: hand & np.array([d.startswith(s + "_") for d in dom]) for s in "LR"}
        g = lambda *names: np.isin(dom, list(names))
        self.grp["handL"] = self.handv["L"]
        self.grp["handR"] = self.handv["R"]
        self.gt = {k: self.tris[m[self.tris].all(1)] for k, m in self.grp.items()}
        self.pairs = self.pairs + [("handL", "handR"), ("armL", "legR"), ("armR", "legL"), ("armL", "shoulder"),
                                   ("armR", "shoulder"), ("handL", "legL"), ("handR", "legR")]
        self.pairs = [p for p in self.pairs if p not in (("armL", "shoulder"), ("armR", "shoulder"))]
        self.rest_pairs = self.overlaps(self.rest, rest=True)

    def surf(self, k):
        if not hasattr(self, "_surf"):
            self._surf = {}
        if k not in self._surf:
            tt = self.gt[k]
            vid = np.unique(tt)
            remap = {v: i for i, v in enumerate(vid)}
            self._surf[k] = (vid, [tuple(remap[v] for v in t) for t in tt])
        return self._surf[k]

    def clearance(self, s, groups):
        """Signed distance (m) from the hand's skin to the given body surfaces (< 0 = inside) and
        the outward normal at the worst point."""
        X = self.posed()
        best = (9.0, Vector((0, 0, 1)))
        hv = np.nonzero(self.handv[s])[0]
        for k in groups:
            vid, tris = self.surf(k)
            tree = BVHTree.FromPolygons([tuple(p) for p in X[vid]], tris)
            for i in hv:
                p = Vector(X[i])
                loc, n, _, d = tree.find_nearest(p)
                if loc is None:
                    continue
                # A5.M1: the head / torso surfaces are open (neck rim, arm holes): a hand far below the head
                # whose nearest head triangle sits on the neck rim read as 140 mm "inside", and the push that
                # followed flung the arm up (react_laugh*: 98 deg upper-arm jump on the first / last frame).
                # Only points within TP.DEEP of the surface count as inside (same rule as tripo_poses.sd_tree).
                sd = d if ((p - loc).dot(n) >= 0 or d > TP.DEEP) else -d
                if sd < best[0]:
                    best = (sd, n.copy())
        return best

    def hand_dist(self, X):
        """Nearest skin (mm) from each hand's vertices to head / torso / legs / other hand."""
        out = {}
        verts = [tuple(p) for p in X]
        trees = {k: BVHTree.FromPolygons(verts, [tuple(t) for t in self.gt[k]]) for k in
                 ("head", "torso", "legL", "legR", "handL", "handR")}
        for s in "LR":
            idx = np.nonzero(self.handv[s])[0][::2]
            for k in ("head", "torso", "legL", "legR", "handR" if s == "L" else None):
                if k is None:
                    continue
                d = min(trees[k].find_nearest(Vector(X[i]))[3] for i in idx)
                out["hand%s_%s_mm" % (s, k)] = round(d * 1000, 2)
        return out


def measure(ctx, name, every=1):
    arm = ctx.arm
    spec = GEST[name]
    base = spec["base"]
    N = spec["N"]
    cache = {}
    TP.setup_clip(ctx, base, cache)
    cache["ctx"] = ctx
    fn = make_frame(spec)
    rows, poses = [], []
    where, best = None, -1
    from collections import Counter
    import tripo_skin as SK
    for f in range(N + 1):
        fn(arm, f, cache)
        X = ctx.posed()
        o15, o2, mx = ctx.stretch(X)
        if o15 > best:
            r_, _ = SK.ratio(ctx.rest, X, ctx.e)
            best, where = o15, Counter(ctx.dom[ctx.e[r_ > 1.5][:, 0]].tolist()).most_common(4)
        row = {"f": f, "over_1_5x": o15, "over_2x": o2, "max": mx}
        row.update(TP.contact(ctx, base, X))
        if f % every == 0 or f == N:
            ov = ctx.overlaps(X)
            row["overlap"] = {"%s/%s" % k: len(v) for k, v in ov.items() if v}
            row.update(ctx.hand_dist(X))
        rows.append(row)
        poses.append(capture(arm))
    fixes = TP.flip_repair(poses)  # A5.M1 safety net: should stay empty
    eased = TP.speed_limit(poses, TP.speed_caps(name))
    # base frame 0 for the seam check
    bc = {}
    TP.setup_clip(ctx, base, bc)
    Nb, bfn = BASES[base][0], BASES[base][1]
    bfn(arm, 0, bc, Nb) if base == "stand_idle" else bfn(arm, 0, bc)
    b0 = capture(arm)
    seam = lambda P_: max(math.degrees(min(P_[b][0].rotation_difference(b0[b][0]).angle, 7)) for b in b0)
    worst = max(rows, key=lambda r: (r["over_1_5x"], r["max"]))
    ovsum = {}
    for r in rows:
        for k, v in r.get("overlap", {}).items():
            ovsum[k] = max(ovsum.get(k, 0), v)
    rep = {"frames": N + 1, "seconds": round(N / FPS, 2), "base": base,
           "over_1_5x_worst": worst["over_1_5x"], "worst_frame": worst["f"], "stretch_where": where,
           "pct_over_1_5x_worst": round(100.0 * worst["over_1_5x"] / len(ctx.e), 3),
           "over_2x_worst": max(r["over_2x"] for r in rows), "max_ratio": max(r["max"] for r in rows),
           "overlap_max_tris": ovsum, "overlap_frames": [r["f"] for r in rows if r.get("overlap")][:40],
           "seam_start_vs_base_f0_deg": round(seam(poses[0]), 4), "seam_end_vs_base_f0_deg": round(seam(poses[-1]), 4),
           "seam_bones": sorted(((round(math.degrees(min(poses[0][b][0].rotation_difference(b0[b][0]).angle, 7)), 2), b)
                                 for b in b0), reverse=True)[:4],
           "reach_short_mm": {k: round(v, 1) for k, v in cache.get("reach", {}).items()},
           "anchor_clearance_min_mm": cache.get("clear_mm", {}), "flip_repairs": fixes,
           "speed_limit": eased}
    for k in rows[0]:
        if k.endswith("_mm") or k.endswith("_deg"):
            vals = [r[k] for r in rows if r.get(k) is not None]
            rep[k] = [min(vals), max(vals)] if vals else None
    rep["guard_moves_mm"] = cache.get("guard_mm", {})
    for k in rows[every]:
        if k.startswith("hand") and k.endswith("_mm") and k not in rep:
            vals = [r[k] for r in rows if k in r]
            mn = min(vals)
            rep[k] = [mn, [r["f"] for r in rows if r.get(k) == mn][0]]
    PT.clear(arm)
    return rep, poses


# ------------------------------------------------------------------ renders
def strip(ctx, name, poses, out, cam, ground):
    """6 frames (0 and the shots) x 3 views (front, side, top), see TP.render_review."""
    N = len(poses) - 1
    fr = [0] + [int(round(N * x)) for x in GEST[name].get("shots", (0.2, 0.35, 0.5, 0.65, 0.8))]
    TP.render_review(ctx, name, GEST[name]["base"], poses, fr, out, cam, ground)
    return fr


# ------------------------------------------------------------------ main
def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    src, dst, sheet_dir = opt("--in"), opt("--out"), opt("--sheet")
    names = opt("--clips").split(",") if opt("--clips") else ORDER
    every = int(opt("--every", "1"))
    if opt("--patch"):  # tuning: python statements run on this module (e.g. GEST["x"].update(...))
        exec(opt("--patch"), globals())
    TP.apply_refs(TP.room_refs(opt("--rooms", TP.ROOMS)))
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
    need = list(TP.OLD) + list(TP.CLIPS)
    missing = [n for n in need if n not in old]
    if missing:
        raise SystemExit("clips missing: %s" % missing)
    for n in ORDER:
        if n in old:
            ad.nla_tracks.remove(old[n])
        if n in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[n])
    ad.action = None
    for t in ad.nla_tracks:
        t.mute = True
    PT.clear(arm)
    BASES.update(TP.CLIPS)
    ctx = GCtx(arm, body)
    PT.set_axes(arm, ctx.H)
    GR.solve(arm, body)
    PT.clear(arm)
    rep = {"edges": int(len(ctx.e)), "kept_clips": sorted(old)}
    baked = {}
    for n in names:
        r, poses = measure(ctx, n, every)
        rep[n] = r
        baked[n] = poses
        print("GEST", n, json.dumps(r))
    print("GESTURES_JSON", json.dumps(rep))
    if sheet_dir:
        os.makedirs(sheet_dir, exist_ok=True)
        cam, plane = TP.scene_setup(sc)
        for n in names:
            rep[n]["sheet_frames"] = strip(ctx, n, baked[n], sheet_dir, cam, plane)
        bpy.data.objects.remove(plane)
        bpy.data.objects.remove(cam)
        with open(os.path.join(sheet_dir, "gestures_report.json"), "w") as fh:
            json.dump(rep, fh, indent=1)
    if not dst:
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
    sc.frame_start, sc.frame_end = 0, 240
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm, body] + grips:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_skins=True,
                              export_morph=True, export_yup=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                              export_frame_range=False)
    print("QUAT_SIGN_FIXES", quat_sign_fix(dst))
    print("TIME_ZERO_FIX", TP.time_zero_fix(dst))


if __name__ == "__main__":
    main()
