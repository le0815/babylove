"""A4.R1: kitchen (room_kitchen) -- CC0 furniture (Kenney Furniture Kit) + simple blocks.

Run:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_room_kitchen.py -- --out <repo root>

Outputs (relative to --out): assets/3d/src/room_kitchen.blend, assets/3d/build/room_kitchen.glb,
assets/previews/3d/rooms/kitchen/*.png (review renders: what the game draws, base x LIGHT, with
a 0.5 m baby stand-in at anchor_baby; the stand-in is never exported).

Scene contract (ART_3D §8, brief A4.R1):
  cam_main     9:16, vertical FOV 38 deg, at tray height looking a little down, from the front;
               the seated baby fills ~45 % of the frame height, tray in the middle of the frame.
  anchor_baby  seat contact point of the high chair (baby's bottom). Local axes = world: +Z up
               (+Y in glTF), baby faces -Y (+Z in glTF), toward cam_main.
  anchor_tray  top centre of the high chair tray (food lands here). The tray top is 0.10 m above
               the seat and U-shaped around the belly (pose highchair_idle: forearms rest on it).
  hit_fridge   box collider on the fridge behind the baby (opens the shop, food tab).
  window_main  window glass (weather), unlit.
The fridge, counters, sink, stove, wall shelf, dining table, plant and toaster are Kenney
Furniture Kit (CC0) models recoloured onto the palette atlas; the high chair, walls, floor,
window frame, plate and cup are simple blocks (no CC0 high chair was found).
Lighting is baked with Cycles into the vertex colour layer LIGHT (COLOR_0); the game draws the room
unlit as base colour x LIGHT, like room_bedroom.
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

NAME, KEY = "room_kitchen", "kitchen"
VFOV = 38.0
BACK = 1.35            # back wall (+Y)
LEFT, RIGHT = -1.7, 1.7
FRONT = -2.2
WALL_H = 2.6
CHAIR = Vector((0.0, 0.42, 0.0))   # high chair footprint centre
SEAT_Z = 0.56                      # top of the seat cushion = anchor_baby height
TRAY_Z = SEAT_Z + 0.10             # top of the tray (pose highchair_idle: forearms rest on it)
TRAY_BACK = CHAIR.y - 0.085        # tray edge in front of the belly (>= 0.08 m from the seat contact)
TRAY_Y = 0.20                      # tray centre (in front of the baby)
TABLE = (0.0, -0.45, 0.72)         # dining table centre (x, y) and top height
WIN = (-0.44, 1.30, 0.5, 0.56)    # window centre x, centre z, width, height
CAM_PITCH, CAM_DIST = 22.0, 1.20
AIM = Vector((0.0, 0.36, 0.66))
FRIDGE_X = 0.24

FLOOR_A, FLOOR_B = "fff4e0", "f3e3cf"
WALL, WALL_LOW, TRIM = "ffe9f0", "fbd3dc", "d9a0b0"
TILE_A, TILE_B = "ffffff", "bfe8c8"
WOOD, WOOD_D = "e6c79c", "c99a6b"


def build_shell(mb):
    # floor: 0.4 m cream tiles (dense grid for the bake)
    nx, ny = 34, 36
    K.grid(mb, "floor", (LEFT, FRONT, 0), (RIGHT - LEFT, 0, 0), (0, BACK - FRONT, 0), nx, ny,
           lambda i, j: FLOOR_A if ((i // 4) + (j // 4)) % 2 == 0 else FLOOR_B)
    # back wall: wainscot, counter backsplash tiles (0.1 m mint/white checker), upper wall
    w = RIGHT - LEFT
    nu = 34
    K.grid(mb, "wall_low", (LEFT, BACK, 0), (w, 0, 0), (0, 0, 0.9), nu, 9, lambda i, j: WALL_LOW)
    K.grid(mb, "splash", (LEFT, BACK, 0.9), (w, 0, 0), (0, 0, 0.6), nu, 6,
           lambda i, j: TILE_A if (i + j) % 2 == 0 else TILE_B)
    K.grid(mb, "wall_up", (LEFT, BACK, 1.5), (w, 0, 0), (0, 0, WALL_H - 1.5), nu, 11, lambda i, j: WALL)
    for x0, s in ((LEFT, 1), (RIGHT, -1)):
        K.grid(mb, "wall_side", (x0, FRONT if s > 0 else BACK, 0), (0, (BACK - FRONT) * s, 0), (0, 0, WALL_H),
               18, 8, lambda i, j: WALL_LOW if j < 3 else WALL)
    K.grid(mb, "ceiling", (LEFT, BACK, WALL_H), (w, 0, 0), (0, FRONT - BACK, 0), 6, 6, lambda i, j: "ffffff")
    mb.box("rail", TRIM, (0, BACK - 0.015, 1.505), (w, 0.03, 0.03))
    mb.box("skirt", "c85a82", (0, BACK - 0.012, 0.035), (w, 0.024, 0.07))
    # window frame (glass = window_main) above the sink
    wx, wz, ww, wh = WIN
    y = BACK - 0.02
    for n, c, s in (("win_top", (wx, y, wz + wh / 2), (ww + 0.1, 0.07, 0.06)),
                    ("win_sill", (wx, y - 0.04, wz - wh / 2), (ww + 0.16, 0.12, 0.05)),
                    ("win_l", (wx - ww / 2, y, wz), (0.06, 0.07, wh)),
                    ("win_r", (wx + ww / 2, y, wz), (0.06, 0.07, wh)),
                    ("win_mull", (wx, y - 0.01, wz), (0.035, 0.045, wh))):
        mb.box(n, "ffffff", c, s)
    # short gathered valance above the window
    mb.cylinder("valance_rod", WOOD_D, (wx, y - 0.08, wz + wh / 2 + 0.08), 0.012, ww + 0.24, axis="X", segs=10)
    for k in range(5):
        mb.ellipsoid("valance_%d" % k, "ff8faf", (wx - ww / 2 + 0.03 + k * (ww - 0.06) / 4, y - 0.08,
                                                 wz + wh / 2 + 0.03), (0.085, 0.035, 0.07), segs=14, rings=8)


def build_high_chair(mb):
    """Wooden high chair: splayed legs, foot rest, padded seat and back, arm rests, white tray."""
    cx, cy = CHAIR.x, CHAIR.y
    seat_base = SEAT_Z - 0.035
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.limb("leg", WOOD, (cx + sx * 0.26, cy + sy * 0.25, 0.0),
                    (cx + sx * 0.17, cy + sy * 0.13, seat_base - 0.03), 0.021, segs=12, rings=6, overlap=0.2)
    for sy in (-1, 1):  # side stretchers
        mb.limb("stretch_side", WOOD_D, (cx - 0.235, cy + sy * 0.21, 0.13), (cx + 0.235, cy + sy * 0.21, 0.13),
                0.012, segs=8, rings=4, overlap=0.1)
    mb.box("foot_rest", WOOD, (cx, cy - 0.215, 0.26), (0.30, 0.09, 0.022))
    for sx in (-1, 1):
        mb.limb("foot_rest_arm", WOOD_D, (cx + sx * 0.14, cy - 0.21, 0.26), (cx + sx * 0.18, cy - 0.12, 0.34),
                0.011, segs=8, rings=4, overlap=0.1)
    mb.box("seat_board", WOOD, (cx, cy, seat_base - 0.015), (0.38, 0.34, 0.035))
    for sx in (-1, 1):
        mb.box("back_post", WOOD, (cx + sx * 0.17, cy + 0.165, SEAT_Z + 0.14), (0.035, 0.035, 0.38))
        mb.box("arm_post", WOOD, (cx + sx * 0.2, cy + 0.08, SEAT_Z + 0.035), (0.03, 0.03, 0.07))
    mb.box("back_top", WOOD, (cx, cy + 0.165, SEAT_Z + 0.31), (0.38, 0.035, 0.05))
    mb.box("back_mid", WOOD, (cx, cy + 0.165, SEAT_Z + 0.04), (0.32, 0.03, 0.05))


def build_chair_pads(atlas):
    cx, cy = CHAIR.x, CHAIR.y
    seat = K.rounded_box("seat_pad", "ffb3c7", (cx, cy - 0.005, SEAT_Z - 0.018), (0.31, 0.30, 0.036), 0.016, atlas)
    back = K.rounded_box("back_pad", "ffb3c7", (cx, cy + 0.14, SEAT_Z + 0.16), (0.30, 0.03, 0.27), 0.014, atlas)
    # U-shaped tray hugging the belly: front part up to TRAY_BACK, two wings reaching back beside
    # the belly where the hands rest (x ~ +-0.09 m)
    front = TRAY_Y - 0.135
    depth = TRAY_BACK - front
    tray = K.rounded_box("tray", "ffffff", (cx, front + depth / 2, TRAY_Z - 0.012), (0.54, depth, 0.024), 0.011, atlas)
    wings = [K.rounded_box("tray_wing", "ffffff", (cx + sx * 0.18, TRAY_BACK + 0.02, TRAY_Z - 0.012),
                           (0.18, 0.16, 0.024), 0.011, atlas) for sx in (-1, 1)]
    inset = K.rounded_box("tray_inset", "bfe8c8", (cx, front + depth / 2 - 0.005, TRAY_Z - 0.002),
                          (0.46, depth - 0.07, 0.006), 0.003, atlas)
    lip = K.rounded_box("tray_lip", "ffffff", (cx, front + 0.01, TRAY_Z + 0.006), (0.52, 0.022, 0.024), 0.01,
                        atlas)
    mb = C.MeshBuilder()
    for sx in (-1, 1):  # tray rails down to the arm posts
        mb.box("tray_rail", "ffffff", (cx + sx * 0.2, cy + 0.0, TRAY_Z - 0.03), (0.03, 0.18, 0.02))
    rails = mb.build("tray_rails", atlas)
    return [seat, back, tray, inset, lip, rails] + wings


def build_tray_props(mb):
    """Bowl of porridge, spoon and milk bottle on the high chair tray (kept off the tray centre,
    where game food lands at anchor_tray)."""
    x, y, z = CHAIR.x, TRAY_Y - 0.01, TRAY_Z
    mb.cylinder("bowl", "ffb3c7", (x - 0.13, y, z + 0.028), 0.042, 0.055, segs=24, radius_top=0.062)
    mb.cylinder("bowl_rim", "ffffff", (x - 0.13, y, z + 0.056), 0.064, 0.006, segs=24)
    mb.ellipsoid("porridge", "fff4e0", (x - 0.13, y, z + 0.052), (0.054, 0.054, 0.012), segs=20, rings=6)
    mb.limb("spoon_handle", "85c1f2", (x - 0.06, y - 0.07, z + 0.008), (x + 0.04, y - 0.085, z + 0.008), 0.006,
            segs=8, rings=4, overlap=0.1)
    mb.ellipsoid("spoon_bowl", "85c1f2", (x - 0.075, y - 0.067, z + 0.01), (0.022, 0.016, 0.007), segs=12, rings=6)
    bx = x + 0.15
    mb.cylinder("bottle", "ffffff", (bx, y + 0.01, z + 0.055), 0.03, 0.11, segs=18)
    mb.cylinder("bottle_milk", "fff4e0", (bx, y + 0.01, z + 0.04), 0.031, 0.075, segs=18)
    mb.cylinder("bottle_collar", "c9b6f0", (bx, y + 0.01, z + 0.12), 0.032, 0.022, segs=18)
    mb.ellipsoid("bottle_teat", "f6d27a", (bx, y + 0.01, z + 0.142), (0.017, 0.017, 0.026), segs=14, rings=8)


def build_table_props(mb):
    tx, ty, tz = TABLE
    mb.cylinder("plate", "ffffff", (tx - 0.45, ty - 0.1, tz + 0.008), 0.09, 0.016, segs=28, radius_top=0.1)
    mb.cylinder("plate_rim", "ffb3c7", (tx - 0.45, ty - 0.1, tz + 0.017), 0.07, 0.003, segs=28)
    mb.cylinder("cup", "85c1f2", (tx + 0.45, ty, tz + 0.05), 0.035, 0.1, segs=18, radius_top=0.04)


def build_shelf(mb):
    # wall shelf right of the fridge with jars
    sx, sz = 1.0, 1.25
    y = BACK - 0.11
    mb.box("shelf_board", WOOD, (sx, y, sz), (0.6, 0.2, 0.03))
    for s in (-1, 1):
        mb.box("shelf_bracket", WOOD_D, (sx + s * 0.24, y + 0.04, sz - 0.06), (0.025, 0.12, 0.1))
    for k, (dx, col, lid) in enumerate(((-0.2, "ffd966", "ff8faf"), (-0.07, "bfe8c8", "c9b6f0"),
                                       (0.06, "fbd3dc", "85c1f2"))):
        mb.cylinder("jar_%d" % k, col, (sx + dx, y, sz + 0.075), 0.045, 0.12, segs=16)
        mb.cylinder("jar_lid_%d" % k, lid, (sx + dx, y, sz + 0.145), 0.048, 0.025, segs=16)


def build_fridge_deco(mb):
    """Magnets, a child's drawing and a note on the fridge door (front face at y = BACK - 0.64)."""
    y = BACK - 0.645
    fx = FRIDGE_X
    dz = -0.15  # keep the drawing below the HUD band in cam_main
    mb.box("drawing", "ffffff", (fx - 0.1, y, 1.12 + dz), (0.19, 0.006, 0.24))
    mb.ellipsoid("drawing_sun", "ffd966", (fx - 0.05, y - 0.005, 1.19 + dz), (0.03, 0.004, 0.03), segs=12, rings=4)
    mb.box("drawing_grass", "8fd0a4", (fx - 0.1, y - 0.005, 1.03 + dz), (0.17, 0.004, 0.04))
    mb.ellipsoid("drawing_heart", "ff8faf", (fx - 0.14, y - 0.005, 1.11 + dz), (0.03, 0.004, 0.026), segs=12, rings=4)
    mb.box("note", "c9b6f0", (fx + 0.13, y, 0.95), (0.12, 0.006, 0.12))
    for k, (dx, mz, col) in enumerate(((-0.17, 1.25, "ff7a7a"), (-0.02, 1.26, "85c1f2"), (0.13, 1.02, "ffd966"),
                                        (0.05, 0.78, "ff8faf"), (-0.12, 0.72, "c9b6f0"), (0.16, 1.32, "8fd0a4"))):
        mb.ellipsoid("magnet_%d" % k, col, (fx + dx, y - 0.008, mz + dz), (0.026, 0.012, 0.026), segs=12, rings=6)


