"""A5.I: newborn care items from free models, all in assets/3d/build/items_newborn.glb.

Run:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_items.py -- --out <repo root> [--no-previews]

Inputs: CC0 GLBs in assets/3d/source/cc0/<pack>/ (see ITEMS_SOURCING.md, assets/LICENSES.md),
read as data only (no code from a pack is ever run).
Outputs (relative to --out): assets/3d/src/items_newborn.blend,
assets/3d/build/items_newborn.glb (12 top-level nodes item_<key>), assets/previews/3d/items/item_<key>_34.png,
assets/previews/3d/items/sheet.png (labelled 3/4 views), assets/previews/3d/items/tray_96.png
(every item rendered at 96 px, as in the item tray).

Contract (ART_3D §3, §9; brief A5.I):
  - One top-level node item_<key> per item (12 in one file, all at the origin), metres, real-world size, origin at the bottom centre of the
    item (music_mobile: top of the hanging loop). Blender +Z up = glTF +Y up; the front of the
    item faces -Y Blender = +Z glTF (toward the camera).
  - music_mobile: item_music_mobile is the static hanging loop; its child node "spin" (same
    origin, so it turns about its own vertical axis) holds everything that rotates.
  - wet_wipe: children "lid" (pivot at the hinge, open pose; rotation identity = closed) and
    "wipe" (hide when closed).
  - Draw calls: one per item except the agreed exceptions music_mobile (2: loop + spin) and
    wet_wipe (3: pouch + lid + wipe) (LEAD review 1).
  - <= 1 500 triangles per item, one material (items_palette: 8x4 palette atlas from
    assets/palette.hex, nearest filtering), no vertex colours, no text or logos.
  - Recoloured onto the pastel palette; glass and metal are painted as soft opaque pastels.
Sources: CC0 (Poly Pizza, Grab3D, Innerscene) and CC BY 4.0 (vinish.dev); credits in
assets/LICENSES.md. The vaccine vials are a lathe profile in this script (no third-party mesh).
"""
import math
import os
import sys
from collections import Counter

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import bl_common as C  # noqa: E402
import room_kit as K  # noqa: E402

BUDGET = 1500
CC0 = K.CC0
PAL = np.array([C.hex_to_srgb(h) for h in C.PALETTE])


# ---------------------------------------------------------------- import / mesh helpers
def load(rel, only=None, skip=()):
    """Import a CC0 GLB; mesh objects with world transforms baked. only/skip: substrings of the
    object name to keep / drop."""
    obs = K._import_glb(os.path.join(CC0, rel))
    out = []
    for o in obs:
        if (only and not any(s in o.name for s in only)) or any(s in o.name for s in skip):
            bpy.data.objects.remove(o)
        else:
            out.append(o)
    return out


