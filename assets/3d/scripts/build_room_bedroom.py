"""A3.0 blockout: bedroom (room_bedroom), built entirely by script.

Run:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_room_bedroom.py -- --out <repo root>

Outputs (relative to --out, default = repo root):
  assets/3d/src/room_bedroom.blend     source scene (re-generated, never hand-edited)
  assets/3d/build/room_bedroom.glb     raw export (Principled, cameras on, no lights, no Draco)
  assets/previews/3d/room_bedroom_*    review renders (EEVEE toon look)

Scene contract (ART_3D §8): cam_main (vertical FOV 38 deg, 9:16), anchor_baby (baby origin;
local +Y = toward the head / back wall, +Z up), anchor_tray, window_main, lamp + hit_lamp.
Visible floor ~3 x 3 m. Blender +Z up, camera looks toward +Y.
"""
import math
import os
import sys

sys.dont_write_bytecode = True  # keep __pycache__ out of the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import bl_common as C  # noqa: E402

NAME = "room_bedroom"
CAM_VFOV = 38.0
ROOM = 3.2           # floor is ROOM x ROOM metres, centred on the origin
WALL_H = 2.7
BASSINET_Z = 0.34    # top of the stand
BASSINET_Y = 0.35    # bassinet sits toward the back wall, window right above it
CAM_PITCH = 33.0     # cam_main looks down at the baby
CAM_DIST = 4.0       # metres from the baby (frame ~1.5 m wide at the bassinet)
FLOOR_A, FLOOR_B = "f3e3cf", "e6c79c"
WALL, WALL_TRIM, WALL_LOW = "fbd3dc", "d9a0b0", "ffe9f0"
WOOD, WOOD_D = "c99a6b", "a9714f"
RATTAN, RATTAN_D = "e6c79c", "c99a6b"


def add_bevel(ob, width=0.012, segs=2):
    m = ob.modifiers.new("soft_edges", "BEVEL")
    m.width = width
    m.segments = segs
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(40)
    m.harden_normals = False
    return m


