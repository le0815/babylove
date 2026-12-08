"""Shared helpers for the CC0 room builds (A4.R1): import third-party GLB furniture (Kenney,
Poly Haven), recolour it onto the palette atlas, soften it, place it at real-world size, bake soft
light into the vertex colour layer LIGHT, and check the 9:16 framing.

Not a standalone script: imported by build_room_<key>.py. Downloaded packs live in
assets/3d/source/cc0/<pack>/ and are read as data only (no code from a pack is ever run).
Conventions (ART_3D §2, §8, §11): Blender metres, +Z up (glTF +Y up after export); the camera
looks toward +Y, the back wall is at +Y; the baby faces -Y (toward the camera).
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import bl_common as C

CC0 = os.path.join(C.REPO_ROOT, "assets", "3d", "source", "cc0")
KENNEY = os.path.join(CC0, "kenney_furniture_kit", "pack", "Models", "GLTF format")

# Kenney Furniture Kit material name -> palette colour (rooms override per item).
KENNEY_DEFAULT = {
    "wood": "e6c79c", "woodDark": "c99a6b", "carpet": "ffb3c7", "carpetDarker": "d9a0b0",
    "carpetWhite": "ffffff", "metal": "fff4e0", "metalLight": "ffffff", "metalMedium": "d9a0b0",
    "metalDark": "8f6246", "glass": "b8e0ff", "plant": "8fd0a4", "lamp": "ffd966",
    "fur": "e6c79c", "_defaultMat": "ffffff",
}


# ---------------------------------------------------------------- mesh utilities
def _link(ob):
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)


def _import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = []
    for o in new:
        if o.type == "MESH":
            o.data = o.data.copy()
            o.data.transform(o.matrix_world)
            meshes.append(o)
    for o in meshes:
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    return meshes


def join(objs, name):
    """Join mesh objects (world transforms baked in) into one object called name."""
    objs = [o for o in objs if o is not None]
    for o in objs:
        _link(o)
        if o.matrix_world != Matrix.Identity(4):
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    return ob


def _single_uv(me):
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers[0].name = "UVMap"
    return me.uv_layers[0]


def _slot_names(ob):
    return [s.material.name.split(".")[0] if s.material else "_defaultMat" for s in ob.material_slots]


def paint_by_material(ob, colours, atlas):
    """Every face takes the palette colour of its source material (colours: name -> hex)."""
    me = ob.data
    hexes = []
    for n in _slot_names(ob):
        h = colours.get(n, KENNEY_DEFAULT.get(n))
        assert h, "no palette colour for material %s" % n
        hexes.append(h)
    uv = _single_uv(me)
    for p in me.polygons:
        u = C.pal_uv(hexes[p.material_index] if hexes else "ffffff")
        for li in p.loop_indices:
            uv.data[li].uv = u
    me.materials.clear()
    me.materials.append(atlas)
    for p in me.polygons:
        p.material_index = 0


def paint_by_texture(ob, atlas, remap):
    """Faces take the palette colour nearest to their source texture colour (sampled at the face
    UV centre). remap: optional {palette hex: palette hex} to shift the chosen colour."""
    me = ob.data
    pal = np.array([C.hex_to_srgb(h) for h in C.PALETTE])
    imgs = []
    for s in ob.material_slots:
        img = None
        if s.material and s.material.use_nodes:
            texs = [nd.image for nd in s.material.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.image]
            diff = [i for i in texs if "diff" in i.name.lower()]
            img = (diff or texs or [None])[0]
        imgs.append(img)
    cache = {}
    uv = me.uv_layers[0]
    out = []
    for p in me.polygons:
        img = imgs[p.material_index] if imgs else None
        if img is None:
            out.append("ffffff")
            continue
        if img.name not in cache:
            w, h = img.size
            cache[img.name] = (np.array(img.pixels[:]).reshape(h, w, 4), w, h)
        px, w, h = cache[img.name]
        cu = sum((uv.data[li].uv for li in p.loop_indices), Vector((0, 0))) / len(p.loop_indices)
        x = int((cu.x % 1.0) * (w - 1))
        y = int((cu.y % 1.0) * (h - 1))
        col = px[max(0, y - 2):y + 3, max(0, x - 2):x + 3, :3].reshape(-1, 3).mean(0)
        if img.colorspace_settings.name != "sRGB":
            col = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.power(np.maximum(col, 0), 1 / 2.4) - 0.055)
        hexcol = C.PALETTE[int(np.argmin(((pal - col) ** 2).sum(1)))]
        out.append(remap.get(hexcol, hexcol) if remap else hexcol)
    uvn = _single_uv(me)
    for p, h in zip(me.polygons, out):
        u = C.pal_uv(h)
        for li in p.loop_indices:
            uvn.data[li].uv = u
    me.materials.clear()
    me.materials.append(atlas)
    for p in me.polygons:
        p.material_index = 0


def place(ob, loc, rot_z=0.0, dims=None, scale=None, mirror_x=False):
    """Rotate about Z (degrees), scale (uniform 'scale', or to 'dims' = (x, y, z) metres after
    rotation; None entries take the mean factor of the given ones), then move the bottom centre
    of the bounding box to loc. Applied to the mesh data."""
    me = ob.data
    if mirror_x:
        me.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
        me.flip_normals()
    me.transform(Matrix.Rotation(math.radians(rot_z), 4, "Z"))
    co = np.array([v.co[:] for v in me.vertices])
    mn, mx = co.min(0), co.max(0)
    size = mx - mn
    if dims is not None:
        f = [d / s if d else None for d, s in zip(dims, size)]
        given = [x for x in f if x]
        avg = sum(given) / len(given)
        f = [x if x else avg for x in f]
    else:
        f = [scale or 1.0] * 3
    ctr = Vector(((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]))
    me.transform(Matrix.Translation(-ctr))
    me.transform(Matrix.Diagonal((f[0], f[1], f[2], 1.0)))
    me.transform(Matrix.Translation(Vector(loc)))
    me.update()
    return ob


def soften(ob, bevel=0.0, sharp_deg=35.0, split=0.0, merge=1e-4, segs=2):
    """Weld, soft bevel on hard edges, smooth shading with sharp edges by angle, and split long
    edges so the baked per-vertex light has enough samples."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
    bm.to_mesh(me)
    bm.free()
    if bevel > 0:
        m = ob.modifiers.new("soft_edges", "BEVEL")
        m.width = bevel
        m.segments = segs
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(40)
        m.miter_outer = "MITER_ARC"
        m.use_clamp_overlap = True
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
    if split > 0:
        for _ in range(3):
            bm = bmesh.new()
            bm.from_mesh(me)
            long = [e for e in bm.edges if e.calc_length() > split]
            if not long:
                bm.free()
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
            bm.to_mesh(me)
            bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    me.update()
    return ob


