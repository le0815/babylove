"""A4.R1: bathroom (room_bathroom) -- CC0 furniture (Kenney Furniture Kit, Poly Haven duck) +
simple blocks.

Run:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_room_bathroom.py -- --out <repo root>

Outputs (relative to --out): assets/3d/src/room_bathroom.blend, assets/3d/build/room_bathroom.glb,
assets/previews/3d/rooms/bathroom/*.png (review renders, base x LIGHT, with a 0.5 m baby stand-in
at anchor_baby / anchor_changing that is never exported).

Scene contract (ART_3D §8, brief A4.R1):
  cam_main         9:16, vertical FOV 38 deg, front view of the baby tub, looking down ~15 deg;
                   the seated baby fills ~45 % of the frame height.
  anchor_baby      top of the low bath seat in the tub where the baby's bottom sits (pose tub_idle:
                   back resting on the rear wall ~0.09 m behind, heels on the tub floor). Local axes = world:
                   +Z up (+Y glTF), baby faces -Y (+Z glTF), toward cam_main.
  tub_water        water surface inside the tub (separate mesh, DEV may hide or animate it).
  shower_head      hand shower (separate mesh) resting in its wall holder; children:
                   hit_shower (collider) and anchor_shower (nozzle centre; the spray leaves along
                   the anchor's local -Y in Blender = local +Z in glTF).
  anchor_changing  top of the changing pad, under the middle of the lying baby's back. The baby
                   lies face up, head toward the wall (+Y Blender = -Z glTF), feet toward the
                   camera. Custom property head_dir = "+Y" (Blender) / "-Z" (glTF).
  cam_changing     9:16, vertical FOV 38 deg, from the front above the changing table, ~65 deg
                   below the horizontal (the head end is at the top of the frame).
  window_main      small window glass above the changing table (weather), unlit.
Kenney Furniture Kit (CC0): baby tub (bathtub, scaled), tub stand (sideTable), changing table
base (bookcaseOpenLow), wall cabinet + mirror + sink, bath mat, plants. Poly Haven (CC0): rubber
duck (recoloured to the palette, decimated). Tiles, pad, shower, bottles, towels: simple blocks.
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import bl_common as C  # noqa: E402
import room_kit as K  # noqa: E402

NAME, KEY = "room_bathroom", "bathroom"
VFOV = 38.0
BACK, FRONT = 1.2, -2.0
LEFT, RIGHT = -2.3, 1.5
WALL_H = 2.6
TILE_H = 1.35                    # tiled wainscot height
TUB = Vector((0.0, 0.80, 0.0))   # baby tub stand footprint centre
STAND_H = 0.60                   # top of the tub stand
TUB_DIMS = (0.80, 0.50, 0.27)
CHG = Vector((-1.45, BACK - 0.37, 0.0))   # changing table footprint centre
CHG_DIMS = (0.82, 0.70, 0.84)
PAD_T = 0.07
SEAT_H = 0.032                   # bath seat under the baby's bottom (heels reach the tub floor)
WIN = (-1.45, 1.62, 0.5, 0.42)   # window centre x, centre z, width, height
SHOWER = Vector((0.17, BACK - 0.05, 1.02))   # shower holder on the wall
CAM_PITCH, CAM_DIST = 17.0, 1.26
CHG_PITCH, CHG_DIST = 65.0, 1.45

TILE_A, TILE_B = "ffffff", "b8e0ff"
FLOOR_A, FLOOR_B = "ffffff", "c9b6f0"
WALL = "fff4e0"


def build_shell(mb):
    w = RIGHT - LEFT
    K.grid(mb, "floor", (LEFT, FRONT, 0), (w, 0, 0), (0, BACK - FRONT, 0), 38, 32,
           lambda i, j: FLOOR_A if ((i // 3) + (j // 3)) % 2 == 0 else FLOOR_B)
    # back wall: 0.15 m tiles up to TILE_H (one quad per tile, 2x2 per bake cell), paint above
    nz = int(round(TILE_H / 0.125))
    K.tiles(mb, "wall_tiles", (LEFT, BACK, 0), (w, 0, 0), (0, 0, TILE_H), 0.125,
            lambda i, j: "ffb3c7" if j == nz - 1 else TILE_B, "ffffff")
    K.grid(mb, "wall_up", (LEFT, BACK, TILE_H), (w, 0, 0), (0, 0, WALL_H - TILE_H), 15, 9, lambda i, j: WALL)
    for x0, s in ((LEFT, 1), (RIGHT, -1)):
        K.grid(mb, "wall_side", (x0, FRONT if s > 0 else BACK, 0), (0, (BACK - FRONT) * s, 0), (0, 0, WALL_H),
               16, 8, lambda i, j: TILE_B if j < 4 else WALL)
    K.grid(mb, "ceiling", (LEFT, BACK, WALL_H), (w, 0, 0), (0, FRONT - BACK, 0), 6, 6, lambda i, j: "ffffff")
    mb.box("tile_cap", "85c1f2", (0, BACK - 0.015, TILE_H + 0.015), (w, 0.03, 0.03))
    mb.box("skirt", "85c1f2", (0, BACK - 0.01, 0.03), (w, 0.02, 0.06))
    wx, wz, ww, wh = WIN
    y = BACK - 0.02
    for n, c, s in (("win_top", (wx, y, wz + wh / 2), (ww + 0.08, 0.06, 0.05)),
                    ("win_sill", (wx, y - 0.03, wz - wh / 2), (ww + 0.12, 0.1, 0.04)),
                    ("win_l", (wx - ww / 2, y, wz), (0.05, 0.06, wh)),
                    ("win_r", (wx + ww / 2, y, wz), (0.05, 0.06, wh))):
        mb.box(n, "ffffff", c, s)


def build_shower_fixed(mb):
    """Slide bar, wall outlet and the holder the hand shower rests in."""
    x, y, z = SHOWER
    mb.cylinder("slide_bar", "ffffff", (x + 0.0, y + 0.015, z + 0.12), 0.012, 0.62, segs=12)
    for dz in (-0.19, 0.43):
        mb.cylinder("bar_mount", "ffffff", (x, y + 0.03, z + dz), 0.02, 0.04, segs=12, axis="Y")
    mb.box("holder", "85c1f2", (x, y - 0.012, z - 0.02), (0.05, 0.05, 0.04))


def build_shower_head(atlas):
    """Hand shower in its holder: local origin at the holder, handle down, head up and tilted
    toward the tub. Returns the object and the nozzle point / spray direction (local)."""
    mb = C.MeshBuilder()
    mb.limb("handle", "ffffff", (0, -0.03, -0.16), (0, -0.035, 0.02), 0.017, radius_b=0.02, segs=14, rings=6,
            overlap=0.1)
    mb.cylinder("head", "ffffff", (0, -0.065, 0.05), 0.052, 0.035, segs=24, axis="Y")
    mb.cylinder("face", "85c1f2", (0, -0.084, 0.05), 0.042, 0.004, segs=24, axis="Y")
    for k in range(7):
        a = 2 * math.pi * k / 7
        r = 0.0 if k == 0 else 0.024
        mb.cylinder("hole", "4f86c6", (r * math.cos(a), -0.087, 0.05 + r * math.sin(a)), 0.005, 0.003, segs=8,
                    axis="Y")
    ob = mb.build("shower_head", atlas)
    ob.location = SHOWER + Vector((0, -0.04, 0.03))
    ob.rotation_euler = (math.radians(-28), 0, math.radians(14))
    return ob, Vector((0, -0.088, 0.05))


def build_shelf(mb):
    """Bath shelf on the wall left of the tub with bottles and a folded towel."""
    sx, sz = -0.30, 1.0
    y = BACK - 0.1
    mb.box("shelf", "ffffff", (sx, y, sz), (0.42, 0.17, 0.025))
    for s in (-1, 1):
        mb.box("shelf_bracket", "85c1f2", (sx + s * 0.17, y + 0.05, sz - 0.05), (0.02, 0.07, 0.08))
    mb.cylinder("bottle_a", "ffb3c7", (sx - 0.12, y, sz + 0.075), 0.032, 0.13, segs=16, radius_top=0.028)
    mb.cylinder("bottle_a_cap", "c85a82", (sx - 0.12, y, sz + 0.155), 0.016, 0.035, segs=12)
    mb.cylinder("bottle_b", "bfe8c8", (sx - 0.04, y, sz + 0.06), 0.03, 0.1, segs=16)
    mb.cylinder("bottle_b_cap", "4e9a6a", (sx - 0.04, y, sz + 0.12), 0.02, 0.02, segs=12)
    mb.box("towel_a", "ffd966", (sx + 0.1, y, sz + 0.035), (0.16, 0.13, 0.045))
    mb.box("towel_b", "ffffff", (sx + 0.1, y, sz + 0.078), (0.15, 0.125, 0.04))


def build_changing_extras(mb):
    """Diaper caddy shelf above the changing table and towels / diapers in its cubbies."""
    cx, cy = CHG.x, CHG.y
    y = BACK - 0.09
    sz = 1.22
    mb.box("chg_shelf", "ffffff", (cx + 0.12, y, sz), (0.5, 0.16, 0.025))
    for k in range(4):
        mb.box("diaper_%d" % k, "ffffff", (cx - 0.04 + k * 0.075, y, sz + 0.06), (0.065, 0.12, 0.095))
        mb.box("diaper_band_%d" % k, "ffb3c7", (cx - 0.04 + k * 0.075, y - 0.061, sz + 0.07), (0.066, 0.004, 0.02))
    mb.cylinder("cream", "c9b6f0", (cx + 0.3, y, sz + 0.04), 0.035, 0.06, segs=16)
    mb.cylinder("cream_lid", "7e6bb0", (cx + 0.3, y, sz + 0.08), 0.037, 0.02, segs=16)
    # rolled towels in the lower cubby, diaper stack in the middle one
    for k in range(3):
        mb.cylinder("towel_roll_%d" % k, ("ffb3c7", "ffd966", "bfe8c8")[k],
                    (cx - 0.22 + k * 0.15, cy - 0.05, 0.12), 0.055, 0.42, segs=14, axis="Y")
    for k in range(3):
        mb.box("stack_%d" % k, "ffffff", (cx, cy - 0.04, 0.46 + k * 0.05), (0.34, 0.28, 0.045))


def build_pad(atlas, top_z):
    """Changing pad: soft mint mattress with raised side bolsters and a padded wall-side end."""
    cx, cy = CHG.x, CHG.y
    pw, pd = CHG_DIMS[0] - 0.12, CHG_DIMS[1] - 0.06
    obs = [K.rounded_box("pad", "bfe8c8", (cx, cy, top_z + PAD_T / 2), (pw, pd, PAD_T), 0.03, atlas)]
    for s in (-1, 1):
        obs.append(K.rounded_box("pad_side", "bfe8c8", (cx + s * (pw / 2 - 0.035), cy, top_z + PAD_T + 0.025),
                                 (0.07, pd, 0.06), 0.03, atlas))
    obs.append(K.rounded_box("pad_head", "ffffff", (cx, cy + pd / 2 - 0.03, top_z + PAD_T + 0.02),
                             (pw - 0.14, 0.06, 0.05), 0.025, atlas))
    # guard rail behind the pad (wall side) and on both sides
    obs.append(K.rounded_box("rail_back", "ffffff", (cx, cy + CHG_DIMS[1] / 2 - 0.02, top_z + 0.08),
                             (CHG_DIMS[0], 0.04, 0.16), 0.015, atlas))
    for s in (-1, 1):
        obs.append(K.rounded_box("rail_side", "ffffff", (cx + s * (CHG_DIMS[0] / 2 - 0.02), cy + 0.04, top_z + 0.07),
                                 (0.035, CHG_DIMS[1] - 0.08, 0.14), 0.015, atlas))
    return obs, Vector((cx, cy - 0.01, top_z + PAD_T))


def ray_down(sc, x, y, z0=3.0):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, Vector((x, y, z0)), Vector((0, 0, -1)))
    assert hit, "ray_down missed at %.2f %.2f" % (x, y)
    return loc, ob


def ray_side(sc, origin, d):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nrm, idx, ob, mat = sc.ray_cast(dg, origin, Vector((d[0], d[1], 0)))
    assert hit, "ray_side missed"
    return (loc - origin).length


def main():
    paths, previews = C.parse_args()
    sc = C.reset_scene()
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280
    img = C.palette_image(paths["src"])
    atlas = C.palette_material("room_atlas", img)

    mb = C.MeshBuilder()
    build_shell(mb)
    build_shower_fixed(mb)
    build_shelf(mb)
    build_changing_extras(mb)
    shell = mb.build("shell", atlas)

    props = [
        K.kenney("sideTable", atlas, (TUB.x, TUB.y, 0), dims=(TUB_DIMS[0] + 0.06, TUB_DIMS[1] + 0.04, STAND_H),
                 colours={"wood": "ffffff", "woodDark": "fbd3dc"}),
        K.kenney("bathtub", atlas, (TUB.x, TUB.y, STAND_H), dims=TUB_DIMS,
                 colours={"carpetWhite": "ffffff", "metalLight": "ffb3c7"}, drop=lambda n: n == "metalDark",
                 bevel=0.006, split=0.12),
        K.kenney("bookcaseOpenLow", atlas, (CHG.x, CHG.y, 0), dims=CHG_DIMS,
                 colours={"wood": "ffffff", "woodDark": "fbd3dc"}, bevel=0.01),
        K.kenney("rugRounded", atlas, (TUB.x, TUB.y - 0.75, 0.002), dims=(0.9, 0.55, 0.012),
                 colours={"carpet": "ffb3c7", "carpetDarker": "ff8faf"}, bevel=0, split=0.15),
        K.kenney("bathroomSinkSquare", atlas, (1.05, BACK - 0.25, 0), dims=(0.6, None, 0.86), bevel=0, split=0,
                 colours={"wood": "fbd3dc", "woodDark": "d9a0b0", "metalLight": "ffffff", "metalDark": "85c1f2",
                          "carpetWhite": "ffffff"}),
        K.kenney("bathroomMirror", atlas, (1.05, BACK - 0.04, 1.05), dims=(0.5, None, 0.7), bevel=0, split=0,
                 colours={"wood": "ffb3c7", "glass": "b8e0ff", "metal": "ffffff"}),
        K.kenney("plantSmall3", atlas, (WIN[0] + 0.18, BACK - 0.06, WIN[1] - WIN[3] / 2 + 0.02),
                 dims=(None, None, 0.16), colours={"wood": "ffb3c7", "plant": "8fd0a4"}),
    ]
    chg_top = CHG_DIMS[2]
    pad, chg_anchor = build_pad(atlas, chg_top)
    bpy.context.view_layer.update()
    tub_floor, _ = ray_down(sc, TUB.x, TUB.y, 2.0)
    # pose tub_idle: back reclined 20 deg resting on the rear wall 0.088 m behind the seat contact,
    # heels 0.028 m below the bottom -> a low bath seat under the bottom, water 0.083 m above it
    d_back = ray_side(sc, Vector((TUB.x, TUB.y, tub_floor.z + 0.14)), (0, 1))
    seat_y = TUB.y + d_back - 0.088 - 0.01
    seat_top = tub_floor.z + SEAT_H
    seat_pt = Vector((TUB.x, seat_y, seat_top))
    water_z = seat_top + 0.083
    inner = [ray_side(sc, Vector((TUB.x, TUB.y, water_z)), d) for d in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    water_dims = (inner[0] + inner[1] - 0.02, inner[2] + inner[3] - 0.02)
    duck = K.polyhaven(os.path.join(K.CC0, "polyhaven_rubber_duck_toy", "rubber_duck_toy_1k.gltf"), atlas,
                       (TUB.x + 0.15, TUB.y - 0.08, water_z - 0.02), rot_z=-30,
                       dims=(None, None, 0.085), ratio=0.22)
    bath_seat = K.rounded_box("bath_seat", "ffffff", (TUB.x, seat_y + 0.01, tub_floor.z + SEAT_H / 2),
                              (0.2, 0.15, SEAT_H), 0.012, atlas, cell=0.05)
    print("PARTS", {o.name: C.tri_count(o)[0] for o in [shell] + props + pad + [duck, bath_seat]})
    static = K.join([shell] + props + pad + [duck, bath_seat], "room_static")

    # water (separate) and window glass
    wb = K.rounded_box("tub_water", "b8e0ff", (TUB.x, TUB.y, water_z - 0.005),
                       (water_dims[0], water_dims[1], 0.01), 0.004, atlas, segs=2, cell=0.05)
    wm = C.MeshBuilder()
    wm.box("glass", "b8e0ff", (0, 0, 0), (WIN[2] - 0.04, 0.01, WIN[3] - 0.04))
    wm.ellipsoid("cloud", "ffffff", (0.08, -0.008, 0.06), (0.08, 0.005, 0.03), segs=12, rings=4)
    window = wm.build("window_main", atlas, smooth=False)
    window.location = (WIN[0], BACK - 0.012, WIN[1])

    head, nozzle = build_shower_head(atlas)
    bpy.context.view_layer.update()
    hit = C.lowpoly_sphere("hit_shower", (0, -0.05, 0.0), (0.08, 0.08, 0.14))
    hit.parent = head
    a_sh = K.empty("anchor_shower", nozzle, "SINGLE_ARROW", rot=(90, 0, 0), size=0.06)
    a_sh.parent = head
    a_baby = K.empty("anchor_baby", seat_pt)
    a_chg = K.empty("anchor_changing", chg_anchor, head_dir="+Y blender / -Z gltf")
    aim = seat_pt + Vector((0, 0.0, 0.17))
    cam = K.camera("cam_main", aim, CAM_PITCH, CAM_DIST, VFOV)
    c_aim = chg_anchor + Vector((0, -0.05, 0.05))
    cam_chg = K.camera("cam_changing", c_aim, CHG_PITCH, CHG_DIST, VFOV)
    sc.camera = cam
    bpy.context.view_layer.update()

    wx, wz, ww, wh = WIN
    lights = [
        ("area", "bake_window", (wx, BACK - 0.08, wz), (wx + 0.6, 0.0, 0.4), (ww, wh), 120, (1.0, 0.97, 0.9)),
        ("area", "bake_ceiling", (-0.4, 0.2, WALL_H - 0.05), (-0.4, 0.2, 0.0), (2.8, 2.4), 420, (1.0, 0.97, 0.95)),
        ("area", "bake_front", (0.0, -1.8, 1.7), (-0.3, 0.7, 0.6), (2.4, 1.4), 240, (0.97, 0.97, 1.0)),
    ]
    lit = [static, wb, head]
    ref, lmin, lmax = K.bake_light(lit, [window], lights)

    tri, vtx, total, calls, hit_tris = K.stats(sc)
    for c in (cam, cam_chg):
        vf = math.degrees(c.data.angle_y)
        assert 35 <= vf <= 40, vf
    req = ("cam_main", "cam_changing", "anchor_baby", "anchor_changing", "anchor_shower", "hit_shower",
           "shower_head", "tub_water", "window_main", "room_static")
    frame = {n: K.view(sc, cam, p) for n, p in (
        ("anchor_baby", a_baby.location), ("baby_head_top", a_baby.location + Vector((0, 0, 0.36))),
        ("face", a_baby.location + Vector((0, -0.1, 0.26))),
        ("shower_head", head.matrix_world.translation), ("window_main", window.location))}
    frame_c = {n: K.view(sc, cam_chg, p) for n, p in (
        ("anchor_changing", a_chg.location), ("head_end", a_chg.location + Vector((0, 0.25, 0.0))),
        ("feet_end", a_chg.location + Vector((0, -0.25, 0.0))), ("window_main", window.location))}
    baby_h = frame["anchor_baby"][1] - frame["baby_head_top"][1]
    lying = frame_c["feet_end"][1] - frame_c["head_end"][1]
    hit_targets = [("anchor_baby", seat_pt, 0.001), ("anchor_changing", chg_anchor, 0.001),
                   ("anchor_shower", a_sh.matrix_world.translation.copy(), 0.001)]

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = K.export_glb(os.path.join(paths["build"], NAME + ".glb"))
    g = C.glb_stats(glb)
    for n in req:
        assert n in g["nodes"], "missing node in glb: " + n
    assert g["cameras"] == 2
    C.report(NAME, [
        ("triangles per mesh", tri), ("vertices per mesh", vtx), ("total triangles", total),
        ("draw calls", calls), ("colliders", hit_tris),
        ("cam_main", "loc %s pitch %.1f deg" % (tuple(round(v, 3) for v in cam.location), CAM_PITCH)),
        ("cam_changing", "loc %s pitch %.1f deg" % (tuple(round(v, 3) for v in cam_chg.location), CHG_PITCH)),
        ("anchor_baby", tuple(round(v, 3) for v in a_baby.location)),
        ("anchor_changing", tuple(round(v, 3) for v in a_chg.location)),
        ("anchor_shower", tuple(round(v, 3) for v in a_sh.matrix_world.translation)),
        ("shower_head", tuple(round(v, 3) for v in head.matrix_world.translation)),
        ("framing cam_main", {k: tuple(round(v, 3) for v in xy) for k, xy in frame.items()}),
        ("framing cam_changing", {k: tuple(round(v, 3) for v in xy) for k, xy in frame_c.items()}),
        ("seated baby (0.36 m)", "%.0f %% of cam_main" % (baby_h * 100)),
        ("tub", "floor z %.3f, rear wall %.3f m behind the seat contact at +0.14 m" % (tub_floor.z, d_back - (seat_y - TUB.y))), ("water", "z %.3f dims %s" % (water_z, tuple(round(v, 3) for v in water_dims))),
        ("lying baby (0.5 m)", "%.0f %% of cam_changing" % (lying * 100)),
        ("bake", "ref %.3f raw min %.3f max %.3f" % (ref, lmin, lmax)),
        ("glb bytes", g["bytes"]), ("glb triangles", g["tris"]), ("glb materials", g["materials"]),
        ("glb colour attrs", g["color_layers"]), ("glb extensions", g["extensions"]),
    ])
    if previews:
        out = os.path.join(paths["previews"], "rooms", KEY)
        os.makedirs(out, exist_ok=True)
        unlit = [o for o in sc.objects if o.type == "MESH"]
        K.dummy_baby("dummy_tub", a_baby.location, "sit")
        K.dummy_baby("dummy_chg", a_chg.location, "lie")
        side = C.add_camera("prev_34", (1.2, -1.7, 1.7), (-0.5, 0.6, 0.6), lens=16)
        shots = [(cam, "room_bathroom_cam_main.png", 720, 1280),
                 (cam_chg, "room_bathroom_cam_changing.png", 720, 1280),
                 (side, "room_bathroom_34.png", 960, 720)]
        p = K.render_set(sc, shots, out, unlit)
        K.framing_overlay(p[0], os.path.join(out, "room_bathroom_cam_main_guides.png"))
        K.framing_overlay(p[1], os.path.join(out, "room_bathroom_cam_changing_guides.png"))
    C.report(NAME + " glb anchor check", C.check_glb_points(glb, hit_targets))


main()