def build_static(mb):
    h = ROOM / 2
    # floor planks (alternating palette tones) on a slab
    mb.box("floor_slab", FLOOR_B, (0, 0, -0.06), (ROOM + 0.04, ROOM + 0.04, 0.12))
    n = 8
    for i in range(n):
        w = ROOM / n
        mb.box("plank_%d" % i, FLOOR_A if i % 2 == 0 else "fff4e0",
               (-h + w * (i + 0.5), 0, 0.002), (w - 0.012, ROOM, 0.008))
    # back wall (+Y) and left wall (-X): L-shaped diorama
    mb.box("wall_back", WALL, (0, h + 0.06, WALL_H / 2), (ROOM + 0.24, 0.12, WALL_H))
    mb.box("wall_left", WALL, (-h - 0.06, 0, WALL_H / 2), (0.12, ROOM, WALL_H))
    mb.box("wainscot_back", WALL_LOW, (0, h - 0.005, 0.35), (ROOM, 0.02, 0.7))
    mb.box("wainscot_left", WALL_LOW, (-h + 0.005, 0, 0.35), (0.02, ROOM, 0.7))
    mb.box("rail_back", WALL_TRIM, (0, h - 0.02, 0.71), (ROOM, 0.04, 0.04))
    mb.box("rail_left", WALL_TRIM, (-h + 0.02, 0, 0.71), (0.04, ROOM, 0.04))
    mb.box("skirt_back", "c85a82", (0, h - 0.02, 0.04), (ROOM, 0.04, 0.08))
    mb.box("skirt_left", "c85a82", (-h + 0.02, 0, 0.04), (0.04, ROOM, 0.08))
    # window frame (glass is the separate object window_main)
    wx, wz, ww, wh = -0.42, 1.18, 0.8, 0.8
    y = h - 0.02
    for name, c, s in (
        ("win_top", (wx, y, wz + wh / 2), (ww + 0.12, 0.08, 0.07)),
        ("win_bottom", (wx, y - 0.03, wz - wh / 2), (ww + 0.2, 0.14, 0.07)),
        ("win_left", (wx - ww / 2, y, wz), (0.07, 0.08, wh)),
        ("win_right", (wx + ww / 2, y, wz), (0.07, 0.08, wh)),
        ("win_mull_v", (wx, y - 0.01, wz), (0.04, 0.05, wh)),
        ("win_mull_h", (wx, y - 0.01, wz + 0.05), (ww, 0.05, 0.04)),
    ):
        mb.box(name, WOOD, c, s)
    mb.cylinder("curtain_rod", WOOD_D, (wx, y - 0.12, wz + wh / 2 + 0.12), 0.018, ww + 0.6, axis="X", segs=10)
    for s in (-1, 1):
        cx = wx + s * (ww / 2 + 0.05)
        # drape: narrow above the tie-back, flared below
        mb.ellipsoid("curtain_top_%d" % s, "ff8faf", (cx, y - 0.12, wz + 0.2), (0.11, 0.045, 0.36), segs=16, rings=10)
        mb.ellipsoid("curtain_low_%d" % s, "ff8faf", (cx + s * 0.02, y - 0.12, wz - 0.3), (0.13, 0.05, 0.2), segs=16, rings=8)
        mb.torus("tieback_%d" % s, "c85a82", (cx, y - 0.12, wz - 0.14), 0.1, 0.02, segs=16, tsegs=6,
                 scale=(1.0, 0.5, 0.3))
    # picture frame + shelf with toys on the right of the back wall
    px, pz = 0.66, 1.36
    mb.box("frame", WOOD, (px, y, pz), (0.62, 0.05, 0.5))
    mb.box("picture", "bfe8c8", (px, y - 0.03, pz), (0.5, 0.02, 0.38))
    hill = mb.ellipsoid("pic_hill", "8fd0a4", (px - 0.04, y - 0.042, pz - 0.19), (0.22, 0.006, 0.16), segs=16, rings=6)
    for i in range(hill["v0"], hill["v1"]):  # keep the hill inside the picture
        x, yy, z = mb.verts[i]
        mb.verts[i] = (min(max(x, px - 0.24), px + 0.24), yy, max(z, pz - 0.185))
    mb.ellipsoid("pic_sun", "ffd966", (px + 0.14, y - 0.05, pz + 0.08), (0.05, 0.01, 0.05), segs=12, rings=6)
    sz = 0.9
    mb.box("shelf", WOOD, (px, y - 0.1, sz), (0.72, 0.2, 0.04))
    for s in (-1, 1):
        mb.box("shelf_bracket_%d" % s, WOOD_D, (px + s * 0.26, y - 0.06, sz - 0.08), (0.04, 0.1, 0.13))
    mb.box("book_a", "c9b6f0", (px - 0.25, y - 0.1, sz + 0.12), (0.05, 0.14, 0.2))
    mb.box("book_b", "bfe8c8", (px - 0.19, y - 0.1, sz + 0.10), (0.05, 0.14, 0.16))
    mb.box("toy_block", "ffd966", (px, y - 0.1, sz + 0.075), (0.11, 0.11, 0.11))
    mb.ellipsoid("toy_ball", "ff7a7a", (px + 0.22, y - 0.1, sz + 0.09), (0.07, 0.07, 0.07), segs=16, rings=8)
    # wall stars
    for i, (sx, sz) in enumerate(((0.1, 2.0), (0.28, 1.15), (-1.2, 1.0), (1.3, 1.95), (-1.25, 2.1), (0.45, 2.3))):
        mb.ellipsoid("star_%d" % i, "ffd966", (sx, y - 0.005, sz), (0.035, 0.008, 0.035), segs=8, rings=4)
    # rug under the bassinet
    by = BASSINET_Y
    mb.cylinder("rug", "c9b6f0", (0, by - 0.1, 0.012), 0.95, 0.012, segs=40)
    mb.torus("rug_edge", "7e6bb0", (0, by - 0.1, 0.016), 0.93, 0.02, segs=40, tsegs=6, scale=(1, 1, 0.4))
    mb.torus("rug_ring", "ffe9f0", (0, by - 0.1, 0.02), 0.72, 0.012, segs=40, tsegs=5, scale=(1, 1, 0.3))
    # bedside table (lamp stands on it)
    tx, ty = 0.56, by + 0.3
    mb.cylinder("table_top", WOOD, (tx, ty, 0.48), 0.22, 0.04, segs=24)
    mb.cylinder("table_leg", WOOD_D, (tx, ty, 0.24), 0.04, 0.46, segs=12)
    mb.cylinder("table_foot", WOOD_D, (tx, ty, 0.02), 0.14, 0.03, segs=20)
    # toy box at the left
    bx_, by_ = -0.66, by + 0.78
    mb.box("toybox", "85c1f2", (bx_, by_, 0.2), (0.5, 0.4, 0.4))
    mb.box("toybox_lid", "4f86c6", (bx_, by_, 0.42), (0.54, 0.44, 0.05))
    mb.ellipsoid("plush", "ffb3c7", (bx_ + 0.07, by_ - 0.03, 0.55), (0.09, 0.08, 0.1), segs=14, rings=8)
    for s in (-1, 1):
        mb.ellipsoid("plush_ear_%d" % s, "ffb3c7", (bx_ + 0.07 + s * 0.06, by_ - 0.03, 0.66), (0.03, 0.025, 0.04),
                     segs=10, rings=6)
    return (tx, ty, 0.50)