def _activate(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def clear_custom_normals(ob):
    me = ob.data
    if "custom_normal" in me.attributes:
        me.attributes.remove(me.attributes["custom_normal"])
    if getattr(me, "has_custom_normals", False):
        _activate(ob)
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
            bpy.ops.mesh.customdata_custom_splitnormals_clear()


def weld(ob, dist):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob


def tris(ob):
    return C.tri_count(ob)[0]


def decimate(ob, target):
    """Collapse decimation (UVs kept, so the source texture can still be sampled) until the
    mesh has <= target triangles."""
    clear_custom_normals(ob)
    for _ in range(6):
        n = tris(ob)
        if n <= target:
            break
        m = ob.modifiers.new("decimate", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = max(0.01, target / n * 0.97)
        m.use_collapse_triangulate = True
        _activate(ob)
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def islands(ob):
    """Connected face groups: list of (face indices, (min xyz), (max xyz))."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, grp = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            grp.append(g.index)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        co = np.array([v.co[:] for i in grp for v in bm.faces[i].verts])
        out.append((grp, tuple(co.min(0)), tuple(co.max(0))))
    bm.free()
    return out


def delete_faces(ob, idx):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in idx], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


# ---------------------------------------------------------------- painting (palette atlas)
def _base_image(m):
    if not m or not m.node_tree:
        return None
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    lk = b.inputs["Base Color"].links if b else []
    if lk and lk[0].from_node.type == "TEX_IMAGE":
        return lk[0].from_node.image
    return None


_PX = {}


def _pixels(img):
    if img.name not in _PX:
        w, h = img.size
        a = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)[:, :, :3]
        if img.colorspace_settings.name != "sRGB":
            a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 0), 1 / 2.4) - 0.055)
        _PX[img.name] = (a, w, h)
    return _PX[img.name]


def nearest_hex(rgb, subset=None):
    pal = C.PALETTE if subset is None else subset
    arr = PAL if subset is None else np.array([C.hex_to_srgb(h) for h in subset])
    return pal[int(np.argmin(((arr - np.asarray(rgb)) ** 2).sum(1)))]


def texture_hexes(ob, remap=None, subset=None):
    """Palette colour per face, by majority vote of the source base-colour texture sampled at
    the face centre and at each corner pulled 40 % toward the centre. remap: {hex: hex}."""
    me = ob.data
    imgs = [_base_image(s.material) for s in ob.material_slots]
    uv = me.uv_layers.active
    out = []
    for p in me.polygons:
        img = imgs[p.material_index] if imgs else None
        if img is None:
            out.append("ffffff")
            continue
        px, w, h = _pixels(img)
        luv = [Vector(uv.data[li].uv) for li in p.loop_indices]
        c = sum(luv, Vector((0, 0))) / len(luv)
        votes = Counter()
        for k, s in enumerate([c] + [c.lerp(q, 0.6) for q in luv]):
            x, y = int((s.x % 1.0) * (w - 1)), int((s.y % 1.0) * (h - 1))
            col = px[max(0, y - 1):y + 2, max(0, x - 1):x + 2].reshape(-1, 3).mean(0)
            votes[nearest_hex(col, subset)] += 1.5 if k == 0 else 1.0
        hx = votes.most_common(1)[0][0]
        out.append((remap or {}).get(hx, hx))
    return out


def paint(ob, hexes, mat):
    """hexes: one palette hex per face, or a single hex for the whole mesh."""
    me = ob.data
    if isinstance(hexes, str):
        hexes = [hexes] * len(me.polygons)
    uv = K._single_uv(me)
    for p, h in zip(me.polygons, hexes):
        u = C.pal_uv(h)
        for li in p.loop_indices:
            uv.data[li].uv = u
    me.materials.clear()
    me.materials.append(mat)
    for p in me.polygons:
        p.material_index = 0
    return ob


def paint_islands(ob, mat, rule):
    """rule(min, max) -> hex for each connected island."""
    hexes = [None] * len(ob.data.polygons)
    for grp, mn, mx in islands(ob):
        h = rule(Vector(mn), Vector(mx))
        for i in grp:
            hexes[i] = h
    return paint(ob, hexes, mat)


def paint_by_z(ob, mat, rule):
    """rule(face centre z) -> hex."""
    return paint(ob, [rule(p.center.z) for p in ob.data.polygons], mat)


def slot_names(ob):
    return [s.material.name if s.material else "" for s in ob.material_slots]


def paint_by_slot(ob, mat, table):
    """table: {substring of the source material name: hex}."""
    names = slot_names(ob)
    hexes = []
    for p in ob.data.polygons:
        n = names[p.material_index] if names else ""
        hexes.append(next(h for k, h in table.items() if k in n))
    return paint(ob, hexes, mat)


def drop_slot_faces(ob, name):
    """Delete the faces whose source material is exactly 'name' (ignoring a .001 suffix)."""
    names = [n.split(".")[0] for n in slot_names(ob)]
    delete_faces(ob, [p.index for p in ob.data.polygons if names[p.material_index] == name])


def import_raw(rel):
    """Import keeping the node hierarchy: {name: object}; empties included."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(CC0, rel))
    return {o.name: o for o in bpy.data.objects if o not in before}


def bake_to(ob, m):
    """Give ob its own mesh with matrix m applied to the vertices; ob ends unparented at identity."""
    ob.data = ob.data.copy()
    ob.data.transform(m)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    return ob


# ---------------------------------------------------------------- added detail (labels, marks)
def band(src, z0, z1, push, hexcol, mat, name="band"):
    """Label band: the slice z0..z1 of src's surface, pushed out along the normals."""
    me = src.data.copy()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    g = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, 0, z0), plane_no=(0, 0, 1), clear_inner=True)
    g = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, 0, z1), plane_no=(0, 0, 1), clear_outer=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * push
    bm.to_mesh(me)
    bm.free()
    me.update()
    return paint(ob, hexcol, mat)


def surface_hit(ob, origin, direction):
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    loc, nrm, _, _ = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    assert loc is not None, ("no surface hit", ob.name, origin)
    return loc, nrm


def plus_sign(name, col, at, arm, thick, depth, mat):
    """Raised plus sign facing -Y, centred at 'at' (front surface point)."""
    mb = C.MeshBuilder()
    c = Vector(at) + Vector((0, depth * 0.35, 0))
    mb.box(name + "_h", col, c, (arm, depth, thick))
    mb.box(name + "_v", col, c, (thick, depth, arm))
    ob = mb.build(name, mat)
    bev = ob.modifiers.new("bev", "BEVEL")
    bev.width = thick * 0.18
    bev.segments = 1
    _activate(ob)
    bpy.ops.object.modifier_apply(modifier=bev.name)
    return ob