def kenney(name, atlas, loc, rot_z=0.0, dims=None, scale=None, colours=None, bevel=0.012,
           split=0.3, sharp_deg=35.0, mirror_x=False, drop=None, segs=2):
    """One Kenney Furniture Kit model, recoloured and placed. drop: optional predicate on a
    face's source material name; those faces are removed first."""
    objs = _import_glb(os.path.join(KENNEY, name + ".glb"))
    ob = join(objs, "k_" + name)
    if drop:
        names = _slot_names(ob)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        dead = [f for f in bm.faces if drop(names[f.material_index] if names else "")]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(ob.data)
        bm.free()
    paint_by_material(ob, colours or {}, atlas)
    place(ob, loc, rot_z, dims, scale, mirror_x)
    soften(ob, bevel, sharp_deg, split, segs=segs)
    return ob


def polyhaven(path, atlas, loc, rot_z=0.0, dims=None, scale=None, remap=None, ratio=None, sharp_deg=60.0):
    objs = _import_glb(path)
    ob = join(objs, "ph_" + os.path.splitext(os.path.basename(path))[0])
    paint_by_texture(ob, atlas, remap)
    if ratio:
        m = ob.modifiers.new("decimate", "DECIMATE")
        m.ratio = ratio
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
    place(ob, loc, rot_z, dims, scale)
    soften(ob, 0.0, sharp_deg, 0.0)
    return ob


# ---------------------------------------------------------------- simple geometry (walls, floors)
def grid(mb, name, origin, u, v, nu, nv, colour):
    """Quad grid (one-sided, facing u x v); colour(i, j) -> palette hex. Dense for the bake."""
    mb._begin(name, colour(0, 0))
    o, u, v = Vector(origin), Vector(u), Vector(v)
    b = len(mb.verts)
    for j in range(nv + 1):
        for i in range(nu + 1):
            mb.verts.append(tuple(o + u * (i / nu) + v * (j / nv)))
    for j in range(nv):
        for i in range(nu):
            a = b + j * (nu + 1) + i
            mb._face((a, a + 1, a + nu + 2, a + nu + 1), colour(i, j))
    return mb._end()


