"""A3.T3 mesh review for Tripo baby meshes (rigged or not; no edits).

For each GLB given: welds the UV-seam splits, finds both hands (wrist = thinnest slice along
the arm, |Y|), and prints per hand: triangles, how many separate finger tubes a sphere around
the wrist cuts at 50-95 % of the hand reach (fused fingers cut as one loop), vertices around
each finger tube, and the mean edge length. Renders wireframe close-ups of both hands (palm =
from the front, back = from behind, same camera rule as processed/hands/*_wire_*.png:
direction front +/- 0.3 x outward, ortho 0.17 x height) and face close-ups (front, 3/4 left and
right, top of the head, eyes) into the --out folder.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_mesh_review.py -- --out <dir> <a.glb>[=<tag>] ...
The rig-free files face +X, +Z up (Tripo export).
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

RES = 512


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    out = a[a.index("--out") + 1]
    files = [x for i, x in enumerate(a) if x != "--out" and (i == 0 or a[i - 1] != "--out")]
    return out, [(f.split("=")[0], f.split("=")[1] if "=" in f else os.path.basename(f)[:-4]) for f in files]


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    body = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    for o in bpy.data.objects:
        if o.type == "MESH" and o is not body:
            o.hide_render = True
    return body


def welded(body):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.transform(body.matrix_world)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    co = np.array([v.co for v in bm.verts])
    tris = np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    return co, tris


HAND_LEN = 0.08  # wrist -> fingertip, fraction of the height (14k rig: L_Hand head -> Mid3 tail 0.075)


def hands(co, tris):
    """Hand = connected part of the arm within HAND_LEN of the outermost (fingertip) vertex in
    |Y|, kept below the ear (z < tip + 0.12 H) so the cheek / ear never join."""
    H = float(np.ptp(co[:, 2]))
    out = {}
    for s, sg in (("L", 1), ("R", -1)):
        y = co[:, 1] * sg
        tip = int(np.argmax(y))
        yw = y[tip] - HAND_LEN * H
        ok = (y > yw) & (co[:, 2] < co[tip, 2] + 0.12 * H)
        adj = {}
        for t in tris:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                if ok[a] and ok[b]:
                    adj.setdefault(a, []).append(b)
                    adj.setdefault(b, []).append(a)
        seen = {tip}
        st = [tip]
        while st:
            x = st.pop()
            for n in adj.get(x, ()):
                if n not in seen:
                    seen.add(n)
                    st.append(n)
        m = np.zeros(len(co), bool)
        m[list(seen)] = True
        sl = m & (y < yw + 0.01 * H)
        out[s] = {"wrist_y": round(float(yw) * sg, 4), "centre": co[sl].mean(0), "mask": m}
    return out


def sphere_loops(co, tris, mask, c, R, frac):
    """Separate loops cut by the sphere |p - c| = frac * R inside the hand mask."""
    r = frac * R
    d = np.linalg.norm(co - c, axis=1) - r
    hv = mask
    cut = [i for i, t in enumerate(tris) if hv[t].all() and (d[t].min() < 0 < d[t].max())]
    edge_face = {}
    for i in cut:
        t = tris[i]
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            if (d[a] < 0) != (d[b] < 0):
                edge_face.setdefault(tuple(sorted((a, b))), []).append(i)
    parent = {i: i for i in cut}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for fs in edge_face.values():
        for f in fs[1:]:
            parent[find(f)] = find(fs[0])
    loops = {}
    for e, fs in edge_face.items():
        loops.setdefault(find(fs[0]), set()).add(e)
    sizes = sorted((len(v) for v in loops.values()), reverse=True)
    return [s for s in sizes if s >= 4]  # drop 1-3 edge slivers


def hand_stats(co, tris, h):
    m = h["mask"]
    c = h["centre"]
    ht = int(m[tris].all(1).sum())
    R = float(np.linalg.norm(co[m] - c, axis=1).max())
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    e = e[m[e].all(1)]
    el = np.linalg.norm(co[e[:, 0]] - co[e[:, 1]], axis=1)
    loops = {"%d%%" % int(f * 100): sphere_loops(co, tris, m, c, R, f) for f in (0.5, 0.6, 0.7, 0.8, 0.9)}
    return {"wrist_y": h["wrist_y"], "triangles": ht, "verts": int(m.sum()),
            "reach_mm_per_height": round(R / float(np.ptp(co[:, 2])) * 1000, 1),
            "mean_edge_mm_per_height": round(float(el.mean()) / float(np.ptp(co[:, 2])) * 1000, 2),
            "sphere_loops_edges": loops}


def scene():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.93, 0.93, 0.95, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    for rot, e in (((0.9, 0, 0.5), 2.4), ((1.0, 0, 3.6), 0.9)):
        ld = bpy.data.lights.new("s", "SUN")
        ld.energy = e
        ld.use_shadow = False
        lo = bpy.data.objects.new("s", ld)
        lo.rotation_euler = rot
        sc.collection.objects.link(lo)
    cd = bpy.data.cameras.new("c")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("c", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def wire_overlay(body):
    wf = body.copy()
    wf.data = body.data.copy()
    bpy.context.scene.collection.objects.link(wf)
    for m in list(wf.modifiers):
        if m.type != "ARMATURE":
            wf.modifiers.remove(m)
    md = wf.modifiers.new("wf", "WIREFRAME")
    md.thickness = 0.0006 * body.dimensions.z
    md.use_replace = True
    mat = bpy.data.materials.new("wire")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.02, 0.02, 0.02, 1)
    wf.data.materials.clear()
    wf.data.materials.append(mat)
    return wf


def shoot(sc, cam, target, d, scale, path):
    d = Vector(d).normalized()
    cam.location = Vector(target) + d * 3
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale
    cam.data.clip_start = 0.01
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def head_box(co):
    top = co[:, 2].max()
    H = float(np.ptp(co[:, 2]))
    hm = co[:, 2] > top - 0.48 * H
    hp = co[hm & (np.abs(co[:, 1]) < 0.2 * H)]
    return np.array([np.median(hp[:, 0]), 0.0, top - 0.24 * H]), H


def main():
    out, files = args()
    os.makedirs(out, exist_ok=True)
    rep = {}
    for path, tag in files:
        body = load(path)
        co, tris = welded(body)
        H = float(np.ptp(co[:, 2]))
        hs = hands(co, tris)
        rep[tag] = {"triangles": int(len(tris)), "height": round(H, 4),
                    "hands": {s: hand_stats(co, tris, h) for s, h in hs.items()}}
        print("REVIEW", tag, json.dumps(rep[tag]))
        sc, cam = scene()
        wire_overlay(body)
        for s, sg in (("L", 1), ("R", -1)):
            m = hs[s]["mask"]
            t = (co[m].mean(0) + hs[s]["centre"]) / 2
            t = co[m][np.argmax(np.linalg.norm(co[m] - hs[s]["centre"], axis=1))] * 0.45 + hs[s]["centre"] * 0.55
            for side, f in (("palm", 1), ("back", -1)):
                shoot(sc, cam, t, (f, 0.3 * sg, 0), 0.17 * H, os.path.join(out, "%s_hand%s_wire_%s.png" % (tag, s, side)))
        # face close-ups, textured (no wire) and wire
        c, H = head_box(co)
        wf = [o for o in bpy.data.objects if o.name.startswith(body.name + ".")]
        for wire in (False, True):
            for o in wf:
                o.hide_render = not wire
            k = "wire_" if wire else ""
            shoot(sc, cam, c, (1, 0, 0.05), 0.55 * H, os.path.join(out, "%s_face_%sfront.png" % (tag, k)))
            if wire:
                continue
            mid = Vector(((co.min(0) + co.max(0)) / 2).tolist())
            shoot(sc, cam, mid, (1, 0.12, 0.08), 1.08 * H, os.path.join(out, "%s_body_front.png" % tag))
            shoot(sc, cam, mid, (-0.6, 0.8, 0.15), 1.08 * H, os.path.join(out, "%s_body_back34.png" % tag))
            shoot(sc, cam, c, (0.75, 0.66, 0.1), 0.55 * H, os.path.join(out, "%s_face_34L.png" % tag))
            shoot(sc, cam, c, (0.75, -0.66, 0.1), 0.55 * H, os.path.join(out, "%s_face_34R.png" % tag))
            shoot(sc, cam, c + Vector((0, 0, 0.16 * H)), (0.45, 0.15, 1), 0.32 * H, os.path.join(out, "%s_head_top.png" % tag))
            shoot(sc, cam, c + Vector((0.12 * H, 0, 0.02 * H)), (1, 0, 0.02), 0.3 * H, os.path.join(out, "%s_eyes.png" % tag))
            shoot(sc, cam, c + Vector((0, 0, 0.2 * H)), (1, 0, 0.1), 0.2 * H, os.path.join(out, "%s_hair_curl.png" % tag))
    print("REVIEW_JSON", json.dumps(rep))


main()
