"""A3.T1: rig test for the Tripo auto-rigged babies (no modelling, no mesh edits).

Imports each Tripo GLB from assets/3d/source/tripo/, poses it by rotating bones only and
renders EEVEE previews (light background, 512x512 tiles) into assets/previews/3d/tripo/:
  <baby>_<pose>_<view>.png   one tile per view
  <baby>_<pose>.png          4x2 contact sheet of the same tiles (2048x1024)
Poses: a_bouncer (hip ~80 deg, knees bent, hands in front of the belly), b_arms_up,
       c_fist (3 joints of every finger incl. thumb), d_head (turn 30, nod 20).
Views: front, side, back34, hand_L, hand_R, feet, shoulder_L, neck.
Also prints per-baby stats (triangles, bbox height, bones with non-zero weight, vertices with
more than 4 influences) and a skin-stretch measure per pose (edge length posed / rest).

Run (Blender 5.3 flatpak, absolute paths, one Blender at a time):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_pose_test.py -- --repo <repo> [--babies boy-v1,girl-v1] \
      [--poses a_bouncer,c_fist] [--views front,hand_L] [--no-render] \
      [--src <dir of GLBs>] [--out <preview dir>]
A3.T2 processed files: --src <repo>/assets/3d/build/tripo --out <repo>/assets/previews/3d/tripo/processed
Default: boy-v1 and girl-v1 get all 4 poses, the other 8 babies only a_bouncer and c_fist.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

ALL = ["boy-v1", "boy-h1", "boy-h2", "boy-h3", "boy-h4",
       "girl-v1", "girl-h1", "girl-h2", "girl-h3", "girl-h4"]
FULL = {"boy-v1", "girl-v1"}
POSES = ["a_bouncer", "b_arms_up", "c_fist", "d_head"]
LIGHT_POSES = ["a_bouncer", "c_fist"]
VIEWS = ["front", "side", "back34", "hand_L", "hand_R", "feet", "shoulder_L", "neck"]
TILE = 512
FINGERS = ["Thumb", "Index", "Mid", "Ring", "Pinky"]


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"repo": None, "src": None, "out": None, "babies": None, "poses": None, "views": None,
         "render": True}
    i = 0
    while i < len(a):
        k = a[i]
        if k == "--no-render":
            o["render"] = False
            i += 1
            continue
        o[k[2:]] = a[i + 1]
        i += 2
    if not o["repo"]:
        o["repo"] = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
    for k in ("babies", "poses", "views"):
        if o[k]:
            o[k] = o[k].split(",")
    return o


# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = TILE
    sc.render.film_transparent = False
    sc.eevee.taa_render_samples = 24
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("bg")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.93, 0.93, 0.95, 1)
    bg.inputs[1].default_value = 0.9
    sc.world = w
    for name, rot, e in (("key", (math.radians(50), 0, math.radians(30)), 2.6),
                         ("fill", (math.radians(60), 0, math.radians(200)), 1.0)):
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = e
        ld.use_shadow = False
        ob = bpy.data.objects.new(name, ld)
        ob.rotation_euler = rot
        sc.collection.objects.link(ob)
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def load(path):
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    for o in bpy.data.objects:  # importer's bone-shape icosphere
        if o.type == "MESH" and o is not body:
            o.hide_render = True
    if arm.animation_data:  # clips in the GLB (NLA tracks) would override the test poses
        arm.animation_data.action = None
        for tr in arm.animation_data.nla_tracks:
            tr.mute = True
        for pb in arm.pose.bones:  # the importer leaves the first clip's frame in the pose
            pb.location, pb.scale = (0, 0, 0), (1, 1, 1)
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1, 0, 0, 0)
        bpy.context.view_layer.update()
    return arm, body


# ---------------------------------------------------------------- stats
def stats(body):
    me = body.data
    me.calc_loop_triangles()
    tris = len(me.loop_triangles)
    zs = [v.co.z for v in me.vertices]
    height = max(zs) - min(zs)
    names = {g.index: g.name for g in body.vertex_groups}
    used = set()
    over4 = 0
    maxinf = 0
    hist = {}
    for v in me.vertices:
        n = 0
        for g in v.groups:
            if g.weight > 1e-4:
                used.add(names[g.group])
                n += 1
        hist[n] = hist.get(n, 0) + 1
        maxinf = max(maxinf, n)
        if n > 4:
            over4 += 1
    bones = [b.name for b in body.parent.data.bones] if body.parent else []
    # head/hair region: every vertex above the Head joint should follow Head only
    arm = body.parent
    hz = (arm.matrix_world @ arm.data.bones["Head"].head_local).z
    mwz = body.matrix_world
    head_bleed = {}
    nhead = 0
    # torso above the hip joints that is pulled along by a thigh (belly/onesie tears in the bouncer)
    tz = (arm.matrix_world @ arm.data.bones["Waist"].tail_local).z
    belly_on_thigh = 0
    for v in me.vertices:
        if (mwz @ v.co).z > tz and any(g.weight > 0.05 and names[g.group].endswith("_Thigh") for g in v.groups):
            belly_on_thigh += 1
    for v in me.vertices:
        if (mwz @ v.co).z <= hz + 0.02 * height:
            continue
        nhead += 1
        for g in v.groups:
            n = names[g.group]
            if g.weight > 0.05 and n not in ("Head", "FacialBone", "L_Eye", "R_Eye"):
                head_bleed[n] = head_bleed.get(n, 0) + 1
    return {"triangles": tris, "vertices": len(me.vertices),
            "bbox_height": round((max(zs) - min(zs)) * body.matrix_world.to_scale().z, 4),
            "bones": len(bones), "bones_weighted": len(used),
            "bones_unweighted": sorted(set(bones) - used),
            "verts_over_4_influences": over4, "max_influences": maxinf,
            "influence_hist": dict(sorted(hist.items())),
            "torso_verts_on_thigh": belly_on_thigh, "head_region_verts": nhead, "head_region_on_other_bones": head_bleed}


def eval_coords(body):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    m = ev.to_mesh()
    co = np.empty(len(m.vertices) * 3, dtype=np.float64)
    m.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return co.reshape(-1, 3)


def dominant_bones(body):
    names = {g.index: g.name for g in body.vertex_groups}
    dom = []
    for v in body.data.vertices:
        g = max(v.groups, key=lambda g: g.weight, default=None)
        dom.append(names[g.group] if g else "-")
    return dom


def stretch(body, rest, edges, dom):
    p = eval_coords(body)
    lr = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
    lp = np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1)
    ok = lr > 1e-6
    r = lp[ok] / lr[ok]
    bad = edges[ok][r > 1.5]
    where = {}
    for a, b in bad:
        k = dom[a] if dom[a] == dom[b] else "%s|%s" % tuple(sorted((dom[a], dom[b])))
        where[k] = where.get(k, 0) + 1
    top = dict(sorted(where.items(), key=lambda kv: -kv[1])[:6])
    return {"stretch_where": top, "edge_stretch_max": round(float(r.max()), 2), "edges_over_2x": int((r > 2).sum()),
            "edges_over_1_5x": int((r > 1.5).sum()), "edge_squash_min": round(float(r.min()), 3)}


# ---------------------------------------------------------------- posing helpers
def P(arm, n):
    return arm.pose.bones[n] if n in arm.pose.bones else None


def upd():
    bpy.context.view_layer.update()


def rot_about(pb, axis, deg):
    """Rotate a pose bone about an armature-space axis through its head."""
    if pb is None:
        return
    q = Quaternion(Vector(axis).normalized(), math.radians(deg)).to_matrix().to_4x4()
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ q @ Matrix.Translation(-h) @ pb.matrix
    upd()


def aim(pb, target_dir, amount=1.0):
    """Rotate a pose bone (with children) so its head->tail points along target_dir."""
    if pb is None:
        return
    cur = (pb.tail - pb.head).normalized()
    q = cur.rotation_difference(Vector(target_dir).normalized())
    if amount != 1.0:
        q = Quaternion().slerp(q, amount)
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
    upd()


THUMB_OVER = 0.012  # thumb tip this far (x H) on the palm side of the index middle phalanx


def aim_vec(pb, cur, want):
    """Rotate a pose bone (with children) about its head so that direction cur becomes want."""
    q = Vector(cur).normalized().rotation_difference(Vector(want).normalized())
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
    upd()


def clear(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    upd()


def bone_mid(arm, names):
    pts = [arm.matrix_world @ arm.pose.bones[n].head for n in names if n in arm.pose.bones]
    return sum(pts, Vector()) / len(pts)


AX = {"F": Vector((1, 0, 0)), "L": Vector((0, 1, 0)), "U": Vector((0, 0, 1)), "H": 1.0}


def set_axes(arm, H):
    """Rig basis from the bones: works for the raw Tripo files (face +X) and the processed
    ones (face -Y)."""
    left = arm.data.bones["L_Thigh"].head_local - arm.data.bones["R_Thigh"].head_local
    left.z = 0
    AX["L"] = left.normalized()
    AX["F"] = AX["L"].cross(AX["U"]).normalized()
    AX["H"] = H


def V(f, l, u):
    """Vector from (forward, left, up) components in the rig basis."""
    return AX["F"] * f + AX["L"] * l + AX["U"] * u


def side_sign(s):
    return 1.0 if s == "L" else -1.0  # Tripo rig: +X forward, +Y = baby's left, +Z up


def pose_bouncer(arm):
    # hips flexed ~80 deg: thighs swing forward (about +Y, negative = toes/knees to +X)
    for s in "LR":
        rot_about(P(arm, s + "_Thigh"), V(0, 1, 0), -80)
        rot_about(P(arm, s + "_Calf"), V(0, 1, 0), 75)
        rot_about(P(arm, s + "_Foot"), V(0, 1, 0), -10)
    # hands in front of the belly: upper arm down and forward, forearm toward belly midline
    belly = (arm.pose.bones["Spine01"].head + arm.pose.bones["Waist"].head) / 2
    for s in "LR":
        sg = side_sign(s)
        aim(P(arm, s + "_Upperarm"), V(0.45, 0.35 * sg, -0.82))
        fa = P(arm, s + "_Forearm")
        tgt = belly + V(0.17, 0.015 * sg, 0.03) * AX["H"]
        aim(fa, tgt - fa.head)
        aim(P(arm, s + "_Hand"), tgt - fa.head)


def pose_arms_up(arm):
    for s in "LR":
        sg = side_sign(s)
        aim(P(arm, s + "_Clavicle"), V(0, 0.85 * sg, 0.5))
        aim(P(arm, s + "_Upperarm"), V(0.05, 0.3 * sg, 0.95))
        aim(P(arm, s + "_Forearm"), V(0.1, 0.18 * sg, 0.98))


def palm_normal(arm, s):
    """Palm normal from the finger fan: cross(finger dir, index->pinky), mirrored for R."""
    h = arm.pose.bones[s + "_Hand"]
    d = (arm.pose.bones[s + "_Mid2"].head - arm.pose.bones[s + "_Mid1"].head).normalized()
    across = arm.pose.bones[s + "_Pinky1"].head - arm.pose.bones[s + "_Index1"].head
    n = d.cross(across).normalized()
    # the thumb chain leans toward the palm side: pick that sign (A3.T5: with the thumb bones on
    # the stub axis the root sits level with the knuckle line, so the root alone is ambiguous)
    t = arm.pose.bones[s + "_Thumb3"].tail - arm.pose.bones[s + "_Thumb1"].head
    if n.dot(t) < 0:
        n = -n
    return n, d, h


def pose_fist(arm):
    for s in "LR":
        n, d, _ = palm_normal(arm, s)
        for f in FINGERS[1:]:
            for j, ang in zip((1, 2, 3), (75, 90, 70)):
                pb = P(arm, "%s_%s%d" % (s, f, j))
                if pb is None:
                    continue
                bd = (pb.tail - pb.head).normalized()
                axis = bd.cross(n)
                rot_about(pb, axis, ang)
        # thumb: curl the two tip joints toward the palm, then swing the whole chain from its root
        # until the tip lies on the palm side of the curled index middle phalanx (thumb over
        # the index, A3.T5; 3 CCD passes on Thumb1)
        t1 = P(arm, s + "_Thumb1")
        for j, ang in ((2, 35), (3, 40)):
            pb = P(arm, "%s_Thumb%d" % (s, j))
            bd = (pb.tail - pb.head).normalized()
            rot_about(pb, bd.cross(n), ang)
        i2 = P(arm, s + "_Index2")
        tgt = (i2.head + i2.tail) / 2 + n * THUMB_OVER * AX["H"]
        for _ in range(3):
            tip = P(arm, s + "_Thumb3").tail
            aim_vec(t1, tip - t1.head, tgt - t1.head)


def pose_head(arm):
    # 30 deg turn (about +Z) and 20 deg nod (about +Y tilts the face down toward +X)
    # NeckTwist01/02 carry no skin weight in these rigs, so the whole turn goes on Head
    rot_about(P(arm, "Head"), V(0, 0, 1), 30)
    rot_about(P(arm, "Head"), V(0, 1, 0), 20)


def pose_grasp(arm):
    """A3.T7: palm grasp around a 16 mm adult finger (tripo_grasp.py)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tripo_grasp
    tripo_grasp.pose_grasp(arm)