def rounded_box(name, col, center, size, r, atlas, segs=3, cell=0.07):
    """Box with all edges rounded (radius r); returns a painted object. Flat faces are split
    into ~cell sized quads so the baked per-vertex light has interior samples."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    nx, ny, nz = (max(0, int(math.ceil(s / cell)) - 1) for s in size)
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts), offset=r, segments=segs, profile=0.5,
                    affect="EDGES", clamp_overlap=True)
    for axis, n in ((0, nx), (1, ny), (2, nz)):
        if n <= 0:
            continue
        lo, hi = -size[axis] / 2 + r, size[axis] / 2 - r
        for k in range(1, n + 1):
            t = lo + (hi - lo) * k / (n + 1)
            no = [0, 0, 0]
            no[axis] = 1
            geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
            bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=Vector([t if i == axis else 0 for i in range(3)]),
                                   plane_no=Vector(no))
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    _link(ob)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(50))
    return paint_all(ob, col, atlas)


def paint_all(ob, hexcol, atlas):
    me = ob.data
    uv = _single_uv(me)
    u = C.pal_uv(hexcol)
    for li in range(len(me.loops)):
        uv.data[li].uv = u
    me.materials.clear()
    me.materials.append(atlas)
    return ob


def box_collider(name, center, size):
    """Hidden low-poly box collider hit_<zone> (12 triangles)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    _link(ob)
    ob.location = center
    ob.display_type = "WIRE"
    ob.hide_render = True
    ob["hit"] = name[4:]
    return ob


def empty(name, loc, kind="ARROWS", rot=(0, 0, 0), size=0.1, **props):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = kind
    e.empty_display_size = size
    _link(e)
    e.location = loc
    e.rotation_euler = tuple(math.radians(a) for a in rot)
    for k, v in props.items():
        e[k] = v
    return e


def camera(name, aim, pitch_deg, dist, vfov=38.0, yaw_deg=0.0):
    """Camera aimed at 'aim', pitch_deg below the horizontal, at distance dist; yaw 0 looks
    toward +Y. The image's up vector stays in the vertical plane of the view (so for top-down
    views the +Y side of the scene is at the top of the frame)."""
    p, y = math.radians(pitch_deg), math.radians(yaw_deg)
    fwd = Vector((math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p)))
    loc = Vector(aim) - fwd * dist
    cam = C.add_camera(name, loc, aim, vfov_deg=vfov)
    z = -fwd
    horiz = Vector((math.sin(y), math.cos(y), 0.0))
    upref = Vector((0, 0, 1)) if pitch_deg < 60 else horiz
    x = upref.cross(z).normalized()
    yv = z.cross(x).normalized()
    cam.matrix_world = Matrix(((x.x, yv.x, z.x, loc.x), (x.y, yv.y, z.y, loc.y),
                               (x.z, yv.z, z.z, loc.z), (0, 0, 0, 1)))
    cam.data.dof.use_dof = False
    cam.data.clip_start = 0.05
    cam.data.clip_end = 30.0
    return cam


def view(sc, cam, pnt):
    """(x, y) of a world point in the frame, both 0..1, y measured from the top."""
    from bpy_extras.object_utils import world_to_camera_view as w2c
    v = w2c(sc, cam, Vector(pnt))
    return (v.x, 1 - v.y)


