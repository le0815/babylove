"""A3.T7 review: the e_grasp pose (tripo_grasp.py) on several versions of a baby, with the
16 mm adult-finger cylinder drawn in, 5 views per hand (palm, back, thumb side, fingertips,
palm without the cylinder), plus hand stats (edge stretch, folded triangles, skin inside the
cylinder).

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_grasp_review.py -- <out dir> <label>=<glb> [<label>=<glb> ...]
  [--amount 1.0] [--res 1024]
Writes <out>/<label>_<side>_<view>.png, <out>/<label>_grasp.png (5x2 sheet) and a GRASP_JSON line.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import tripo_grasp as GR  # noqa: E402
import tripo_pose_test as PT  # noqa: E402
import tripo_skin as SK  # noqa: E402

VIEWS = ["palm", "back", "axis", "tips", "palm_nocyl"]
SLAB = 0.035  # camera clipping slab around the hand (m): the head / belly do not hide it


def hand_stats(arm, body, rest, M0):
    names, W = SK.weights(body)
    cols = [i for i, n in enumerate(names) if n[2:].startswith(GR.HAND_BONES)]
    hm = W[:, cols].sum(1) > 0.5
    e = np.empty(len(body.data.edges) * 2, dtype=np.int64)
    body.data.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    e = e[hm[e].all(1)]
    M = SK.bone_mats(arm, names)
    X = SK.lbs(rest, W, M)
    r, _ = SK.ratio(rest, X, e)
    me = body.data
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", t)
    t = t.reshape(-1, 3)
    t = t[hm[t].all(1)]

    def nrm(P):
        n = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
    Wn = W / np.maximum(W.sum(1, keepdims=True), 1e-12)
    Bv = np.einsum("vb,bij->vij", Wn[t[:, 0]], M[:, :3, :3])
    ref = np.einsum("tij,tj->ti", Bv, nrm(rest))
    folded = int((np.einsum("ti,ti->t", nrm(X), ref) < 0).sum())
    out = {"hand_edges": int(len(e)), "over_1_5x": int((r > 1.5).sum()), "over_2x": int((r > 2).sum()),
           "max": round(float(r.max()), 2), "under_0_5x": int((r < 0.5).sum()), "folded_tris": folded}
    inside = {}
    for s, (c, a, rad) in GR.cylinders(arm).items():
        rel = X - np.array(c)
        a = np.array(a)
        d = np.linalg.norm(rel - np.outer(rel @ a, a), axis=1) - rad
        sel = hm & (np.abs(rel @ a) < 0.03)
        inside[s] = {"verts_inside_0_3mm": int((sel & (d < -0.0003)).sum()), "deepest_mm": round(float(-d[sel].min()) * 1000, 2)}
    out["cylinder"] = inside
    return out


def add_cyl(c, a, r, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=0.06, location=c)
    ob = bpy.context.object
    ob.rotation_euler = Vector(a).to_track_quat("Z", "Y").to_euler()
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    out = a[0]
    amount, res = 1.0, 1024
    items = []
    i = 1
    while i < len(a):
        if a[i] == "--amount":
            amount = float(a[i + 1]); i += 2; continue
        if a[i] == "--set":  # tuning: --set NAME=value on tripo_grasp
            k, v = a[i + 1].split("=")
            setattr(GR, k, type(getattr(GR, k))(float(v)) if not isinstance(getattr(GR, k), dict) else eval(v)); i += 2; continue
        if a[i] == "--res":
            res = int(a[i + 1]); i += 2; continue
        items.append(a[i].split("=", 1)); i += 1
    os.makedirs(out, exist_ok=True)
    rep = {}
    for label, path in items:
        sc, cam = PT.reset()
        sc.render.resolution_x = sc.render.resolution_y = res
        arm, body = PT.load(path)
        rest = SK.rest_coords(body)
        H = float(np.ptp(rest[:, 2]))
        q, info = GR.solve(arm, body)
        PT.clear(arm)
        GR.grasp(arm, amount)
        st = hand_stats(arm, body, rest, None)
        st["tris"] = len(body.data.polygons)
        st["solve"] = info
        rep[label] = st
        mat = bpy.data.materials.new("adult_finger")
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.34, 0.42, 1)
        tiles = []
        for s in "LR":
            c, ax, r = GR.cylinders(arm)[s]
            h = GR.Hand(arm, body, s) if False else None
            PT.clear(arm)
            n, d, _ = PT.palm_normal(arm, s)
            GR.grasp(arm, amount)
            cyl = add_cyl(c, ax, r, mat)
            sg = 1 if s == "L" else -1
            dirs = {"palm": n * 1.0 + d * 0.15, "back": -n + d * 0.15, "axis": -ax + n * 0.08,
                    "tips": d + n * 0.4, "palm_nocyl": n * 1.0 + d * 0.15}
            for v in VIEWS:
                cyl.hide_render = v == "palm_nocyl"
                PT.look(cam, c, dirs[v], 0.13 * H)
                cam.data.clip_start, cam.data.clip_end = 3.0 - SLAB, 3.0 + SLAB
                p = os.path.join(out, "%s_%s_%s.png" % (label, s, v))
                sc.render.filepath = p
                bpy.ops.render.render(write_still=True)
                tiles.append(p)
            bpy.data.objects.remove(cyl)
        sheet(tiles, os.path.join(out, "%s_grasp.png" % label), res)
    print("GRASP_JSON", json.dumps(rep))


def sheet(tiles, path, res):
    cols, rows, T = 5, 2, 400
    big = np.ones((rows * T, cols * T, 4), dtype=np.float32)
    for k, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        img.scale(T, T)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(T, T, 4)
        r, c = divmod(k, cols)
        big[(rows - 1 - r) * T:(rows - r) * T, c * T:(c + 1) * T] = px
        bpy.data.images.remove(img)
    im = bpy.data.images.new("sheet", cols * T, rows * T, alpha=True)
    im.pixels[:] = big.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()


main()