POSE_FN = {"rest": lambda arm: None, "a_bouncer": pose_bouncer, "b_arms_up": pose_arms_up, "c_fist": pose_fist,
           "d_head": pose_head, "e_grasp": pose_grasp}


# ---------------------------------------------------------------- cameras
def look(cam, target, direction, scale):
    direction = Vector(direction).normalized()
    cam.location = target + direction * 3.0
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale
    cam.data.clip_start = 0.01
    cam.data.clip_end = 10


def body_box(body):
    co = eval_coords(body)
    mw = np.array(body.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    return Vector(co.min(0)), Vector(co.max(0))


def frame(view, arm, body, H, pose):
    lo, hi = body_box(body)
    c = (lo + hi) / 2
    ext = max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z)
    W = lambda n: arm.matrix_world @ arm.pose.bones[n].head
    if view == "front":
        return c, V(1, 0.12, 0.08), ext * 1.08
    if view == "side":
        return c, V(0.05, 1, 0.08), ext * 1.08
    if view == "back34":
        return W("Head") - V(0, 0, 0.04 * H), V(-0.8, 0.6, 0.35), H * 0.6
    if view.startswith("dbg_"):  # dbg_<bone>_<x>_<y>_<z>_<scale>
        _, bn, x, y, z, k = view.split("_", 1)[0], *view[4:].rsplit("_", 4)
        return W(bn), (float(x), float(y), float(z)), H * float(k)
    if view in ("hand_L", "hand_R"):
        s = view[-1]
        t = (W(s + "_Hand") + W(s + "_Mid2")) / 2
        sg = side_sign(s)
        if pose == "b_arms_up":  # hands sit beside the head: look from outside and behind
            return t, V(-0.35, 1.0 * sg, 0.25), H * 0.24
        return t, V(0.9, 0.55 * sg, 0.35), H * 0.2
    if view == "feet":
        t = (W("L_Foot") + W("R_Foot")) / 2
        return t, V(0.8, 0.45, 0.4), H * 0.42
    if view == "shoulder_L":
        t = W("L_Upperarm")
        return t, V(0.75, 0.55, -0.15), H * 0.32
    if view == "neck":
        t = (W("Spine02") + W("Head")) / 2
        return t, V(0.75, -0.55, -0.3), H * 0.34


