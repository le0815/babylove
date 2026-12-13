"""A4.G2: authored touch / care reaction clips (react_<key>) for the Tripo baby, played as ADDITIVE
overlays on top of whatever base pose clip runs (stand_idle, highchair_idle, tub_idle, lie_idle,
sleep_idle).

Built on tripo_gestures.py (A4.G1): every reaction is a GEST-style spec (same channels: arm IK /
direct shoulder-elbow-wrist channels, head / torso / leg channels, finger curls, contact anchors,
monotone cubic keys) evaluated on a FROZEN base pose (the base clip's frame 0, cycles=0), so the
baked clip minus its frame 0 is a pure per-bone delta. tripo_gestures_merge.mjs (DELTA=1) turns
the baked full-pose take into delta tracks: rotation q_rel(t) = q(0)^-1 * q(t) (glTF local, post-
multiplied), translation t(t) - t(0); frame 0 is identity, so three.js plays them with
AnimationUtils.makeClipAdditive(clip) (a no-op on the values; it sets the additive blend mode) and
gets base * q_rel per bone.

Review: every clip is applied the same way (base pose at its own running frame, local rotation
post-multiplied by the delta) on each base pose it is meant for, measured (skin stretch, body
overlaps, mattress / floor) and rendered into assets/previews/3d/reactions/<clip>_<pose>.jpg
(game-like view + side view, 7 frames per row).

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_reactions.py -- --in <boy-v1-tex.glb> [--out <baked.glb>] \
      [--sheet <dir>] [--clips react_laugh,...] [--bases stand_idle,...] [--probe]
then merge the deltas into the build GLB (then npm run assets:3d):
  DELTA=1 NODES=bottle_grip node assets/3d/scripts/tripo_gestures_merge.mjs <build.glb> <baked.glb> <build.glb> <names>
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

import tripo_gestures as TG  # noqa: E402
from tripo_gestures import bias, kseq, osc, window, wob  # noqa: E402,F401

TP, PT, GR = TG.TP, TG.PT, TG.GR
V = PT.V
FPS = TG.FPS

# ------------------------------------------------------------------ setup (as tripo_gestures.main)
def load(src):
    TP.apply_refs(TP.room_refs(TP.ROOMS))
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
    ad.action = None
    for t in ad.nla_tracks:
        t.mute = True
    PT.clear(arm)
    TG.BASES.update(TP.CLIPS)
    ctx = TG.GCtx(arm, body)
    PT.set_axes(arm, ctx.H)
    GR.solve(arm, body)
    PT.clear(arm)
    return sc, arm, body, grips, ctx


def base_pose(ctx, base, f, cache, placed=True):
    """The base clip at its frame f (placed in its room frame unless placed=False)."""
    N, fn, _, _ = TG.BASES[base]
    if not cache.get("_base") == base:
        TP.setup_clip(ctx, base, cache)
        cache["_base"] = base
    cache["noplace"] = not placed
    fn(ctx.arm, f % N, cache)
    cache["noplace"] = False


def probe(ctx):
    arm = ctx.arm
    pb = arm.pose.bones
    inv = lambda p: [round(p.dot(V(1, 0, 0)) * 1000, 1), round(p.dot(V(0, 1, 0)) * 1000, 1), round(p.dot(V(0, 0, 1)) * 1000, 1)]
    out = {"H": ctx.H}
    X = ctx.rest
    hv = ctx.grp["head"]
    H = arm.data.bones["Head"].head_local
    P_ = X[hv] - np.array(H)
    f = P_ @ np.array(V(1, 0, 0)); u = P_ @ np.array(V(0, 0, 1)); l = P_ @ np.array(V(0, 1, 0))
    out["head_extent_flu_mm"] = [[round(float(a.min()) * 1000), round(float(a.max()) * 1000)] for a in (f, l, u)]
    # front-most head point near the centre line, by height band (face profile)
    prof = []
    for z0 in range(-40, 160, 10):
        m = (np.abs(l) < 0.01) & (u * 1000 >= z0) & (u * 1000 < z0 + 10)
        if m.any():
            prof.append((z0, round(float(f[m].max()) * 1000)))
    out["face_profile_u_f"] = prof
    for base in TP.CLIPS:
        c = {}
        base_pose(ctx, base, 0, c, placed=False)
        rel = lambda n, part="head": inv(getattr(pb[n], part) - pb["Head"].head)
        out[base] = {n: rel(n) for n in ("L_Clavicle", "L_Upperarm", "L_Forearm", "L_Hand", "R_Hand", "Spine02")}
        out[base]["L_Mid3_tail"] = rel("L_Mid3", "tail")
        out[base]["elbowL_deg"] = round(math.degrees((pb["L_Upperarm"].tail - pb["L_Upperarm"].head).angle(pb["L_Forearm"].tail - pb["L_Forearm"].head)), 1)
        out[base]["arm_len_mm"] = round(((pb["L_Upperarm"].tail - pb["L_Upperarm"].head).length + (pb["L_Forearm"].tail - pb["L_Forearm"].head).length) * 1000, 1)
        out[base]["head_axes"] = {k: [round(x, 2) for x in (pb["Head"].matrix.to_3x3() @ arm.data.bones["Head"].matrix_local.to_3x3().inverted() @ V(*v))] for k, v in (("F", (1, 0, 0)), ("U", (0, 0, 1)))}
        PT.clear(arm)
    return out

# ------------------------------------------------------------------ deltas, preview, render
_make_frame = TG.make_frame


def make_frame(spec):
    """tripo_gestures.make_frame plus an optional spec["post"](arm, t, cache) run after the
    layered frame (used for the standing bounce, a planted knee bend)."""
    fn = _make_frame(spec)
    post = spec.get("post")
    if not post:
        return fn

    def f2(arm, f, cache):
        fn(arm, f, cache)
        post(arm, f / spec["N"], cache)
    return f2


TG.make_frame = make_frame
ROOT_BONES = ("Pelvis",)


def ref_pose(ctx, spec):
    """The frozen base pose the clip is authored on (all channels zero): the delta reference. It is
    the clip's frame 0 except for the held loops (react_pet / cry / bottle start in their hold)."""
    cache = {}
    TP.setup_clip(ctx, spec["base"], cache)
    cache["ctx"] = ctx
    fn = _make_frame(dict(base=spec["base"], N=1, cycles=0, flutter=0.0))
    fn(ctx.arm, 0, cache)
    p = TG.capture(ctx.arm)
    PT.clear(ctx.arm)
    return p


