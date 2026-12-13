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
  bassinet_idle   150 f (5 s)  A4.G3: awake in the bassinet, hands resting on the belly (sleep-like arms),
                               frog legs, glances, finger fidgets, foot kicks (BI below)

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
import re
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
ROOMS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build"))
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


# ------------------------------------------------------------------ curves (loopable keys)
def mono(keys, t):
    """Monotone cubic Hermite (Fritsch-Carlson) through keys [(t, v)], t in 0..1; zero slope at
    the first and last key (a clip that starts and ends on its keys loops without a kink)."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    xs = [k[0] for k in keys]
    ys = [k[1] for k in keys]
    n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        m[i] = 0.0 if d[i - 1] * d[i] <= 0 else (d[i - 1] + d[i]) / 2
    for i in range(n - 1):
        if d[i] == 0:
            m[i] = m[i + 1] = 0.0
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


def K(*pairs):
    """Loop keys: value 0 at t = 0 and t = 1 added when missing."""
    k = list(pairs)
    if k[0][0] > 0:
        k = [(0.0, 0.0)] + k
    if k[-1][0] < 1:
        k = k + [(1.0, 0.0)]
    return lambda t: mono(k, t % 1.0)


def wave(cycles, phase=0.0):
    """sin wave with a whole number of cycles over the clip (loops)."""
    return lambda t: math.sin(TAU * (cycles * t + phase))


# ------------------------------------------------------------------ room references (A5.PF)
SEAT_SCALE = 0.86  # src/config/character.ts tripo.seatScale: the baby is drawn 0.86 x in the kitchen and tub
REF = {"tray_z": 0.10 / SEAT_SCALE, "tray_hole_x": 0.07 / SEAT_SCALE, "tray_edge_y": -0.085 / SEAT_SCALE,
       "water_z": 0.083 / SEAT_SCALE}


def room_refs(build_dir):
    """Tray top / belly cut-out (room_kitchen.glb: anchor_baby, anchor_tray, ray casts) and the water
    surface (room_bathroom.glb: anchor_baby, tub_water), in baby units from anchor_baby (front = -Y).
    Clears the Blender file; call before importing the baby."""
    k = os.path.join(build_dir, "room_kitchen.glb")
    b = os.path.join(build_dir, "room_bathroom.glb")
    if not (os.path.exists(k) and os.path.exists(b)):
        print("ROOM_REFS missing room GLBs, using defaults")
        return dict(REF)
    out = {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=k)
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    ab = bpy.data.objects["anchor_baby"].matrix_world.translation.copy()
    at = bpy.data.objects["anchor_tray"].matrix_world.translation.copy()

    def down(x, y):
        hit, loc, *_ = sc.ray_cast(dg, Vector((ab.x + x, ab.y + y, ab.z + 0.25)), Vector((0, 0, -1)))
        return loc.z - ab.z if hit and loc.z > ab.z + 0.02 else None

    out["tray_z"] = (at.z - ab.z) / SEAT_SCALE
    out["tray_anchor_y"] = (at.y - ab.y) / SEAT_SCALE
    out["tray_wing_z"] = [round(w / SEAT_SCALE, 4) if w else None for w in (down(0.10, -0.03), down(0.12, 0.0))]
    out["tray_hole_x"] = next(x / 1000 for x in range(0, 200) if down(x / 1000, -0.03) is not None) / SEAT_SCALE
    out["tray_edge_y"] = -next(y / 1000 for y in range(0, 200) if down(0.0, -y / 1000) is not None) / SEAT_SCALE
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=b)
    ab = bpy.data.objects["anchor_baby"].matrix_world.translation.copy()
    wt = bpy.data.objects["tub_water"]
    out["water_z"] = (max((wt.matrix_world @ Vector(c)).z for c in wt.bound_box) - ab.z) / SEAT_SCALE
    bpy.ops.wm.read_factory_settings(use_empty=True)
    out = {kk: (round(v, 4) if isinstance(v, float) else v) for kk, v in out.items()}
    print("ROOM_REFS", json.dumps(out))
    return out


# ------------------------------------------------------------------ A5.M1: smooth IK and flip repair
REACH_KNEE, REACH_MAX = 0.93, 0.985


def soft_reach(d0, ab):
    """Shoulder-to-wrist distance the two-bone IK solves for: d0 up to REACH_KNEE of the arm length, then
    eased (tanh) toward REACH_MAX. The old hard clamp at REACH_MAX made the elbow angle jump when a target
    went in and out of reach (the baby's arm is 74 mm long: near full extension 1 mm of target moved the
    elbow ~9 deg, highchair_idle flicked the left forearm 22 deg in one frame, 5 times a loop)."""
    k, m = ab * REACH_KNEE, ab * REACH_MAX
    if d0 <= k:
        return d0
    return k + (m - k) * math.tanh((d0 - k) / (m - k))


def sph_lerp(S, P0, P1, w):
    """Point between P0 and P1 seen from S: direction slerped, distance lerped (a target moved this way keeps
    its distance from the shoulder instead of cutting past it)."""
    v0, v1 = P0 - S, P1 - S
    l0, l1 = v0.length, v1.length
    if l0 < 1e-6 or l1 < 1e-6:
        return P0.lerp(P1, w)
    d = v0.normalized().slerp(v1.normalized(), w, v0.normalized().lerp(v1.normalized(), w))
    if d.length < 1e-6:
        return P0.lerp(P1, w)
    return S + d.normalized() * (l0 + (l1 - l0) * w)


def hinge_pole(S, E, W, dn):
    """A5.M1 fixed pole of the two-bone arm IK: the side the elbow goes to (unit, normal to the shoulder ->
    target line dn). The pole is the elbow side of the pose being solved, P = (wrist - shoulder) x h with
    h = upper arm x forearm (its hinge axis), held fixed while the target moves and only projected normal
    to dn. The old rule (the current elbow's offset from the target line) is near zero for the nearly straight
    lying arms (20 deg bend): when the target crossed that line the elbow went to the other side and the upper
    arm turned 165 deg in one frame (react_yawn_lie, react_refuse_lie, wake_up ...). A pole from the hinge alone
    (dn x h) fails the other way, when the target lies along h (lying palms to the chest). Where the target
    lies along P the hinge rule takes over. For a target on the wrist all rules give the same pole."""
    h = (E - S).cross(W - E)
    d0 = W - S
    if h.length > 1e-9 and d0.length > 1e-6:
        h = h.normalized()
        P = d0.normalized().cross(h)
        pf = P - dn * P.dot(dn)
        ph = dn.cross(h)
        ph = ph - dn * ph.dot(dn)
        if ph.dot(P) < 0:
            ph = -ph
        k = max(0.0, 0.35 - pf.length) / 0.35
        v = pf + ph * k
        if v.length > 1e-6:
            return v.normalized()
    perp = (E - S) - dn * (E - S).dot(dn)
    return perp.normalized() if perp.length > 1e-6 else V(0, 0, -1)


FLIP_DEG = 25.0  # a bone turning more than this in one 1/30 s frame is a solver flip, not motion
FLIP_GROUPS = {
    "L_arm": ("L_Clavicle", "L_Upperarm", "L_Forearm", "L_Hand"),
    "R_arm": ("R_Clavicle", "R_Upperarm", "R_Forearm", "R_Hand"),
    "L_leg": ("L_Thigh", "L_Calf", "L_Foot", "L_ToeBase"),
    "R_leg": ("R_Thigh", "R_Calf", "R_Foot", "R_ToeBase"),
    "head": ("Head",),
    "torso": ("Waist", "Spine01", "Spine02"),
}


def flip_repair(poses, thr=FLIP_DEG, span_max=15):
    """Safety net run on every baked take (list of {bone: (q, loc)} per 30 fps frame) before export:
    quaternions are kept in one hemisphere frame to frame, then any bone of a chain (FLIP_GROUPS) that turns
    more than thr deg in one frame is re-solved from the adjacent good poses: a jump that comes back within
    span_max frames (a flip and its return) has the frames between replaced by the slerp of the two good
    poses around it; a lone jump is spread over the frames around it (smootherstep). The whole chain is
    re-solved together so the hand path stays one motion. Returns the list of repairs (empty when the take
    was clean; the IK fixes of A5.M1 aim at that)."""
    n = len(poses)
    if n < 3:
        return []
    bones = list(poses[0])
    for b in bones:
        for i in range(1, n):
            q, loc = poses[i][b]
            if q.dot(poses[i - 1][b][0]) < 0:
                q = q.copy()
                q.negate()
                poses[i][b] = (q, loc)
    ang = lambda b, i, j: math.degrees(poses[i][b][0].rotation_difference(poses[j][b][0]).angle)
    fixes = []

    def blend(chain, i0, i1, ease=False):
        for i in range(i0 + 1, i1):
            u = (i - i0) / (i1 - i0)
            if ease:
                u = u * u * u * (u * (6 * u - 15) + 10)
            for b in chain:
                qa, qb = poses[i0][b][0], poses[i1][b][0]
                poses[i][b] = (qa.slerp(qb, u), poses[i][b][1])

    for _ in range(4):
        found = False
        for g, chain in FLIP_GROUPS.items():
            chain = [b for b in chain if b in poses[0]]
            stp = [0.0] + [max(ang(b, i - 1, i) for b in chain) for i in range(1, n)]
            # a flip is a step far larger than the motion next to it; fast but steady motion (a kick) is not one
            jumps = [i for i in range(1, n) if stp[i] > thr and
                     stp[i] > 2.5 * max(stp[i - 1] if i > 1 else 0.0, stp[i + 1] if i + 1 < n else 0.0)]
            if not jumps:
                continue
            found = True
            used = set()
            for j in jumps:
                if j in used:
                    continue
                pair = None
                for j2 in jumps:
                    if j < j2 <= j + span_max and j2 not in used and \
                            max(ang(b, j - 1, j2) for b in chain) <= thr * (j2 - j + 1) * 0.5:
                        pair = j2
                        break
                if pair is not None:
                    blend(chain, j - 1, pair)
                    used.update((j, pair))
                    fixes.append((g, j - 1, pair, "pair"))
                else:
                    step = max(ang(b, j - 1, j) for b in chain)
                    k = int(math.ceil(step / (thr * 0.5)))
                    i0, i1 = max(0, j - 1 - k), min(n - 1, j + k)
                    blend(chain, i0, i1, ease=True)
                    used.add(j)
                    fixes.append((g, i0, i1, "spread"))
        if not found:
            break
    return fixes


SPEED_CAPS = {"L_arm": 12.0, "R_arm": 12.0, "head": 7.0}  # deg per 1/30 s frame: 360 deg/s arms, 210 deg/s head
CALM_CAP = 3.6  # deg per frame (108 deg/s), every chain: base idles and all their _b/_c/_d variants


def speed_caps(name):
    # A5.M1 acceptance: every idle loop (base and variants, the gestures in them included) under 120 deg/s
    if name in CLIPS or re.search(r"_idle(_[a-z])?$", name):
        return {g: CALM_CAP for g in FLIP_GROUPS}
    return dict(SPEED_CAPS)


def speed_limit(poses, caps, iters=None):
    """A5.M1: after flip_repair, a chain still turning faster than its cap (deg per frame; SPEED_CAPS) is eased
    where it does: the frames on both sides of a too-fast step are pulled half way toward the slerp of their
    neighbours (local Laplacian smoothing of the whole chain), repeated until every step is under the cap.
    Only the over-fast stretches move (the first / last frame never: they meet the base clip); returns per
    chain the passes used and the largest pose change (deg) it made."""
    n = len(poses)
    rep = {}
    if n < 3:
        return rep
    if iters is None:
        # a calm cap spreads a whole gesture (a slap, a splash) over more frames: diffusion needs more passes
        iters = 400 if caps and max(caps.values()) <= CALM_CAP else 80
    orig = [{b: st[b][0].copy() for b in st} for st in poses]
    ang = lambda b, i, j: math.degrees(poses[i][b][0].rotation_difference(poses[j][b][0]).angle)
    for g, cap in caps.items():
        chain = [b for b in FLIP_GROUPS[g] if b in poses[0]]
        it = 0
        for it in range(iters):
            over = [i for i in range(1, n) if max(ang(b, i - 1, i) for b in chain) > cap]
            if not over:
                break
            idx = sorted({k for i in over for k in (i - 1, i) if 0 < k < n - 1})
            new = {}
            for i in idx:
                for b in chain:
                    a_, c_ = poses[i - 1][b][0], poses[i + 1][b][0]
                    mid = a_.slerp(c_, 0.5)
                    q = poses[i][b][0]
                    if q.dot(mid) < 0:
                        mid = -mid
                    new[(i, b)] = q.slerp(mid, 0.5)
            for (i, b), q in new.items():
                poses[i][b] = (q, poses[i][b][1])
        dev = max((math.degrees(orig[i][b].rotation_difference(poses[i][b][0]).angle) for i in range(n) for b in chain), default=0.0)
        if it or dev > 0.01:
            rep[g] = {"passes": it + 1, "max_change_deg": round(dev, 1)}
    return rep


def smooth_track(rec, N, sigma=2.0):
    """rec {frame: wrist target (Vector)} of one loop (frames 0..N-1) -> function f -> target: circular
    Gaussian smoothing (sigma frames), evaluated with a periodic Catmull-Rom spline at fractional frames."""
    fr = sorted(rec)
    pts = [rec[f] for f in fr]
    M = len(pts)
    r = int(math.ceil(3 * sigma))
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    sw = sum(w)
    sm = [sum((pts[(i + k) % M] * w[k + r] for k in range(-r, r + 1)), Vector()) / sw for i in range(M)]

    def at(f):
        x = (f % N) * M / N
        i = int(math.floor(x))
        u = x - i
        p0, p1, p2, p3 = sm[(i - 1) % M], sm[i % M], sm[(i + 1) % M], sm[(i + 2) % M]
        return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u)
    return at


# ------------------------------------------------------------------ arm contact solver (A5.PF)
ARM = ("Upperarm", "Forearm", "Hand")


def chain_keep(arm, s):
    return {n: arm.pose.bones[s + "_" + n].rotation_quaternion.copy() for n in ARM}


def chain_set(arm, s, keep):
    for n, q in keep.items():
        arm.pose.bones[s + "_" + n].rotation_quaternion = q
    PT.upd()


def _frame3(x, y, fallback):
    x = x.normalized()
    z = x.cross(y)
    if z.length < 1e-6:
        z = x.cross(fallback)
    z.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def ik_arm(arm, s, T, pole_add=None):
    """Wrist (Hand head) to T; the elbow stays a hinge bending to the side it bends to now (plus
    pole_add). Returns how far (mm) T was out of reach."""
    up, fo, ha = P(arm, s + "_Upperarm"), P(arm, s + "_Forearm"), P(arm, s + "_Hand")
    S, E, W = up.head.copy(), fo.head.copy(), ha.head.copy()
    a, b = (E - S).length, (W - E).length
    D = T - S
    d0 = D.length
    d = soft_reach(max(d0, abs(a - b) + 0.002), a + b)
    dn = D.normalized()
    pn = hinge_pole(S, E, W, dn)
    if pole_add is not None and pole_add.length > 1e-6:
        pn = pn + pole_add
        pn = (pn - dn * pn.dot(dn)).normalized()
    c = max(-1.0, min(1.0, (a * a + d * d - b * b) / (2 * a * d)))
    E2 = S + dn * (a * c) + pn * (a * math.sqrt(1 - c * c))
    T2 = S + dn * d
    M1 = _frame3(E - S, W - S, pn)
    M2 = _frame3(E2 - S, T2 - S, pn)
    pb_m = Matrix.Translation(S) @ (M2 @ M1.transposed()).to_4x4() @ Matrix.Translation(-S)
    up.matrix = pb_m @ up.matrix
    PT.upd()
    E_, W_ = fo.head.copy(), ha.head.copy()
    PT.aim_vec(fo, W_ - E_, T2 - E_)
    return max(0.0, d0 - (a + b) * 0.985) * 1000


def elbow_deg(arm, s):
    """Elbow flexion (0 = straight arm)."""
    up, fo = P(arm, s + "_Upperarm"), P(arm, s + "_Forearm")
    return math.degrees((up.tail - up.head).angle(fo.tail - fo.head))


def elbow_add(arm, s, deg):
    """Bend (+) or open (-) the elbow about its own hinge, kept within 3..150 deg."""
    if not deg:
        return
    up, fo = P(arm, s + "_Upperarm"), P(arm, s + "_Forearm")
    u = (up.tail - up.head).normalized()
    f = (fo.tail - fo.head).normalized()
    ax = u.cross(f)
    if ax.length < 0.05:
        ax = u.cross(F_ax()) * PT.side_sign(s)
    cur = math.degrees(u.angle(f))
    deg = max(3.0 - cur, min(150.0 - cur, deg))
    PT.rot_about(fo, ax.normalized(), deg)


def orient_hand(arm, s, d=None, n=None, split=0.5, wmax=45.0, amount=1.0):
    """Hand bone toward d (wrist bend capped at wmax deg off the forearm), palm normal toward n
    (roll shared by forearm and hand)."""
    fb, hb = P(arm, s + "_Forearm"), P(arm, s + "_Hand")
    for _ in range(2):
        if n is not None:
            roll_palm(arm, s, n, split, amount)
        if d is not None:
            fd = (fb.tail - fb.head).normalized()
            want = Vector(d).normalized()
            ang = fd.angle(want)
            if ang > math.radians(wmax):
                want = fd.slerp(want, math.radians(wmax) / ang)
            PT.aim(hb, want)


class Sub:
    """Fast linear-blend skinning of a vertex subset (pre-placement armature space)."""

    def __init__(self, ctx, idx):
        self.idx = np.asarray(idx)
        W = ctx.W[self.idx]
        cols = np.nonzero(W.sum(0) > 0)[0]
        Wc = W[:, cols]
        self.W = Wc / np.maximum(Wc.sum(1, keepdims=True), 1e-12)
        self.h = np.c_[ctx.rest[self.idx], np.ones(len(self.idx))]
        self.names = [ctx.names[c] for c in cols]

    def posed(self, arm):
        M = SK.bone_mats(arm, self.names)
        per = np.einsum("bij,vj->vbi", M[:, :3, :], self.h)
        return np.einsum("vb,vbi->vi", self.W, per)


HANDB = ("Hand", "Thumb", "Index", "Mid", "Ring", "Pinky")


class Body:
    """Skin pieces for the solver: each hand + forearm, and the guard surface (trunk, thighs, shins)
    that hands and forearms must stay outside of."""

    def __init__(self, ctx):
        dom = ctx.dom
        hand = np.array([d[2:].startswith(HANDB) for d in dom])
        self.limb = {}
        for s in "LR":
            side = np.array([d.startswith(s + "_") for d in dom])
            hv = np.nonzero(hand & side)[0]
            fv = np.nonzero(dom == s + "_Forearm")[0]
            self.limb[s] = (Sub(ctx, np.r_[hv, fv]), len(hv))
        guard = ctx.grp["torso"] | ctx.grp["pelvis"] | np.isin(
            dom, ["L_Clavicle", "R_Clavicle", "L_Thigh", "R_Thigh", "L_Calf", "R_Calf"])
        tt = ctx.tris[guard[ctx.tris].all(1)]
        vid = np.unique(tt)
        remap = np.full(len(dom), -1)
        remap[vid] = np.arange(len(vid))
        self.trunk = Sub(ctx, vid)
        self.ttris = [tuple(int(i) for i in t) for t in remap[tt]]
        self.stamp, self.tree = None, None

    def trunk_tree(self, arm, stamp):
        if stamp is None or stamp != self.stamp or self.tree is None:
            X = self.trunk.posed(arm)
            self.tree = BVHTree.FromPolygons([tuple(p) for p in X], self.ttris)
            self.stamp = stamp
        return self.tree


DEEP = 0.012


def sd_tree(tree, X, step=2):
    """Smallest signed distance (m) of the points to the surface (< 0 = inside), the outward normal
    there and the point."""
    best = (9.0, Vector((0, 0, 1)), None)
    for p in X[::step]:
        q = Vector(p)
        loc, n, _, d = tree.find_nearest(q)
        if loc is None:
            continue
        # the guard surface is open (neck, arm and leg holes): a far point whose nearest triangle sits on a
        # hole rim can read as inside, so only points within DEEP count as inside
        sd = d if ((q - loc).dot(n) >= 0 or d > DEEP) else -d
        if sd < best[0]:
            best = (sd, n.copy(), q)
    return best


def body_of(ctx):
    if not hasattr(ctx, "_body"):
        ctx._body = Body(ctx)
    return ctx._body


def mirror(v, s):
    return Vector((v[0] * PT.side_sign(s), v[1], v[2]))


def solve_arm(arm, s, A, cache, stamp=None, T_off=None):
    """Two-bone IK of one arm to a wrist target given in the placed clip frame (x for the left
    arm, mirrored for the right), hand aimed (d) and palm turned (n), then the target nudged along
    the surface normal until the hand / forearm skin rests on A["surf"] (("plane", z) in the placed
    frame or "trunk") within A["band"] (m), never inside the trunk / thighs.
    Returns {sd_mm, guard_mm, short_mm, it}."""
    ctx = cache["ctx"]
    B = body_of(ctx)
    G = cache.get("G") or Matrix.Identity(4)
    Gi, R = G.inverted(), G.to_3x3()
    Ri = R.inverted()
    if A.get("pre"):
        pre = A["pre"]
        arm_chain(arm, s, None, pre.get("upper"), pre.get("fore"), pre.get("hand"))
    T = Gi @ mirror(A["T"], s)
    if T_off is not None:
        T = T + Ri @ mirror(T_off, s)
    tree = B.trunk_tree(arm, stamp)
    d = Ri @ mirror(A["d"], s) if A.get("d") else None
    n = A.get("n")
    if n == "surf":
        loc, nn, _, _ = tree.find_nearest(T)
        n = -nn
    elif n is not None:
        n = Ri @ mirror(n, s)
    pole = Ri @ mirror(A["pole"], s) if A.get("pole") else None
    surf = A.get("surf")
    lo, hi = A.get("band", (0.0002, 0.0025))
    goal = A.get("gap", (lo + hi) / 2)
    keep = chain_keep(arm, s)
    sub, nh = B.limb[s]
    Rn, tn = np.array(R), np.array(G.translation)
    info = {}
    for it in range(A.get("iters", 14)):
        chain_set(arm, s, keep)
        short = ik_arm(arm, s, T, pole)
        orient_hand(arm, s, d, n, A.get("split", 0.5), A.get("wmax", 45.0), A.get("roll", 1.0))
        X = sub.posed(arm)
        gsd, gn, _ = sd_tree(tree, X)
        sd, sn = None, None
        if surf == "trunk":
            sd, sn = gsd, gn
        elif surf:
            z = (X @ Rn.T + tn)[:, 2] - surf[1]
            sd, sn = float(z.min()), Ri @ Vector((0, 0, 1))
        info = {"sd_mm": round(sd * 1000, 2) if sd is not None else None, "guard_mm": round(gsd * 1000, 2),
                "short_mm": round(short, 1), "it": it}
        if surf != "trunk" and gsd < 0.0003:
            T = T + gn * (0.0008 - gsd)
            continue
        if surf and (sd < lo or sd > hi):
            if short > 0.5 and sd > hi:
                if not A.get("fit"):
                    break  # out of reach: nothing more to gain
                # A7.G "fit" (shorter arms, girl-v1): pull the target back into reach along the shoulder line,
                # the next pass presses it onto the surface again; the alternation settles on the reachable
                # point nearest the surface (use with "iters" ~30)
                S = P(arm, s + "_Upperarm").head
                v = T - S
                T = S + v * max(0.3, (v.length - short / 1000.0 - 0.002) / v.length)
                continue
            T = T + sn * (goal - sd)
            continue
        break
    cache.setdefault("solve", {})[s] = info
    cache.setdefault("T_last", {})[s] = T.copy()
    return info


def guard_arm(arm, s, cache, plane=None, stamp=None, lo=0.0002, deep=-0.0015):
    """Push a hand / forearm that a gesture moved into the trunk / thighs (or below the plane z in
    the placed frame) back out by moving the wrist (IK, the hand keeps its orientation relative to
    the forearm)."""
    ctx = cache["ctx"]
    B = body_of(ctx)
    G = cache.get("G") or Matrix.Identity(4)
    R = G.to_3x3()
    Ri = R.inverted()
    Rn, tn = np.array(R), np.array(G.translation)
    tree = B.trunk_tree(arm, stamp)
    sub, nh = B.limb[s]
    pb = arm.pose.bones
    moved = 0.0
    for it in range(6):
        X = sub.posed(arm)
        gsd, gn, _ = sd_tree(tree, X, step=3)
        push = None
        if gsd < deep:  # only a real crossing (the resting forearm may graze the round belly)
            push = gn * (0.0008 - gsd)
        if plane is not None:
            z = float(((X @ Rn.T + tn)[:, 2] - plane).min())
            if z < lo:
                v = Ri @ Vector((0, 0, 1)) * (lo + 0.0004 - z)
                push = v if push is None else push + v
        if push is None:
            break
        ik_arm(arm, s, pb[s + "_Hand"].head + push)  # the hand rides on the forearm (child bone)
        moved += push.length
    return round(moved * 1000, 2)


# ------------------------------------------------------------------ poses
def lean(arm, deg, head_back=0.7):
    """Spine flexion forward (+) shared by Spine01 / Spine02, the head gives back head_back of it."""
    PT.rot_about(P(arm, "Spine01"), L_ax(), deg * 0.5)
    PT.rot_about(P(arm, "Spine02"), L_ax(), deg * 0.5)
    PT.rot_about(P(arm, "Head"), L_ax(), -deg * head_back)


def head_move(arm, yaw=0.0, nod=0.0, tilt=0.0):
    """yaw + = looks to the baby's left, nod + = looks down (toward the chest), tilt + = ear to the
    left shoulder."""
    hd = P(arm, "Head")
    if yaw:
        PT.rot_about(hd, U_ax(), yaw)
    if nod:
        PT.rot_about(hd, L_ax(), nod)
    if tilt:
        PT.rot_about(hd, F_ax(), -tilt)


def fingers_lr(arm, base, t, amp=0.08, cycles=2, lag=0.3):
    """Relaxed fingers, a slow open / close that the right hand does lag (part of a cycle) later."""
    for s in "LR":
        ph = 0.0 if s == "L" else lag
        GR.grasp(arm, max(0.0, base + amp * math.sin(TAU * (cycles * t + ph))), sides=s)


# standing: arms hang at the sides, the round belly keeps them a little off the body (abducted), the
# elbows soft (~15 deg), hands beside the hips, palms toward the body, shoulders down
ST = dict(N=180, clav_drop=5.0, upper=(0.05, 0.5, -0.87), fore=(0.24, 0.36, -0.9), hand=(0.22, 0.24, -0.94),
          palm=(0.15, -1.0, 0.0), split=0.4, fingers=0.4, breath=(2.6, 1.2, 1.3), breaths=4,
          sway_mm=4.0, sway_tilt=1.8, arm_swing=4.0, arm_lag=0.07, el_wave=5.0)
ST_HEAD = dict(yaw=K((0.1, 0), (0.22, 11), (0.38, 10), (0.5, 0), (0.64, -7), (0.76, -8), (0.88, 0)),
               nod=K((0.1, 0), (0.24, 3), (0.4, -2), (0.62, 2), (0.85, 0)),
               tilt=K((0.12, 0), (0.28, 4), (0.45, 1), (0.66, -3), (0.86, 0)))


def stand_neutral(arm):
    PT.clear(arm)
    fingers(arm, ST["fingers"])
    for s in "LR":
        sg = PT.side_sign(s)
        PT.rot_about(P(arm, s + "_Clavicle"), F_ax(), -ST["clav_drop"] * sg)
        arm_chain(arm, s, None, ST["upper"], ST["fore"], ST["hand"])
        roll_palm(arm, s, V(ST["palm"][0], ST["palm"][1] * sg, ST["palm"][2]), ST["split"])


def stand_frame(arm, f, cache, N=None):
    N = N or ST["N"]
    t = f / N
    stand_neutral(arm)
    fingers_lr(arm, ST["fingers"], t, 0.07, 2, 0.35)
    br = 0.5 - 0.5 * math.cos(TAU * ST["breaths"] * t)
    sw = math.sin(TAU * t)  # one weight shift left / right per clip
    for s in "LR":
        sg = PT.side_sign(s)
        lag = 0.0 if s == "L" else ST["arm_lag"]  # the right arm follows ~0.4 s later
        sws = math.sin(TAU * (t - lag))
        PT.rot_about(P(arm, s + "_Upperarm"), L_ax(), ST["arm_swing"] * sws * sg * 0.5)
        PT.rot_about(P(arm, s + "_Upperarm"), F_ax(), -ST["arm_swing"] * 0.4 * br * sg)
        elbow_add(arm, s, ST["el_wave"] * (0.5 + 0.5 * math.sin(TAU * (2 * t + (0.15 if s == "L" else 0.45)))))
    breathe(arm, br, *ST["breath"])
    head_move(arm, ST_HEAD["yaw"](t), ST_HEAD["nod"](t), ST_HEAD["tilt"](t))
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




def stamp_of(cache, f, tag):
    return (id(cache), tag, round(float(f), 4))


def ride(arm, s, A, cache, f, tag, off=(0.0, 0.0, 0.0)):
    if A.get("stick") and s in cache.get("stick", {}):
        return ride_stick(arm, s, A, cache, f, off)
    track = cache.get("T_track", {}).get((tag, s))
    if track is not None:
        return ride_track(arm, s, A, cache, track(f))
    info = solve_arm(arm, s, A, cache, stamp=stamp_of(cache, f, tag), T_off=off)
    if cache.get("T_rec") is not None:
        cache["T_rec"].setdefault((tag, s), {})[float(f)] = cache["T_last"][s].copy()
    return info


# A5.M1: the surface solve of solve_arm (nudge loop, out-of-reach break) lands on a slightly different wrist
# target from one frame to the next; near full reach that was a 22 deg forearm flick (highchair_idle, 5 per
# loop). Seated clips (TRACK_CLIPS) now solve every frame once in setup_clip (T_rec), smooth the wrist
# targets over the loop (smooth_track) and each frame only runs the IK + hand orientation to that target.
TRACK_CLIPS = ("highchair_idle", "tub_idle")


def ride_track(arm, s, A, cache, T):
    G = cache.get("G") or Matrix.Identity(4)
    Ri = G.to_3x3().inverted()
    d = Ri @ mirror(A["d"], s) if A.get("d") else None
    n = A.get("n")
    if n is not None and n != "surf":
        n = Ri @ mirror(n, s)
    elif n == "surf":
        n = None
    pole = Ri @ mirror(A["pole"], s) if A.get("pole") else None
    if A.get("pre"):
        pre = A["pre"]
        arm_chain(arm, s, None, pre.get("upper"), pre.get("fore"), pre.get("hand"))
    short = ik_arm(arm, s, T, pole)
    orient_hand(arm, s, d, n, A.get("split", 0.5), A.get("wmax", 45.0), A.get("roll", 1.0))
    info = {"short_mm": round(short, 1), "track": True}
    cache.setdefault("solve", {})[s] = info
    return info


# A4.G3: hands resting on the body ("stick" arms). The surface solve of solve_arm, run on every frame, lands
# a few mm apart from one frame to the next (its nudge loop stops anywhere inside the band as the breathing
# chest moves), so a resting hand trembled (up to 8 mm / frame in sleep_idle). A stick arm is solved once on
# the clip's neutral pose (setup_clip); the wrist is kept in the Spine02 frame (it rides on the breaths) and
# each frame only runs the two-bone IK to it (+ the slide offset), the hand orientation and the guard.
def stick_setup(ctx, name, cache):
    C = LIE_CFG[name]
    A = C["arm"]
    arm = ctx.arm
    cache["stick"], cache["stick_off"] = {}, {}
    for s in "LR":
        off = tuple(C["offR"]) if s == "R" else (0.0, 0.0, 0.0)
        solve_arm(arm, s, A, cache, stamp=("stick", id(cache), s), T_off=off)
        sp = arm.pose.bones["Spine02"].matrix
        cache["stick"][s] = sp.inverted() @ arm.pose.bones[s + "_Hand"].head
        cache["stick_off"][s] = Vector(off)


def ride_stick(arm, s, A, cache, f, off):
    G = cache.get("G") or Matrix.Identity(4)
    Ri = G.to_3x3().inverted()
    sp = arm.pose.bones["Spine02"].matrix
    T = sp @ cache["stick"][s] + Ri @ mirror(Vector(off) - cache["stick_off"][s], s)
    d = Ri @ mirror(A["d"], s) if A.get("d") else None
    n = Ri @ mirror(A["n"], s) if A.get("n") else None
    pole = Ri @ mirror(A["pole"], s) if A.get("pole") else None
    short = ik_arm(arm, s, T, pole)
    orient_hand(arm, s, d, n, A.get("split", 0.5), A.get("wmax", 45.0), A.get("roll", 1.0))
    mv = guard_arm(arm, s, cache, stamp=stamp_of(cache, f, "stick"))
    info = {"short_mm": round(short, 1), "guard_mm": mv}
    cache.setdefault("solve", {})[s] = info
    return info


def done(arm, cache):
    if "G" in cache and not cache.get("noplace"):
        place(arm, cache["G"])


# high chair: sits upright, leans a little toward the tray, both hands rest on the tray (palms down on
# the tray wings beside the belly: the arms are too short for the tray front), they slide on it
HC = dict(N=150, hip=90.0, abduct=6.0, ext=4.0, knee=88.0, foot=8.0, recline=10.0, upright=0.6, lean=0.0,
          fingers=0.3, breath=(2.0, 1.0, 1.0), breaths=4, rock=0.8,
          arm=dict(pre=dict(upper=(0.25, 0.65, -0.7), fore=(0.75, 0.4, -0.5), hand=(0.85, 0.2, -0.5)),
                   T=(0.106, -0.03, 0.13), d=(-0.3, -1.0, -0.35), n=None, pole=(0.6, 0.3, 0.0), split=0.5,
                   surf=("plane", REF["tray_z"]), band=(0.0002, 0.0025)))
HC_MOVE = dict(Ly=K((0.12, 0), (0.26, -0.008), (0.42, -0.006), (0.56, 0)),
               Ry=K((0.4, 0), (0.54, -0.007), (0.7, -0.008), (0.84, 0)),
               Lx=K((0.6, 0), (0.72, 0.006), (0.86, 0)), Rx=K((0.1, 0), (0.22, 0.005), (0.34, 0)),
               yaw=K((0.08, 0), (0.2, -9), (0.36, -8), (0.48, 0), (0.6, 7), (0.74, 8), (0.86, 0)),
               nod=K((0.1, 0), (0.22, 5), (0.4, 3), (0.62, 6), (0.86, 0)),
               tilt=K((0.15, 0), (0.3, -3), (0.5, 0), (0.7, 3), (0.9, 0)))


def recline(arm, C):
    """Seated: the pelvis tips back C["recline"] deg (the thighs keep their world angle, so the
    hip flexes less), the chest and head give back C["upright"] of it (upright look)."""
    r = C["recline"]
    PT.rot_about(P(arm, "Pelvis"), L_ax(), -r)
    PT.rot_about(P(arm, "Spine02"), L_ax(), r * C["upright"] * 0.6)
    PT.rot_about(P(arm, "Head"), L_ax(), r * C["upright"] * 0.4)


def seat_neutral(arm, C):
    PT.clear(arm)
    for s in "LR":
        leg(arm, s, C["hip"] - C["recline"], C["abduct"], C["ext"], C["knee"], C["foot"])
    recline(arm, C)
    if C.get("lean"):
        lean(arm, C["lean"])
    fingers(arm, C["fingers"])
    for s in "LR":
        pre = C["arm"]["pre"]
        arm_chain(arm, s, None, pre["upper"], pre["fore"], pre["hand"])


def highchair_neutral(arm):
    seat_neutral(arm, HC)


def highchair_frame(arm, f, cache, N=None):
    N = N or HC["N"]
    t = f / N
    highchair_neutral(arm)
    fingers_lr(arm, HC["fingers"], t, 0.12, 3, 0.4)
    br = 0.5 - 0.5 * math.cos(TAU * HC["breaths"] * t)
    breathe(arm, br, *HC["breath"])
    lean(arm, HC["rock"] * math.sin(TAU * t), 0.8)
    head_move(arm, HC_MOVE["yaw"](t), HC_MOVE["nod"](t), HC_MOVE["tilt"](t))
    for s in "LR":
        ride(arm, s, HC["arm"], cache, f, "hc", (HC_MOVE[s + "x"](t), HC_MOVE[s + "y"](t), 0.0))
    done(arm, cache)


# tub: sits in the water leaning back a little, arms hang at the sides with soft elbows, the hands
# rest in the water surface beside the hips and paddle (slide) on it in turn
TB = dict(N=120, hip=75.0, abduct=9.0, ext=10.0, knee=25.0, foot=-8.0, recline=20.0, upright=0.6, lean=0.0,
          fingers=0.2, breath=(2.0, 1.0, 1.0), breaths=3, paddle=0.012, dip=6.0,
          arm=dict(pre=dict(upper=(0.2, 0.6, -0.5), fore=(0.6, 0.3, -0.4), hand=(0.6, 0.24, -0.48)),
                   T=(0.13, -0.03, 0.12), d=(0.2, -0.4, -0.9), n=None, split=0.5, wmax=40.0,
                   surf=("plane", REF["water_z"]), band=(-0.004, 0.003), gap=-0.001))
TB_MOVE = dict(yaw=K((0.1, 0), (0.25, 8), (0.42, 7), (0.55, 0), (0.7, -6), (0.85, 0)),
               nod=K((0.15, 0), (0.3, 4), (0.5, 2), (0.7, 4), (0.9, 0)),
               sway=wave(1, 0.1))


def tub_neutral(arm):
    seat_neutral(arm, TB)


def tub_frame(arm, f, cache, N=None):
    N = N or TB["N"]
    t = f / N
    tub_neutral(arm)
    fingers_lr(arm, TB["fingers"], t, 0.1, 2, 0.15)
    br = 0.5 - 0.5 * math.cos(TAU * TB["breaths"] * t)
    breathe(arm, br, *TB["breath"])
    for nm, w in (("Spine01", 0.45), ("Spine02", 0.55)):
        PT.rot_about(P(arm, nm), F_ax(), 1.5 * TB_MOVE["sway"](t) * w)
    head_move(arm, TB_MOVE["yaw"](t), TB_MOVE["nod"](t), -1.5 * TB_MOVE["sway"](t))
    # two paddles per clip: the trunk tips forward (dip) so the hands reach into the water, the right
    # hand ~0.5 s behind the left
    dip = 0.5 - 0.5 * math.cos(TAU * 2 * t)
    lean(arm, TB["dip"] * dip, 0.8)
    for s in "LR":
        ph = 0.0 if s == "L" else 0.12
        y = TB["paddle"] * math.sin(TAU * (2 * t - ph))
        ride(arm, s, TB["arm"], cache, f, "tb", (0.0, y, 0.0))
    done(arm, cache)


# lying awake (changing table, bassinet with the lamp on): frog legs, arms fall out to the sides and
# down onto the mattress (the shoulders sit ~85 mm above it on this round body, so the hand and the
# end of the forearm reach it, not the upper arm), slow kicks in turn, glances
LI = dict(N=150, hip=50.0, abduct=12.0, ext=8.0, knee=60.0, foot=5.0, fingers=0.45, head_flex=6.0, head_turn=0.0,
          head_tilt=0.0, belly=2.8, clav=0.6, breaths=4, retract=15.0, kick=4.5, kick_lag=0.08,
          arm=dict(pre=dict(upper=(-0.3, 0.88, -0.38), fore=(-0.4, 0.78, -0.45), hand=(-0.6, 0.68, -0.45)),
                   T=(0.14, 0.04, 0.03), d=(0.2, -0.3, -0.93), n=None, split=0.5, wmax=75.0,
                   surf=("plane", 0.0), band=(0.0002, 0.0025)),
          offR=(0.0, -0.01, 0.0),
          yaw=K((0.1, 0), (0.24, 14), (0.4, 12), (0.52, 0), (0.66, -10), (0.8, -11), (0.9, 0)),
          nod=K((0.2, 0), (0.35, 4), (0.6, 2), (0.8, 0)),
          slide=dict(Ly=K((0.3, 0), (0.42, 0.007), (0.55, 0)), Ry=K((0.62, 0), (0.74, 0.008), (0.88, 0))))
# asleep: looser frog legs, head turned to one side, both hands laid on the chest / belly (palms down,
# forearms on the body), slow deep belly breaths the hands ride on
SL = dict(LI, hip=40.0, abduct=16.0, ext=10.0, knee=50.0, foot=10.0, fingers=0.35, head_turn=22.0, head_tilt=6.0,
          belly=3.4, clav=0.4, breaths=3, retract=0.0, kick=1.2, kick_lag=0.1,
          arm=dict(pre=dict(upper=(0.433, 0.660, 0.065), fore=(0.290, -1.031, -0.506), hand=(0.169, -0.785, -0.422)),
                   T=(0.046, 0.003, 0.142), d=(-0.5, -0.8, -0.2), n=(0, 0, -1), surf="trunk", pole=(0.308, 0.373, 0.342),
                   split=0.62, roll=0.31, wmax=18.6, band=(0.0002, 0.0025), stick=True),
          offR=(0.0, -0.012, 0.0),
          yaw=K((0.3, 0), (0.5, 1.5), (0.7, 0)), nod=K((0.2, 0), (0.5, 1.0), (0.8, 0)),
          slide=dict(Ly=K((0.5, 0), (0.6, 0.002), (0.7, 0)), Ry=K((0.2, 0), (0.3, 0.002), (0.4, 0))))


# A4.G3: awake in the bassinet (lamp on): not the changing-table splay of lie_idle but the sleep pose's
# arms (both hands up on the chest under the chin, higher than asleep), softly frog-bent legs,
# head straight up and glancing around, quicker breaths, finger fidgets, the hands slide a little
# on the chest, small foot kicks. Frame 0 sits close to sleep_idle frame 0 (fall_asleep / wake_up
# bridge the two with full-body takes, tripo_sleep.py).
BI = dict(SL, hip=45.0, abduct=14.0, ext=9.0, knee=56.0, foot=6.0, fingers=0.4, fidget=0.1, head_turn=0.0, head_tilt=0.0,
          head_flex=5.0, belly=3.0, clav=0.5, breaths=4, retract=0.0, kick=3.5, kick_lag=0.12,
          arm=dict(pre=dict(upper=(0.2, 0.9, -0.3), fore=(0.7, -0.4, 0.5), hand=(0.5, -0.6, 0.6)),
                   T=(0.052, 0.03, 0.14), d=(-0.8, 0.2, -0.3), n=(0, 0, -1), surf="trunk", pole=(1.0, -0.2, -0.6),
                   split=0.6, roll=0.4, wmax=30.0, band=(0.0002, 0.0025), stick=True),
          offR=(0.0, -0.01, 0.0),
          yaw=K((0.08, 0), (0.2, 12), (0.34, 11), (0.46, 0), (0.6, -9), (0.74, -10), (0.86, 0)),
          nod=K((0.15, 0), (0.3, 3), (0.55, 1.5), (0.75, 0)),
          slide=dict(Ly=K((0.25, 0), (0.38, 0.006), (0.5, 0)), Ry=K((0.58, 0), (0.7, -0.006), (0.84, 0))))


def lie_neutral(arm, C):
    PT.clear(arm)
    for s in "LR":
        sg = PT.side_sign(s)
        leg(arm, s, C["hip"], C["abduct"], C["ext"], C["knee"], C["foot"])
        if C.get("retract"):  # shoulders fall back toward the mattress
            PT.rot_about(P(arm, s + "_Clavicle"), U_ax(), C["retract"] * sg)
        pre = C["arm"]["pre"]
        arm_chain(arm, s, None, pre["upper"], pre["fore"], pre["hand"])
    fingers(arm, C["fingers"])
    PT.rot_about(P(arm, "Head"), L_ax(), C["head_flex"])
    PT.rot_about(P(arm, "Head"), U_ax(), C["head_turn"])
    PT.rot_about(P(arm, "Head"), F_ax(), C["head_tilt"])


def leg_wiggle(arm, s, hip=0.0, knee=0.0):
    th = P(arm, s + "_Thigh")
    if hip:
        PT.rot_about(th, L_ax(), -hip)
    if knee:
        ca = P(arm, s + "_Calf")
        ax = th.matrix.to_3x3() @ arm.data.bones[s + "_Thigh"].matrix_local.to_3x3().inverted() @ L_ax()
        PT.rot_about(ca, ax, knee)


def lie_frame_cfg(tag, C):
    def fn(arm, f, cache, N=None):
        N = N or C["N"]
        t = f / N
        lie_neutral(arm, C)
        fingers_lr(arm, C["fingers"], t, C.get("fidget", 0.1 if tag == "li" else 0.04), 2, 0.4)
        br = 0.5 - 0.5 * math.cos(TAU * C["breaths"] * t)
        belly_breath(arm, br * C["belly"], C["clav"] * br)
        for s in "LR":  # small kicks, the right leg kick_lag of the cycle behind
            ph = 0.0 if s == "L" else C["kick_lag"]
            k = 0.5 - 0.5 * math.cos(TAU * (2 * t - ph))
            leg_wiggle(arm, s, C["kick"] * 0.4 * k, -C["kick"] * k)
        PT.rot_about(P(arm, "Head"), U_ax(), C["yaw"](t))
        PT.rot_about(P(arm, "Head"), L_ax(), C["nod"](t))
        for s in "LR":
            off = Vector(C["offR"]) if s == "R" else Vector((0, 0, 0))
            off = off + Vector((0.0, C["slide"][s + "y"](t), 0.0))
            ride(arm, s, C["arm"], cache, f, tag, tuple(off))
        done(arm, cache)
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



# A7.G: per-baby tuning. The numbers in this file (and the module constants of tripo_gestures, tripo_reactions,
# tripo_sleep) were set on boy-v1; another baby (girl-v1: shorter arms and legs, rounder trunk) overrides some of
# them through a JSON file named by $TRIPO_POSE_SET (a5m1_rebuild.sh passes it into Blender), so every script that
# imports this module sees the same values. Keys are global names of this module ("HC", "LI", ...) or
# "<module>.<NAME>" ("tripo_reactions.MOUTH"); dict values are merged recursively, lists become tuples.
def _tup(v):
    return tuple(_tup(x) for x in v) if isinstance(v, list) else v


def _merge(dst, src):
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            dst[k] = dict(dst[k])
            _merge(dst[k], v)
        else:
            dst[k] = _tup(v)


def pose_set(module=__name__):
    p = os.environ.get("TRIPO_POSE_SET")
    if not p:
        return {}
    with open(p) as fh:
        js = json.load(fh)
    pre = "" if module == __name__ else module + "."
    return {k[len(pre):]: v for k, v in js.items() if (k.startswith(pre) if pre else "." not in k)}


def apply_pose_set(g, module=__name__):
    """Merge the $TRIPO_POSE_SET entries for module into its globals g; returns the names changed."""
    sets = pose_set(module)
    for k, v in sets.items():
        if k not in g:
            raise SystemExit("TRIPO_POSE_SET: unknown name %s.%s" % (module, k))
        if isinstance(v, dict) and isinstance(g[k], dict):
            _merge(g[k], v)
        else:
            g[k] = _tup(v)
    if sets:
        print("POSE_SET", module, sorted(sets))
    return sorted(sets)


apply_pose_set(globals())

# ------------------------------------------------------------------ clips
LIE_CFG = {"lie_idle": LI, "sleep_idle": SL, "bassinet_idle": BI}
LIE_NAMES = tuple(LIE_CFG)
CLIPS = {
    "stand_idle": (ST["N"], stand_frame, stand_neutral, None),
    "highchair_idle": (HC["N"], highchair_frame, highchair_neutral, "seat"),
    "tub_idle": (TB["N"], tub_frame, tub_neutral, "seat"),
    "lie_idle": (LI["N"], lie_frame_cfg("li", LI), lambda arm: lie_neutral(arm, LI), "lie"),
    "sleep_idle": (SL["N"], lie_frame_cfg("sl", SL), lambda arm: lie_neutral(arm, SL), "lie"),
    "bassinet_idle": (BI["N"], lie_frame_cfg("bi", BI), lambda arm: lie_neutral(arm, BI), "lie"),
}
EXTREME = {"stand_idle": 40, "highchair_idle": 40, "tub_idle": 30, "lie_idle": 40, "sleep_idle": 40, "bassinet_idle": 40}
OLD = ("wave_arms", "grasp", "idle_bounce")
SYM_PAIRS = ["Clavicle", "Upperarm", "Forearm", "Hand", "Thigh", "Calf", "Foot", "ToeBase"]
FINGER_PAIRS = ["Mid3", "Thumb3", "Index3", "Pinky3"]


def apply_refs(refs):
    REF.update(refs)
    HC["arm"]["surf"] = ("plane", REF["tray_z"])
    TB["arm"]["surf"] = ("plane", REF["water_z"])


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
    cache["ctx"] = ctx
    if kind:
        neutral(arm)
        breathe(arm, 0.0, 0, 0, 0)
        X = ctx.posed()
        if kind == "seat":
            cache["G"] = seat_G(ctx, X)
        else:
            cache["G"], cache["tilt"] = lie_G(ctx, X)
            if LIE_CFG.get(name, {}).get("arm", {}).get("stick"):
                stick_setup(ctx, name, cache)
    if name in TRACK_CLIPS:  # A5.M1: per-frame surface solve once, smoothed wrist targets (ride_track)
        cache["T_rec"] = {}
        for f in range(N):
            fn(arm, f, cache)
        rec = cache.pop("T_rec")
        cache["T_track"] = {k: smooth_track(v, N) for k, v in rec.items()}
        PT.clear(arm)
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
    fixes = flip_repair(poses)
    eased = speed_limit(poses, speed_caps(name))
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
           "overlap_max_tris": ovsum, "loop_err_deg": round(math.degrees(loop_err), 4), "flip_repairs": fixes,
           "speed_limit": eased}
    for k in rows[0]:
        if (k.endswith("_mm") or k.endswith("_deg")) and k != "zmin_mm":
            vals = [r[k] for r in rows if r.get(k) is not None]
            rep[k] = [min(vals), max(vals)] if vals else None
    rep["solve_last"] = cache.get("solve")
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
    out.update(arm_metrics(ctx, name, X))
    return out


def arm_metrics(ctx, base, X):
    """Elbow flexion per arm (deg, 0 = straight) and the contact numbers of the hands (mm, placed
    frame): highchair hand skin above the tray top (only over the tray, not the belly cut-out), tub
    hand skin vs the water surface, lie / sleep hand and arm skin above the mattress, and the
    signed distance hand / forearm to the trunk (< 0 = inside)."""
    arm = ctx.arm
    out = {"elbowL_deg": round(elbow_deg(arm, "L"), 1), "elbowR_deg": round(elbow_deg(arm, "R"), 1)}
    B = body_of(ctx)
    tree = None
    if base in ("stand_idle",) + LIE_NAMES:
        tree = BVHTree.FromPolygons([tuple(p) for p in X[B.trunk.idx]], B.ttris)
    for s in "LR":
        sub, nh = B.limb[s]
        H, Fo = X[sub.idx[:nh]], X[sub.idx[nh:]]
        if base == "highchair_idle":
            over = (np.abs(H[:, 0]) >= REF["tray_hole_x"]) | (H[:, 1] <= REF["tray_edge_y"])
            out["hand%s_tray_mm" % s] = round(float(H[over, 2].min() - REF["tray_z"]) * 1000, 2) if over.any() else None
            out["fore%s_tray_mm" % s] = round(float(Fo[:, 2].min() - REF["tray_z"]) * 1000, 2)
        elif base == "tub_idle":
            out["hand%s_water_mm" % s] = round(float(H[:, 2].min() - REF["water_z"]) * 1000, 2)
        elif base in LIE_NAMES:
            up = X[ctx.dom == s + "_Upperarm"]
            out["hand%s_mattress_mm" % s] = round(float(H[:, 2].min()) * 1000, 2)
            out["fore%s_mattress_mm" % s] = round(float(Fo[:, 2].min()) * 1000, 2)
            out["upper%s_mattress_mm" % s] = round(float(up[:, 2].min()) * 1000, 2)
        if tree is not None:
            out["hand%s_body_mm" % s] = round(sd_tree(tree, H, 2)[0] * 1000, 2)
            out["fore%s_body_mm" % s] = round(sd_tree(tree, Fo, 2)[0] * 1000, 2)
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


REVIEW_VIEWS = (("front", (0, -1, 0.12)), ("side", (1, 0, 0.06)), ("top", (0.0, -0.1, 1.0)))
REVIEW_T = 400


def review_props(base):
    """Stand-ins for the review renders: the kitchen tray (U shape, top at REF tray_z) and the bath
    water (translucent, top at REF water_z)."""
    objs = []

    def box(name, lo, hi, color, alpha=1.0):
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.active_object
        o.name = name
        o.scale = [h - l for l, h in zip(lo, hi)]
        o.location = [(h + l) / 2 for l, h in zip(lo, hi)]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes["Principled BSDF"]
        bs.inputs[0].default_value = (*color, 1)
        if alpha < 1:
            bs.inputs["Alpha"].default_value = alpha
            m.surface_render_method = "BLENDED"
        o.data.materials.append(m)
        objs.append(o)

    if base == "highchair_idle":
        z, hx, ey = REF["tray_z"], REF["tray_hole_x"], REF["tray_edge_y"]
        box("tray", (-0.3, -0.3, z - 0.025), (0.3, ey, z), (0.92, 0.92, 0.88))
        for sx in (-1, 1):
            a, b = sorted((sx * hx, sx * 0.3))
            box("tray_wing", (a, ey - 0.001, z - 0.025), (b, 0.06, z), (0.92, 0.92, 0.88))
    elif base == "tub_idle":
        box("water", (-0.3, -0.3, REF["water_z"] - 0.003), (0.3, 0.3, REF["water_z"]), (0.4, 0.68, 0.95), 0.4)
    return objs


def render_review(ctx, name, base, poses, frames, out, cam, ground):
    """6 frames x 3 views (front, side, top) on one sheet: views are rows, frames are columns."""
    arm = ctx.arm
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = REVIEW_T
    props = review_props(base)
    ground.location.z = -0.12 if base in ("highchair_idle", "tub_idle") else 0.0
    box = None
    for f in frames:
        for pb in arm.pose.bones:
            pb.rotation_quaternion, pb.location = poses[f][pb.name]
        PT.upd()
        X = ctx.posed()
        box = (X.min(0), X.max(0)) if box is None else (np.minimum(box[0], X.min(0)), np.maximum(box[1], X.max(0)))
    c = Vector(((box[0] + box[1]) / 2).tolist())
    ext = float(max(box[1] - box[0])) * 1.1
    tiles = []
    for vn, vd in REVIEW_VIEWS:
        for f in frames:
            for pb in arm.pose.bones:
                pb.rotation_quaternion, pb.location = poses[f][pb.name]
            PT.upd()
            PT.look(cam, c, vd, ext)
            p = os.path.join(out, "_%s_%s_f%03d.png" % (name, vn, f))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tiles.append(p)
    sheet(tiles, os.path.join(out, name + ".png"), cols=len(frames), T=REVIEW_T)
    for p in tiles:
        os.remove(p)
    for o in props:
        bpy.data.objects.remove(o)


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
    apply_refs(room_refs(opt("--rooms", ROOMS)))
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
    rep = {"room_refs": dict(REF), "tris": len(ctx.tris), "bones": len(arm.data.bones), "edges": int(len(ctx.e)),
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
                r_, _ = SK.ratio(ctx.rest, X, ctx.e)
                from collections import Counter
                where = Counter(ctx.dom[ctx.e[r_ > 1.5][:, 0]].tolist()).most_common(5)
                rep[n + "_f%d" % f] = {"stretch": ctx.stretch(X), "where": where, "rolls": {k: round(v, 1) for k, v in ROLLS.items()}, "solve": cache.get("solve"), **contact(ctx, n, X),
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
            N = CLIPS[n][0]
            fr = [0, 1] if keys_only else [int(round(N * k / 6)) for k in range(6)]
            render_review(ctx, n, n, baked[n], fr, sheet_dir, cam, plane)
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
    sc.frame_start, sc.frame_end = 0, max(CLIPS[n][0] for n in names)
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
