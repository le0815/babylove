"""Meshy motion -> Tripo baby (boy-v1-tex.glb) retarget, generic over poses (A4.G3-B).

Input: Meshy "animate" GLBs (rig task + text-to-motion or library action), each on Meshy's 24-bone
skeleton (Hips, Spine02, Spine01, Spine, neck, Head: Meshy numbers the spine top-down; *Shoulder,
*Arm, *ForeArm, *Hand, *UpLeg, *Leg, *Foot, *ToeBase; no fingers), rigged on the rest-pose mesh of
boy-v1-tex.glb, so both skeletons share one mesh and one world frame.
Output: an armature-only GLB (bone rotations + Pelvis translation, 30 fps, every frame keyed, the
same Armature / bone rest transforms as the game GLB, so three.js binds the clips by bone name).

Per clip:
  * retarget: world-space rotation deltas from each rest pose (Meshy T-pose vs Tripo rest), a swing
    that points each Tripo limb bone where the Meshy bone points, solved down the hierarchy into
    local quaternions; neck + Head drive Head; spine / clavicles damped (DAMP) and limb twist
    damped (TWIST) because the round Tripo trunk and its skin weights stretch otherwise;
    24 -> 30 fps;
  * fingers: frame 0 of the game's idle for that pose (FINGER_SRC), constant;
  * placement by pose (origin conventions of tripo_poses.py):
      lie    per frame a small tilt about X so the back of the head and the back of the torso
             touch the mattress together, lowest at z = 0, Spine01 at x = y = 0, head toward +Y,
             face up; legs lifted (hip flex) out of the mattress; final contact pass
      stand  lowest sole skin on z = 0, the feet midpoint at x = y = 0
      seat   (high chair) / tub: the buttock contact patch centre at the origin, lowest bottom
             skin on z = 0
    all smoothed over time;
  * arms (settle_arms): a rigid swing at the shoulder lifts hand + forearm out of the trunk (and,
    lying, out of the mattress) and lays a hand that comes near the trunk on it; then the elbow is
    turned out about the shoulder->wrist line; elbow bend and wrist are left as retargeted;
  * loop: the tail is crossfaded into the head (LOOP_XFADE); transition: starts on frame 0 of its
    start clip and ends on frame 0 of its end clip (EDGE_BLEND).

Run (Blender 5.3 flatpak, absolute paths, ALWAYS through the shared lock):
  flock /tmp/claude-1000/blender.lock flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/meshy_retarget.py -- --in <boy-v1-tex.glb> --meshy <raw dir> \
      [--clips <spec>] [--out <glb>] [--sheet <dir>] [--step 6] [--chain a,b,c] [--closeup] [--ref]

  --clips   comma list of  name=raw.glb[:pose[:loop | :start>end][:opt=v...]]
            options (A4.G4-C): trim=N drops the first N output frames, neck=F keeps share F of the Head
            rotation (damps big head swings), blend=N frames for the start / end blend of a transition
            raw.glb relative to --meshy (or absolute); pose lie | stand | seat | tub (default lie);
            "loop" makes a seamless loop; "start>end" names clips of the same list whose first
            pose this clip starts from / ends on (either side may be empty, e.g. ":>stand_idle_m").
            Default: the A4.G3-B sleep chain (DEFAULT_CLIPS).
            Example (standing):
              --clips "meshy_stand_idle=anim_stand.glb:stand:loop,meshy_wave=anim_wave.glb:stand:meshy_stand_idle>meshy_stand_idle"
  --out     GLB to write (put it in assets/3d/build/ so npm run assets:3d optimizes it into public/)
  --sheet   review folder: meshy_report.json (per clip: stretch, overlaps, contact, hand speed, loop
            error, continuity at the clip joints) and tiles.json (PNG tiles: lying clips top-down,
            the game's bassinet camera, and side; upright clips front and side)
  --step    review tile every N frames; --chain review order (default: --clips order);
  --closeup arm close-ups; --ref measures the game's lie_idle / sleep_idle for comparison;
  --wristik IK the wrists onto the Meshy wrist positions first (more stretch; off by default);
  --nosettle skip settle_arms (diagnosis).
The report is also printed as MESHY_JSON.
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

import tripo_pose_test as PT  # noqa: E402
import tripo_poses as TP  # noqa: E402
from tripo_clips import capture, quat_sign_fix  # noqa: E402

FPS = 30
SRC_FPS = 24
MAP = {  # Meshy bone -> Tripo bone
    "Hips": "Pelvis", "Spine02": "Waist", "Spine01": "Spine01", "Spine": "Spine02", "Head": "Head",
    "LeftShoulder": "L_Clavicle", "LeftArm": "L_Upperarm", "LeftForeArm": "L_Forearm", "LeftHand": "L_Hand",
    "RightShoulder": "R_Clavicle", "RightArm": "R_Upperarm", "RightForeArm": "R_Forearm", "RightHand": "R_Hand",
    "LeftUpLeg": "L_Thigh", "LeftLeg": "L_Calf", "LeftFoot": "L_Foot", "LeftToeBase": "L_ToeBase",
    "RightUpLeg": "R_Thigh", "RightLeg": "R_Calf", "RightFoot": "R_Foot", "RightToeBase": "R_ToeBase",
}
# Meshy bone -> child joint whose head marks where the limb points (swing match)
AIM = {"LeftArm": "LeftForeArm", "LeftForeArm": "LeftHand", "RightArm": "RightForeArm", "RightForeArm": "RightHand",
       "LeftUpLeg": "LeftLeg", "LeftLeg": "LeftFoot", "RightUpLeg": "RightLeg", "RightLeg": "RightFoot"}
TAIM = {"L_Upperarm": "L_Forearm", "L_Forearm": "L_Hand", "R_Upperarm": "R_Forearm", "R_Forearm": "R_Hand",
        "L_Thigh": "L_Calf", "L_Calf": "L_Foot", "R_Thigh": "R_Calf", "R_Calf": "R_Foot"}
FINGERS = ("Thumb", "Index", "Mid", "Ring", "Pinky")
# default set (A4.G3-B): name=raw file[:pose[:loop | :start>end]]
DEFAULT_CLIPS = ("meshy_bassinet_idle=anim_bassinet_idle.glb:lie:loop,"
                 "meshy_sleep_idle=anim_sleep_idle.glb:lie:loop,"
                 "meshy_fall_asleep=anim_fall_asleep.glb:lie:meshy_bassinet_idle>meshy_sleep_idle,"
                 "meshy_wake_up=anim_wake_up.glb:lie:meshy_sleep_idle>meshy_bassinet_idle")
POSES = ("lie", "stand", "seat", "tub")
FINGER_SRC = {"lie": "sleep_idle", "stand": "stand_idle", "seat": "highchair_idle", "tub": "tub_idle"}
BASE = FINGER_SRC  # contact metrics of each pose (tripo_poses.contact names)


def parse_clips(spec, mdir):
    """'name=raw[:pose[:loop|:start>end]],...' -> ordered {name: dict(src, pose, loop, start, end)}.
    raw is a Meshy animate GLB, relative to --meshy (or absolute)."""
    out = {}
    for item in [x.strip() for x in spec.split(",") if x.strip()]:
        name, rhs = item.split("=", 1)
        parts = rhs.split(":")
        c = dict(src=parts[0] if os.path.isabs(parts[0]) else os.path.join(mdir or "", parts[0]),
                 pose=parts[1] if len(parts) > 1 and parts[1] else "lie", loop=False, start=None, end=None)
        if c["pose"] not in POSES:
            raise SystemExit("pose of %s must be one of %s" % (name, POSES))
        c.update(trim=0, neck=None, blend=None, lp=None, hiplock=None)
        for tok in parts[2:]:
            if tok == "loop":
                c["loop"] = True
            elif tok.startswith("lp="):
                c["lp"] = float(tok[3:])
            elif tok.startswith("hiplock="):
                c["hiplock"] = float(tok[8:])
            elif tok.startswith("trim="):
                c["trim"] = int(tok[5:])
            elif tok.startswith("neck="):
                c["neck"] = float(tok[5:])
            elif tok.startswith("blend="):
                c["blend"] = int(tok[6:])
            elif ">" in tok:
                c["start"], c["end"] = [x or None for x in tok.split(">")]
        out[name.strip()] = c
    for n, c in out.items():
        for k in ("start", "end"):
            if c[k] and c[k] not in out:
                raise SystemExit("%s: %s clip %s is not in --clips" % (n, k, c[k]))
    return out
LOOP_XFADE = 24      # frames of tail blended into the head of a loop
EDGE_BLEND = (18, 24)  # frames a transition takes to leave its start pose / reach its end pose
TILT_MAX = 25.0      # deg, per-frame contact tilt search range about X
SMOOTH = 2.0         # frames, gaussian sigma for placement and arm smoothing
# share of the Meshy local rotation kept on these bones: the round Tripo trunk stretches badly when
# the Meshy spine bends or the shoulders shrug at full strength, and the back lies flat anyway
# twist about the bone axis kept on the limbs (Tripo skin weights do not take Meshy's forearm and
# wrist roll: the sleeve and wrist skin twist and stretch)
TWIST = {"L_Upperarm": 0.3, "R_Upperarm": 0.3, "L_Forearm": 0.4, "R_Forearm": 0.4, "L_Hand": 0.3, "R_Hand": 0.3,
         "L_Thigh": 0.4, "R_Thigh": 0.4, "L_Calf": 0.4, "R_Calf": 0.4}
DAMP = {"Waist": 0.35, "Spine01": 0.35, "Spine02": 0.35, "L_Clavicle": 0.5, "R_Clavicle": 0.5}
REST_GAP = (0.025, 0.055)  # m: a hand nearer the trunk than the first is laid on it, beyond the second left free
REST_BAND = (0.0005, 0.003)  # m: resting hand skin above the trunk skin


def qang(a, b):
    """Angle (rad) between two rotations, sign of the quaternion ignored."""
    return 2 * math.acos(min(1.0, abs(a.dot(b))))


def qrot(m):
    return m.to_3x3().normalized().to_quaternion()


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def gauss(a, sigma, wrap=False):
    a = np.asarray(a, dtype=float)
    if sigma <= 0 or len(a) < 3:
        return a
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    pad = np.concatenate([a[-r:], a, a[:r]]) if wrap else np.concatenate([np.repeat(a[:1], r, 0), a, np.repeat(a[-1:], r, 0)])
    if a.ndim == 1:
        return np.convolve(pad, k, mode="valid")
    return np.stack([np.convolve(pad[:, i], k, mode="valid") for i in range(a.shape[1])], 1)


def lowpass_hiplock(poses, lp=None, hiplock=None, wrap=True):
    """A5.M1 options of a clip (lp=Hz, hiplock=deg):
    lp: zero-phase Gaussian low-pass of every bone rotation and the Pelvis location at lp Hz (-3 dB; sigma =
        0.1325 / lp s), wrapped for loops: Meshy text-to-motion carries 8-15 Hz jitter (100-340 deg/s on the
        hands even in idles) that reads as trembling;
    hiplock: the Pelvis keeps only its slow motion (location smoothed over 0.5 s) and its rotation stays within
        hiplock deg of the clip's mean Pelvis rotation (Meshy drifts and rolls the hips 4-35 mm / up to 20 deg)."""
    bones = list(poses[0])
    out = [dict(st) for st in poses]
    if lp:
        sig = 0.1325 / lp * FPS
        for b in bones:
            qs = smooth_quats([st[b][0] for st in poses], sig, wrap)
            for i, q in enumerate(qs):
                out[i][b] = (q, out[i][b][1])
        locs = gauss([list(st["Pelvis"][1]) for st in out], sig, wrap)
        for i, l in enumerate(locs):
            out[i]["Pelvis"] = (out[i]["Pelvis"][0], Vector(l))
    if hiplock:
        locs = gauss([list(st["Pelvis"][1]) for st in out], 0.5 * FPS / 3, wrap)
        arr = np.array([[st["Pelvis"][0].w, st["Pelvis"][0].x, st["Pelvis"][0].y, st["Pelvis"][0].z] for st in out])
        for i in range(1, len(arr)):
            if (arr[i] * arr[i - 1]).sum() < 0:
                arr[i] = -arr[i]
        mean = Quaternion(arr.mean(0)).normalized()
        lim = math.radians(hiplock)
        for i, st in enumerate(out):
            q = st["Pelvis"][0]
            d = mean.rotation_difference(q)
            ang = d.angle
            if ang > lim:
                d = Quaternion(d.axis, lim * math.tanh(ang / lim))
                q = mean @ d
            out[i]["Pelvis"] = (q, Vector(locs[i]))
    if wrap and len(out) > 1:
        out[-1] = dict(out[0])
    return out