def sheet(tiles, out):
    cols, rows = 4, 2
    big = np.ones((rows * TILE, cols * TILE, 4), dtype=np.float32)
    for i, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(TILE, TILE, 4)
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * TILE
        big[y0:y0 + TILE, c * TILE:(c + 1) * TILE] = px
        bpy.data.images.remove(img)
    im = bpy.data.images.new("sheet", cols * TILE, rows * TILE, alpha=True)
    im.pixels[:] = big.ravel()
    im.filepath_raw = out
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


# ---------------------------------------------------------------- main
def main():
    o = args()
    src = o["src"] or os.path.join(o["repo"], "assets", "3d", "source", "tripo")
    out = o["out"] or os.path.join(o["repo"], "assets", "previews", "3d", "tripo")
    os.makedirs(out, exist_ok=True)
    report = {}
    for baby in o["babies"] or ALL:
        sc, cam = reset()
        arm, body = load(os.path.join(src, baby + ".glb"))
        st = stats(body)
        H = st["bbox_height"]
        set_axes(arm, H)
        upd()
        rest = eval_coords(body)
        e = np.empty(len(body.data.edges) * 2, dtype=np.int64)
        body.data.edges.foreach_get("vertices", e)
        edges = e.reshape(-1, 2)
        dom = dominant_bones(body)
        poses = o["poses"] or (POSES if baby in FULL else LIGHT_POSES)
        st["poses"] = {}
        for pose in poses:
            clear(arm)
            sk = body.data.shape_keys.key_blocks.get("fix_hip_sit") if body.data.shape_keys else None
            if sk:  # corrective: 100 % at the bouncer's 80 deg hip flexion, off otherwise
                sk.value = 1.0 if pose == "a_bouncer" else 0.0
            POSE_FN[pose](arm)
            st["poses"][pose] = stretch(body, rest, edges, dom)
            if not o["render"]:
                continue
            tiles = []
            for v in o["views"] or VIEWS:
                t, d, s = frame(v, arm, body, H, pose)
                look(cam, t, d, s)
                p = os.path.join(out, "%s_%s_%s.png" % (baby, pose, v))
                sc.render.filepath = p
                bpy.ops.render.render(write_still=True)
                tiles.append(p)
            if not o["views"]:
                sheet(tiles, os.path.join(out, "%s_%s.png" % (baby, pose)))
        report[baby] = st
        print("STATS", baby, json.dumps(st))
    print("REPORT_JSON", json.dumps(report))
    if not o["babies"] and not o["poses"]:
        with open(os.path.join(out, "stats.json"), "w") as fh:
            json.dump(report, fh, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