def deltas(poses, spec, p0):
    """Per frame {bone: (q_rel, dloc)}: q_rel = q_ref^-1 q(t) (local, post-multiplied), dloc only
    for the Pelvis of clips that move it (spec pelvis=True)."""
    out = []
    for st in poses:
        d = {}
        for b, (q, loc) in st.items():
            if b in ROOT_BONES and not spec.get("pelvis"):
                continue
            q0 = p0[b][0]
            r = q0.inverted() @ q
            dl = (loc - p0[b][1]) if b in ROOT_BONES else Vector()
            if r.angle > 1e-4 or dl.length > 1e-6:
                d[b] = (r, dl)
        out.append(d)
    return out


def apply_delta(arm, d):
    pb = arm.pose.bones
    for b, (r, dl) in d.items():
        p = pb[b]
        p.rotation_quaternion = p.rotation_quaternion @ r
        if dl.length:
            p.location = p.location + dl
    PT.upd()


SUPPORT_WHERE = {}


def surface_check(ctx, base, X):
    """mm below the support (negative = through it): mattress z=0 for lie / sleep (whole body),
    floor z=0 for stand (feet), tray top for the high chair (hands / forearms in front of the
    belly cut-out), water is not a collider."""
    if base in LIE:
        i = int(X[:, 2].argmin())
        SUPPORT_WHERE[base] = str(ctx.dom[i])
        return round(float(X[i, 2]) * 1000, 1)
    if base == "stand_idle":
        return round(float(X[:, 2].min()) * 1000, 1)
    if base == "highchair_idle":
        z, ey = TP.REF["tray_z"], TP.REF["tray_edge_y"]
        arms = ctx.grp["armL"] | ctx.grp["armR"]
        A = X[arms]
        m = A[:, 1] < ey  # in front of the tray's inner edge (front = -Y)
        if not m.any():
            return 99.0
        return round(float((A[m, 2] - z).min()) * 1000, 1)
    return 99.0


def preview(ctx, name, base, D, every=3):
    """Base clip running from its frame 0 with the deltas post-multiplied; returns metrics and
    captured poses per frame."""
    arm = ctx.arm
    cache = {}
    poses, rows = {}, []
    N = len(D) - 1
    for f in range(N + 1):
        PT.clear(arm)
        base_pose(ctx, base, f, cache)
        if f % every == 0 or f == N:
            X0 = ctx.posed()
            s0 = ctx.stretch(X0)[0]
            o0 = {k: len(v) for k, v in ctx.overlaps(X0).items()}
        apply_delta(arm, D[f])
        poses[f] = TG.capture(arm)
        if f % every == 0 or f == N:
            X = ctx.posed()
            s = ctx.stretch(X)
            ov = {"%s/%s" % k: len(v) - o0.get(k, 0) for k, v in ctx.overlaps(X).items() if len(v) - o0.get(k, 0) > 0}
            rows.append({"f": f, "stretch_add": s[0] - s0, "max_ratio": s[2], "overlap": ov,
                         "support_mm": surface_check(ctx, base, X), **ctx.hand_dist(X)})
    worst = max(rows, key=lambda r: r["stretch_add"])
    rep = {"stretch_add_worst": worst["stretch_add"], "stretch_frame": worst["f"],
           "pct_edges": round(100.0 * worst["stretch_add"] / len(ctx.e), 3),
           "max_ratio": max(r["max_ratio"] for r in rows),
           "support_min_mm": min(r["support_mm"] for r in rows), "support_bone": SUPPORT_WHERE.get(base),
           "overlap_frames": {r["f"]: r["overlap"] for r in rows if r["overlap"]}}
    for k in rows[0]:
        if k.startswith("hand") and k.endswith("_mm"):
            rep[k + "_min"] = min(r[k] for r in rows)
    PT.clear(arm)
    return rep, poses


GAME_VIEW = {"stand_idle": (0, -1, 0.3), "highchair_idle": (0, -1, 0.35), "tub_idle": (0, -1, 0.5),
             "lie_idle": (0.0, -0.35, 1.0), "sleep_idle": (0.0, -0.35, 1.0), "bassinet_idle": (0.0, -0.35, 1.0)}
SIDE_VIEW = {"stand_idle": (1, -0.25, 0.08), "highchair_idle": (1, -0.25, 0.08), "tub_idle": (1, -0.25, 0.08),
             "lie_idle": (1, -0.15, 0.08), "sleep_idle": (1, -0.15, 0.08), "bassinet_idle": (1, -0.15, 0.08)}


