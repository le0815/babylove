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


def paint_faces(ob, colour):
    """Point every face's UVs at one palette cell: colour(face) -> palette hex."""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    for poly in me.polygons:
        u = pal_uv(colour(poly))
        for li in poly.loop_indices:
            uv[li].uv = u


def tube(name, pts, radius, col, cyclic=False, segs=8, smooth_pts=0):
    """Round tube along a polyline (optionally Catmull-Rom smoothed), as a mesh object with
    palette UVs (piping, wire frames)."""
    pts = [Vector(p) for p in pts]
    if smooth_pts:
        P = ([pts[-1]] + pts + pts[:2]) if cyclic else ([pts[0]] + pts + [pts[-1]])
        out = []
        last = len(P) - 2 if cyclic else len(P) - 2
        for i in range(1, last):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            for k in range(smooth_pts):
                t = k / smooth_pts
                out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                  + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
        if not cyclic:
            out.append(pts[-1])
        pts = out
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = max(1, segs // 4 - 1)
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (q.x, q.y, q.z, 1)
    sp.use_cyclic_u = cyclic
    tmp = bpy.data.objects.new(name + "_curve", cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    paint_faces(ob, lambda f: col)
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
def export_glb(path, cameras=False, vertex_color=None):
    """vertex_color: name of the one colour attribute exported as COLOR_0 (baked AO / LIGHT)."""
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
        export_vertex_color="NAME" if vertex_color else "NONE",
        export_vertex_color_name=vertex_color or "Color",
        export_all_vertex_colors=False, export_active_vertex_color_when_no_material=False,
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
    colours = set()
    for m in g.get("meshes", []):
        for p in m["primitives"]:
            colours.update(k for k in p["attributes"] if k.startswith("COLOR_"))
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
        "tris": tris, "verts": verts, "extensions": sorted(ext), "color_layers": sorted(colours),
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


# ---------------------------------------------------------------- soft-3D preview (render only)
# Owner decision 2026-11-30: soft 3D, no outlines. Previews use EEVEE with smooth shading:
# base colour x baked vertex colour (AO / LIGHT), soft key/fill/rim, glossy eyes. The export
# materials stay simple Principled; the real shader lives in three.js.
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


def soft_world(sc, bg_hex=BG_HEX, ambient=0.55, tint=(1.0, 0.94, 0.92)):
    """Camera sees a flat backdrop colour; everything else is lit by a warm ambient."""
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
    bg_amb.inputs["Color"].default_value = (*tint, 1)
    bg_amb.inputs["Strength"].default_value = ambient
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_amb.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return w


def add_sun(name, direction, strength=3.0, color=(1, 1, 1), angle_deg=0.0, shadow=False):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = strength
    ld.color = color
    ld.angle = math.radians(angle_deg)
    ld.use_shadow = shadow
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    d = Vector(direction).normalized()
    ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return ob


def soft_character_lights(scale=1.0):
    """Key (warm, upper left of the camera), fill (cool, right), rim (behind, warm)."""
    return [
        add_sun("key", (-0.55, -0.75, 0.75), 2.4 * scale, (1.0, 0.95, 0.88), 35, True),
        add_sun("fill", (0.8, -0.5, 0.2), 0.7 * scale, (0.92, 0.93, 1.0), 60, False),
        add_sun("rim", (0.25, 0.9, 0.5), 1.6 * scale, (1.0, 0.92, 0.82), 20, False),
    ]


def _img_and_rough(m):
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    img = None
    rgb = (0.8, 0.8, 0.8)
    em = 0.0
    if bsdf:
        lnk = bsdf.inputs["Base Color"].links
        if lnk and lnk[0].from_node.type == "TEX_IMAGE":
            img = lnk[0].from_node.image
        else:
            rgb = tuple(bsdf.inputs["Base Color"].default_value)[:3]
        es = bsdf.inputs["Emission Strength"].default_value
        if es > 0 and max(bsdf.inputs["Emission Color"].default_value[:3]) > 0:
            em = es
    return img, rgb, em, (bsdf.inputs["Roughness"].default_value if bsdf else 0.6)


def _base_node(nt, img, rgb, interp):
    if img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.interpolation = interp
        return tex.outputs["Color"]
    n = nt.nodes.new("ShaderNodeRGB")
    n.outputs[0].default_value = (*rgb, 1)
    return n.outputs[0]


def _times_attr(nt, colour, layer):
    if not layer:
        return colour
    at = nt.nodes.new("ShaderNodeVertexColor")
    at.layer_name = layer
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(colour, mul.inputs[6])
    nt.links.new(at.outputs["Color"], mul.inputs[7])
    return mul.outputs[2]


def soft_material(m, layer="AO", rim=0.16, interp="Linear"):
    """Preview copy of an export material: base x vertex colour, soft skin, fresnel rim."""
    img, rgb, em, rough = _img_and_rough(m)
    p = bpy.data.materials.new("soft_" + m.name)
    p.use_nodes = True
    nt = p.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    base = _times_attr(nt, _base_node(nt, img, rgb, interp), layer)
    if em > 0:
        e = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(base, e.inputs["Color"])
        e.inputs["Strength"].default_value = em * 1.2
        nt.links.new(e.outputs[0], out.inputs["Surface"])
        return p
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(base, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    eye = "eye" in m.name
    if eye:
        # glossy without a coat layer: EEVEE's coat closure leaves NaN tiles (black / dotted
        # squares anywhere on screen, A3.0c review)
        b.inputs["Roughness"].default_value = min(rough, 0.08)
        b.inputs["Specular IOR Level"].default_value = 0.8
    else:
        b.inputs["Subsurface Weight"].default_value = 0.18
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.25)
        b.inputs["Subsurface Scale"].default_value = 0.004
        b.inputs["Specular IOR Level"].default_value = 0.35
    shader = b.outputs[0]
    if rim > 0 and not eye:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.5
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "POWER"
        pw.inputs[1].default_value = 2.2
        nt.links.new(lw.outputs["Facing"], pw.inputs[0])
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (1.0, 0.86, 0.72, 1)
        mulr = nt.nodes.new("ShaderNodeMath")
        mulr.operation = "MULTIPLY"
        mulr.inputs[1].default_value = rim
        nt.links.new(pw.outputs[0], mulr.inputs[0])
        nt.links.new(mulr.outputs[0], e.inputs["Strength"])
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(shader, add.inputs[0])
        nt.links.new(e.outputs[0], add.inputs[1])
        shader = add.outputs[0]
    nt.links.new(shader, out.inputs["Surface"])
    return p


def unlit_material(m, layer="LIGHT", interp="Closest"):
    """Room preview: what the game draws -- base colour x baked LIGHT, no realtime lights."""
    img, rgb, em, _ = _img_and_rough(m)
    p = bpy.data.materials.new("unlit_" + m.name)
    p.use_nodes = True
    nt = p.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    base = _base_node(nt, img, rgb, interp)
    col = base if em > 0 else _times_attr(nt, base, layer)
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col, e.inputs["Color"])
    e.inputs["Strength"].default_value = 1.0 if em == 0 else max(em, 1.0)
    nt.links.new(e.outputs[0], out.inputs["Surface"])
    return p


def _swap(objects, make):
    cache = {}
    for ob in objects:
        if ob.type != "MESH" or ob.hide_render or not ob.data.materials:
            continue
        for i, m in enumerate(ob.data.materials):
            if m.name not in cache:
                cache[m.name] = make(m)
            ob.data.materials[i] = cache[m.name]


def apply_soft_preview(objects, layer="AO", rim=0.16):
    _swap(objects, lambda m: soft_material(m, layer, rim))


def apply_unlit_preview(objects, layer="LIGHT"):
    _swap(objects, lambda m: unlit_material(m, layer))


def blob_shadow(name, centre, radii, strength=0.38, rot_z=0.0):
    """Fake contact shadow for previews (what DEV draws in game): a quad with a soft radial
    falloff multiplied over whatever is under it."""
    me = bpy.data.meshes.new(name)
    rx, ry = radii
    me.from_pydata([(-rx, -ry, 0), (rx, -ry, 0), (rx, ry, 0), (-rx, ry, 0)], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-1, -1, 0)
    mp.inputs["Scale"].default_value = (2, 2, 1)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.6
    nt.links.new(grad.outputs["Fac"], pw.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = strength
    nt.links.new(pw.outputs[0], mul.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (1, 1, 1, 1)
    dark = nt.nodes.new("ShaderNodeEmission")
    dark.inputs["Color"].default_value = (0.18, 0.10, 0.12, 1)
    dark.inputs["Strength"].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(dark.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = centre
    ob.rotation_euler = (0, 0, rot_z)
    return ob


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


def render_tile(sc, cam, label, size, path, samples=24):
    """Square render with a small label at the bottom (text object in front of the camera)."""
    cu = bpy.data.curves.new("label_" + label, "FONT")
    cu.body = label
    cu.align_x = "CENTER"
    s = cam.data.ortho_scale if cam.data.type == "ORTHO" else 0.4
    cu.size = s * 0.075
    t = bpy.data.objects.new("label_" + label, cu)
    m = bpy.data.materials.new("label")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    o = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    e = m.node_tree.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (0.09, 0.04, 0.04, 1)
    m.node_tree.links.new(e.outputs[0], o.inputs["Surface"])
    cu.materials.append(m)
    sc.collection.objects.link(t)
    t.parent = cam
    t.location = (0, -s * 0.47, -0.5)
    render_still(sc, cam, path, size, size, samples)
    bpy.data.objects.remove(t)
    return path


def contact_sheet(paths, cols, out, bg=(1.0, 1.0, 1.0)):
    """Assemble square tiles into one grid PNG (pure Blender, no PIL); deletes the tiles."""
    import numpy as np
    ims = [bpy.data.images.load(p) for p in paths]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = np.ones((rows * h, cols * w, 4))
    sheet[:, :, :3] = bg
    for i, im in enumerate(ims):
        px = np.array(im.pixels[:]).reshape(h, w, 4)
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * h  # Blender rows start at the bottom
        sheet[y0:y0 + h, c * w:(c + 1) * w] = px
    img = bpy.data.images.new(os.path.basename(out), cols * w, rows * h, alpha=False)
    img.pixels.foreach_set(sheet.astype(np.float32).ravel())
    img.filepath_raw = out
    img.file_format = "PNG"
    img.save()
    for im, p in zip(ims, paths):
        bpy.data.images.remove(im)
        os.remove(p)
    print("PREVIEW", out)
    return out


def render_turntable(sc, target_obj_loc, radius, height, path, size=480, seconds=6, fps=30,
                     lens=50, target=None, ortho_scale=None, samples=8):
    """Orbit camera 360 deg; Blender's own FFmpeg writer encodes a small H.264 mp4."""
    setup_render(sc, size, size, samples=samples)
    pivot = bpy.data.objects.new("turntable_pivot", None)
    sc.collection.objects.link(pivot)
    pivot.location = target_obj_loc
    cd = bpy.data.cameras.new("turntable_cam")
    if ortho_scale:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    else:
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