def dot(name, col, at, radii, mat, segs=10, rings=6):
    mb = C.MeshBuilder()
    mb.ellipsoid(name, col, at, radii, segs=segs, rings=rings)
    return mb.build(name, mat)


# ---------------------------------------------------------------- finishing
def finish(objs, key, scale=1.0, height=None, rot_z=0.0, centre_xy=None, sharp_deg=50.0, parent=None):
    """Join objs into item_<key>; rotate about Z (degrees), scale (uniform: scale, or to the
    given height), move the bottom centre (or centre_xy, in source units) to the origin, smooth
    shading with sharp edges by angle."""
    ob = K.join(objs, "item_" + key) if len(objs) > 1 else objs[0]
    ob.name = ob.data.name = "item_" + key
    me = ob.data
    clear_custom_normals(ob)
    co = np.array([v.co[:] for v in me.vertices])
    mn, mx = co.min(0), co.max(0)
    cx, cy = centre_xy if centre_xy else ((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2)
    me.transform(Matrix.Translation((-cx, -cy, -mn[2])))
    me.transform(Matrix.Rotation(math.radians(rot_z), 4, "Z"))
    s = height / (mx[2] - mn[2]) if height else scale
    me.transform(Matrix.Scale(s, 4))
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    me.update()
    return ob


# ---------------------------------------------------------------- items
def milk_bottle(mat):
    """Poly Pizza Baby Bottle: cream body (milk), soft blue collar, honey nipple, three
    measuring ticks on the front."""
    ob = load("polypizza_bottles/baby-bottle.glb")[0]
    weld(ob, 1e-4)
    paint_by_z(ob, mat, lambda z: "ffffff" if z < 0.85 else ("85c1f2" if z < 1.155 else "f6d27a"))
    parts = [ob]
    for i, z in enumerate((0.28, 0.43, 0.58)):
        hit, _ = surface_hit(ob, (0, -2, z), (0, 1, 0))
        w = 0.16 if i % 2 == 0 else 0.10
        mb = C.MeshBuilder()
        mb.box("tick", "85c1f2", hit + Vector((w * 0.5 - 0.08, 0.004, 0)), (w, 0.03, 0.032))
        parts.append(mb.build("tick%d" % i, mat))
    return finish(parts, "milk_bottle", height=0.15, sharp_deg=55)


def diaper_s(mat):
    """Grab3D Diaper (open, soft blue edges, yellow tabs)."""
    ob = load("grab3d_diaper/diaper.glb")[0]
    weld(ob, 2e-4)
    decimate(ob, 1420)
    paint(ob, texture_hexes(ob, {"4f86c6": "85c1f2", "f3e3cf": "ffffff", "fff4e0": "ffffff",
                                  "ffe9f0": "ffffff", "fbd3dc": "ffffff", "d49a2e": "ffd966"}), mat)
    return finish([ob], "diaper_s", sharp_deg=70)


def baby_soap(mat):
    """Poly Pizza Hand Wash Bottle: aqua body, white pump, white label with bubbles; the spout
    points front-left."""
    ob = load("polypizza_bottles/hand-wash-bottle.glb")[0]
    weld(ob, 1e-4)
    paint_by_z(ob, mat, lambda z: "b8e0ff" if z < 1.33 else "ffffff")
    parts = [ob]
    lab = band(ob, 0.42, 1.02, 0.012, "ffffff", mat, "label")
    parts.append(lab)
    for name, col, x, z, r in (("b1", "85c1f2", -0.12, 0.80, 0.085), ("b2", "ffb3c7", 0.07, 0.66, 0.065),
                               ("b3", "85c1f2", 0.16, 0.84, 0.045)):
        hit, _ = surface_hit(lab, (x, -2, z), (0, 1, 0))
        parts.append(dot(name, col, hit + Vector((0, 0.004, 0)), (r, 0.022, r), mat))
    return finish(parts, "baby_soap", height=0.17, centre_xy=(0.0, 0.0), rot_z=215.0, sharp_deg=55)


def rattle(mat):
    """Grab3D Baby Rattle (wooden ring, pastel beads, star ball)."""
    ob = load("grab3d_baby_rattle/baby-rattle.glb")[0]
    weld(ob, 1e-4)
    decimate(ob, 1420)
    paint(ob, texture_hexes(ob, {"c99a6b": "e6c79c", "c98a68": "e6c79c", "a9714f": "c99a6b"}), mat)
    return finish([ob], "rattle", sharp_deg=70)


def pacifier(mat):
    """Grab3D Pacifier: pink butterfly shield, cream ring and button, nipple toward +Y."""
    body, handle = load("grab3d_pacifier/pacifier.glb")
    for o, t in ((body, 1050), (handle, 380)):
        weld(o, 5e-5)
        decimate(o, t)
    paint(body, texture_hexes(body, {"f3e3cf": "fff4e0"}), mat)
    paint(handle, "fff4e0", mat)
    return finish([body, handle], "pacifier", sharp_deg=70)


def vitamin_d(mat):
    """Innerscene dropper bottle 30 mL: peach bottle (pastel amber), white label with a sun,
    cream collar, pink bulb. The pipette inside the bottle is dropped."""
    obs = load("innerscene_glass_dropper_bottle/cosmetic-glass-dropper-bottle-30-ml.glb", skip=("pipette",))
    body = collar = bulb = None
    for o in obs:
        n = o.name.lower()
        if "collar" in n:
            collar = o
        elif "bulb" in n:
            bulb = o
        elif "bottle" in n:
            body = o
    for o, t in ((body, 420), (collar, 260), (bulb, 200)):
        weld(o, 2e-5)
        decimate(o, t)
    paint(body, "f1b99a", mat)
    paint(collar, "fff4e0", mat)
    paint(bulb, "ff8faf", mat)
    lab = band(body, 0.016, 0.046, 0.0004, "ffffff", mat, "label")
    hit, _ = surface_hit(lab, (0, -1, 0.031), (0, 1, 0))
    sun = dot("sun", "ffd966", hit + Vector((0, 0.0004, 0)), (0.0062, 0.0012, 0.0062), mat, segs=12)
    return finish([body, collar, bulb, lab, sun], "vitamin_d", sharp_deg=60)


def fever_syrup(mat):
    """vinish.dev Cough Syrup Bottle (CC BY 4.0): short neck and ribbed screw cap already. Pink
    bottle (pastel amber), cream wrap label, white front patch with a raised coral plus sign
    instead of the source drop icon. The syrup inside and the separate dosing cup are dropped."""
    ob = load("vinish_fever_syrup/cough-syrup-bottle.glb", only=("Bottle",))[0]
    drop_slot_faces(ob, "Syrup")
    names = slot_names(ob)
    cap = [p for p in ob.data.polygons if "Cap" in names[p.material_index]]
    cc = np.array([ob.data.vertices[v].co[:] for p in cap for v in p.vertices])
    ax, ay = (cc[:, 0].min() + cc[:, 0].max()) / 2, (cc[:, 1].min() + cc[:, 1].max()) / 2
    front = [p for p in ob.data.polygons if "Label_Syrup" in names[p.material_index]]
    fc = sum((p.center for p in front), Vector()) / len(front)
    ang = math.atan2(fc.y - ay, fc.x - ax)
    me = ob.data
    me.transform(Matrix.Translation((-ax, -ay, 0)))
    me.transform(Matrix.Rotation(-math.pi / 2 - ang, 4, "Z"))  # front label toward -Y
    me.update()
    weld(ob, 1e-5)
    decimate(ob, 1180)
    paint_by_slot(ob, mat, {"Glass": "ffb3c7", "Cap": "ffffff", "Label_Syrup": "ffffff", "Label_Back": "fff4e0"})
    hit, _ = surface_hit(ob, (0, -1, fc.z), (0, 1, 0))
    plus = plus_sign("plus", "ff7a7a", hit, 0.017, 0.0058, 0.0016, mat)
    return finish([ob, plus], "fever_syrup", centre_xy=(0.0, 0.0), sharp_deg=55)


def warm_blanket(mat):
    """vinish.dev Patchwork Quilt (CC BY 4.0): soft folded quilt, rounded fold edges. The source
    patchwork is only a texture on a two-triangle top, so the top is cut into a 6 x 6 grid and
    painted as a pastel checker patchwork (cream cells between pink, mint, blush and sky); the folds
    are pink and the linen back cream."""
    ob = load("vinish_warm_blanket/patchwork-quilt.glb")[0]
    weld(ob, 1e-5)
    # the visible top of the quilt is two triangles in the source (the patchwork is only a
    # texture): cut it into a 6 x 6 grid so each cell takes its own patch colour
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    zmax = max(v.co.z for v in bm.verts)
    topf = [f for f in bm.faces if f.normal.z > 0.95 and f.calc_center_median().z > zmax - 0.004]
    co = np.array([v.co[:] for f in topf for v in f.verts])
    mn, mx = co.min(0), co.max(0)
    for axis in (0, 1):
        for k in range(1, 6):
            t = mn[axis] + (mx[axis] - mn[axis]) * k / 6
            geom = list({e for f in topf for e in f.edges}) + list({v for f in topf for v in f.verts}) + topf
            no = (1, 0, 0) if axis == 0 else (0, 1, 0)
            pc = (t, 0, 0) if axis == 0 else (0, t, 0)
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=pc, plane_no=no, dist=1e-6)
            topf = [f for f in bm.faces if f.normal.z > 0.95 and f.calc_center_median().z > zmax - 0.004]
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    names = slot_names(ob)
    patches = ["ffb3c7", "fff4e0", "bfe8c8", "fbd3dc", "b8e0ff", "ffffff"]

    def colour(p):
        if "Back" in names[p.material_index]:
            return "fff4e0"
        if p.normal.z > 0.95 and p.center.z > zmax - 0.004:
            i = min(5, int((p.center.x - mn[0]) / (mx[0] - mn[0]) * 6))
            j = min(5, int((p.center.y - mn[1]) / (mx[1] - mn[1]) * 6))
            return patches[(i * 7 + j * 3 + (i * j) % 2) % 5] if (i + j) % 2 == 0 else patches[(i + j) % 2 * 5]
        return "ffb3c7"
    paint(ob, [colour(p) for p in ob.data.polygons], mat)
    # decimate everything except the patch grid on top, then put the grid back
    grid = bpy.data.objects.new("quilt_top", ob.data.copy())
    bpy.context.scene.collection.objects.link(grid)
    is_top = [p.normal.z > 0.95 and p.center.z > zmax - 0.004 for p in ob.data.polygons]
    delete_faces(grid, [i for i, t in enumerate(is_top) if not t])
    delete_faces(ob, [i for i, t in enumerate(is_top) if t])
    decimate(ob, 1400 - tris(grid))
    ob = K.join([ob, grid], "quilt")
    weld(ob, 1e-5)
    ob = finish([ob], "warm_blanket", sharp_deg=70)
    me = ob.data
    co = np.array([v.co[:] for v in me.vertices])
    sz = co.max(0) - co.min(0)
    f = 0.32 / max(sz[0], sz[1])
    me.transform(Matrix.Scale(f, 4))
    me.update()
    return ob