def smooth_quats(qs, sigma, wrap=False):
    arr = np.array([[q.w, q.x, q.y, q.z] for q in qs])
    for i in range(1, len(arr)):
        if (arr[i] * arr[i - 1]).sum() < 0:
            arr[i] = -arr[i]
    out = gauss(arr, sigma, wrap)
    return [Quaternion(r).normalized() for r in out]


class Tripo:
    def __init__(self, arm):
        self.arm = arm
        self.Tw = arm.matrix_world.copy()
        self.Tq = qrot(self.Tw)
        b = arm.data.bones
        self.order = [x.name for x in arm.data.bones if x.parent is None]
        stack = list(self.order)
        self.order = []
        while stack:
            n = stack.pop(0)
            self.order.append(n)
            stack[:0] = [c.name for c in b[n].children]
        self.rest = {n: qrot(b[n].matrix_local) for n in self.order}
        self.rest_head = {n: b[n].head_local.copy() for n in self.order}
        self.parent = {n: (b[n].parent.name if b[n].parent else None) for n in self.order}
        self.rel = {n: (self.rest[self.parent[n]].inverted() @ self.rest[n] if self.parent[n] else self.rest[n])
                    for n in self.order}


def load_meshy(path):
    before = set(bpy.data.objects)
    acts = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    ma = next(o for o in new if o.type == "ARMATURE")
    act = next(a for a in bpy.data.actions if a not in acts)
    ma.animation_data.action = act
    for o in new:
        o.hide_render = True
    return ma, act, new