def render(ctx, name, base, poses, frames, out, cam, ground, tag):
    TP.REVIEW_VIEWS = (("game", GAME_VIEW[base]), ("side", SIDE_VIEW[base]))
    TP.REVIEW_T = 300
    TP.render_review(ctx, tag, base, poses, frames, out, cam, ground)
    png = os.path.join(out, tag + ".png")
    img = bpy.data.images.load(png)
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 88
    img.save_render(os.path.join(out, tag + ".jpg"), scene=sc)
    bpy.data.images.remove(img)
    sc.render.image_settings.file_format = "PNG"
    os.remove(png)


# ------------------------------------------------------------------ bottle grip
def add_bottle_grip(arm, poses, f, spec):
    """Empty bottle_grip, child of the R_Hand bone, at the middle of the two palms in the held
    react_bottle pose; glTF axes: +Y along the bottle axis toward the nipple (the mouth end), +Z
    toward the baby's front-ish (orthogonal), +X = Y x Z. Blender local +Z = glTF +Y."""
    for pb in arm.pose.bones:
        pb.rotation_quaternion, pb.location = poses[f][pb.name]
    PT.upd()
    pb = arm.pose.bones
    pL = TG.contact_pt(arm, "L", "palm")
    pR = TG.contact_pt(arm, "R", "palm")
    c = (pL + pR) / 2
    mouth = TG.anchor_pt(arm, "Head", MOUTH)
    ax = (mouth - c).normalized()
    side = (pL - pR).normalized()
    fwd = side.cross(ax).normalized()
    x = ax.cross(fwd).normalized()
    m = Matrix((x, fwd, ax)).transposed().to_4x4()
    m.translation = c
    ob = bpy.data.objects.new("bottle_grip", None)
    ob.empty_display_type = "ARROWS"
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = "R_Hand"
    bpy.context.view_layer.update()
    ob.matrix_world = arm.matrix_world @ m
    bpy.context.view_layer.update()
    hand = pb["R_Hand"].matrix
    loc = hand.inverted() @ c
    rep = {"palm_gap_mm": round((pL - pR).length * 1000, 1),
           "grip_to_mouth_mm": round((mouth - c).length * 1000, 1),
           "axis_up_deg": round(math.degrees(math.asin(max(-1, min(1, ax.dot(V(0, 0, 1)))))), 1),
           "grip_rel_head_flu_mm": [round((c - pb["Head"].head).dot(V(*v)) * 1000, 1) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))],
           "local_in_R_Hand_bone_space_m": [round(v, 4) for v in loc]}
    PT.clear(arm)
    return ob, rep


def closeups(ctx, cam, out, keep, req):
    """Upper-body close-ups (3x the sheet scale) of chosen frames: game view, front, side."""
    arm = ctx.arm
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = 420
    for item in req:
        n, b, f = item.split(":")
        f = int(f)
        poses = keep.get((n, b))
        if not poses:
            continue
        f = min(poses, key=lambda k: abs(k - f))
        for pb in arm.pose.bones:
            pb.rotation_quaternion, pb.location = poses[f][pb.name]
        PT.upd()
        pb = arm.pose.bones
        c = (pb["L_Upperarm"].head + pb["R_Upperarm"].head) / 2 * 0.6 + pb["Head"].head * 0.4
        tiles = []
        for vn, vd in (("game", GAME_VIEW[b]), ("front", (0.35, -1, 0.15) if b not in LIE else (0.3, -0.2, 1)),
                       ("side", SIDE_VIEW[b])):
            PT.look(cam, c, vd, 0.2)
            p = os.path.join(out, "_cu_%s_%s.png" % (n, vn))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tiles.append(p)
        tag = "closeup_%s_%s_f%03d" % (n, b, f)
        TP.sheet(tiles, os.path.join(out, tag + ".png"), cols=3, T=420)
        for p in tiles:
            os.remove(p)
        png = os.path.join(out, tag + ".png")
        img = bpy.data.images.load(png)
        sc.render.image_settings.file_format = "JPEG"
        img.save_render(os.path.join(out, tag + ".jpg"), scene=sc)
        bpy.data.images.remove(img)
        sc.render.image_settings.file_format = "PNG"
        os.remove(png)

# ------------------------------------------------------------------ the reactions
MOUTH = (110, 0, 5)       # mouth centre, mm (f, l, u) from the Head bone's rest head
EYE = (96, 44, 62)        # left eye (lower lid), same frame (out of the 74 mm arm's reach)
CHEEK = (72, 84, -6)      # left cheek below / outside the eye: the closest a knuckle gets
TP.apply_pose_set(globals(), "tripo_reactions")  # A7.G: per-baby MOUTH / EYE / CHEEK (see tripo_poses.pose_set)
SEAT = ("highchair_idle", "tub_idle")
LIE = ("lie_idle", "sleep_idle", "bassinet_idle")


def sym(bone, off, kind):
    """Anchor for both hands; Head anchors are mirrored by make_frame, other bones here."""
    if bone == "Head":
        return {"L": (bone, off, kind), "R": (bone, off, kind)}
    return {"L": (bone, off, kind), "R": (bone, (off[0], -off[1], off[2]), kind)}


def pulses(amp, n, a=0.12, sharp=1.5, phase=0.0):
    """n one-sided pulses (0..amp), faded in / out."""
    return lambda t: amp * max(0.0, math.sin(math.pi * 2 * (n * t + phase))) ** sharp * window(t, a)


def held(v, *parts):
    """Loop channel: constant v plus whole-cycle sines [(amp, cycles, phase)] (t=0 equals t=1)."""
    return lambda t: v + sum(A * math.sin(2 * math.pi * (c * t + p)) for A, c, p in parts)


def ramp(v, t0=0.12, t1=0.88, a=0.1):
    """0 -> v by t0 (+a), hold, back to 0 at t1 (+a)."""
    return kseq((t0, 0), (t0 + a, v), (t1 - a, v), (t1, 0))