def build_bassinet(mb):
    """Rattan bassinet (nôi mây) on a small wooden stand, pillow at the +Y (head) end."""
    rx, ry, hgt = 0.33, 0.47, 0.2
    z0 = BASSINET_Z
    # stand
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.limb("stand_leg", WOOD_D, (sx * 0.24, sy * 0.33, 0.0), (sx * 0.2, sy * 0.29, z0), 0.022,
                    segs=10, rings=6, overlap=0.3)
    mb.box("stand_frame", WOOD, (0, 0, z0 - 0.01), (0.46, 0.64, 0.03))
    # basket walls: outer shell, inner shell, bottom, rim
    def ring_shell(name, col, scale, r0, r1, zb, zt, segs=40, inward=False):
        mb._begin(name, col)
        b = len(mb.verts)
        rows = 6
        for j in range(rows + 1):
            t = j / rows
            z = zb + (zt - zb) * t
            r = r0 + (r1 - r0) * math.sin(t * math.pi / 2)
            for k in range(segs):
                th = 2 * math.pi * k / segs
                mb.verts.append((scale[0] * r * math.cos(th), scale[1] * r * math.sin(th), z))
        for j in range(rows):
            for k in range(segs):
                a, bb = b + j * segs + k, b + j * segs + (k + 1) % segs
                c, d = bb + segs, a + segs
                col_j = RATTAN_D if j in (2, 4) else RATTAN
                mb._face((a, d, c, bb) if inward else (a, bb, c, d), col_j)
        return mb._end()
    ring_shell("basket_out", RATTAN, (rx, ry), 0.86, 1.0, z0, z0 + hgt)
    ring_shell("basket_in", RATTAN, (rx - 0.03, ry - 0.03), 0.86, 1.0, z0 + 0.03, z0 + hgt, inward=True)
    mb.cylinder("basket_floor", RATTAN_D, (0, 0, z0 + 0.03), 0.86, 0.02, segs=40)
    sc_floor = mb.parts[-1]
    for i in range(sc_floor["v0"], sc_floor["v1"]):
        x, y, z = mb.verts[i]
        mb.verts[i] = (x * (rx - 0.03), y * (ry - 0.03), z)
    mb.torus("basket_rim", RATTAN_D, (0, 0, z0 + hgt), 1.0, 0.03, segs=48, tsegs=8,
             scale=(rx - 0.015, ry - 0.015, 1.0))
    rim = mb.parts[-1]
    # torus scale also squashed the tube; rebuild tube thickness in Z
    for i in range(rim["v0"], rim["v1"]):
        x, y, z = mb.verts[i]
        mb.verts[i] = (x, y, z0 + hgt + (z - (z0 + hgt)) * 1.0)
    # mattress + pillow
    mz = z0 + 0.085
    mb.ellipsoid("mattress", "ffe9f0", (0, 0, mz - 0.03), (rx - 0.045, ry - 0.045, 0.05), segs=32, rings=10)
    mb.ellipsoid("pillow", "ffffff", (0, 0.24, mz + 0.012), (0.16, 0.1, 0.03), segs=24, rings=10)
    return Vector((0, -0.01, mz + 0.018))  # anchor_baby: on the mattress, head on the pillow


