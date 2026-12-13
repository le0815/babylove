"""A4.G3-A: the bassinet sleep chain for the Tripo baby, full-body takes (not additive):

  bassinet_idle(_b, _c)  awake in the bassinet (tripo_poses.BI, tripo_gestures GEST bassinet_idle_b / _c)
  fall_asleep   96 f (3.2 s)  from bassinet_idle frame 0: yawn, the arms stretch up beside the head (straight,
                              hands lifted off the mattress), legs stretch, then the arms settle slowly onto the
                              chest while the whole body eases into the sleep pose (head turns to the side);
                              ends exactly on sleep_idle frame 0
  wake_up       84 f (2.8 s)  from sleep_idle frame 0: both arms stretch up, the right knuckles rub the side of the head by the cheek
                              (3 small strokes) while the head turns back up, then the hand goes back onto the
                              chest; ends exactly on bassinet_idle frame 0

A transition is a GEST spec (tripo_gestures.make_frame) on a cross-fade base: per frame the start clip at its
running frame (from 0) and the end clip at the frame that reaches its frame 0 on the last frame, each with its
own contact solve, local rotations slerped by w(t) (eased) and the placement (rotation about X + translation)
blended the same way; the gesture channels (stretch anchors, finger splay, legs, head) ride on top, start and
end at 0. Fingers are written absolutely by make_frame, so the base finger curls (with their fidget) are given
as channels too. Hands / forearms are kept out of the trunk and above the mattress (make_frame guard); hands
anchored beside / on the head keep a skin gap to the head and torso.

Review: every frame is measured (skin stretch over the clip's own start, body overlaps, mattress, wrist speed)
and the whole chain bassinet_idle -> fall_asleep -> sleep_idle -> wake_up -> bassinet_idle is rendered at the
game's top-down bassinet view (and a side view), one tile per 0.2 s, into <sheet>/chain_*.jpg.

Run (Blender 5.3 flatpak, absolute paths; through the shared lock):
  flock /tmp/claude-1000/blender.lock flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_sleep.py -- --in <boy-v1-tex.glb> [--out <baked.glb>] [--sheet <dir>] \
      [--clips bassinet_idle,bassinet_idle_b,bassinet_idle_c,fall_asleep,wake_up] [--every 6]
then merge into the build GLB (and npm run assets:3d):
  node assets/3d/scripts/tripo_gestures_merge.mjs <build.glb> <baked.glb> <build.glb> bassinet_idle,bassinet_idle_b,...
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import tripo_reactions as TR  # noqa: E402  (load, render helpers; make_frame with pre / post hooks)
from tripo_gestures import kseq  # noqa: E402

TG, TP, PT = TR.TG, TR.TP, TR.PT
V = PT.V
FPS = TG.FPS
TAU = 2 * math.pi


def ease(t0, t1):
    def f(t):
        x = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
        return x * x * x * (x * (6 * x - 15) + 10)  # smootherstep: zero speed and acceleration at both ends
    return f


def base_fingers(base, s):
    """tripo_poses.fingers_lr of a lying base clip at its time tb (0..1)."""
    C = TP.LIE_CFG[base]
    amp = C.get("fidget", 0.1 if base == "lie_idle" else 0.04)
    ph = 0.0 if s == "L" else 0.4
    return lambda tb: C["fingers"] + amp * math.sin(TAU * (2 * tb + ph))


def G_parts(cache):
    return cache["tilt"], Vector(cache["G"].translation)


def xfade(name, A, B, N, w):
    """Register the cross-fade base <name>: clip A from its frame 0, clip B reaching its frame 0 at f = N."""
    NA, NB = TG.BASES[A][0], TG.BASES[B][0]
    subs = {}

    def frames(f):
        return f % NA, (NB - (N - f)) % NB

    def fn(arm, f, cache, N_=None):
        ctx = cache["ctx"]
        cA, cB = subs.setdefault("A", {}), subs.setdefault("B", {})
        fa, fb = frames(f)
        TR.base_pose(ctx, A, fa, cA, placed=False)
        qa = TG.capture(arm)
        TR.base_pose(ctx, B, fb, cB, placed=False)
        qb = TG.capture(arm)
        k = w(f / N)
        for pb in arm.pose.bones:
            a, la = qa[pb.name]
            b, lb = qb[pb.name]
            if a.dot(b) < 0:
                b = -b
            pb.rotation_quaternion = a.slerp(b, k)
            pb.location = la.lerp(lb, k)
        PT.upd()
        (ta, tra), (tb, trb) = G_parts(cA), G_parts(cB)
        G = Matrix.Translation(tra.lerp(trb, k)) @ Matrix.Rotation(math.radians(ta + (tb - ta) * k), 4, "X")
        cache["G"], cache["tilt"] = G, ta + (tb - ta) * k
        if not cache.get("noplace"):
            TP.place(arm, G)

    def neutral(arm):
        TP.lie_neutral(arm, TP.LIE_CFG[A])

    TP.CLIPS[name] = (2 * N, fn, neutral, "lie")  # 2N with the spec's cycles=0.5: make_frame hands fn f itself (f = N included)
    TG.BASES[name] = TP.CLIPS[name]
    TG.BASE_FING[name] = 0.0  # the fingers come from the channels (fingers_x below)
    TG.GUARD_PLANE[name] = lambda: 0.0
    TP.LIE_NAMES = TP.LIE_NAMES + (name,)
    return frames


def fingers_x(A, B, N, w, frames, s, extra=None):
    fA, fB = base_fingers(A, s), base_fingers(B, s)
    NA, NB = TG.BASES[A][0], TG.BASES[B][0]

    def f(t):
        fa, fb = frames(t * N)
        k = w(t)
        v = fA(fa / NA) * (1 - k) + fB(fb / NB) * k
        return v + (TG.ch({"x": extra}, "x", t) if extra is not None else 0.0)
    return f


# ------------------------------------------------------------------ the takes
STRETCH = (26, 122, 8)   # beside the head, out and a little up (mm, f/l/u from the Head bone's rest head; mirrored for R)
RUB = (34, 112, 2)       # the side of the head beside the cheek, just inside the stretch point (reachable: the
                         # face itself, like react_wake's cheek / eye anchors, is 30-70 mm out of these short arms' reach)
TP.apply_pose_set(globals(), "tripo_sleep")  # A7.G: per-baby STRETCH / RUB
SPECS = {}


def spec_fall():
    N = 96
    w = ease(0.36, 0.95)
    frames = xfade("_x_fall", "bassinet_idle", "sleep_idle", N, w)
    up = kseq((0.06, 0), (0.3, 1.0), (0.47, 1.0), (0.82, 0))
    s = dict(base="_x_fall", N=N, cycles=0.5, flutter=0.03, flutter_cycles=2.0,
             anchor={"L": ("Head", STRETCH, "knuckle"), "R": ("Head", STRETCH, "knuckle")}, gap=2.0,
             clear=("head", "torso"), Ltw=up, Rtw=kseq((0.08, 0), (0.32, 1.0), (0.47, 1.0), (0.84, 0)),
             Lflex=kseq((0.12, 0), (0.32, -30), (0.47, -30), (0.72, 0)), Rflex=kseq((0.14, 0), (0.34, -28), (0.47, -28), (0.74, 0)),
             Lclav=kseq((0.08, 0), (0.32, 5), (0.47, 5), (0.8, 0)), Rclav=kseq((0.08, 0), (0.32, 5), (0.47, 5), (0.8, 0)),
             Lknee=kseq((0.08, 0), (0.3, -14), (0.48, -14), (0.75, 0)), Rknee=kseq((0.1, 0), (0.32, -12), (0.48, -12), (0.77, 0)),
             Lfoot=kseq((0.08, 0), (0.3, 10), (0.48, 10), (0.75, 0)), Rfoot=kseq((0.1, 0), (0.32, 10), (0.48, 10), (0.77, 0)),
             hr=kseq((0.12, 0), (0.32, 5), (0.48, 4), (0.72, 0)),
             shots=(0.0, 0.15, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0))
    for sd in "LR":
        s[sd + "c"] = fingers_x("bassinet_idle", "sleep_idle", N, w, frames, sd,
                                kseq((0.1, 0), (0.3, -0.3), (0.47, -0.3), (0.68, 0.08), (0.85, 0)))
    return s


def _wake_pre(spec, t):
    k = ease(0.34, 0.52)(t)
    rub = math.sin(TAU * 3 * (t - 0.54) / 0.24) * 5.0 if 0.54 <= t <= 0.78 else 0.0
    off = tuple(a + (b - a) * k for a, b in zip(STRETCH, RUB))
    spec["anchor"]["R"] = ("Head", (off[0] + rub * 0.5, off[1], off[2] + rub), "knuckle")


def spec_wake():
    N = 84
    w = ease(0.1, 0.62)
    frames = xfade("_x_wake", "sleep_idle", "bassinet_idle", N, w)
    s = dict(base="_x_wake", N=N, cycles=0.5, flutter=0.03, flutter_cycles=2.0, pre=_wake_pre,
             anchor={"L": ("Head", STRETCH, "knuckle"), "R": ("Head", STRETCH, "knuckle")}, gap=2.0,
             clear=("head", "torso"),
             Ltw=kseq((0.04, 0), (0.26, 1.0), (0.36, 1.0), (0.62, 0)),
             Rtw=kseq((0.04, 0), (0.26, 1.0), (0.78, 1.0), (1.0, 0)),
             Lflex=kseq((0.06, 0), (0.26, -28), (0.36, -28), (0.56, 0)), Rflex=kseq((0.06, 0), (0.26, -28), (0.34, -20), (0.5, 0)),
             Rroll=kseq((0.36, 0), (0.5, 30), (0.78, 30), (0.96, 0)),
             Lclav=kseq((0.04, 0), (0.26, 5), (0.36, 5), (0.6, 0)), Rclav=kseq((0.04, 0), (0.26, 5), (0.78, 4), (0.98, 0)),
             Lknee=kseq((0.04, 0), (0.24, -8), (0.36, -8), (0.58, 0)), Rknee=kseq((0.06, 0), (0.26, -7), (0.36, -7), (0.6, 0)),
             Lfoot=kseq((0.04, 0), (0.24, 10), (0.36, 10), (0.58, 0)), Rfoot=kseq((0.06, 0), (0.26, 10), (0.36, 10), (0.6, 0)),
             hr=kseq((0.42, 0), (0.54, 9), (0.78, 9), (0.94, 0)), hy=kseq((0.42, 0), (0.54, -6), (0.78, -6), (0.94, 0)),
             shots=(0.0, 0.12, 0.26, 0.36, 0.46, 0.56, 0.66, 0.78, 0.9, 1.0))
    s["anchor"] = dict(s["anchor"])
    s["Lc"] = fingers_x("sleep_idle", "bassinet_idle", N, w, frames, "L",
                        kseq((0.04, 0), (0.24, -0.3), (0.36, -0.3), (0.56, 0)))
    s["Rc"] = fingers_x("sleep_idle", "bassinet_idle", N, w, frames, "R",
                        kseq((0.04, 0), (0.24, -0.3), (0.34, -0.25), (0.48, 0.55), (0.8, 0.55), (0.98, 0)))
    return s


TAKES = {"fall_asleep": spec_fall, "wake_up": spec_wake}
ORDER = ["bassinet_idle", "bassinet_idle_b", "bassinet_idle_c", "fall_asleep", "wake_up", "sleep_idle", "sleep_idle_b",
         "sleep_idle_c"]  # sleep_idle(_b, _c) re-baked: stick arms (tripo_poses.ride_stick), same poses


# ------------------------------------------------------------------ measuring
def measure(ctx, name):
    """Bake one clip; per frame: >1.5x edges over the clip's frame 0 (the rig's lying pose already has some
    at the shoulders), new body overlaps (vs frame 0), mattress (lowest skin z, placed frame), hand skin to
    head / torso, wrist speed (m/s, placed frame)."""
    arm = ctx.arm
    if name in TP.CLIPS and name not in TG.GEST and name not in TAKES:
        rep, poses = TP.measure_clip(ctx, name)
        return {k: rep[k] for k in ("frames", "seconds", "over_1_5x_worst", "max_ratio", "overlap_max_tris", "loop_err_deg",
                                    "zmin_mm", "arms_zmin_mm", "legs_zmin_mm", "handL_body_mm", "handR_body_mm", "flip_repairs", "speed_limit") if k in rep}, poses
    if name in TAKES:
        TG.GEST[name] = TAKES[name]()
    rep, poses = TG.measure(ctx, name, 2)
    keep = ("frames", "seconds", "base", "over_1_5x_worst", "worst_frame", "stretch_where", "overlap_max_tris", "overlap_frames",
            "seam_start_vs_base_f0_deg", "seam_end_vs_base_f0_deg", "seam_bones", "reach_short_mm", "anchor_clearance_min_mm",
            "guard_moves_mm", "arms_zmin_mm", "legs_zmin_mm", "head_zmin_mm", "back_zmin_mm", "handL_torso_mm", "handR_torso_mm",
            "handL_head_mm", "handR_head_mm", "flip_repairs", "speed_limit")
    return {k: rep[k] for k in keep if k in rep}, poses


def pose_set(arm, st):
    for pb in arm.pose.bones:
        pb.rotation_quaternion, pb.location = st[pb.name]
    PT.upd()


def motion(ctx, poses):
    """Wrist speed (m/s) per side over the take, the stretch / overlap growth over frame 0, the mattress."""
    arm = ctx.arm
    pb = arm.pose.bones
    W, rows = {"L": [], "R": []}, []
    pose_set(arm, poses[0])
    X0 = ctx.posed()
    s0 = ctx.stretch(X0)[0]
    o0 = {k: len(v) for k, v in ctx.overlaps(X0).items()}
    for i, st in enumerate(poses):
        pose_set(arm, st)
        for s in "LR":
            W[s].append(pb[s + "_Hand"].head.copy())
        if i % 2 == 0 or i == len(poses) - 1:
            X = ctx.posed()
            ov = {"%s/%s" % k: len(v) - o0.get(k, 0) for k, v in ctx.overlaps(X).items() if len(v) - o0.get(k, 0) > 0}
            rows.append({"f": i, "stretch_add": ctx.stretch(X)[0] - s0, "zmin_mm": round(float(X[:, 2].min()) * 1000, 1), "ov": ov})
    sp = {s: [(W[s][i + 1] - W[s][i]).length * FPS for i in range(len(W[s]) - 1)] for s in "LR"}
    out = {"wrist_speed_max_ms": {s: round(max(v), 3) for s, v in sp.items()},
           "wrist_speed_at_f": {s: int(np.argmax(v)) for s, v in sp.items()},
           "wrist_speed_top": {s: sorted(((round(x, 2), i) for i, x in enumerate(v)), reverse=True)[:4] for s, v in sp.items()},
           "wrist_travel_mm": {s: round(sum(v) / FPS * 1000, 1) for s, v in sp.items()},
           "stretch_add_max": max(r["stretch_add"] for r in rows),
           "zmin_mm_min": min(r["zmin_mm"] for r in rows),
           "new_overlap_frames": {r["f"]: r["ov"] for r in rows if r["ov"]}}
    PT.clear(arm)
    return out


def seam(pa, pb_):
    return round(max(math.degrees(min(pa[b][0].rotation_difference(pb_[b][0]).angle, 7)) for b in pa), 3), \
        round(max((pa[b][1] - pb_[b][1]).length for b in pa) * 1000, 3)


# ------------------------------------------------------------------ chain renders
GAME = (0.0, -0.35, 1.0)
SIDE = (1.0, -0.15, 0.08)


def chain_render(ctx, seq, out, cam, ground, tag, view, T=260, cols=10):
    """seq: [(label, pose)], one tile each, cols per row."""
    arm = ctx.arm
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = T
    box = None
    for _, st in seq[::3]:
        pose_set(arm, st)
        X = ctx.posed()
        box = (X.min(0), X.max(0)) if box is None else (np.minimum(box[0], X.min(0)), np.maximum(box[1], X.max(0)))
    c = Vector(((box[0] + box[1]) / 2).tolist())
    ext = float(max(box[1] - box[0])) * 1.05
    tiles = []
    for i, (lab, st) in enumerate(seq):
        pose_set(arm, st)
        PT.look(cam, c, view, ext)
        p = os.path.join(out, "_%s_%03d.png" % (tag, i))
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        tiles.append(p)
    png = os.path.join(out, tag + ".png")
    TP.sheet(tiles, png, cols=cols, T=T)
    for p in tiles:
        os.remove(p)
    img = bpy.data.images.load(png)
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 88
    img.save_render(os.path.join(out, tag + ".jpg"), scene=sc)
    bpy.data.images.remove(img)
    sc.render.image_settings.file_format = "PNG"
    os.remove(png)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    sc, arm, body, grips, ctx = TR.load(opt("--in"))
    if opt("--patch"):
        exec(opt("--patch"), globals())
    names = opt("--clips").split(",") if opt("--clips") else ORDER
    every = int(opt("--every", "6"))
    sheet_dir, dst = opt("--sheet"), opt("--out")
    rep, baked = {}, {}
    for n in names:
        r, poses = measure(ctx, n)
        r.update(motion(ctx, poses))
        rep[n], baked[n] = r, poses
        print("SLEEP", n, json.dumps(r, default=str))
    # chain seams: the takes against the clips they join (frame 0 of the idles)
    ref = {}
    for b in ("bassinet_idle", "sleep_idle"):
        c = {}
        TR.base_pose(ctx, b, 0, c, placed=True)
        ref[b] = TG.capture(arm)
        PT.clear(arm)
    if "fall_asleep" in baked:
        rep["seam_fall_asleep"] = {"start_vs_bassinet_f0": seam(baked["fall_asleep"][0], ref["bassinet_idle"]),
                                   "end_vs_sleep_f0": seam(baked["fall_asleep"][-1], ref["sleep_idle"])}
    if "wake_up" in baked:
        rep["seam_wake_up"] = {"start_vs_sleep_f0": seam(baked["wake_up"][0], ref["sleep_idle"]),
                               "end_vs_bassinet_f0": seam(baked["wake_up"][-1], ref["bassinet_idle"])}
    for n in ("bassinet_idle_b", "bassinet_idle_c", "bassinet_idle"):
        if n in baked:
            rep["seam_" + n] = {"start": seam(baked[n][0], ref["bassinet_idle"]), "end": seam(baked[n][-1], ref["bassinet_idle"])}
    print("SLEEP_SEAMS", json.dumps({k: v for k, v in rep.items() if k.startswith("seam_")}))
    if sheet_dir:
        os.makedirs(sheet_dir, exist_ok=True)
        cam, plane = TP.scene_setup(sc)
        sc.eevee.taa_render_samples = 12
        plane.scale = (1.6, 1.6, 1)
        sleep = {}
        c = {}
        for f in range(0, 151, every):
            TR.base_pose(ctx, "sleep_idle", f, c, placed=True)
            sleep[f] = TG.capture(arm)
        PT.clear(arm)
        seq = []
        for n in ("bassinet_idle", "fall_asleep"):
            if n in baked:
                P_ = baked[n]
                fr = list(range(0, len(P_), every)) if n != "bassinet_idle" else list(range(0, len(P_), every * 3))
                if n == "fall_asleep" and fr[-1] != len(P_) - 1:
                    fr.append(len(P_) - 1)
                seq += [(n, P_[f]) for f in fr]
        seq += [("sleep_idle", sleep[f]) for f in sorted(sleep)[::3]]
        if "wake_up" in baked:
            P_ = baked["wake_up"]
            fr = list(range(0, len(P_), every))
            if fr[-1] != len(P_) - 1:
                fr.append(len(P_) - 1)
            seq += [("wake_up", P_[f]) for f in fr]
        if "bassinet_idle" in baked:
            seq += [("bassinet_idle", baked["bassinet_idle"][f]) for f in range(0, 151, every * 3)]
        rep["chain_tiles"] = [s[0] for s in seq]
        chain_render(ctx, seq, sheet_dir, cam, plane, "chain_game", GAME)
        chain_render(ctx, seq, sheet_dir, cam, plane, "chain_side", SIDE)
        for n in names:
            if n.startswith("bassinet_idle_") or n in TAKES:
                P_ = baked[n]
                fr = list(range(0, len(P_), every)) + ([len(P_) - 1] if (len(P_) - 1) % every else [])
                chain_render(ctx, [(n, P_[f]) for f in fr], sheet_dir, cam, plane, n + "_game", GAME, T=300, cols=8)
        if opt("--closeups"):
            plane.hide_render = True
            keep = {(n, "sleep_idle"): {f: baked[n][f] for f in range(len(baked[n]))} for n in names}
            TR.closeups(ctx, cam, sheet_dir, keep, ["%s:sleep_idle:%s" % tuple(x.split(":")) for x in opt("--closeups").split(",")])
        bpy.data.objects.remove(plane)
        bpy.data.objects.remove(cam)
        with open(os.path.join(sheet_dir, "sleep_report.json"), "w") as fh:
            json.dump(rep, fh, indent=1, default=str)
    if not dst:
        return
    ad = arm.animation_data
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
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
    PT.clear(arm)
    sc.frame_start, sc.frame_end = 0, 150
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm, body] + grips:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_skins=True,
                              export_morph=True, export_yup=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                              export_frame_range=False)
    print("QUAT_SIGN_FIXES", TG.quat_sign_fix(dst))
    print("TIME_ZERO_FIX", TP.time_zero_fix(dst))


if __name__ == "__main__":
    main()