def plant_drop(arm, dz):
    """Standing: lower the pelvis by dz (m) with the soles kept in place (knees bend forward,
    thighs / calves solved as a two-bone chain per leg, feet keep their orientation)."""
    if dz <= 0:
        return
    pb = arm.pose.bones
    feet = {s: pb[s + "_Foot"].matrix.copy() for s in "LR"}
    pel = pb["Pelvis"]
    pel.matrix = Matrix.Translation(V(0, 0, -dz)) @ pel.matrix
    PT.upd()
    for s in "LR":
        th, ca, fo = pb[s + "_Thigh"], pb[s + "_Calf"], pb[s + "_Foot"]
        T = feet[s].translation.copy()
        for _ in range(3):
            S, K, A = th.head.copy(), ca.head.copy(), fo.head.copy()
            a, b = (K - S).length, (A - K).length
            D = T - S
            d = min(D.length, (a + b) * 0.999)
            dn = D.normalized()
            c = max(-1.0, min(1.0, (a * a + d * d - b * b) / (2 * a * d)))
            K2 = S + dn * (a * c) + V(1, 0, 0) * (a * math.sqrt(1 - c * c))  # knee forward
            PT.aim_vec(th, K - S, K2 - S)
            K_, A_ = ca.head.copy(), fo.head.copy()
            PT.aim_vec(ca, A_ - K_, T - K_)
        m = feet[s].copy()
        m.translation = fo.head.copy()
        fo.matrix = m
        PT.upd()


def lie_safe(s):
    """Lying: tilting the head back (hp < 0) or arching (tp < 0) drives the head / back into the
    mattress, so those channels keep only their forward part."""
    if s["base"] in LIE:
        for k in ("hp", "tp"):
            if k in s:
                v = s[k]
                s[k] = (lambda v_: (lambda t: max(0.0, TG.ch({"x": v_}, "x", t))))(v)
    return s


def spec_laugh(base):
    s = dict(base=base, N=42, cycles=0, flutter=0.0,
             Lclav=pulses(14, 3, 0.1), Rclav=pulses(14, 3, 0.1, phase=0.03),
             hp=kseq((0.15, -14), (0.5, -10), (0.82, -14)), hr=osc(6, 1.5, 0.0, 0.2), hy=osc(5, 1, 0.1, 0.25),
             tp=lambda t: (-5 + 2.5 * math.sin(2 * math.pi * 3 * t)) * window(t, 0.15),
             Lc=ramp(-0.2, 0.1, 0.9), Rc=ramp(-0.2, 0.1, 0.9),
             anchor=sym("Spine02", (62, 40, -8), "palm"), gap=2.0,
             Ltw=lambda t: (1.0 - 0.38 * max(0.0, math.sin(2 * math.pi * 3 * t + 1.2))) * window(t, 0.18),
             Rtw=lambda t: (1.0 - 0.38 * max(0.0, math.sin(2 * math.pi * 3 * t + 1.2))) * window(t, 0.18),
             Lpl=ramp(0.5), Rpl=ramp(0.5), Lroll=ramp(25), Rroll=ramp(25), Lflex=ramp(-10), Rflex=ramp(-10),
             shots=(0.12, 0.22, 0.35, 0.5, 0.62, 0.75, 0.9))
    if base in LIE:
        s.update(Lhip=pulses(18, 3, phase=0.1), Rhip=pulses(18, 3, phase=0.15), Lknee=pulses(-25, 3, phase=0.1),
                 Rknee=pulses(-25, 3, phase=0.15), Lpl=ramp(1.0), Rpl=ramp(1.0), Lpf=ramp(-0.6), Rpf=ramp(-0.6),
                 anchor=sym("Spine02", (48, 50, -15), "palm"))
    return lie_safe(s)


def spec_giggle(base):
    s = dict(base=base, N=42, cycles=0, flutter=0.0,
             tp=kseq((0.12, 0), (0.25, 9), (0.5, 7), (0.75, 9), (0.9, 0)),
             ty=lambda t: 12 * math.sin(2 * math.pi * 2 * t) * window(t, 0.15),
             tr=lambda t: 5 * math.sin(2 * math.pi * 2 * t + 0.6) * window(t, 0.15),
             hr=kseq((0.12, 0), (0.25, 11), (0.45, 8), (0.6, 12), (0.88, 0)),
             hp=kseq((0.12, 0), (0.25, 10), (0.6, 8), (0.88, 0)), hy=kseq((0.12, 0), (0.25, -12), (0.6, -8), (0.88, 0)),
             Rclav=kseq((0.12, 0), (0.25, 9), (0.6, 8), (0.88, 0)), Lclav=kseq((0.12, 0), (0.25, 5), (0.6, 4), (0.88, 0)),
             anchor=sym("Spine02", (84, 48, -14), "wrist"), Ltw=ramp(0.9, 0.08, 0.9, 0.12), Rtw=ramp(0.9, 0.1, 0.88, 0.12),
             Lpl=ramp(-0.4), Rpl=ramp(-0.4), Lroll=ramp(20), Rroll=ramp(20),
             shots=(0.12, 0.22, 0.32, 0.45, 0.6, 0.75, 0.88))
    if base == "stand_idle":
        s.update(pelvis=True, sway=lambda t: 4.0 * math.sin(2 * math.pi * 2 * t) * window(t, 0.15),
                 swt=lambda t: 1.5 * math.sin(2 * math.pi * 2 * t) * window(t, 0.15))
    else:
        s.update(Lhip=ramp(14, 0.1, 0.85, 0.15), Rhip=ramp(16, 0.12, 0.85, 0.15),
                 Lknee=ramp(18, 0.1, 0.85, 0.15), Rknee=ramp(20, 0.12, 0.85, 0.15))
    if base in LIE:
        s.update(Lpl=ramp(0.8), Rpl=ramp(0.8), Lpf=ramp(-0.6), Rpf=ramp(-0.6), anchor=sym("Spine02", (62, 58, -14), "wrist"))
    return lie_safe(s)