def mesh_map(ma, new, ctx):
    """Uniform scale + offset from the Meshy rest mesh to the Tripo rest mesh (the same mesh,
    rescaled by Meshy): height ratio, feet on the same z, centres on the same x / y."""
    me = next(o for o in new if o.type == "MESH")
    P = np.array([tuple(me.matrix_world @ v.co) for v in me.data.vertices])
    T = ctx.rest
    k = float(np.ptp(T[:, 2]) / np.ptp(P[:, 2]))
    off = (T.min(0) + T.max(0)) / 2 - k * (P.min(0) + P.max(0)) / 2
    off[2] = T[:, 2].min() - k * P[:, 2].min()
    return k, Vector(off.tolist())


def retarget(tr, ma, act, fingers, kmap, damp=None):
    """Per output frame (30 fps): the Tripo local pose {bone: (quat, loc)} before placement, the
    wrist targets (Meshy wrist relative to the Meshy chest, carried onto the Tripo rest mesh) and
    the FK hand rotations (armature space)."""
    sc = bpy.context.scene
    k, off = kmap
    to_t = lambda p: Vector(p) * k + off  # Meshy rest world -> Tripo rest (armature) space
    f0, f1 = act.frame_range
    Mw = ma.matrix_world
    mb = ma.data.bones
    rest_m = {n: qrot(Mw @ mb[n].matrix_local) for n in MAP}
    hips_rest = Mw @ mb["Hips"].head_local
    head_rest = Mw @ mb["Head"].head_local
    s = k
    chest_rest_m = Mw @ mb["Spine"].matrix_local
    N = int(math.floor((f1 - f0) * FPS / SRC_FPS))
    inv_map = {v: k for k, v in MAP.items()}
    Tqi = tr.Tq.inverted()
    out = []
    for f in range(N + 1):
        t = f0 + f * SRC_FPS / FPS
        fi = int(math.floor(t))
        sc.frame_set(fi, subframe=t - fi)
        pbm = ma.pose.bones
        W = {n: qrot(Mw @ pbm[n].matrix) for n in MAP}
        heads = {n: Mw @ pbm[n].head for n in pbm.keys()}
        pose_rot = {}
        st = {}
        for n in tr.order:
            par = tr.parent[n]
            base = (pose_rot[par] @ tr.rel[n]) if par else tr.rest[n]
            m = inv_map.get(n)
            if m is None:
                q = fingers.get(n, Quaternion())
                pose_rot[n] = base @ q
                st[n] = (q.copy(), Vector())
                continue
            delta = W[m] @ rest_m[m].inverted()  # world
            D = Tqi @ delta @ tr.Tq @ tr.rest[n]  # armature space
            if m in AIM:
                want = Tqi @ (heads[AIM[m]] - heads[m])
                cur = (D @ tr.rest[n].inverted()) @ (tr.rest_head[TAIM[n]] - tr.rest_head[n])
                if want.length > 1e-6 and cur.length > 1e-6:
                    D = cur.normalized().rotation_difference(want.normalized()) @ D
            dmp = damp or DAMP
            if n in dmp:
                D = base.slerp(D if base.dot(D) >= 0 else -D, dmp[n])
            q = base.inverted() @ D
            if n in TWIST:  # swing-twist split about the local Y (bone) axis, twist scaled down
                tw = Quaternion((q.w, 0.0, q.y, 0.0))
                if tw.magnitude > 1e-6:
                    tw.normalize()
                    sw = q @ tw.inverted()
                    q = sw @ Quaternion().slerp(tw, TWIST[n])
                D = base @ q
            pose_rot[n] = D
            loc = Vector()
            if par is None:  # Pelvis: translation follows the Meshy hips (placement fixes it later)
                tgt = tr.rest_head[n] + Tqi @ ((heads["Hips"] - hips_rest) * s)
                loc = tr.rest[n].inverted() @ (tgt - tr.rest_head[n])
            st[n] = (q, loc)
        chest_m = Mw @ pbm["Spine"].matrix
        wr = {sd: to_t(chest_rest_m @ chest_m.inverted() @ heads[h]) for sd, h in (("L", "LeftHand"), ("R", "RightHand"))}
        hands = {sd: pose_rot[sd + "_Hand"].copy() for sd in "LR"}
        out.append((st, wr, hands))
    return out