def lathe(name, profile, mat, segs=24):
    """Surface of revolution about Z. profile: [(r, z, hex)], bottom to top; each band between
    point i and i+1 takes the colour of point i+1. r = 0 closes the end with a fan."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for r, z, _ in profile:
        if r < 1e-9:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs), z))
                          for k in range(segs)])
    cols = []
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        col = profile[i + 1][2]
        for k in range(segs):
            k1 = (k + 1) % segs
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k1], b[k]))
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[k1], b[0]))
            else:
                f = bm.faces.new((a[k], a[k1], b[k1], b[k]))
            cols.append(col)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return paint(ob, cols, mat)


def vaccine(mat, key, cap_col, stripe_col):
    """Vaccine vial (real size, 15 mm x 41 mm), built as a lathe profile after LEAD review 1 (the
    Innerscene vial has no visible neck, so it read as a stack of cans): slim pale glass body,
    rounded shoulder, clear narrow neck, white aluminium crimp cap, coloured flip-off cap on top
    (HepB blue, BCG coral); a slim white label with one stripe in the cap colour."""
    glass, white = "b8e0ff", "ffffff"
    R, RL = 0.0075, 0.00765
    prof = [
        (0.0, 0.0, glass), (0.0058, 0.0, glass), (0.0070, 0.0004, glass), (R, 0.0016, glass),
        (R, 0.0095, glass), (RL, 0.0095, white), (RL, 0.0128, white), (RL, 0.0128, stripe_col),
        (RL, 0.0143, stripe_col), (RL, 0.0143, white), (RL, 0.0176, white), (R, 0.0176, white),
        (R, 0.0250, glass), (0.0071, 0.0270, glass), (0.0062, 0.0285, glass), (0.0050, 0.0295, glass),
        (0.0042, 0.0300, glass), (0.0042, 0.0328, glass),
        (0.0058, 0.0328, white), (0.0061, 0.0333, white), (0.0061, 0.0364, white), (0.0057, 0.0368, white),
        (0.0056, 0.0368, cap_col), (0.0059, 0.0372, cap_col), (0.0059, 0.0392, cap_col),
        (0.0055, 0.0400, cap_col), (0.0043, 0.0403, cap_col), (0.0, 0.0403, cap_col),
    ]
    ob = lathe(key, prof, mat, segs=24)
    weld(ob, 1e-7)
    return finish([ob], key, sharp_deg=40)


def vaccine_hepb(mat):
    return vaccine(mat, "vaccine_hepb", "4f86c6", "85c1f2")


def vaccine_bcg(mat):
    return vaccine(mat, "vaccine_bcg", "ff7a7a", "ff8faf")


def music_mobile(mat):
    """Grab3D Hanging Baby Mobile: the top loop stays (item_music_mobile, origin at the top of
    the loop); everything below is the child node "spin", rotating about the loop's axis."""
    ob = load("grab3d_mobile_hanging/mobile-hanging.glb")[0]
    weld(ob, 3e-4)
    clear_custom_normals(ob)
    isl = islands(ob)
    top = max(mx[2] for _, mn, mx in isl)
    loop = [g for g, mn, mx in isl if mn[2] > top - 0.05]
    loop_ids = [i for g in loop for i in g]
    co = np.array([ob.data.vertices[v].co[:] for i in loop_ids for v in ob.data.polygons[i].vertices])
    ax, ay = (co[:, 0].min() + co[:, 0].max()) / 2, (co[:, 1].min() + co[:, 1].max()) / 2
    # split the loop off into its own object
    hook = bpy.data.objects.new("hook", ob.data.copy())
    bpy.context.scene.collection.objects.link(hook)
    keep = set(loop_ids)
    delete_faces(hook, [i for i in range(len(hook.data.polygons)) if i not in keep])
    delete_faces(ob, loop_ids)
    decimate(hook, 90)
    decimate(ob, BUDGET - tris(hook) - 20)
    paint(hook, texture_hexes(hook), mat)
    paint(ob, texture_hexes(ob, {"c99a6b": "e6c79c", "c98a68": "e6c79c"}), mat)
    for o in (hook, ob):
        me = o.data
        me.transform(Matrix.Translation((-ax, -ay, -top)))
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(70))
        me.update()
    hook.name = hook.data.name = "item_music_mobile"
    ob.name = ob.data.name = "spin"
    ob.parent = hook
    return hook


