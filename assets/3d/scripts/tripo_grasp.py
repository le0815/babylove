"""A3.T7: palm grasp around an adult finger (no modelling: bone rotations only).

The adult finger is a cylinder GRASP_D wide (16 mm for the 0.5 m baby, scaled with the height)
lying across the palm (axis index -> pinky knuckles), just proximal of the knuckle line, resting
on the palm skin. Each finger joint (Index/Mid/Ring/Pinky 1-2-3) curls about (bone dir x palm
normal), from the knuckle out, in CURL_STEP steps until the skin it moves touches the cylinder
(a vertex comes within GAP of the surface while moving toward it) or the joint reaches its
limit CURL_MAX (lighter than the old c_fist test, 75/90/70). The thumb opposes the fingers:
Thumb1 swings (3 CCD passes) until the thumb tip points at the top of the cylinder over the
index finger, then Thumb2/Thumb3 curl onto the cylinder the same way.
The solved pose is stored as local bone rotations; grasp(arm, amount) slerps them from the rest
(amount 0 = open, 1 = closed), which is what the clip keys and the fix_grasp_* drivers use.
Positions are taken from numpy linear-blend skinning of the hand vertices (tripo_skin).
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Quaternion, Vector  # noqa: E402

import tripo_pose_test as PT  # noqa: E402
import tripo_skin as SK  # noqa: E402

GRASP_D = 0.016 / 0.5  # x H
CYL_BACK = 0.06  # cylinder axis this far (x knuckle-to-wrist length) proximal of the knuckle line
RIGID = 0.9  # contact test only on skin this rigidly bound to the moving segment (not the joint blend)
CURL_MAX = {1: 60.0, 2: 70.0, 3: 40.0}  # end joint 55 pinched the short end phalanges
THUMB_MAX = {2: 30.0, 3: 40.0}
THUMB_LIFT = 0.10  # x H... thumb tip target: this far (x radius) above the cylinder top
CURL_STEP = 2.0
J1_STEP, J1_MIN = 6.0, 0.0
GAP = 0.0004 / 0.5  # x H (unused: kept for the docs)
PEN = 0.0006 / 0.5  # x H: soft pad may sink this deep into the adult finger before the joint stops
FINGERS = ["Index", "Mid", "Ring", "Pinky"]
HAND_BONES = ("Hand", "Thumb", "Index", "Mid", "Ring", "Pinky")
_SOLVED = {}


def _body(arm):
    return next(o for o in bpy.data.objects if o.type == "MESH" and any(
        m.type == "ARMATURE" and m.object == arm for m in o.modifiers))


class Hand:
    def __init__(self, arm, body, s):
        self.arm, self.s = arm, s
        names, W = SK.weights(body)
        rest = SK.rest_coords(body)
        H = float(np.ptp(rest[:, 2]))
        self.H = H
        cols = [i for i, n in enumerate(names) if n[:2] == s + "_" and n[2:].startswith(HAND_BONES)]
        m = W[:, cols].sum(1) > 0.05
        self.idx = np.nonzero(m)[0]
        self.rest = rest[self.idx]
        Wv = W[self.idx]
        used = np.nonzero(Wv.sum(0) > 0)[0]
        self.W = Wv[:, used]
        self.names = [names[j] for j in used]
        self.Wall = W[self.idx]
        self.allnames = names
        PT.clear(arm)
        n, d, h = PT.palm_normal(arm, s)
        pb = arm.pose.bones
        across = pb[s + "_Pinky1"].head - pb[s + "_Index1"].head
        across = (across - d * across.dot(d)).normalized()
        K = sum((pb[s + "_%s1" % f].head for f in FINGERS), Vector()) / 4
        # palm plane from the wrist -> knuckle line (the resting fingers are already bent toward
        # the palm, so the finger direction tilts the palm normal)
        d = (K - pb[s + "_Hand"].head).normalized()
        n = (n - d * n.dot(d)).normalized()
        across = (across - d * across.dot(d) - n * across.dot(n)).normalized()
        c0 = K - d * CYL_BACK * (K - pb[s + "_Hand"].head).length
        r = GRASP_D * H / 2
        # lift the cylinder along the palm normal until no hand vertex (open hand) is inside it
        rel = self.rest - np.array(c0)
        nn, dd = np.array(n), np.array(d)
        x, y = rel @ dd, rel @ nn
        th = [i for i, nm in enumerate(self.allnames) if nm.startswith(s + "_Thumb")]
        not_thumb = self.Wall[:, th].sum(1) < 0.3  # the thumb leans over the palm: it moves anyway
        # only the strip between the index and pinky knuckles: the thenar mound beside it is soft
        aa = np.array(across)
        ai = (np.array(pb[s + "_Index1"].head) - np.array(c0)) @ aa
        ap = (np.array(pb[s + "_Pinky1"].head) - np.array(c0)) @ aa
        az = rel @ aa
        m = (np.abs(x) < r) & not_thumb & (az > min(ai, ap)) & (az < max(ai, ap))
        req = np.where(m, y + np.sqrt(np.clip(r * r - x ** 2, 0, None)), -1)
        t = float(req.max())
        self.lift_by = (self.allnames[int(self.Wall[int(req.argmax())].argmax())], round(float(x[req.argmax()]) * 1000, 1),
                        round(float(y[req.argmax()]) * 1000, 1), round(float(np.percentile(y[m], 90)) * 1000, 1))
        self.n, self.d, self.a, self.r = n, d, across, r
        self.c = c0 + n * t

    def pos(self):
        M = SK.bone_mats(self.arm, self.names)
        return SK.lbs(self.rest, self.W, M)

    def axis_dist(self, X):
        rel = X - np.array(self.c)
        a = np.array(self.a)
        return np.linalg.norm(rel - np.outer(rel @ a, a), axis=1) - self.r

    def wrap(self, p):
        """Angle (deg) of a point around the cylinder axis, from the distal side over the top:
        how far a fingertip has wrapped around the adult finger."""
        rel = np.array(p - self.c)
        x, y = rel @ np.array(self.d), rel @ np.array(self.n)
        phi = math.degrees(math.atan2(y, x))
        return phi + 360 if phi < -100 else phi

    def mask(self, bones):
        cols = [self.allnames.index(b) for b in bones if b in self.allnames]
        return self.Wall[:, cols].sum(1) / np.maximum(self.Wall.sum(1), 1e-12) > RIGID

    def curl(self, bone, moving, limit, axis_fn):
        pb = self.arm.pose.bones[bone]
        base = pb.matrix.copy()
        d0 = self.axis_dist(self.pos())
        gap = GAP * self.H
        ang = 0.0
        while ang + CURL_STEP <= limit:
            pb.matrix = base
            PT.upd()
            PT.rot_about(pb, axis_fn(pb), ang + CURL_STEP)
            dd = self.axis_dist(self.pos())
            hit = moving & (dd < np.minimum(d0, 0) - PEN * self.H)
            if hit.any():
                break
            ang += CURL_STEP
        pb.matrix = base
        PT.upd()
        PT.rot_about(pb, axis_fn(pb), ang)
        return ang


def solve_finger(arm, h, s, f, ax):
    """Wrap one finger: try the knuckle (joint 1) from CURL_MAX down in J1_STEP steps, curl
    joints 2 and 3 onto the cylinder for each, keep the deepest total curl (the finger reaches
    furthest around the adult finger). Pure greedy from the knuckle stops the knuckle on first
    contact and leaves the middle joint nothing to do. Score: wrap angle of the fingertip."""
    names = ["%s_%s%d" % (s, f, j) for j in (1, 2, 3)]
    masks = [h.mask(names[j:]) for j in range(3)]
    best = None
    for a1 in np.arange(CURL_MAX[1], J1_MIN - 0.1, -J1_STEP):
        for nm in names:
            arm.pose.bones[nm].rotation_quaternion = (1, 0, 0, 0)
        PT.upd()
        d0 = h.axis_dist(h.pos())
        PT.rot_about(arm.pose.bones[names[0]], ax(arm.pose.bones[names[0]]), float(a1))
        dd = h.axis_dist(h.pos())
        if (masks[0] & (dd < np.minimum(d0, 0) - PEN * h.H)).any():
            continue
        a2 = h.curl(names[1], masks[1], CURL_MAX[2], ax)
        a3 = h.curl(names[2], masks[2], CURL_MAX[3], ax)
        tot = h.wrap(arm.pose.bones[names[2]].tail)
        if best is None or tot > best[0] + 1e-6:
            best = (tot, float(a1), a2, a3)
    if best is None:
        best = (0, 0.0, 0.0, 0.0)
    for nm in names:
        arm.pose.bones[nm].rotation_quaternion = (1, 0, 0, 0)
    PT.upd()
    for nm, a in zip(names, best[1:]):
        PT.rot_about(arm.pose.bones[nm], ax(arm.pose.bones[nm]), a)
    return {"%s%d" % (f, j + 1): best[j + 1] for j in range(3)}


def solve(arm, body=None):
    """Closed grasp from the rest pose; returns {bone: local quaternion} and per-hand info."""
    body = body or _body(arm)
    H = float(np.ptp(SK.rest_coords(body)[:, 2]))
    PT.set_axes(arm, H)
    PT.clear(arm)
    hands = {s: Hand(arm, body, s) for s in "LR"}
    info = {}
    for s, h in hands.items():
        n = h.n
        ax = lambda pb: (pb.tail - pb.head).normalized().cross(n)
        angles = {}
        for f in FINGERS:
            angles.update(solve_finger(arm, h, s, f, ax))
        # thumb: aim the chain from its root at the cylinder top over the index finger
        pb = arm.pose.bones
        t1 = pb[s + "_Thumb1"]
        i2 = pb[s + "_Index2"]
        ia = (i2.head - h.c).dot(h.a)
        tgt = h.c + h.a * ia + n * h.r * (1 + THUMB_LIFT)
        tip = pb[s + "_Thumb3"].tail
        swing_axis = (tip - t1.head).cross(tgt - t1.head).normalized()
        full = math.degrees((tip - t1.head).angle(tgt - t1.head))
        angles["Thumb1"] = h.curl(s + "_Thumb1", h.mask([s + "_Thumb%d" % k for k in (1, 2, 3)]), full,
                                  lambda pb_: swing_axis)
        for j in (2, 3):
            bones = ["%s_Thumb%d" % (s, k) for k in range(j, 4)]
            angles["Thumb%d" % j] = h.curl("%s_Thumb%d" % (s, j), h.mask(bones), THUMB_MAX[j], ax)
        X = h.pos()
        dd = h.axis_dist(X)
        dom = np.array(h.allnames)[h.Wall.argmax(1)]
        from collections import Counter
        info[s + "_inside_by_bone"] = dict(Counter(dom[dd < -0.0003]).most_common(6))
        info[s] = {"angles": {k: round(v) for k, v in angles.items()},
                   "cyl_center": [round(x, 4) for x in h.c], "cyl_axis": [round(x, 4) for x in h.a],
                   "radius_mm": round(h.r * 1000, 2),
                   "inside_verts": int((dd < -0.0003).sum()), "deepest_mm": round(float(-dd.min()) * 1000, 2)}
    q = {b.name: b.rotation_quaternion.copy() for b in arm.pose.bones
         if b.name[2:].startswith(("Thumb", "Index", "Mid", "Ring", "Pinky"))}
    _SOLVED[arm.name] = (q, info, {s: (h.c.copy(), h.a.copy(), h.r) for s, h in hands.items()})
    return q, info


def grasp(arm, amount=1.0, sides="LR"):
    """Apply the solved grasp (solving once per armature) at amount 0..1 on top of the pose."""
    if arm.name not in _SOLVED:
        keep = {b.name: (b.rotation_quaternion.copy(), b.location.copy()) for b in arm.pose.bones}
        solve(arm)
        for b in arm.pose.bones:
            b.rotation_quaternion, b.location = keep[b.name]
        PT.upd()
    q = _SOLVED[arm.name][0]
    for name, qq in q.items():
        if name[0] in sides:
            pb = arm.pose.bones[name]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion().slerp(qq, amount)
    PT.upd()


def pose_grasp(arm):
    grasp(arm, 1.0)


def cylinders(arm):
    """Rest-pose cylinders (centre, axis, radius) per hand, armature space."""
    return _SOLVED[arm.name][2]