def solve_arms(tr, frames):
    """IK each wrist onto its target (given in the Tripo rest frame of Spine02, carried by the
    posed Spine02), then the hand back to its FK orientation."""
    arm = tr.arm
    pb = arm.pose.bones
    c0 = arm.data.bones["Spine02"].matrix_local
    out = []
    short = 0.0
    for st, wr, hands in frames:
        apply(arm, st)
        C = pb["Spine02"].matrix @ c0.inverted()
        for sd in "LR":
            short = max(short, TP.ik_arm(arm, sd, C @ wr[sd]))
            PT.upd()  # the hand keeps its local rotation and rides on the forearm
        out.append(capture(arm))
    return out, round(short, 1)


def apply(arm, st):
    for pb in arm.pose.bones:
        pb.scale = (1, 1, 1)  # matrix writes can leave a scale behind; poses are rotation + Pelvis offset only
        if pb.name in st:
            pb.rotation_quaternion, pb.location = st[pb.name]
    PT.upd()


def contact_G(ctx):
    """Tilt about X (through the origin) and translation: back of head and torso both on z = 0,
    Spine01 at x = y = 0. Returns (angle deg, z0, spine xy after rotation)."""
    X = ctx.posed()
    sup = ctx.grp["torso"] | ctx.grp["pelvis"]
    hd = ctx.grp["head"]
    best = None
    for a10 in range(int(-TILT_MAX * 10), int(TILT_MAX * 10) + 1, 5):
        a = a10 / 10.0
        Rn = np.array(Matrix.Rotation(math.radians(a), 3, "X"))
        Y = X @ Rn.T
        d = abs(Y[hd, 2].min() - Y[sup, 2].min())
        if best is None or d < best[0]:
            best = (d, a, Y)
    _, a, Y = best
    z0 = float(min(Y[hd, 2].min(), Y[sup, 2].min()))
    sp = np.array(Matrix.Rotation(math.radians(a), 3, "X") @ ctx.arm.pose.bones["Spine01"].head)
    return a, z0, sp


def place_all(ctx, poses, wrap):
    arm = ctx.arm
    params = []
    for st in poses:
        apply(arm, st)
        params.append(contact_G(ctx))
    ang = gauss([p[0] for p in params], SMOOTH * 2, wrap)
    xy = gauss([[p[2][0], p[2][1]] for p in params], SMOOTH * 2, wrap)
    out = []
    zs = []
    for k, st in enumerate(poses):
        apply(arm, st)
        R = Matrix.Rotation(math.radians(ang[k]), 4, "X")
        TP.place(arm, R)
        X = ctx.posed()
        sup = ctx.grp["torso"] | ctx.grp["pelvis"] | ctx.grp["head"]
        zs.append(float(X[sup, 2].min()))
    zs = gauss(zs, SMOOTH, wrap)
    for k, st in enumerate(poses):
        apply(arm, st)
        G = Matrix.Translation(Vector((-xy[k][0], -xy[k][1], -zs[k]))) @ Matrix.Rotation(math.radians(ang[k]), 4, "X")
        TP.place(arm, G)
        out.append(capture(arm))
    return out, [round(float(a), 1) for a in ang[::15]]


ARMB = ("Clavicle", "Upperarm", "Forearm", "Hand")