def wet_wipe(mat):
    """vinish.dev Sachet Mockup adapted by Baby Love (CC BY 4.0): lavender wipes pouch, mint
    flip-top. Children: "lid" (origin at the hinge; the source open pose is kept, rotation
    identity = closed) and "wipe" (the sheet sticking out; hide it when closed)."""
    objs = import_raw("vinish_wet_wipe/wet-wipe.glb")
    lid, lining, wipe = objs["Flip_Top_Lid"], objs["Lid_Lining"], objs["Wipe"]
    m_lid = lid.matrix_world.copy()
    lining_m = m_lid.inverted() @ lining.matrix_world
    statics = [o for n, o in objs.items() if o.type == "MESH" and o not in (lid, lining, wipe)]
    mats = {o.name: o.matrix_world.copy() for o in statics + [wipe]}
    bake_to(lining, lining_m)
    bake_to(lid, Matrix.Identity(4))
    for o in statics + [wipe]:
        bake_to(o, mats[o.name])
    for o in list(objs.values()):
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    pouch = objs["Soft_Pouch"]
    weld(pouch, 1e-5)
    # LEAD review 1: the source pouch reads as a flat mat. Puff it into a soft pillow: the top
    # rises to PUFF_TOP over a flat central plateau (where the flip-top sits) and falls to a
    # pressed seam at the edges; the bottom stays flat on z = 0.
    me = pouch.data
    # the flat top has almost no inner vertices: cut it into a grid so it can bend
    bm = bmesh.new()
    bm.from_mesh(me)
    co = np.array([v.co[:] for v in bm.verts])
    mn, mx = co.min(0), co.max(0)
    for axis, n in ((0, 8), (1, 14)):
        for k in range(1, n):
            t = mn[axis] + (mx[axis] - mn[axis]) * k / n
            pc, no = [0, 0, 0], [0, 0, 0]
            pc[axis], no[axis] = t, 1
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=pc,
                                   plane_no=no, dist=1e-6)
    bm.to_mesh(me)
    bm.free()
    co = np.array([v.co[:] for v in me.vertices])
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    hx, hy = (mx[0] - mn[0]) / 2, (mx[1] - mn[1]) / 2
    top_c = co[:, 2].max()
    f_c = PUFF_TOP / top_c
    for v in me.vertices:
        d = min(1 - abs(v.co.x - cx) / hx, 1 - abs(v.co.y - cy) / hy)
        t = min(1.0, max(0.0, (d - 0.03) / 0.22))
        t = math.sin(t * math.pi / 2)  # round shoulder, quick rise from the seam
        v.co.z *= 0.35 + (f_c - 0.35) * t
    me.update()
    dz = top_c * (f_c - 1)
    lift = Matrix.Translation((0, 0, dz))
    for o in statics + [wipe]:
        if o is not pouch:
            o.data.transform(lift)
    m_lid = lift @ m_lid
    paint(pouch, "c9b6f0", mat)
    decimate(pouch, 820)
    print("wet_wipe pouch top %.4f -> %.4f m" % (top_c, max(v.co.z for v in me.vertices)))
    rim = objs["Flip_Top_Rim"]
    weld(rim, 1e-5)
    decimate(rim, 170)
    for o in statics:
        if o is pouch:
            continue
        paint(o, "4e9a6a" if o.name == "Recess" else "8fd0a4", mat)
    paint(lid, "8fd0a4", mat)
    paint(lining, "ffffff", mat)
    paint(wipe, "ffffff", mat)
    root = K.join(statics, "item_wet_wipe")
    root.name = root.data.name = "item_wet_wipe"
    lid = K.join([lid, lining], "lid")
    lid.name = lid.data.name = "lid"
    wipe.name = wipe.data.name = "wipe"
    for o in (root, lid, wipe):
        clear_custom_normals(o)
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.set_sharp_from_angle(angle=math.radians(45))
    co = np.array([v.co[:] for v in root.data.vertices])
    assert abs(co[:, 2].min()) < 1e-4
    lid.parent = root
    lid.matrix_world = m_lid
    wipe.parent = root
    return root