def _kick(cyc, ph, a=0.1):
    return lambda t: max(0.0, math.sin(2 * math.pi * (cyc * t + ph))) ** 1.3 * window(t, a)


def spec_kick(base):
    kL, kR = _kick(3, 0.0), _kick(3, 0.5)
    s = dict(base=base, N=36, cycles=0, flutter=0.0,
             hp=kseq((0.15, -6), (0.85, -6)), Lclav=pulses(5, 3), Rclav=pulses(5, 3, phase=0.5),
             shots=(0.08, 0.17, 0.33, 0.42, 0.5, 0.67, 0.83))
    if base in LIE:
        s.update(Lhip=lambda t: 34 * kL(t), Rhip=lambda t: 34 * kR(t), Lknee=lambda t: -62 * kL(t), Rknee=lambda t: -62 * kR(t),
                 Lfoot=lambda t: 22 * kL(t), Rfoot=lambda t: 22 * kR(t))
    else:  # seated: the thighs rest on the seat, the calves swing out
        s.update(Lhip=lambda t: 8 * kL(t), Rhip=lambda t: 8 * kR(t), Lknee=lambda t: -55 * kL(t), Rknee=lambda t: -55 * kR(t),
                 Lfoot=lambda t: 15 * kL(t), Rfoot=lambda t: 15 * kR(t))
    return lie_safe(s)


def spec_kick_side(base, side):
    """A5.M1: react_kick_L / react_kick_R: the touched leg kicks (3 kicks), the other one only stirs (a fifth of
    it, half a beat later), so a tap on one foot answers with that foot."""
    s = spec_kick(base)
    k1, k2 = _kick(3, 0.0), _kick(3, 0.5)
    o = "R" if side == "L" else "L"
    lie = base in LIE
    hip, knee, foot = (34, -62, 22) if lie else (8, -55, 15)
    s.update({side + "hip": lambda t: hip * k1(t), side + "knee": lambda t: knee * k1(t), side + "foot": lambda t: foot * k1(t),
              o + "hip": lambda t: 0.2 * hip * k2(t), o + "knee": lambda t: 0.2 * knee * k2(t), o + "foot": lambda t: 0.2 * foot * k2(t)})
    s["Lclav" if side == "L" else "Rclav"] = pulses(5, 3)
    s["Rclav" if side == "L" else "Lclav"] = lambda t: 0.0
    return lie_safe(s)


def spec_kick_stand(base):
    # three happy bounces: knees dip (planted feet), arms fly up / out on every rise
    dip = lambda t: (0.5 - 0.5 * math.cos(2 * math.pi * 3 * t)) * window(t, 0.06)
    bounce = lambda t: (1.0 - (0.5 - 0.5 * math.cos(2 * math.pi * 3 * t + math.pi * 0.35))) * window(t, 0.15)
    return dict(base=base, N=36, cycles=0, pelvis=True, flutter=0.0,
                post=lambda arm, t, cache: plant_drop(arm, 0.022 * dip(t)),
                Lab=lambda t: (12 + 34 * bounce(t)) * window(t, 0.12), Rab=lambda t: (12 + 34 * bounce(t)) * window(t, 0.12),
                Lsw=lambda t: 26 * bounce(t), Rsw=lambda t: 26 * bounce(t),
                Lclav=lambda t: 10 * bounce(t), Rclav=lambda t: 10 * bounce(t),
                Lel=lambda t: (12 + 15 * bounce(t)) * window(t, 0.12), Rel=lambda t: (12 + 15 * bounce(t)) * window(t, 0.12),
                hp=lambda t: (-8 + 5 * bounce(t)) * window(t, 0.12),
                tp=lambda t: 4 * dip(t), shots=(0.1, 0.17, 0.27, 0.33, 0.43, 0.5, 0.6))


def spec_pet(base):
    # loop: the head leans (rolls) into a hand above it and nuzzles, shoulders slightly up
    return dict(base=base, N=30, cycles=0, flutter=0.0, loop=True,
                hr=held(11, (3, 1, 0.0)), hp=held(-5, (2, 1, 0.25)), hy=held(7, (2.5, 1, 0.1)),
                Lclav=held(6, (1.5, 1, 0.3)), Rclav=held(6, (1.5, 1, 0.3)), tp=held(-2), tr=held(2.5, (1, 1, 0.0)),
                shots=(0.0, 0.14, 0.28, 0.43, 0.57, 0.71, 0.86))


def spec_soothe(base):
    br = kseq((0.08, 0), (0.32, 1.0), (0.42, 1.0), (0.75, -1.0), (0.9, -0.8))  # in, out, settle
    k = lambda v_in, v_out: (lambda t: (v_in * max(0.0, ch_(br, t)) + v_out * max(0.0, -ch_(br, t))))
    return dict(base=base, N=60, cycles=0, flutter=0.0,
                Lclav=k(11, -4), Rclav=k(11, -4), tp=k(-6, 5), hp=k(-8, 6), hr=k(0, 5),
                Lcsh=k(-4, 2), Rcsh=k(-4, 2), Lel=k(-5, 6), Rel=k(-5, 6),
                shots=(0.1, 0.22, 0.35, 0.5, 0.65, 0.78, 0.92))