def hand_sd(tree, X, cap=0.04):
    """Smallest signed distance (m) of hand points to the trunk skin, sign from the surface normal
    (hands do not come near the open neck / arm holes, so no depth cap like tripo_poses.sd_tree
    beyond cap); the outward normal there."""
    best = (9.0, Vector((0, 0, 1)))
    for p in X[::2]:
        q = Vector(p)
        loc, n, _, d = tree.find_nearest(q)
        if loc is None or d > cap:
            continue
        sd = d if (q - loc).dot(n) >= 0 else -d
        if sd < best[0]:
            best = (sd, n.copy())
    return best


SWING_MAX = 50.0  # deg, most the shoulder swing may add to the retargeted arm
ROLL_MAX = 40.0  # deg, most the elbow may be turned out about the shoulder->wrist line


def settle_arms(ctx, poses, wrap, mattress=True, tray=False):
    """Per frame and arm: the arm swings rigidly at the shoulder (Upperarm rotated about the axis
    shoulder->hand x trunk normal; elbow, forearm twist and wrist untouched, so the arm skin does
    not stretch) until hand + forearm are outside the trunk, and a hand that comes near the trunk
    rests on it (skin gap REST_BAND, weight from the hand-trunk gap, smoothed over time). The
    arm chains are smoothed afterwards."""
    arm = ctx.arm
    B = TP.body_of(ctx)
    pb = arm.pose.bones
    gaps = {s: [] for s in "LR"}
    for k, st in enumerate(poses):
        apply(arm, st)
        tree = B.trunk_tree(arm, ("gap", id(poses), k))
        for s in "LR":
            sub, nh = B.limb[s]
            gaps[s].append(hand_sd(tree, sub.posed(arm)[:nh])[0])
    W = {s: gauss([1.0 - smoothstep((g - REST_GAP[0]) / (REST_GAP[1] - REST_GAP[0])) for g in gaps[s]], 5.0, wrap)
         for s in "LR"}
    lo, hi = REST_BAND
    goal = (lo + hi) / 2
    out = []
    info = {"swing_max_deg": 0.0, "rest_w_mean": {s: round(float(np.mean(W[s])), 2) for s in "LR"}}
    for k, st in enumerate(poses):
        apply(arm, st)
        tree = B.trunk_tree(arm, ("set", id(poses), k))
        for s in "LR":
            w = float(W[s][k])
            sub, nh = B.limb[s]
            up = pb[s + "_Upperarm"]
            total = 0.0
            for it in range(16):
                X = sub.posed(arm)
                fsd, fn, _ = TP.sd_tree(tree, X[nh:])
                hsd, hn = hand_sd(tree, X[:nh])
                sd, n = (hsd, hn) if hsd <= fsd else (fsd, fn)
                zmin = float(X[:, 2].min()) if mattress else 9.0
                if tray:  # high chair: hand / forearm skin over the tray (not the belly cut-out) stays above its top
                    ov = (np.abs(X[:, 0]) >= TP.REF["tray_hole_x"]) | (X[:, 1] <= TP.REF["tray_edge_y"])
                    if ov.any():
                        zmin = min(zmin, float(X[ov, 2].min() - TP.REF["tray_z"]))
                if zmin < lo and zmin < sd:  # under the mattress
                    sd, n = zmin, Vector((0, 0, 1))
                if sd < lo:
                    need = goal - sd
                elif w > 0.02 and hsd > hi:
                    need = (goal - hsd) * w
                    n = hn
                else:
                    break
                if abs(need) < 0.0003:
                    break
                lever = pb[s + "_Hand"].head - up.head
                ax = lever.cross(n)
                if ax.length < 1e-6 or lever.length < 1e-6:
                    break
                ang = max(-6.0, min(6.0, math.degrees(need / lever.length)))
                if abs(total + ang) > SWING_MAX:
                    break
                PT.rot_about(up, ax.normalized(), ang)
                total += ang
            # forearm still in the trunk: turn the elbow out about the shoulder->wrist line (the
            # hand stays where it is, the elbow rises off the body)
            roll = 0.0
            sgn = None
            for it in range(12):
                X = sub.posed(arm)
                fsd = TP.sd_tree(tree, X[nh:])[0]
                if fsd >= lo or abs(roll) >= ROLL_MAX:
                    break
                axis = (pb[s + "_Hand"].head - up.head).normalized()
                if sgn is None:  # pick the direction that lifts the forearm
                    PT.rot_about(up, axis, 4.0)
                    f1 = TP.sd_tree(tree, sub.posed(arm)[nh:])[0]
                    PT.rot_about(up, axis, -4.0)
                    sgn = 1.0 if f1 > fsd else -1.0
                PT.rot_about(up, axis, 4.0 * sgn)
                roll += 4.0 * sgn
            info["roll_max_deg"] = max(info.get("roll_max_deg", 0.0), abs(roll))
            info["swing_max_deg"] = max(info["swing_max_deg"], round(abs(total), 1))
            info.setdefault("left_mm", []).append(round(sd * 1000, 1))
        out.append(capture(arm))
    lm = info.pop("left_mm", [0])
    info["left_mm_min_mean"] = [min(lm), round(float(np.mean(lm)), 1)]
    for s in "LR":
        for b in ARMB:
            n = s + "_" + b
            qs = smooth_quats([p[n][0] for p in out], 1.5, wrap)
            for p, q in zip(out, qs):
                p[n] = (q, p[n][1])
    return out, info