def tiles(mb, name, origin, u, v, tile, colour, grout, gap=0.008, lift=0.003):
    """Tiled surface: a coarse grout-coloured backing grid plus one slightly raised quad per tile.
    origin/u/v as in grid (u x v = facing direction); colour(i, j) -> tile hex."""
    o, u, v = Vector(origin), Vector(u), Vector(v)
    nu, nv = max(1, int(round(u.length / tile))), max(1, int(round(v.length / tile)))
    n = u.cross(v).normalized()
    grid(mb, name + "_grout", o, u, v, max(1, nu // 2), max(1, nv // 2), lambda i, j: grout)
    du, dv = u / nu, v / nv
    gu, gv = du.normalized() * (gap / 2), dv.normalized() * (gap / 2)
    for j in range(nv):
        for i in range(nu):
            c = o + du * i + dv * j + n * lift
            mb._begin(name, colour(i, j))
            b = len(mb.verts)
            for p in (c + gu + gv, c + du - gu + gv, c + du + dv - gu - gv, c + dv + gu - gv):
                mb.verts.append(tuple(p))
            mb._face((b, b + 1, b + 2, b + 3), colour(i, j))
            mb._end()


# ---------------------------------------------------------------- baked lighting
def _area(made, name, loc, target, size, power, col):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size
    ld.energy = power
    ld.color = col
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    C.look_at(ob, target)
    made.append(ob)


def _point(made, name, loc, power, col, radius=0.1):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = power
    ld.color = col
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    made.append(ob)


def bake_light(objs, unlit, lights, world=((1.0, 0.93, 0.9), 0.65), layer="LIGHT", samples=96,
               floor=0.6, tint_keep=0.45, gamma=0.85, grade=(1.0, 1.0, 1.0), ref_pct=92, unlit_value=None):
    """Cycles DIFFUSE (direct + indirect, no albedo) into the colour layer 'layer', then a soft
    remap like the bedroom: value = floor + (1 - floor) * (l / ref)^gamma, keeping tint_keep of
    the light colour, times grade. lights: [("area", name, loc, target, (w, h), W, rgb) |
    ("point", name, loc, W, rgb, radius)]. Unlit meshes (glass, glow) get unlit_value or grade."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    w = bpy.data.worlds.new("bake_world_" + layer)
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*world[0], 1)
    bg.inputs["Strength"].default_value = world[1]
    made = []
    for L in lights:
        if L[0] == "area":
            _area(made, *L[1:])
        else:
            _point(made, *L[1:])
    for ob in objs + unlit:
        me = ob.data
        a = me.color_attributes.get(layer) or me.color_attributes.new(layer, "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = a
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="VERTEX_COLORS", margin=0)
    cols = {}
    for ob in objs:
        n = len(ob.data.vertices)
        c = np.zeros(n * 4)
        ob.data.color_attributes[layer].data.foreach_get("color", c)
        cols[ob.name] = c.reshape(n, 4)
    W3 = np.array([0.2126, 0.7152, 0.0722])
    lum = np.concatenate([(c[:, :3] @ W3) for c in cols.values()])
    ref = float(np.percentile(lum, ref_pct))
    g = np.array(grade)
    for ob in objs:
        c = cols[ob.name]
        l = c[:, :3] @ W3
        tint = np.where((l > 1e-4)[:, None], c[:, :3] / np.maximum(l, 1e-6)[:, None], 1.0)
        tint = (1 - tint_keep) + tint_keep * tint
        lv = floor + (1 - floor) * np.clip(l / ref, 0, 1) ** gamma
        c[:, :3] = np.clip(tint * lv[:, None] * g, 0, 1)
        c[:, 3] = 1
        ob.data.color_attributes[layer].data.foreach_set("color", c.ravel())
    uv_ = tuple(unlit_value) if unlit_value else tuple(g)
    for ob in unlit:
        n = len(ob.data.vertices)
        ob.data.color_attributes[layer].data.foreach_set("color", [v for _ in range(n) for v in (*uv_, 1.0)])
    for ob in made:
        bpy.data.objects.remove(ob)
    return ref, float(lum.min()), float(lum.max())


# ---------------------------------------------------------------- export
def export_glb(path, extra_layers=()):
    """LIGHT is exported as COLOR_0; extra_layers (e.g. LIGHT_OFF) follow as COLOR_1..."""
    if not extra_layers:
        return C.export_glb(path, cameras=True, vertex_color="LIGHT")
    keep = ("LIGHT",) + tuple(extra_layers)
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH" and "LIGHT" in ob.data.color_attributes:
            ca = ob.data.color_attributes
            for n in list(ca.keys()):
                if n not in keep:
                    ca.remove(ca[n])
            ca.active_color = ca["LIGHT"]
            ca.render_color_index = ca.active_color_index
    props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    opts = dict(filepath=path, export_format="GLB", use_selection=False, use_visible=False, export_extras=True,
                export_cameras=True, export_lights=False, export_yup=True, export_apply=True,
                export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT",
                export_animations=False, export_morph=False, export_skins=False,
                export_draco_mesh_compression_enable=False, export_meshopt_compression_enable=False,
                export_vertex_color="ACTIVE", export_all_vertex_colors=True,
                export_active_vertex_color_when_no_material=False)
    bpy.ops.export_scene.gltf(**{k: v for k, v in opts.items() if k in props})
    return path


# ---------------------------------------------------------------- review previews
def dummy_material(hexcol):
    m = bpy.data.materials.new("dummy_" + hexcol)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    lin = C.srgb_to_linear(C.hex_to_srgb(hexcol))
    ramp.color_ramp.elements[0].color = (*lin, 1)
    ramp.color_ramp.elements[1].color = (lin[0] * 0.7, lin[1] * 0.58, lin[2] * 0.62, 1)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(ramp.outputs["Color"], e.inputs["Color"])
    nt.links.new(e.outputs[0], out.inputs["Surface"])
    return m


def dummy_baby(name, anchor, pose="stand", height=0.5):
    """Review stand-in for the baby (never exported): soft ellipsoids, 'height' tall when
    standing. pose: stand (origin = feet), sit (origin = seat contact, legs toward -Y, torso +
    head 0.36 m), lie (origin = middle of the back on the mattress, head toward +Y)."""
    h = height
    hr = h * 0.2
    parts = []

    def ell(col, c, r):
        mb = C.MeshBuilder()
        mb.ellipsoid("p", col, c, r, segs=20, rings=10)
        ob = mb.build(name + "_" + col, dummy_material(col))
        parts.append(ob)
    if pose == "stand":
        ell("85c1f2", (0, 0, h * 0.17), (h * 0.16, h * 0.12, h * 0.17))
        ell("bfe8c8", (0, 0, h * 0.42), (h * 0.19, h * 0.15, h * 0.2))
        ell("f8dec8", (0, 0, h - hr), (hr, hr * 0.95, hr))
        ell("ff8faf", (0, -hr * 0.95, h - hr), (0.016, 0.016, 0.016))
    elif pose == "sit":
        ell("85c1f2", (0, -h * 0.14, h * 0.07), (h * 0.17, h * 0.2, h * 0.07))
        ell("bfe8c8", (0, 0, h * 0.24), (h * 0.19, h * 0.15, h * 0.2))
        ell("f8dec8", (0, 0, h * 0.72 - hr), (hr, hr * 0.95, hr))
        ell("ff8faf", (0, -hr * 0.95, h * 0.72 - hr), (0.016, 0.016, 0.016))
    else:
        ell("85c1f2", (0, -h * 0.3, h * 0.08), (h * 0.16, h * 0.17, h * 0.08))
        ell("bfe8c8", (0, -h * 0.03, h * 0.12), (h * 0.19, h * 0.2, h * 0.12))
        ell("f8dec8", (0, h * 0.5 - hr, hr * 0.9), (hr, hr, hr * 0.92))
        ell("ff8faf", (0, h * 0.5 - hr, hr * 1.82), (0.016, 0.016, 0.016))
    for ob in parts:
        ob.location = Vector(anchor)
    return parts


def framing_overlay(path_in, path_out):
    """Copy of a 9:16 preview with the HUD bands (top 13 %, bottom 78 %) in red and the safe
    zone for the baby (20-80 %) dotted in blue."""
    img = bpy.data.images.load(path_in)
    w, h = img.size
    px = np.array(img.pixels[:]).reshape(h, w, 4)
    for frac in (0.13, 0.78):
        y = int((1 - frac) * h)
        px[max(0, y - 2):y + 1, :, :3] = (0.9, 0.2, 0.3)
    for frac in (0.20, 0.80):
        y = int((1 - frac) * h)
        px[max(0, y - 1):y + 1, ::8, :3] = (0.25, 0.3, 0.9)
    out = bpy.data.images.new("overlay", w, h)
    out.pixels[:] = px.ravel()
    out.filepath_raw = path_out
    out.file_format = "PNG"
    out.save()
    print("PREVIEW", path_out)


def render_set(sc, shots, out_dir, unlit_objs):
    """shots: [(camera, filename, w, h)]. Unlit room preview (what the game draws)."""
    C.soft_world(sc, ambient=0.0)
    C.apply_unlit_preview(unlit_objs)
    paths = []
    for cam, fn, w, h in shots:
        p = os.path.join(out_dir, fn)
        C.render_still(sc, cam, p, w, h, samples=16)
        paths.append(p)
    return paths


def stats(sc, budget_tris=25000, budget_calls=20):
    """Triangles per mesh, total, draw calls (one per mesh x material, colliders excluded)."""
    meshes = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith(("hit_", "dummy"))]
    tri = {o.name: C.tri_count(o)[0] for o in meshes}
    vtx = {o.name: C.tri_count(o)[1] for o in meshes}
    hits = [o for o in sc.objects if o.type == "MESH" and o.name.startswith("hit_")]
    hit_tris = {o.name: C.tri_count(o)[0] for o in hits}
    calls = sum(max(1, len(o.data.materials)) for o in meshes)
    total = sum(tri.values())
    print("STATS tris", tri, "total", total, "calls", calls)
    assert total <= budget_tris, ("triangles", total)
    assert calls <= budget_calls, ("draw calls", calls)
    assert all(v <= 65535 for v in vtx.values()), vtx
    assert all(t <= 64 for t in hit_tris.values()), hit_tris
    return tri, vtx, total, calls, hit_tris