def ch_(keys, t):
    return TG.ch({"x": keys}, "x", t)


def spec_refuse(base):
    s = dict(base=base, N=36, cycles=0, flutter=0.0,
                hy=kseq((0.08, 0), (0.22, -30), (0.4, 24), (0.58, -28), (0.74, 16), (0.92, 0)),
                hp=kseq((0.1, 0), (0.25, -8), (0.75, -8), (0.92, 0)), hr=kseq((0.08, 0), (0.22, 6), (0.4, -5), (0.58, 6), (0.75, -3), (0.92, 0)),
                ty=kseq((0.08, 0), (0.22, -10), (0.4, 7), (0.58, -9), (0.75, 4), (0.92, 0)), tp=kseq((0.1, 0), (0.25, -5), (0.75, -5), (0.92, 0)),
                anchor={"R": ("Spine02", (230, -55, 45), "wrist")}, mirror_anchor=False,
                Rtw=kseq((0.1, 0), (0.25, 1.0), (0.7, 1.0), (0.88, 0)), Rflex=ramp(-45, 0.12, 0.88, 0.14),
                Rroll=ramp(-25), Rclav=ramp(6), Rprot=ramp(10),
                Lel=ramp(15), shots=(0.1, 0.22, 0.32, 0.4, 0.58, 0.75, 0.88))
    if base in LIE:  # lying: the push swats out to the side (seen from above; straight up is foreshortened)
        s["anchor"] = {"R": ("Spine02", (70, -200, 40), "wrist")}
    return lie_safe(s)


def spec_cry(base):
    # loop: fists up beside the cheeks, shoulders shake (sobs), head back a little, slow leg kicks
    s = dict(base=base, N=60, cycles=0, flutter=0.0, loop=True, guard=False,
             anchor=sym("Head", (82, 72, -22), "fist"), gap=2.0,
             Ltw=held(1.0), Rtw=held(1.0), Lpl=held(0.7), Rpl=held(0.7),
             Lc=held(0.85, (0.05, 2, 0.0)), Rc=held(0.85, (0.05, 2, 0.5)), LcT=held(0.3), RcT=held(0.3),
             Lroll=held(15), Rroll=held(15), Lflex=held(15), Rflex=held(15),
             Lclav=held(6, (4, 6, 0.0)), Rclav=held(6, (4, 6, 0.05)),
             hp=held(-8, (2, 6, 0.1)), hy=held(0, (5, 2, 0.0)), hr=held(0, (4, 1, 0.2)),
             tp=held(2, (1.5, 6, 0.1)),
             shots=(0.0, 0.14, 0.28, 0.43, 0.57, 0.71, 0.86))
    if base != "stand_idle":
        s.update(Lhip=held(-6, (10, 2, 0.0)), Rhip=held(-6, (10, 2, 0.5)),
                 Lknee=held(-12, (22, 2, 0.0)), Rknee=held(-12, (22, 2, 0.5)))
    return lie_safe(s)


def spec_yawn(base):
    up = kseq((0.1, 0), (0.35, 1.0), (0.58, 1.0), (0.85, 0))
    return lie_safe(dict(base=base, N=54, cycles=0, flutter=0.0,
                anchor=sym("Spine02", (45, 175, 55), "wrist"), Ltw=up, Rtw=up, gap=2.0,
                Lflex=kseq((0.15, 0), (0.38, -35), (0.58, -35), (0.82, 0)), Rflex=kseq((0.15, 0), (0.38, -35), (0.58, -35), (0.82, 0)),
                Lc=kseq((0.15, 0), (0.38, -0.25), (0.58, -0.25), (0.75, 0.25), (0.92, 0)), Rc=kseq((0.15, 0), (0.38, -0.25), (0.58, -0.25), (0.75, 0.25), (0.92, 0)),
                Lclav=kseq((0.1, 0), (0.38, 12), (0.58, 12), (0.85, 0)), Rclav=kseq((0.1, 0), (0.38, 12), (0.58, 12), (0.85, 0)),
                tp=kseq((0.1, 0), (0.4, -10), (0.58, -10), (0.85, 2), (0.95, 0)),
                hp=kseq((0.08, 0), (0.38, -18), (0.6, -16), (0.85, 5), (0.95, 0)), hr=kseq((0.3, 0), (0.45, 6), (0.62, 4), (0.85, 0)),
                shots=(0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88)))


RUB = [0.0]


def _wake_pre(spec, t):
    # rub: the eye anchor slides up and down (3 strokes) while the hand is there
    w = math.sin(2 * math.pi * 3 * (t - 0.55) / 0.3) if 0.55 <= t <= 0.85 else 0.0
    spec["anchor"]["R"] = ("Head", (CHEEK[0], CHEEK[1], CHEEK[2] + 8 * w), "knuckle")