def place_upright(ctx, poses, pose, wrap):
    """stand: lowest sole skin on z = 0, the feet midpoint at x = y = 0 (tripo_poses stand_idle);
    seat / tub: the centre of the buttock contact patch at the origin, lowest bottom skin on
    z = 0 (tripo_poses.seat_G). Per frame, smoothed over time."""
    arm = ctx.arm
    tr = []
    for st in poses:
        apply(arm, st)
        X = ctx.posed()
        if pose == "stand":
            feet = ctx.grp["legL"] | ctx.grp["legR"]
            z0 = float(X[feet, 2].min())
            mid = (np.array(arm.pose.bones["L_Foot"].head) + np.array(arm.pose.bones["R_Foot"].head)) / 2
            tr.append([-mid[0], -mid[1], -z0])
        else:
            tr.append(list(TP.seat_G(ctx, X).translation))
    tr = gauss(tr, SMOOTH, wrap)
    out = []
    for st, t in zip(poses, tr):
        apply(arm, st)
        TP.place(arm, Matrix.Translation(Vector(t.tolist())))
        out.append(capture(arm))
    return out, [round(float(v), 4) for v in tr[0]]


def bad(st):
    """Bones whose pose is not finite / not a unit rotation."""
    return [n for n, (q, l) in st.items() if not all(math.isfinite(v) for v in (*q, *l)) or abs(q.magnitude - 1) > 1e-3]


def check(stage, poses):
    """Raise on non-finite values; re-normalize rotations (matrix writes can leave them a little
    off unit length)."""
    for k, st in enumerate(poses):
        b = [n for n, (q, l) in st.items() if not all(math.isfinite(v) for v in (*q, *l)) or q.magnitude < 0.5]
        if b:
            raise SystemExit("bad pose after %s at frame %d: %s %s" % (stage, k, b[:6], [tuple(st[n][0]) for n in b[:2]]))
        for n, (q, l) in list(st.items()):
            st[n] = (q.normalized(), l)


def recontact(ctx, poses, wrap):
    """Final vertical placement: lowest head / torso / pelvis skin on z = 0 (smoothed)."""
    arm = ctx.arm
    sup = ctx.grp["torso"] | ctx.grp["pelvis"] | ctx.grp["head"]
    sub = TP.Sub(ctx, np.nonzero(sup)[0])
    zs = []
    for st in poses:
        apply(arm, st)
        zs.append(float(sub.posed(arm)[:, 2].min()))
    zs = gauss(zs, SMOOTH, wrap)
    out = []
    for st, z in zip(poses, zs):
        apply(arm, st)
        TP.place(arm, Matrix.Translation(Vector((0, 0, -z))))
        out.append(capture(arm))
    return out


LEGS = {"L": ("L_Thigh", "L_Calf", "L_Foot", "L_ToeBase"), "R": ("R_Thigh", "R_Calf", "R_Foot", "R_ToeBase")}


def guard_legs(ctx, poses, wrap, lo=0.0015):
    """Feet / legs that the contact tilt pushed under the mattress: flex the hip (rotate the thigh
    about the baby's left axis) until the leg skin clears z = lo, then smooth the thighs."""
    arm = ctx.arm
    out = []
    worst = 0.0
    subs = {sd: TP.Sub(ctx, np.nonzero(np.isin(ctx.dom, LEGS[sd]))[0]) for sd in "LR"}
    for st in poses:
        apply(arm, st)
        for sd in "LR":
            z = float(subs[sd].posed(arm)[:, 2].min())
            it = 0
            while z < lo and it < 40:
                PT.rot_about(arm.pose.bones[sd + "_Thigh"], PT.AX["L"], -1.5)
                z = float(subs[sd].posed(arm)[:, 2].min())
                it += 1
            worst = max(worst, it * 1.5)
        out.append(capture(arm))
    if worst > 0:
        for sd in "LR":
            n = sd + "_Thigh"
            qs = smooth_quats([p[n][0] for p in out], SMOOTH * 2, wrap)
            for p, q in zip(out, qs):
                p[n] = (q, p[n][1])
    return out, worst


def blend(a, b, w):
    return {n: (a[n][0].slerp(b[n][0], w) if a[n][0].dot(b[n][0]) >= 0 else a[n][0].slerp(-b[n][0], w),
                a[n][1].lerp(b[n][1], w)) for n in a}


def make_loop(poses, L):
    N = len(poses) - 1 - L
    out = []
    for f in range(N):
        if f < L:
            out.append(blend(poses[N + f], poses[f], smoothstep(f / L)))
        else:
            out.append(poses[f])
    out.append(out[0])
    return out


def make_transition(poses, start, end, Ls, Le):
    N = len(poses) - 1
    out = []
    for f, p in enumerate(poses):
        if start is not None and f < Ls:
            p = blend(start, p, smoothstep(f / Ls))
        if end is not None and f > N - Le:
            p = blend(p, end, smoothstep((f - (N - Le)) / Le))
        out.append(p)
    return out


