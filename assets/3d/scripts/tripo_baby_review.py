"""A7.G review: renders the same shots of two finished Tripo baby GLBs (e.g. girl-v1 next to boy-v1) and puts each
pair side by side (left = first GLB), grouped into contact sheets.

Shots (posed from the GLB's own clips; react_* are additive in the game, so pass a GLB composed with
tripo_review_compose.mjs, whose rv_<react> clips are base idle * delta):
  body     stand_idle f0: front, back, left side, 3/4
  close    stand_idle f0, ortho close-ups (about 3x phone density): face front / 3/4, ears, hands (back, palm),
           feet, neck + shoulder, back of the head (bow / curl), top of the head
  rooms    highchair_idle, tub_idle, lie_idle (changing table), sleep_idle and bassinet_idle (from above)
  motion   frames of rv_react_laugh, rv_react_cry, rv_react_laugh_seat, rv_react_refuse (head turn: bow), fall_asleep
Optional --closed-a / --closed-b: eyes-closed textures used for the sleep_idle / fall_asleep end shots.

Run (Blender 5.3 flatpak, absolute paths, through the shared lock):
  flock /tmp/babylove-blender.lock flatpak run --filesystem=<repo> org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_baby_review.py -- --a <girl.glb> --b <boy.glb> --out <dir> \
      [--groups body,close,rooms,motion] [--res 512] [--samples 16] [--closed-a <png>] [--closed-b <png>]
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import tripo_pose_test as PT  # noqa: E402

F, B_, Lf, U = (0, -1, 0), (0, 1, 0), (1, 0, 0), (0, 0, 1)  # face -Y, the baby's left = +X


def shots_for(groups):
    S = []
    if "body" in groups:
        for name, d in (("front", (0, -1, 0.05)), ("back", (0, 1, 0.05)), ("side_L", (1, 0, 0.05)),
                        ("q34", (0.6, -0.8, 0.15))):
            S.append(("body", "body_" + name, "stand_idle", 0, ("full", d, 1.15)))
    if "close" in groups:
        S += [("close", "face_front", "stand_idle", 0, ("bone", "Head", (0, -0.025, 0.035), (0, -1, 0.02), 0.13)),
              ("close", "face_q34", "stand_idle", 0, ("bone", "Head", (0, -0.025, 0.035), (0.55, -0.83, 0.05), 0.13)),
              ("close", "ear_L", "stand_idle", 0, ("ear", 1, (1, -0.25, 0.05), 0.06)),
              ("close", "ear_R", "stand_idle", 0, ("ear", -1, (-1, -0.25, 0.05), 0.06)),
              ("close", "hand_L_back", "stand_idle", 0, ("hand", "L_Hand", (0.75, -0.2, 0.62), 0.07)),
              ("close", "hand_L_palm", "stand_idle", 0, ("hand", "L_Hand", (-0.2, -0.9, -0.35), 0.07)),
              ("close", "hand_R_back", "stand_idle", 0, ("hand", "R_Hand", (-0.75, -0.2, 0.62), 0.07)),
              ("close", "hand_R_palm", "stand_idle", 0, ("hand", "R_Hand", (0.2, -0.9, -0.35), 0.07)),
              ("close", "feet_front", "stand_idle", 0, ("feet", (0, -1, 0.35), 0.13)),
              ("close", "feet_side", "stand_idle", 0, ("feet", (1, -0.3, 0.2), 0.13)),
              ("close", "neck_shoulder", "stand_idle", 0, ("bone", "L_Upperarm", (-0.02, 0, 0.01), (0.7, -0.6, 0.35), 0.12)),
              ("close", "head_back", "stand_idle", 0, ("bone", "Head", (0, 0, 0.06), (0.25, 1, 0.45), 0.15)),
              ("close", "head_top", "stand_idle", 0, ("bone", "Head", (0, 0, 0.08), (0, -0.35, 1), 0.15))]
    if "rooms" in groups:
        for clip, views in (("highchair_idle", (("front", (0, -1, 0.15)), ("side", (1, -0.2, 0.1)))),
                            ("tub_idle", (("front", (0, -1, 0.3)), ("side", (1, -0.2, 0.15)))),
                            ("lie_idle", (("top", (0, -0.15, 1)), ("side", (1, 0, 0.25)))),
                            ("sleep_idle", (("top", (0, -0.15, 1)), ("face", None))),
                            ("bassinet_idle", (("top", (0, -0.15, 1)), ("side", (1, 0, 0.25))))):
            for v, d in views:
                if d is None:
                    S.append(("rooms", clip + "_" + v, clip, 0, ("bone", "Head", (0, 0, 0.0), (0, -0.25, 1), 0.2)))
                else:
                    S.append(("rooms", clip + "_" + v, clip, 0, ("full", d, 1.15)))
    if "motion" in groups:
        for clip, fr, d in (("rv_react_laugh", (0.0, 0.3, 0.55, 0.8), (0, -1, 0.1)),
                            ("rv_react_cry", (0.0, 0.3, 0.55, 0.8), (0, -1, 0.1)),
                            ("rv_react_laugh_seat", (0.25, 0.5, 0.75), (0.4, -0.9, 0.15)),
                            ("rv_react_refuse", (0.25, 0.5, 0.75), (0.35, 0.9, 0.35)),
                            ("fall_asleep", (0.0, 0.35, 0.7, 1.0), (0.5, -0.3, 0.8))):
            for f in fr:
                S.append(("motion", "%s_%02d" % (clip, int(f * 100)), clip, f, ("full", d, 1.15)))
    return S


def eval_co(body):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    co = co.reshape(-1, 3)
    mw = np.array(body.matrix_world)
    return co @ mw[:3, :3].T + mw[:3, 3]


def set_clip(arm, clip, f):
    ad = arm.animation_data
    for t in ad.nla_tracks:
        t.mute = True
    act = bpy.data.actions.get(clip)
    if act is None:
        return False
    ad.action = act
    if hasattr(ad, "action_slot") and act.slots:
        ad.action_slot = act.slots[0]
    lo, hi = act.frame_range
    fr = lo + (hi - lo) * f if isinstance(f, float) else lo + f
    bpy.context.scene.frame_set(int(round(fr)))
    bpy.context.view_layer.update()
    return True


def render_one(sc, cam, arm, body, rest, spec, path):
    kind = spec[0]
    co = eval_co(body)
    if kind == "full":
        d, pad = Vector(spec[1]).normalized(), spec[2]
        lo, hi = Vector(co.min(0)), Vector(co.max(0))
        c = (lo + hi) / 2
        # extent seen from d (bbox corners projected on the camera plane)
        right = d.cross(Vector(U)) if abs(d.z) < 0.95 else Vector(Lf)
        right.normalize()
        up = right.cross(d).normalized()
        P = co - np.array(c)
        ext = max(np.ptp(P @ np.array(right)), np.ptp(P @ np.array(up)))
        PT.look(cam, c, d, ext * pad)
    elif kind == "bone":
        pb = arm.pose.bones[spec[1]]
        c = arm.matrix_world @ pb.head + Vector(spec[2])
        PT.look(cam, c, spec[3], spec[4])
    elif kind == "hand":
        pb = arm.pose.bones[spec[1]]
        hd = arm.matrix_world @ pb.head
        names = [g.name for g in body.vertex_groups]
        side = spec[1][0]
        ids = [i for i, n in enumerate(names) if n.startswith(side + "_") and n[2:].startswith(
            ("Hand", "Thumb", "Index", "Mid", "Ring", "Pinky"))]
        dom = rest["dom"]
        m = np.isin(dom, ids)
        c = Vector(co[m].mean(0)) if m.any() else hd
        PT.look(cam, c, spec[2], spec[3])
    elif kind == "ear":
        sg = spec[1]
        top = co[:, 2].max()
        H = float(np.ptp(co[:, 2]))
        hd = co[co[:, 2] > top - 0.45 * H]
        xm = np.abs(hd[:, 0]).max()
        e = hd[(hd[:, 0] * sg) > 0.85 * xm]
        PT.look(cam, Vector(e.mean(0)), spec[2], spec[3])
    elif kind == "feet":
        low = co[co[:, 2] < co[:, 2].min() + 0.06]
        c = Vector(low.mean(0))
        PT.look(cam, c, spec[1], spec[2])
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def run(glb, out, tag, groups, closed=None, res=512, samples=16):
    sc, cam = PT.reset()
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.eevee.taa_render_samples = samples
    arm, body = PT.load(glb)
    names = [g.name for g in body.vertex_groups]
    W = np.zeros((len(body.data.vertices), len(names)))
    for v in body.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    rest = {"dom": W.argmax(1)}
    mat = body.data.materials[0]
    texn = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
    base_img = texn[0].image if texn else None
    closed_img = bpy.data.images.load(closed) if closed else None
    done = {}
    for grp, name, clip, f, spec in shots_for(groups):
        if not set_clip(arm, clip, f):
            print("REVIEW skip", tag, name, "no clip", clip)
            continue
        use_closed = closed_img is not None and (clip == "sleep_idle" or (clip == "fall_asleep" and f >= 0.99))
        for n in texn:
            n.image = closed_img if use_closed else base_img
        p = os.path.join(out, "_%s_%s.png" % (tag, name))
        render_one(sc, cam, arm, body, rest, spec, p)
        done[name] = (grp, p)
    return done


def load_px(p):
    im = bpy.data.images.load(p)
    w, h = im.size
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(im)
    return a


def save_px(a, p):
    h, w = a.shape[:2]
    im = bpy.data.images.new(os.path.basename(p), w, h, alpha=True)
    im.pixels[:] = a.ravel()
    im.filepath_raw = p
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    ga, gb, out = opt("--a"), opt("--b"), opt("--out")
    groups = opt("--groups", "body,close,rooms,motion").split(",")
    res, samples = int(opt("--res", "512")), int(opt("--samples", "16"))
    os.makedirs(out, exist_ok=True)
    da = run(ga, out, "a", groups, opt("--closed-a"), res, samples)
    db = run(gb, out, "b", groups, opt("--closed-b"), res, samples) if gb else {}
    sheets = {}
    for name, (grp, pa) in da.items():
        A = load_px(pa)
        if name in db:
            Bm = load_px(db[name][1])
            gap = np.ones((A.shape[0], 8, 4), np.float32)
            gap[..., :3] = 0.55
            A = np.concatenate([A, gap, Bm], 1)
            os.remove(db[name][1])
        os.remove(pa)
        save_px(A, os.path.join(out, "%s.png" % name))
        sheets.setdefault(grp, []).append(A)
    for grp, tiles in sheets.items():
        cols = 2 if tiles[0].shape[1] > tiles[0].shape[0] else 4
        h, w = tiles[0].shape[:2]
        rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
        canvas = np.ones((len(rows) * (h + 8), cols * (w + 8), 4), np.float32)
        for r, row in enumerate(rows):
            for c, t in enumerate(row):
                y0 = (len(rows) - 1 - r) * (h + 8)  # Blender images are bottom-up
                canvas[y0:y0 + h, c * (w + 8):c * (w + 8) + w] = t[:h, :w]
        save_px(canvas, os.path.join(out, "sheet_%s.png" % grp))
    print("REVIEW_DONE", out, sorted(da))


if __name__ == "__main__":
    main()