def spec_wake(base):
    st = kseq((0.06, 0), (0.22, 1.0), (0.32, 1.0), (0.45, 0))
    s = dict(base=base, N=48, cycles=0, flutter=0.0, pre=_wake_pre,
             anchor={"L": ("Spine02", (45, 175, 55), "wrist"), "R": ("Head", CHEEK, "knuckle")}, gap=2.0,
             Ltw=st, Rtw=kseq((0.06, 0), (0.2, 0.0), (0.5, 1.0), (0.86, 1.0), (0.97, 0)),
             Lflex=kseq((0.06, 0), (0.22, -30), (0.32, -30), (0.45, 0)),
             Rc=kseq((0.4, 0), (0.5, 0.75), (0.86, 0.75), (0.97, 0)), Rroll=kseq((0.4, 0), (0.5, 40), (0.86, 40), (0.97, 0)),
             Rpl=kseq((0.4, 0), (0.5, 0.8), (0.86, 0.8), (0.97, 0)),
             Lclav=kseq((0.06, 0), (0.22, 10), (0.32, 10), (0.45, 0)), Rclav=kseq((0.45, 0), (0.55, 10), (0.86, 10), (0.97, 0)),
             tp=kseq((0.06, 0), (0.22, -8), (0.32, -8), (0.45, 0)),
             hp=kseq((0.06, 0), (0.22, -12), (0.32, -12), (0.45, 0), (0.55, 10), (0.86, 10), (0.97, 0)),
             hr=kseq((0.45, 0), (0.55, 16), (0.86, 16), (0.97, 0)), hy=kseq((0.45, 0), (0.55, -10), (0.86, -10), (0.97, 0)),
             shots=(0.12, 0.25, 0.42, 0.55, 0.65, 0.75, 0.9))
    s["anchor"] = dict(s["anchor"])
    if base in LIE:  # lying: the elbow rises off the mattress instead of going under the head
        s.update(Rpf=kseq((0.4, 0), (0.5, 0.5), (0.86, 0.5), (0.97, 0)))
    return lie_safe(s)


def spec_bottle(base):
    # loop: both hands up at the bottle (palms in, curled around it), head bobs with the sucking
    return dict(base=base, N=60, cycles=0, flutter=0.0, loop=True, guard=False,
                anchor={"L": ("Head", (MOUTH[0] + 5, 28, MOUTH[2] - 64), "palm"), "R": ("Head", (MOUTH[0] + 5, 28, MOUTH[2] - 64), "palm")},
                gap=2.0, Ltw=held(1.0), Rtw=held(1.0), Lpl=held(0.6), Rpl=held(0.6),
                Lroll=held(55), Rroll=held(55), Lc=held(0.65, (0.04, 4, 0.0)), Rc=held(0.65, (0.04, 4, 0.0)), LcT=held(0.2), RcT=held(0.2),
                Lclav=held(6), Rclav=held(6), Lprot=held(16), Rprot=held(16),
                hp=held(15, (3, 4, 0.0)), tp=held(5, (1, 4, 0.1)),
                shots=(0.0, 0.14, 0.28, 0.43, 0.57, 0.71, 0.86))


# clip name -> (spec maker, authoring base, preview bases)
ALL_B = ("stand_idle", "highchair_idle", "tub_idle", "lie_idle")
REACT = {
    "react_laugh": (spec_laugh, "stand_idle", ("stand_idle",)),
    "react_laugh_seat": (spec_laugh, "highchair_idle", ("highchair_idle",)),
    "react_laugh_tub": (spec_laugh, "tub_idle", ("tub_idle",)),
    "react_laugh_lie": (spec_laugh, "lie_idle", ("lie_idle",)),
    "react_giggle": (spec_giggle, "stand_idle", ("stand_idle",)),
    "react_giggle_seat": (spec_giggle, "highchair_idle", ("highchair_idle",)),
    "react_giggle_tub": (spec_giggle, "tub_idle", ("tub_idle",)),
    "react_giggle_lie": (spec_giggle, "lie_idle", ("lie_idle",)),
    "react_kick": (spec_kick, "lie_idle", ("lie_idle",)),
    "react_kick_seat": (spec_kick, "highchair_idle", SEAT),
    "react_kick_stand": (spec_kick_stand, "stand_idle", ("stand_idle",)),
    "react_pet": (spec_pet, "stand_idle", ALL_B[:3]),
    "react_pet_lie": (lambda b: lie_safe(spec_pet(b)), "lie_idle", ("lie_idle",)),
    "react_soothe": (spec_soothe, "stand_idle", ALL_B[:3]),
    "react_soothe_lie": (lambda b: lie_safe(spec_soothe(b)), "lie_idle", ("lie_idle",)),
    "react_refuse": (spec_refuse, "stand_idle", ("stand_idle",)),
    "react_refuse_seat": (spec_refuse, "highchair_idle", SEAT),
    "react_refuse_lie": (spec_refuse, "lie_idle", ("lie_idle",)),
    "react_cry": (spec_cry, "stand_idle", ("stand_idle",)),
    "react_cry_seat": (spec_cry, "highchair_idle", ("highchair_idle",)),
    "react_cry_tub": (spec_cry, "tub_idle", ("tub_idle",)),
    "react_cry_lie": (spec_cry, "lie_idle", ("lie_idle",)),
    "react_yawn": (spec_yawn, "stand_idle", SEAT + ("stand_idle",)),
    "react_yawn_lie": (spec_yawn, "lie_idle", ("lie_idle",)),
    "react_yawn_sleep": (spec_yawn, "sleep_idle", ("sleep_idle",)),
    "react_wake": (spec_wake, "sleep_idle", ("sleep_idle",) + ALL_B),
    "react_bottle": (spec_bottle, "highchair_idle", ALL_B),
}
# A5.M1: reactions in the bassinet, additive on bassinet_idle (the game played the *_lie deltas there, blended
# toward lie_idle frame 0). react_yawn_sleep keeps its name and is now authored on bassinet_idle too.
SLEEP_B = ("bassinet_idle",)
REACT.update({
    "react_laugh_sleep": (spec_laugh, "bassinet_idle", SLEEP_B),
    "react_giggle_sleep": (spec_giggle, "bassinet_idle", SLEEP_B),
    "react_kick_sleep": (spec_kick, "bassinet_idle", SLEEP_B),
    "react_pet_sleep": (lambda b: lie_safe(spec_pet(b)), "bassinet_idle", SLEEP_B),
    "react_soothe_sleep": (lambda b: lie_safe(spec_soothe(b)), "bassinet_idle", SLEEP_B),
    "react_refuse_sleep": (spec_refuse, "bassinet_idle", SLEEP_B),
    "react_cry_sleep": (spec_cry, "bassinet_idle", SLEEP_B),
    "react_yawn_sleep": (spec_yawn, "bassinet_idle", SLEEP_B),
})
# A5.M1: one-leg kicks, react_kick_<L|R><kick suffix> (lie: none, seat / tub: _seat, bassinet: _sleep)
for _sd in "LR":
    REACT.update({
        "react_kick_" + _sd: ((lambda s_: lambda b: spec_kick_side(b, s_))(_sd), "lie_idle", ("lie_idle",)),
        "react_kick_%s_seat" % _sd: ((lambda s_: lambda b: spec_kick_side(b, s_))(_sd), "highchair_idle", SEAT),
        "react_kick_%s_sleep" % _sd: ((lambda s_: lambda b: spec_kick_side(b, s_))(_sd), "bassinet_idle", SLEEP_B),
    })