def measure(ctx, name, poses, loop):
    arm = ctx.arm
    rows = []
    hands = []
    for f, st in enumerate(poses):
        apply(arm, st)
        X = ctx.posed()
        o15, o2, mx = ctx.stretch(X)
        r = {"f": f, "o15": o15, "o2": o2, "max": mx}
        if f % 10 == 0:
            from collections import Counter
            rr, _ = TP.SK.ratio(ctx.rest, X, ctx.e)
            where = Counter(ctx.dom[ctx.e[rr > 1.5][:, 0]].tolist()).most_common(4)
            r["where"] = where
        if f % 3 == 0:
            r["ov"] = {"%s/%s" % k: len(v) for k, v in ctx.overlaps(X).items() if v}
        r.update(TP.contact(ctx, BASE.get(getattr(ctx, "pose_base", "lie"), "sleep_idle"), X))
        rows.append(r)
        hands.append([np.array(arm.pose.bones[s + "_Hand"].head) for s in "LR"])
    H = np.array(hands)
    v = np.linalg.norm(np.diff(H, axis=0), axis=2) * FPS  # m/s
    acc = np.linalg.norm(np.diff(H, 2, axis=0), axis=2) * FPS * FPS
    q0, qn = poses[0], poses[-1]
    loop_err = max(qang(q0[b][0], qn[b][0]) for b in q0)
    ov = {}
    for r in rows:
        for k, c in r.get("ov", {}).items():
            ov[k] = max(ov.get(k, 0), c)
    rep = {"frames": len(poses), "seconds": round((len(poses) - 1) / FPS, 3), "loop": loop,
           "loop_err_deg": round(math.degrees(loop_err), 3),
           "stretch_over_1_5x_max": max(r["o15"] for r in rows), "stretch_over_2x_max": max(r["o2"] for r in rows),
           "stretch_ratio_max": max(r["max"] for r in rows), "overlap_max_tris": ov,
           "hand_speed_max_mps": round(float(v.max()), 3), "hand_speed_frame": int(v.max(1).argmax()),
           "hand_acc_max_mps2": round(float(acc.max()), 2),
           "stretch_where_worst": max((r for r in rows if "where" in r), key=lambda r: r["o15"])["where"]}
    for k in rows[0]:
        if k.endswith("_mm"):
            vals = [r[k] for r in rows if r.get(k) is not None]
            rep[k] = [min(vals), max(vals)] if vals else None
    return rep


VIEWS = {"lie": (("top", (0.0, 0.0, 0.0)), ("side", (math.pi / 2, 0.0, math.pi / 2))),  # bassinet camera: top-down
         "upright": (("front", (math.pi / 2, 0.0, 0.0)), ("side", (math.pi / 2, 0.0, math.pi / 2)))}


def review(ctx, chain, out, step, size=300):
    """Review tiles of the chain [(label, pose, poses)], every step frames: lying clips top-down
    (head up, the game's bassinet camera) and from the side, upright clips from the front and the
    side. Returns {view: [(label, frame, png)]} (views of lying clips: top / side)."""
    sc = bpy.context.scene
    cam, plane = TP.scene_setup(sc)
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.film_transparent = False
    arm = ctx.arm
    paths = {"a": [], "b": []}
    for label, pose, poses in chain:
        apply(arm, poses[0])
        X = ctx.posed()
        c = Vector(((X.min(0) + X.max(0)) / 2).tolist())
        ext = float(max(X.max(0) - X.min(0))) * 1.25
        views = VIEWS["lie" if pose == "lie" else "upright"]
        for slot, (vn, rot) in zip("ab", views):
            for f in range(0, len(poses), step):
                apply(arm, poses[f])
                d = Vector((0, 0, 1)) if vn == "top" else (Vector((0, -1, 0)) if vn == "front" else Vector((1, 0, 0)))
                PT.look(cam, c, d, ext)
                cam.rotation_euler = rot
                p = os.path.join(out, "_t_%s_%s_%03d.png" % (vn, label, f))
                sc.render.filepath = p
                bpy.ops.render.render(write_still=True)
                paths[slot].append((label, f, p))
    bpy.data.objects.remove(plane)
    bpy.data.objects.remove(cam)
    return {"top": paths["a"], "side": paths["b"]}