def build_lamp(mat, glow, base):
    bx, by, bz = base
    mb = C.MeshBuilder()
    mb.cylinder("lamp_base", "fff4e0", (0, 0, 0.03), 0.095, 0.06, segs=20, radius_top=0.075)
    mb.cylinder("lamp_stem", "c99a6b", (0, 0, 0.16), 0.018, 0.22, segs=10)
    lamp = mb.build("lamp", mat)
    lamp.location = (bx, by, bz)
    sh = C.MeshBuilder()
    # mushroom shade (glows when the lamp is on: material lamp_glow)
    sh.ellipsoid("lamp_shade", "ffd966", (0, 0, 0.0), (0.19, 0.19, 0.14), segs=24, rings=12)
    for i in range(len(sh.verts)):
        x, y, z = sh.verts[i]
        sh.verts[i] = (x, y, max(z, -0.02))
    shade = sh.build("lamp_shade", glow)
    shade.parent = lamp
    shade.location = (0, 0, 0.29)
    shade["toggle"] = "lamp"
    # collider centred on the shade, in lamp-local space (identity parent inverse): the old
    # world-space location + matrix_parent_inverse used a stale lamp.matrix_world (identity,
    # no depsgraph update yet), so the lamp translation ended up applied twice
    hit = C.lowpoly_sphere("hit_lamp", shade.location, (0.23, 0.23, 0.29))
    hit.parent = lamp
    return lamp, shade, hit