PUFF_TOP = 0.036  # wet_wipe pouch thickness at the centre (m)


ITEMS = [
    ("milk_bottle", milk_bottle, "Baby Bottle (MiniPoly, Poly Pizza)"),
    ("diaper_s", diaper_s, "Diaper (Grab3D)"),
    ("baby_soap", baby_soap, "Hand Wash Bottle (MiniPoly, Poly Pizza)"),
    ("rattle", rattle, "Baby Rattle (Grab3D)"),
    ("pacifier", pacifier, "Pacifier (Grab3D)"),
    ("vitamin_d", vitamin_d, "Cosmetic glass dropper bottle 30 mL (Innerscene)"),
    ("fever_syrup", fever_syrup, "Cough Syrup Bottle (vinish.dev)"),
    ("warm_blanket", warm_blanket, "Patchwork Quilt (vinish.dev)"),
    ("vaccine_hepb", vaccine_hepb, "lathe profile in this script (no third-party mesh)"),
    ("vaccine_bcg", vaccine_bcg, "lathe profile in this script (no third-party mesh)"),
    ("music_mobile", music_mobile, "Hanging Baby Mobile (Grab3D)"),
    ("wet_wipe", wet_wipe, "Sachet Mockup (vinish.dev), adapted"),
]


# ---------------------------------------------------------------- export / checks
def hierarchy(root):
    return [root] + [c for c in root.children_recursive]