def main():
    paths, previews = C.parse_args()
    sc = C.reset_scene()
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280
    img = C.palette_image(paths["src"])
    atlas = C.palette_material("room_atlas", img)

    mb = C.MeshBuilder()
    build_shell(mb)
    build_high_chair(mb)
    build_table_props(mb)
    build_tray_props(mb)
    build_shelf(mb)
    build_fridge_deco(mb)
    shell = mb.build("shell", atlas)
    pads = build_chair_pads(atlas)

    kc = {"wood": "fbd3dc", "woodDark": "d9a0b0", "metal": "ffffff", "metalLight": "ffffff",
          "metalMedium": "d9a0b0", "metalDark": "c99a6b", "glass": "b8e0ff", "_defaultMat": "ffffff",
          "carpetWhite": "ffffff"}
    d = 0.6
    props = [
        # fridge right behind the high chair (hit_fridge), mint body
        K.kenney("kitchenFridge", atlas, (FRIDGE_X, BACK - 0.33, 0), dims=(0.62, 0.62, 1.62),
                 colours={"metalLight": "bfe8c8", "metalMedium": "ffffff", "metal": "ffffff", "metalDark": "8fd0a4"},
                 bevel=0.02),
        # counter to the left: cabinet, sink, cabinet; upper cabinets
        K.kenney("kitchenCabinet", atlas, (FRIDGE_X - 0.62, BACK - d / 2 - 0.01, 0), dims=(0.6, d, 0.9), colours=kc),
        K.kenney("kitchenSink", atlas, (FRIDGE_X - 1.22, BACK - d / 2 - 0.01, 0), dims=(0.6, d, 0.9), colours=kc),
        K.kenney("kitchenCabinetUpper", atlas, (FRIDGE_X - 1.22, BACK - 0.17, 1.72), dims=(0.6, 0.32, 0.6), colours=kc),
        K.kenney("kitchenStove", atlas, (0.86, BACK - d / 2 - 0.01, 0), dims=(0.6, d, 0.9),
                 colours=dict(kc, metal="ffffff", metalDark="8f6246", glass="85c1f2"), bevel=0, split=0),
        K.kenney("toaster", atlas, (FRIDGE_X - 0.75, BACK - 0.36, 0.9), dims=(0.26, None, None),
                 colours={"metalLight": "ff8faf", "metal": "ffffff", "metalMedium": "c85a82", "metalDark": "8f6246"},
                 segs=1),
        K.kenney("plantSmall2", atlas, (-0.66, BACK - 0.08, WIN[1] - WIN[3] / 2 + 0.025), dims=(None, None, 0.2),
                 colours={"wood": "ffb3c7", "plant": "8fd0a4"}),
        K.kenney("plantSmall1", atlas, (1.12, BACK - 0.11, 1.265), dims=(None, None, 0.18),
                 colours={"wood": "c9b6f0", "plant": "8fd0a4"}),
        # dining table in front of the high chair, with a pink runner
        K.kenney("table", atlas, (TABLE[0], TABLE[1], 0), dims=(1.25, 0.72, TABLE[2]),
                 colours={"wood": WOOD}, bevel=0.01),
    ]
    print("PARTS", {o.name: C.tri_count(o)[0] for o in [shell] + pads + props})
    static = K.join([shell] + pads + props, "room_static")

    # window glass (weather) + sky
    wm = C.MeshBuilder()
    wm.box("glass", "b8e0ff", (0, 0, 0), (WIN[2] - 0.04, 0.01, WIN[3] - 0.04))
    wm.ellipsoid("cloud", "ffffff", (-0.12, -0.008, 0.12), (0.09, 0.005, 0.035), segs=12, rings=4)
    window = wm.build("window_main", atlas, smooth=False)
    window.location = (WIN[0], BACK - 0.012, WIN[1])

    hit = K.box_collider("hit_fridge", (FRIDGE_X, BACK - 0.33, 0.81), (0.64, 0.64, 1.64))
    a_baby = K.empty("anchor_baby", (CHAIR.x, CHAIR.y, SEAT_Z))
    a_tray = K.empty("anchor_tray", (CHAIR.x, TRAY_Y - 0.01, TRAY_Z))
    cam = K.camera("cam_main", AIM, CAM_PITCH, CAM_DIST, VFOV)
    sc.camera = cam
    bpy.context.view_layer.update()

    wx, wz, ww, wh = WIN
    lights = [
        ("area", "bake_window", (wx, BACK - 0.1, wz), (wx + 0.5, 0.0, 0.3), (ww, wh), 220, (1.0, 0.95, 0.85)),
        ("area", "bake_ceiling", (0.0, 0.2, WALL_H - 0.05), (0.0, 0.2, 0.0), (2.4, 2.4), 380, (1.0, 0.93, 0.86)),
        ("area", "bake_front", (0.4, -2.0, 1.6), (0.0, 0.6, 0.6), (2.0, 1.4), 240, (1.0, 0.96, 0.92)),
    ]
    ref, lmin, lmax = K.bake_light([static], [window], lights)

    tri, vtx, total, calls, hit_tris = K.stats(sc)
    vf = math.degrees(cam.data.angle_y)
    assert 35 <= vf <= 40, vf
    req = ("cam_main", "anchor_baby", "anchor_tray", "hit_fridge", "window_main", "room_static")
    frame = {n: K.view(sc, cam, p) for n, p in (
        ("anchor_baby", a_baby.location), ("baby_head_top", a_baby.location + Vector((0, 0, 0.36))),
        ("face", a_baby.location + Vector((0, -0.1, 0.26))),
        ("anchor_tray", a_tray.location), ("hit_fridge (centre)", hit.location),
        ("window_main", window.location))}
    baby_h = frame["anchor_baby"][1] - frame["baby_head_top"][1]

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = K.export_glb(os.path.join(paths["build"], NAME + ".glb"))
    g = C.glb_stats(glb)
    for n in req:
        assert n in g["nodes"], "missing node in glb: " + n
    assert g["cameras"] == 1
    C.report(NAME, [
        ("triangles per mesh", tri), ("vertices per mesh", vtx), ("total triangles", total),
        ("draw calls", calls), ("colliders", hit_tris), ("cam vfov", "%.1f deg" % vf),
        ("cam_main", "loc %s pitch %.1f deg" % (tuple(round(v, 3) for v in cam.location), CAM_PITCH)),
        ("anchor_baby", tuple(round(v, 3) for v in a_baby.location)),
        ("anchor_tray", tuple(round(v, 3) for v in a_tray.location)),
        ("framing (x, y top)", {k: tuple(round(v, 3) for v in xy) for k, xy in frame.items()}),
        ("seated baby (0.36 m) frame height", "%.0f %%" % (baby_h * 100)),
        ("bake", "ref %.3f raw min %.3f max %.3f" % (ref, lmin, lmax)),
        ("glb bytes", g["bytes"]), ("glb triangles", g["tris"]), ("glb materials", g["materials"]),
        ("glb colour attrs", g["color_layers"]), ("glb extensions", g["extensions"]),
    ])
    if previews:
        out = os.path.join(paths["previews"], "rooms", KEY)
        os.makedirs(out, exist_ok=True)
        unlit = [o for o in sc.objects if o.type == "MESH"]
        K.dummy_baby("dummy", a_baby.location, "sit")
        side = C.add_camera("prev_34", (1.35, -1.75, 1.55), (-0.1, 0.6, 0.65), lens=18)
        shots = [(cam, "room_kitchen_cam_main.png", 720, 1280), (side, "room_kitchen_34.png", 960, 720)]
        p = K.render_set(sc, shots, out, unlit)
        K.framing_overlay(p[0], os.path.join(out, "room_kitchen_cam_main_guides.png"))


main()