def main():
    paths, previews = C.parse_args()
    sc = C.reset_scene()
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280  # cam_main aspect 9:16 in the glb
    img = C.palette_image(paths["src"])
    mat = C.palette_material("room_atlas", img)
    glow = C.emissive_material("lamp_glow", "ffd966", strength=1.0)

    mb = C.MeshBuilder()
    lamp_base = build_static(mb)
    static = mb.build("room_static", mat)
    add_bevel(static)

    bb = C.MeshBuilder()
    anchor = build_bassinet(bb)
    bassinet = bb.build("bassinet", mat)
    bassinet.location = (0, BASSINET_Y, 0)
    anchor = anchor + Vector((0, BASSINET_Y, 0))
    add_bevel(bassinet, 0.008)

    # window glass: separate object so the game can swap the sky for weather events
    wm = C.MeshBuilder()
    wm.box("glass", "b8e0ff", (0, 0, 0), (0.76, 0.01, 0.76))
    wm.ellipsoid("cloud_a", "ffffff", (-0.18, -0.008, 0.2), (0.12, 0.005, 0.05), segs=12, rings=4)
    wm.ellipsoid("cloud_b", "ffffff", (0.16, -0.008, -0.12), (0.1, 0.005, 0.045), segs=12, rings=4)
    window = wm.build("window_main", mat, smooth=False)
    window.location = (-0.42, ROOM / 2 - 0.005, 1.18)

    lamp, shade, hit = build_lamp(mat, glow, lamp_base)

    def empty(name, loc, kind="PLAIN_AXES"):
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = kind
        e.empty_display_size = 0.1
        sc.collection.objects.link(e)
        e.location = loc
        return e

    a_baby = empty("anchor_baby", anchor, "ARROWS")
    # camera aim: a point a bit below the baby so the baby lands mid-way in the free band (13-78 %)
    aim = Vector(anchor) + Vector((0, -0.05, 0.02))
    p = math.radians(CAM_PITCH)
    cam_loc = aim + Vector((0, -math.cos(p), math.sin(p))) * CAM_DIST
    a_tray = empty("anchor_tray", (0.0, BASSINET_Y - 0.75, 0.55))
    cam = C.add_camera("cam_main", cam_loc, aim, vfov_deg=CAM_VFOV)
    cam.data.dof.use_dof = False
    sc.camera = cam

    # ---- stats + budget asserts (ART_3D §3, §8)
    meshes = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith("hit_")]
    tri = {o.name: C.tri_count(o)[0] for o in meshes}
    vtx = {o.name: C.tri_count(o)[1] for o in meshes}
    hit_tris = C.tri_count(hit)[0]
    mats = sorted({m.name for o in meshes for m in o.data.materials})
    total = sum(tri.values())
    lamp_tris = tri["lamp"] + tri["lamp_shade"]
    assert total <= 40000, total
    assert len(mats) <= 4, mats
    assert lamp_tris <= 3000, lamp_tris
    assert hit_tris <= 64, hit_tris
    assert all(v <= 65535 for v in vtx.values()), vtx
    vf = math.degrees(cam.data.angle_y)
    assert 35 <= vf <= 40, vf
    for n in ("cam_main", "anchor_baby", "anchor_tray", "window_main", "lamp", "hit_lamp"):
        assert n in sc.objects, n
    bpy.context.view_layer.update()
    # hit_* placement targets, checked on the re-imported glb (world space, Blender Z-up)
    hit_targets = [("hit_lamp", shade.matrix_world.translation.copy(), 0.005),
                   ("hit_lamp", hit.matrix_world.translation.copy(), 0.001)]  # export round-trip

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = C.export_glb(os.path.join(paths["build"], NAME + ".glb"), cameras=True)
    g = C.glb_stats(glb)
    for n in ("cam_main", "anchor_baby", "anchor_tray", "window_main", "lamp", "hit_lamp"):
        assert n in g["nodes"], "missing node in glb: " + n
    assert g["cameras"] == 1
    C.report(NAME, [
        ("objects", ", ".join(sorted(o.name for o in sc.objects))),
        ("triangles per mesh", tri), ("vertices per mesh", vtx),
        ("total triangles", total), ("lamp triangles", lamp_tris), ("hit_lamp triangles", hit_tris),
        ("materials", mats), ("cam_main vfov", "%.1f deg" % vf),
        ("glb bytes", g["bytes"]), ("glb triangles", g["tris"]), ("glb materials", g["materials"]),
        ("glb extensions", g["extensions"]),
    ])
    if previews:
        render_previews(sc, cam, paths["previews"])
    C.report(NAME + " glb collider check", C.check_glb_points(glb, hit_targets))


def render_previews(sc, cam, out):
    C.setup_world(sc, ambient=0.3)
    C.add_sun("key", (-0.45, -0.8, 1.0), 3.0)
    C.apply_toon_preview([o for o in sc.objects if o.type == "MESH"], outline_scale=2.0)
    f = lambda n: os.path.join(out, "%s_%s.png" % (NAME, n))
    C.render_still(sc, cam, f("cam_main"), 720, 1280)
    side = C.add_camera("prev_side", (4.6, -0.4, 1.6), (0, 0.2, 0.7), lens=40)
    C.render_still(sc, side, f("side"), 960, 720)
    c34 = C.add_camera("prev_34", (3.4, -3.6, 3.0), (-0.1, 0.2, 0.6), lens=32)
    C.render_still(sc, c34, f("34"), 960, 720)
    front = C.add_camera("prev_front", (0, -6.0, 1.4), (0, 0.0, 1.1), lens=35)
    C.render_still(sc, front, f("front"), 960, 720)
    C.render_turntable(sc, (0, 0, 0.6), 5.2, 3.0, os.path.join(out, NAME + "_turntable.mp4"),
                       size=400, lens=24, seconds=6)


main()