def export_items(roots, path):
    """All items in one GLB (ART_3D §9): one top-level node item_<key> per item, all at the
    origin, with their child nodes (spin, lid, wipe)."""
    bpy.ops.object.select_all(action="DESELECT")
    for r in roots.values():
        for o in hierarchy(r):
            o.hide_set(False)
            o.select_set(True)
    props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    opts = dict(filepath=path, export_format="GLB", use_selection=True, use_visible=False,
                export_extras=True, export_cameras=False, export_lights=False, export_yup=True,
                export_apply=True, export_texcoords=True, export_normals=True, export_tangents=False,
                export_materials="EXPORT", export_image_format="AUTO", export_animations=False,
                export_morph=False, export_skins=False, export_draco_mesh_compression_enable=False,
                export_meshopt_compression_enable=False, export_vertex_color="NONE",
                export_active_vertex_color_when_no_material=False)
    bpy.ops.export_scene.gltf(**{k: v for k, v in opts.items() if k in props})
    return path


def bounds(root):
    pts = [o.matrix_world @ v.co for o in hierarchy(root) for v in o.data.vertices]
    mn = Vector([min(p[i] for p in pts) for i in range(3)])
    mx = Vector([max(p[i] for p in pts) for i in range(3)])
    return mn, mx


# ---------------------------------------------------------------- previews
def preview_setup(sc, objs):
    C.soft_world(sc, ambient=0.32)
    C.soft_character_lights(0.85)
    C._swap(objs, lambda m: C.soft_material(m, None, 0.12, "Closest"))


def item_camera(root, key, elev, azim=35.0, fill=0.78, lens=70.0):
    mn, mx = bounds(root)
    ctr = (mn + mx) / 2
    r = (mx - mn).length / 2
    half = math.atan(18.0 / lens)
    dist = r / math.sin(half) / fill
    e, a = math.radians(elev), math.radians(azim)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam = C.add_camera("cam_" + key, ctr + d * dist, ctr, lens=lens)
    cam.data.clip_start = dist * 0.05
    cam.data.clip_end = dist * 4
    return cam, dist


