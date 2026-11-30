"""Shared helpers for Baby Love headless Blender scripts (ART_3D §11, §13.1).

Not a standalone script: imported by build_*.py / preview_*.py in this folder.
Everything here is deterministic so that re-running a build script reproduces the
.blend, the raw .glb and the review previews.
"""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Matrix, Vector

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.normpath(os.path.join(SCRIPTS_DIR, "..", "..", ".."))


# ---------------------------------------------------------------- arguments / paths
def parse_args():
    """Args after "--". --out <dir> is the output root (defaults to the repo root);
    files go to <out>/assets/3d/src, <out>/assets/3d/build, <out>/assets/previews/3d.
    --no-previews skips rendering."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out, previews = REPO_ROOT, True
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            out = os.path.abspath(argv[i + 1])
            i += 1
        elif argv[i] == "--no-previews":
            previews = False
        i += 1
    paths = {
        "root": out,
        "src": os.path.join(out, "assets", "3d", "src"),
        "build": os.path.join(out, "assets", "3d", "build"),
        "previews": os.path.join(out, "assets", "previews", "3d"),
    }
    for k in ("src", "build", "previews"):
        os.makedirs(paths[k], exist_ok=True)
    return paths, previews


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.render.fps = 30
    return sc


# ---------------------------------------------------------------- palette
def load_palette():
    with open(os.path.join(REPO_ROOT, "assets", "palette.hex")) as f:
        cols = [l.strip().lower() for l in f if l.strip()]
    assert len(cols) == 32, "palette.hex must hold 32 colours"
    return cols


PALETTE = load_palette()
PAL_W, PAL_H = 8, 4


def pal_index(hexcol):
    h = hexcol.lower().lstrip("#")
    assert h in PALETTE, "colour %s is not in assets/palette.hex" % h
    return PALETTE.index(h)


def hex_to_srgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_to_linear(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def pal_uv(hexcol):
    """UV at the centre of the palette cell (8x4 atlas, index 0 top-left)."""
    i = pal_index(hexcol)
    col, row = i % PAL_W, i // PAL_W
    return ((col + 0.5) / PAL_W, 1.0 - (row + 0.5) / PAL_H)


def palette_image(src_dir):
    """8x4 px atlas with the 32 palette colours, saved as assets/3d/src/palette_atlas.png."""
    path = os.path.join(src_dir, "palette_atlas.png")
    img = bpy.data.images.new("palette_atlas", PAL_W, PAL_H, alpha=False)
    px = [0.0] * (PAL_W * PAL_H * 4)
    for i, h in enumerate(PALETTE):
        c = hex_to_srgb(h)
        col, row = i % PAL_W, i // PAL_W
        y = PAL_H - 1 - row  # Blender pixel rows start at the bottom
        o = (y * PAL_W + col) * 4
        px[o:o + 4] = [c[0], c[1], c[2], 1.0]
    img.pixels[:] = px
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.filepath = path
    img.source = "FILE"
    img.reload()
    return img


def palette_material(name, img, roughness=0.85):
    """Simple Principled material reading the palette atlas with nearest filtering."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.5  # glTF default -> no KHR_materials_specular
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    tex.location = (-400, 200)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def emissive_material(name, hexcol, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    lin = srgb_to_linear(hex_to_srgb(hexcol))
    bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    bsdf.inputs["Roughness"].default_value = 0.6
    return m


# ---------------------------------------------------------------- mesh building
class MeshBuilder:
    """Accumulates soft primitives into one mesh, each face coloured by a palette cell."""

    def __init__(self):
        self.verts, self.faces, self.face_cols, self.parts = [], [], [], []

    def _begin(self, name, col):
        self._p = {"name": name, "col": col, "v0": len(self.verts)}

    def _end(self, **extra):
        p = self._p
        p["v1"] = len(self.verts)
        p.update(extra)
        self.parts.append(p)
        return p

    def ellipsoid(self, name, col, center, radii, frame=None, segs=24, rings=12, **extra):
        """frame = (ax, ay, az) unit vectors for the radii (defaults to world axes)."""
        self._begin(name, col)
        c = Vector(center)
        ax, ay, az = frame or (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
        rx, ry, rz = radii
        base = len(self.verts)
        # poles on the az axis so a feature disc looks clean from the front
        self.verts.append(tuple(c - az * rz))
        for r in range(1, rings):
            phi = math.pi * r / rings
            z = -math.cos(phi)
            s = math.sin(phi)
            for k in range(segs):
                th = 2 * math.pi * k / segs
                p = c + ax * (rx * s * math.cos(th)) + ay * (ry * s * math.sin(th)) + az * (rz * z)
                self.verts.append(tuple(p))
        self.verts.append(tuple(c + az * rz))
        top = len(self.verts) - 1
        ring = lambda r, k: base + 1 + (r - 1) * segs + (k % segs)
        for k in range(segs):
            self._face((base, ring(1, k + 1), ring(1, k)), col)
        for r in range(1, rings - 1):
            for k in range(segs):
                self._face((ring(r, k), ring(r, k + 1), ring(r + 1, k + 1), ring(r + 1, k)), col)
        for k in range(segs):
            self._face((ring(rings - 1, k), ring(rings - 1, k + 1), top), col)
        return self._end(center=c, frame=(ax, ay, az), radii=radii, **extra)

    def limb(self, name, col, a, b, radius, radius_b=None, segs=16, rings=10, overlap=0.6, **extra):
        """Ellipsoid stretched between joints a and b (chubby vinyl-toy segment)."""
        a, b = Vector(a), Vector(b)
        axis = (b - a)
        L = axis.length
        az = axis.normalized()
        helper = Vector((0, 0, 1)) if abs(az.z) < 0.9 else Vector((1, 0, 0))
        ax = az.cross(helper).normalized()
        ay = az.cross(ax).normalized()
        r = radius if radius_b is None else (radius + radius_b) / 2
        return self.ellipsoid(name, col, (a + b) / 2, (r, r, L / 2 + r * overlap),
                              frame=(ax, ay, az), segs=segs, rings=rings, a=a, b=b, **extra)

    def box(self, name, col, center, size, **extra):
        self._begin(name, col)
        cx, cy, cz = center
        sx, sy, sz = (s / 2 for s in size)
        b = len(self.verts)
        for dz in (-1, 1):
            for dy in (-1, 1):
                for dx in (-1, 1):
                    self.verts.append((cx + dx * sx, cy + dy * sy, cz + dz * sz))
        for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            self._face(tuple(b + i for i in f), col)
        return self._end(**extra)

    def cylinder(self, name, col, center, radius, height, segs=24, radius_top=None, axis="Z", caps=True, **extra):
        self._begin(name, col)
        cx, cy, cz = center
        rt = radius if radius_top is None else radius_top
        b = len(self.verts)
        for zi, (z, r) in enumerate(((-height / 2, radius), (height / 2, rt))):
            for k in range(segs):
                th = 2 * math.pi * k / segs
                u, v = r * math.cos(th), r * math.sin(th)
                if axis == "Z":
                    p = (cx + u, cy + v, cz + z)
                elif axis == "Y":
                    p = (cx + u, cy + z, cz + v)
                else:
                    p = (cx + z, cy + u, cz + v)
                self.verts.append(p)
        for k in range(segs):
            self._face((b + k, b + (k + 1) % segs, b + segs + (k + 1) % segs, b + segs + k), col)
        if caps:
            self._face(tuple(b + k for k in reversed(range(segs))), col)
            self._face(tuple(b + segs + k for k in range(segs)), col)
        return self._end(**extra)

    def torus(self, name, col, center, R, r, segs=32, tsegs=10, scale=(1, 1, 1), **extra):
        self._begin(name, col)
        cx, cy, cz = center
        b = len(self.verts)
        for i in range(segs):
            th = 2 * math.pi * i / segs
            for j in range(tsegs):
                ph = 2 * math.pi * j / tsegs
                x = (R + r * math.cos(ph)) * math.cos(th)
                y = (R + r * math.cos(ph)) * math.sin(th)
                z = r * math.sin(ph)
                self.verts.append((cx + x * scale[0], cy + y * scale[1], cz + z * scale[2]))
        for i in range(segs):
            for j in range(tsegs):
                a = b + i * tsegs + j
                b2 = b + ((i + 1) % segs) * tsegs + j
                c = b + ((i + 1) % segs) * tsegs + (j + 1) % tsegs
                d = b + i * tsegs + (j + 1) % tsegs
                self._face((a, b2, c, d), col)
        return self._end(**extra)

    def _face(self, f, col):
        self.faces.append(f)
        self.face_cols.append(col)

    def build(self, name, material, smooth=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        me.update()
        uv = me.uv_layers.new(name="UVMap")
        uvs = []
        for poly, col in zip(me.polygons, self.face_cols):
            u = pal_uv(col)
            uvs.extend(u * poly.loop_total)
        uv.data.foreach_set("uv", uvs)
        me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
        me.materials.append(material)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def lowpoly_sphere(name, center, radii, segs=8, rings=5):
    """hit_* collider: 8x5 UV sphere = 64 triangles, no material."""
    mb = MeshBuilder()
    mb.ellipsoid(name, PALETTE[15], (0, 0, 0), radii, segs=segs, rings=rings)
    me = bpy.data.meshes.new(name)
    me.from_pydata(mb.verts, [], mb.faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = center
    ob.display_type = "WIRE"
    ob.hide_render = True
    ob["hit"] = name[4:]
    return ob


def tri_count(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    n, v = len(me.loop_triangles), len(me.vertices)
    ev.to_mesh_clear()
    return n, v


# ---------------------------------------------------------------- export / validation
def export_glb(path, cameras=False):
    props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    opts = dict(
        filepath=path, export_format="GLB", use_selection=False, use_visible=False,
        export_extras=True, export_cameras=cameras, export_lights=False, export_yup=True,
        export_apply=True, export_texcoords=True, export_normals=True, export_tangents=False,
        export_materials="EXPORT", export_image_format="AUTO",
        export_animations=True, export_animation_mode="NLA_TRACKS", export_frame_step=1,
        export_force_sampling=True, export_optimize_animation_size=True,
        export_morph=True, export_morph_normal=True, export_morph_tangent=False,
        export_skins=True, export_influence_nb=4, export_all_influences=False,
        export_def_bones=False, export_leaf_bone=False,
        export_draco_mesh_compression_enable=False, export_meshopt_compression_enable=False,
        export_use_ktx_compression=False if "export_use_ktx_compression" in props else None,
    )
    opts = {k: v for k, v in opts.items() if k in props and v is not None}
    bpy.ops.export_scene.gltf(**opts)
    return path


def read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67 and ver == 2
    clen, ctype = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + clen])
    return gltf, len(data)


def glb_stats(path):
    g, size = read_glb(path)
    acc = g.get("accessors", [])
    tris = verts = 0
    morphs = set()
    for m in g.get("meshes", []):
        for p in m["primitives"]:
            if "indices" in p:
                tris += acc[p["indices"]]["count"] // 3
            verts += acc[p["attributes"]["POSITION"]]["count"]
        morphs.update(m.get("extras", {}).get("targetNames", []))
    ext = set(g.get("extensionsUsed", []))
    assert "KHR_draco_mesh_compression" not in ext, "Draco must never be used"
    return {
        "bytes": size,
        "nodes": [n.get("name", "") for n in g.get("nodes", [])],
        "meshes": len(g.get("meshes", [])),
        "materials": [m.get("name") for m in g.get("materials", [])],
        "joints": sum(len(s["joints"]) for s in g.get("skins", [])),
        "morphs": sorted(morphs),
        "clips": [a.get("name") for a in g.get("animations", [])],
        "cameras": len(g.get("cameras", [])),
        "tris": tris, "verts": verts, "extensions": sorted(ext),
    }


def world_bbox_centre(ob):
    """Centre of the world-space axis-aligned bounding box of ob (origin for empties)."""
    if ob.type != "MESH":
        return ob.matrix_world.translation.copy()
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])


def check_glb_points(path, targets):
    """Re-import the exported .glb into an empty scene and assert that each named node sits
    at its target. targets = [(name, target world point in Blender Z-up metres, tolerance)].
    Meshes are measured by their world-space bbox centre, empties by their origin; armatures
    are measured in rest pose. Wipes the current scene. Returns report rows."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=path)
    for ob in bpy.context.scene.objects:
        if ob.type == "ARMATURE":
            ob.data.pose_position = "REST"
    bpy.context.view_layer.update()
    by_name = {ob.name: ob for ob in bpy.context.scene.objects}
    rows, bad = [], []
    for name, target, tol in targets:
        assert name in by_name, "missing node in re-imported glb: " + name
        got = world_bbox_centre(by_name[name])
        err = (got - Vector(target)).length
        rows.append((name, "err %.4f m (tol %.3f)  at (%.3f, %.3f, %.3f)" % ((err, tol) + tuple(got))))
        if err > tol:
            bad.append("%s off by %.4f m (tol %.3f): got %s, want %s" % (name, err, tol,
                                                                        tuple(got), tuple(target)))
    assert not bad, "glb placement check failed:\n  " + "\n  ".join(bad)
    return rows


def report(title, rows):
    print("\n==== %s ====" % title)
    for k, v in rows:
        print("  %-22s %s" % (k, v))
    print("==== end %s ====\n" % title)


# ---------------------------------------------------------------- toon preview (render only)
BG_HEX = "f3e3cf"


def setup_render(sc, w, h, samples=16):
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = samples
    except AttributeError:
        pass
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 90


def setup_world(sc, bg_hex=BG_HEX, ambient=0.28):
    w = bpy.data.worlds.new("preview_world")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (*srgb_to_linear(hex_to_srgb(bg_hex)), 1)
    bg_amb = nt.nodes.new("ShaderNodeBackground")
    bg_amb.inputs["Color"].default_value = (1.0, 0.93, 0.95, 1)
    bg_amb.inputs["Strength"].default_value = ambient
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_amb.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])


def add_sun(name, direction, strength=3.2):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = strength
    ld.use_shadow = False
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    d = Vector(direction).normalized()
    ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return ob


SHADOW_TINT = (0.70, 0.60, 0.80)  # warm purple shadow band instead of grey


def _toon_tree(m, base_img=None, base_rgb=None, emission=0.0):
    """Shader to RGB toon: 4 hard bands, purple-tinted shadows, thin warm rim light."""
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    out = N("ShaderNodeOutputMaterial")
    if base_img is not None:
        tex = N("ShaderNodeTexImage")
        tex.image = base_img
        tex.interpolation = "Closest"
        base = tex.outputs["Color"]
    else:
        rgb = N("ShaderNodeRGB")
        rgb.outputs[0].default_value = (*base_rgb, 1)
        base = rgb.outputs[0]
    if emission > 0:
        em = N("ShaderNodeEmission")
        nt.links.new(base, em.inputs["Color"])
        em.inputs["Strength"].default_value = emission
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        return m
    diff = N("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1, 1, 1, 1)
    s2r = N("ShaderNodeShaderToRGB")
    nt.links.new(diff.outputs[0], s2r.inputs[0])
    bw = N("ShaderNodeRGBToBW")
    nt.links.new(s2r.outputs["Color"], bw.inputs[0])
    ramp = N("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    st = cr.elements
    st[0].position, st[0].color = 0.0, (*SHADOW_TINT, 1)
    st[1].position, st[1].color = 0.22, (0.86, 0.80, 0.88, 1)
    e = st.new(0.45)
    e.color = (0.96, 0.94, 0.95, 1)
    e = st.new(0.75)
    e.color = (1.0, 1.0, 1.0, 1)
    nt.links.new(bw.outputs[0], ramp.inputs[0])
    mul = N("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(base, mul.inputs[6])
    nt.links.new(ramp.outputs["Color"], mul.inputs[7])
    lw = N("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    rim = N("ShaderNodeValToRGB")
    rim.color_ramp.interpolation = "CONSTANT"
    rim.color_ramp.elements[0].color = (0, 0, 0, 1)
    rim.color_ramp.elements[1].position = 0.82
    rim.color_ramp.elements[1].color = (0.22, 0.14, 0.05, 1)
    nt.links.new(lw.outputs["Facing"], rim.inputs[0])
    add = N("ShaderNodeMix")
    add.data_type = "RGBA"
    add.blend_type = "ADD"
    add.inputs["Factor"].default_value = 1.0
    nt.links.new(mul.outputs[2], add.inputs[6])
    nt.links.new(rim.outputs["Color"], add.inputs[7])
    em = N("ShaderNodeEmission")
    nt.links.new(add.outputs[2], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def _outline_tree(m, base_img=None, base_rgb=None):
    """Inverted-hull outline: darker, more saturated version of the same colour (never black)."""
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    out = N("ShaderNodeOutputMaterial")
    if base_img is not None:
        tex = N("ShaderNodeTexImage")
        tex.image = base_img
        tex.interpolation = "Closest"
        base = tex.outputs["Color"]
    else:
        rgb = N("ShaderNodeRGB")
        rgb.outputs[0].default_value = (*base_rgb, 1)
        base = rgb.outputs[0]
    hsv = N("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.5
    hsv.inputs["Value"].default_value = 0.42
    nt.links.new(base, hsv.inputs["Color"])
    em = N("ShaderNodeEmission")
    nt.links.new(hsv.outputs[0], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def _material_source(m):
    """(image, linear rgb, emission strength) read back from an export (Principled) material."""
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    img, rgb, em = None, (0.8, 0.8, 0.8), 0.0
    if bsdf:
        lnk = bsdf.inputs["Base Color"].links
        if lnk and lnk[0].from_node.type == "TEX_IMAGE":
            img = lnk[0].from_node.image
        else:
            rgb = tuple(bsdf.inputs["Base Color"].default_value)[:3]
        em = bsdf.inputs["Emission Strength"].default_value if bsdf.inputs["Emission Strength"].default_value > 0 and max(bsdf.inputs["Emission Color"].default_value[:3]) > 0 else 0.0
    return img, rgb, em


def apply_toon_preview(objects, outline_mm=2.0, outline_scale=1.0):
    """Swap export materials for preview-only toon + outline materials (call after export)."""
    cache = {}
    for ob in objects:
        if ob.type != "MESH" or ob.hide_render or not ob.data.materials:
            continue
        mats = list(ob.data.materials)
        toon, outl = [], []
        for m in mats:
            if m.name not in cache:
                img, rgb, em = _material_source(m)
                t = _toon_tree(bpy.data.materials.new("toon_" + m.name), img, rgb, emission=em * 1.0)
                o = None if em > 0 else _outline_tree(bpy.data.materials.new("outline_" + m.name), img, rgb)
                cache[m.name] = (t, o)
            toon.append(cache[m.name][0])
            outl.append(cache[m.name][1])
        ob.data.materials.clear()
        for t in toon:
            ob.data.materials.append(t)
        if ob.get("no_outline") or all(o is None for o in outl):
            continue
        for o, t in zip(outl, toon):
            ob.data.materials.append(o if o is not None else t)
        mod = ob.modifiers.new("preview_outline", "SOLIDIFY")
        mod.thickness = outline_mm / 1000.0 * outline_scale
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.use_rim = False
        mod.use_even_offset = False
        mod.material_offset = len(toon)


def add_camera(name, loc, target, lens=None, ortho_scale=None, vfov_deg=None):
    cd = bpy.data.cameras.new(name)
    if ortho_scale:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    elif vfov_deg:
        cd.sensor_fit = "VERTICAL"
        cd.angle_y = math.radians(vfov_deg)
    elif lens:
        cd.lens = lens
    cd.clip_start, cd.clip_end = 0.01, 100
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    return ob


def look_at(ob, target, up=(0, 0, 1)):
    d = Vector(target) - Vector(ob.location)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def render_still(sc, cam, path, w, h, samples=16):
    setup_render(sc, w, h, samples)
    sc.camera = cam
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("PREVIEW", path)


def render_turntable(sc, target_obj_loc, radius, height, path, size=480, seconds=6, fps=30,
                     lens=50, target=None):
    """Orbit camera 360 deg; Blender's own FFmpeg writer encodes a small H.264 mp4."""
    setup_render(sc, size, size, samples=8)
    pivot = bpy.data.objects.new("turntable_pivot", None)
    sc.collection.objects.link(pivot)
    pivot.location = target_obj_loc
    cd = bpy.data.cameras.new("turntable_cam")
    cd.lens = lens
    cam = bpy.data.objects.new("turntable_cam", cd)
    sc.collection.objects.link(cam)
    cam.parent = pivot
    cam.location = (0, -radius, height)
    tgt = bpy.data.objects.new("turntable_target", None)
    sc.collection.objects.link(tgt)
    tgt.parent = pivot
    tgt.location = (0, 0, 0) if target is None else target
    c = cam.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    n = seconds * fps
    sc.frame_start, sc.frame_end = 0, n - 1
    sc.render.fps = fps
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert("rotation_euler", index=2, frame=0)
    pivot.rotation_euler = (0, 0, 2 * math.pi)
    pivot.keyframe_insert("rotation_euler", index=2, frame=n)
    _linear_keys(pivot)
    sc.camera = cam
    im = sc.render.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "VIDEO"
    im.file_format = "FFMPEG"
    ff = sc.render.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    ff.constant_rate_factor = "MEDIUM"
    ff.ffmpeg_preset = "GOOD"
    ff.gopsize = 30
    ff.audio_codec = "NONE"
    sc.render.use_file_extension = False
    sc.render.filepath = path
    bpy.ops.render.render(animation=True)
    if hasattr(im, "media_type"):
        im.media_type = "IMAGE"
    im.file_format = "PNG"
    sc.render.use_file_extension = True
    print("PREVIEW", path)
    return pivot


def _linear_keys(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return
    act = ad.action
    curves = []
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        curves = act.fcurves
    else:  # slotted/layered actions (Blender 4.4+)
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves.extend(bag.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def action_fcurves(act):
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        return list(act.fcurves)
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out