def closeups(ctx, chain, out, size=600):
    """Close-ups of the arms on the trunk (3 frames per clip, from above-left and above-right)."""
    sc = bpy.context.scene
    cam, plane = TP.scene_setup(sc)
    sc.render.resolution_x = sc.render.resolution_y = size
    arm = ctx.arm
    tiles = []
    for label, pose, poses in chain:
        for f in (0, len(poses) // 2, (3 * len(poses)) // 4):
            apply(arm, poses[f])
            c = (arm.pose.bones["Spine02"].head + arm.pose.bones["Waist"].head) / 2
            for d in ((0.8, -0.3, 0.6), (-0.8, -0.3, 0.6)):
                PT.look(cam, c, d, 0.26)
                p = os.path.join(out, "_c_%s_%03d_%d.png" % (label, f, len(tiles)))
                sc.render.filepath = p
                bpy.ops.render.render(write_still=True)
                tiles.append((label, f, p))
    bpy.data.objects.remove(plane)
    bpy.data.objects.remove(cam)
    return tiles


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    src, mdir, dst, sheet_dir = opt("--in"), opt("--meshy"), opt("--out"), opt("--sheet")
    step = int(opt("--step", "6"))
    clips = parse_clips(opt("--clips", DEFAULT_CLIPS), mdir)
    if any(c["pose"] in ("seat", "tub") for c in clips.values()):  # tray top / water from the room GLBs
        TP.apply_refs(TP.room_refs(opt("--rooms", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build"))))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=src)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    for o in list(bpy.data.objects):
        if o not in (arm, body):
            bpy.data.objects.remove(o)
    ad = arm.animation_data
    # relaxed fingers: frame 0 of the current idle of each pose
    for t in ad.nla_tracks:
        t.mute = True
    fingers = {}
    for pose, an in FINGER_SRC.items():
        ad.action = bpy.data.actions[an]
        sc.frame_set(0)
        fingers[pose] = {pb.name: pb.rotation_quaternion.copy() for pb in arm.pose.bones if pb.name[2:].startswith(FINGERS)}
    ad.action = None
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    PT.clear(arm)
    ctx = TP.Ctx(arm, body)
    PT.set_axes(arm, ctx.H)
    tr = Tripo(arm)
    rep = {"arm_world_identity": arm.matrix_world == Matrix.Identity(4), "fingers_from": FINGER_SRC,
           "clips": {n: dict(c, src=os.path.basename(c["src"])) for n, c in clips.items()}}
    if "--ref" in a:  # the current hand-made lying clips, same metrics, for comparison
        for rn in ("lie_idle", "sleep_idle"):
            acti = bpy.data.actions[rn]
            ad.action = acti
            ps = []
            for f in range(0, int(acti.frame_range[1]) + 1, 2):
                sc.frame_set(f)
                ps.append(capture(arm))
            ad.action = None
            rep["ref_" + rn] = measure(ctx, rn, ps, True)
        PT.clear(arm)
    raw = {}
    for name, c in clips.items():
        ma, act, new = load_meshy(c["src"])
        kmap = mesh_map(ma, new, ctx)
        damp = dict(DAMP, Head=c["neck"]) if c["neck"] is not None else None
        frames = retarget(tr, ma, act, fingers[c["pose"]], kmap, damp)
        frames = frames[c["trim"]:]
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.actions.remove(act)
        PT.clear(arm)
        # default: forward kinematics only (the wrist IK onto the Meshy wrist, --wristik, twists the
        # arm skin); settle_arms then fixes contact with the trunk
        poses, short = solve_arms(tr, frames) if "--wristik" in a else ([f[0] for f in frames], 0)
        raw[name] = poses
        rep.setdefault("mesh_map", {})[name] = [round(kmap[0], 4)] + [round(v, 4) for v in kmap[1]]
        rep.setdefault("ik_short_mm", {})[name] = short
        PT.clear(arm)
    final = {}
    # loops first, then clips whose start / end poses are ready
    order = sorted(clips, key=lambda n: (not clips[n]["loop"], bool(clips[n]["start"] or clips[n]["end"])))
    for name in order:
        c = clips[name]
        check("retarget", raw[name])
        ctx.pose_base = c["pose"]
        if c["pose"] == "lie":
            placed, tilt = place_all(ctx, raw[name], wrap=False)
            check("place", placed)
            placed, legfix = guard_legs(ctx, placed, wrap=False)
            check("legs", placed)
        else:
            placed, tilt = place_upright(ctx, raw[name], c["pose"], wrap=False)
            legfix = None
        guarded, ainfo = settle_arms(ctx, placed, wrap=False, mattress=c["pose"] == "lie", tray=c["pose"] == "seat") if "--nosettle" not in a else (placed, {})
        check("arms", guarded)
        guarded = recontact(ctx, guarded, wrap=False) if c["pose"] == "lie" else place_upright(ctx, guarded, c["pose"], False)[0]
        check("contact", guarded)
        if c["loop"]:
            poses = make_loop(guarded, LOOP_XFADE)
            if c["lp"] or c["hiplock"]:
                # the loop's last frame repeats its first: filter the N distinct frames wrapped, then close it
                body_ = lowpass_hiplock(poses[:-1], c["lp"], c["hiplock"], wrap=True)
                poses = body_ + [dict(body_[0])]
        else:
            st = final[c["start"]][0] if c["start"] else None
            en = final[c["end"]][0] if c["end"] else None
            poses = make_transition(guarded, st, en, *((c["blend"], c["blend"]) if c["blend"] else EDGE_BLEND))
        final[name] = poses
        r = measure(ctx, name, poses, c["loop"])
        r.update({"placement": tilt, "arms": ainfo, "leg_lift_deg": legfix})
        rep[name] = r
        PT.clear(arm)
    # continuity: pose jump (deg, worst bone) where a transition meets its start / end clip
    rep["chain_joint_deg"] = {}
    for n, c in clips.items():
        for x, y in ((c["start"], n), (n, c["end"])):
            if x and y:
                A, B = final[x][-1] if x != n else final[x][-1], final[y][0]
                rep["chain_joint_deg"]["%s>%s" % (x, y)] = round(math.degrees(max(qang(A[b][0], B[b][0]) for b in A)), 3)
    print("MESHY_JSON", json.dumps(rep))
    if sheet_dir:
        os.makedirs(sheet_dir, exist_ok=True)
        with open(os.path.join(sheet_dir, "meshy_report.json"), "w") as fh:
            json.dump(rep, fh, indent=1)
        seq = opt("--chain")  # review order, e.g. a,b,c (default: --clips order)
        seq = seq.split(",") if seq else list(clips)
        chain = [("%02d_%s" % (k, n), clips[n]["pose"], final[n]) for k, n in enumerate(seq)]
        tiles = review(ctx, chain, sheet_dir, step)
        if "--closeup" in a:
            tiles["close"] = closeups(ctx, chain, sheet_dir)
        with open(os.path.join(sheet_dir, "tiles.json"), "w") as fh:
            json.dump(tiles, fh)
    if not dst:
        return
    for name in clips:
        poses = final[name]
        act = bpy.data.actions.new(name)
        ad.action = act
        prev = {}
        for f, st in enumerate(poses):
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
        t = ad.nla_tracks.new()
        t.name = name
        t.strips.new(name, 0, act)
    PT.clear(arm)
    bpy.data.objects.remove(body)  # skeleton + clips only: three.js binds the tracks by bone name
    sc.frame_start, sc.frame_end = 0, max(len(p) for p in final.values())
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_skins=True,
                              export_yup=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_frame_range=False)
    print("QUAT_SIGN_FIXES", quat_sign_fix(dst))
    print("TIME_ZERO_FIX", TP.time_zero_fix(dst))


if __name__ == "__main__":
    main()