def label_text(cam, dist, text):
    cu = bpy.data.curves.new("label", "FONT")
    cu.body = text
    cu.align_x = "CENTER"
    d = cam.data.clip_start * 2.0
    hh = d * 18.0 / cam.data.lens
    cu.size = hh * 0.11
    t = bpy.data.objects.new("label", cu)
    m = bpy.data.materials.new("label")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    o = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    e = m.node_tree.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (0.09, 0.04, 0.04, 1)
    m.node_tree.links.new(e.outputs[0], o.inputs["Surface"])
    cu.materials.append(m)
    bpy.context.scene.collection.objects.link(t)
    t.parent = cam
    t.location = (0, -hh * 0.9, -d)
    return t


VIEW = {  # key: (elevation, azimuth)
    "diaper_s": (42, 30), "rattle": (48, 25), "warm_blanket": (32, 32), "pacifier": (22, 28),
    "music_mobile": (8, 25), "wet_wipe": (24, 30),
}


def render_previews(sc, roots, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    allobjs = [o for r in roots.values() for o in hierarchy(r)]
    preview_setup(sc, allobjs)
    shadows = {}
    for key, r in roots.items():
        if key != "music_mobile":
            mn, mx = bounds(r)
            rad = max(mx.x - mn.x, mx.y - mn.y) * 0.62
            sh = C.blob_shadow("shadow_" + key, (0, 0, 0.0002), (rad, rad), 0.32)
            shadows[key] = sh
    sheet, tray = [], []
    for key, r in roots.items():
        for k2, r2 in roots.items():
            for o in hierarchy(r2):
                o.hide_render = k2 != key
            if k2 in shadows:
                shadows[k2].hide_render = k2 != key
        elev, azim = VIEW.get(key, (20, 35))
        cam, dist = item_camera(r, key, elev, azim)
        C.render_still(sc, cam, os.path.join(out_dir, "item_%s_34.png" % key), 640, 640, 32)
        t = label_text(cam, dist, key)
        p = os.path.join(out_dir, "_tile_%s.png" % key)
        C.render_still(sc, cam, p, 360, 360, 32)
        bpy.data.objects.remove(t)
        sheet.append(p)
        cam2, _ = item_camera(r, key + "_tray", elev, azim, fill=0.9)
        p = os.path.join(out_dir, "_tray_%s.png" % key)
        C.render_still(sc, cam2, p, 96, 96, 32)
        tray.append(p)
    C.contact_sheet(sheet, 4, os.path.join(out_dir, "sheet.png"), bg=(0.953, 0.890, 0.812))
    C.contact_sheet(tray, len(tray), os.path.join(out_dir, "tray_96.png"))


# ---------------------------------------------------------------- main
def main():
    paths, previews = C.parse_args()
    prev_dir = os.path.join(paths["previews"], "items")
    sc = C.reset_scene()
    atlas = C.palette_image(paths["src"])
    mat = C.palette_material("items_palette", atlas, roughness=0.8)
    roots, rows = {}, []
    for key, fn, src in ITEMS:
        root = fn(mat)
        assert root.name == "item_" + key, root.name
        objs = hierarchy(root)
        n = sum(tris(o) for o in objs)
        v = max(len(o.data.vertices) for o in objs)
        assert n <= BUDGET, (key, n)
        assert v <= 65535, (key, v)
        assert all(len(o.data.materials) == 1 for o in objs), key
        mn, mx = bounds(root)
        if key == "music_mobile":
            assert abs(mx.z) < 1e-4, ("mobile pivot must be the top of the loop", mx.z)
        else:
            assert abs(mn.z) < 1e-4, (key, "bottom must be at z = 0", mn.z)
        sz = mx - mn
        rows.append((key, "%5d tris  %5.1f x %5.1f x %5.1f cm  nodes %s  <- %s" % (
            n, sz.x * 100, sz.y * 100, sz.z * 100, [o.name for o in objs], src)))
        roots[key] = root
    path = export_items(roots, os.path.join(paths["build"], "items_newborn.glb"))
    st = C.glb_stats(path)
    rows.append(("items_newborn.glb", "%d B, %d tris, %d meshes, top-level %s" % (
        st["bytes"], st["tris"], st["meshes"], sorted("item_" + k for k in roots))))
    assert st["bytes"] <= 1_000_000, st["bytes"]
    C.report("items_newborn", rows)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(paths["src"], "items_newborn.blend"))
    if previews:
        render_previews(sc, roots, prev_dir)


main()