# ------------------------------------------------------------------ main
_mf = make_frame


def make_frame2(spec):
    fn = _mf(spec)
    pre = spec.get("pre")
    if not pre:
        return fn

    def f3(arm, f, cache):
        pre(spec, f / spec["N"])
        fn(arm, f, cache)
    return f3


TG.make_frame = make_frame2


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    sc, arm, body, grips, ctx = load(opt("--in"))
    if "--probe" in a:
        print("PROBE_JSON", json.dumps(probe(ctx)))
        return
    names = opt("--clips").split(",") if opt("--clips") else list(REACT)
    only_b = opt("--bases").split(",") if opt("--bases") else None
    sheet_dir, dst = opt("--sheet"), opt("--out")
    if opt("--patch"):
        exec(opt("--patch"), globals())
    rep = {}
    baked, D_all, refs = {}, {}, {}
    for n in names:
        mk, base, _ = REACT[n]
        TG.GEST[n] = mk(base)
        r, poses = TG.measure(ctx, n, 3)
        r = {k: v for k, v in r.items() if k in ("seconds", "base", "over_1_5x_worst", "worst_frame", "stretch_where", "overlap_max_tris",
                                                 "overlap_frames", "seam_end_vs_base_f0_deg", "reach_short_mm", "anchor_clearance_min_mm", "flip_repairs", "speed_limit",
                                                 "guard_moves_mm")}
        ref = ref_pose(ctx, TG.GEST[n])
        refs[n] = ref
        D = deltas(poses, TG.GEST[n], ref)
        bones = sorted({b for d in D for b in d})
        r["bones"] = bones
        r["max_delta_deg"] = {b: round(max(math.degrees(d[b][0].angle) for d in D if b in d), 1) for b in bones}
        r["start_delta_deg"] = round(max((math.degrees(D[0][b][0].angle) for b in D[0]), default=0), 2)
        r["loop_seam_deg"] = round(max((math.degrees(D[0].get(b, (Quaternion(), 0))[0].rotation_difference(D[-1].get(b, (Quaternion(), 0))[0]).angle)
                                        for b in bones), default=0), 3)
        baked[n], D_all[n] = poses, D
        rep[n] = {"author": r}
        print("REACT", n, json.dumps(r))
    if sheet_dir:
        os.makedirs(sheet_dir, exist_ok=True)
        cam, plane = TP.scene_setup(sc)
        sc.eevee.taa_render_samples = 12
        keep = {}
        for n in names:
            spec = TG.GEST[n]
            N = spec["N"]
            frames = sorted({int(round(N * x)) for x in spec["shots"]})
            for b in REACT[n][2]:
                if only_b and b not in only_b:
                    continue
                m, poses = preview(ctx, n, b, D_all[n])
                keep[(n, b)] = poses
                rep[n][b] = m
                print("PREVIEW", n, b, json.dumps(m))
                render(ctx, n, b, poses, frames, sheet_dir, cam, plane, "%s_%s" % (n, b))
        if opt("--closeups"):
            plane.hide_render = True
            closeups(ctx, cam, sheet_dir, keep, opt("--closeups").split(","))
        bpy.data.objects.remove(plane)
        bpy.data.objects.remove(cam)
        with open(os.path.join(sheet_dir, "reactions_report.json"), "w") as fh:
            json.dump(rep, fh, indent=1, default=str)
    if not dst:
        return
    ad = arm.animation_data
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    extra = []
    if "react_bottle" in baked:
        sp = TG.GEST["react_bottle"]
        ob, g = add_bottle_grip(arm, baked["react_bottle"], int(sp["N"] * 0.25), sp)
        extra.append(ob)
        rep["bottle_grip"] = g
        print("BOTTLE_GRIP", json.dumps(g))
    takes = []
    for n in names:
        takes.append((n, baked[n]))
        if TG.GEST[n].get("loop"):
            takes.append(("_ref_" + n, [refs[n], refs[n]]))  # the delta reference of a held loop
    for n, seq in takes:
        act = bpy.data.actions.new(n)
        ad.action = act
        prev = {}
        for f, st in enumerate(seq):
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
    PT.clear(arm)
    sc.frame_start, sc.frame_end = 0, 60
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm, body] + grips + extra:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_skins=True,
                              export_morph=True, export_yup=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                              export_frame_range=False)
    print("QUAT_SIGN_FIXES", TG.quat_sign_fix(dst))
    print("TIME_ZERO_FIX", TP.time_zero_fix(dst))
    print("REACT_JSON", json.dumps(rep, default=str))


if __name__ == "__main__":
    main()
