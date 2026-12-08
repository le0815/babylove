"""A4.R1: night nursery corner for the sleep screen (room_sleep, key "sleep") -- crib, mobile,
night lamp. CC0 Kenney Furniture Kit props + simple blocks; night lighting baked.

Run:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_room_sleep.py -- --out <repo root>

Outputs (relative to --out): assets/3d/src/room_sleep.blend, assets/3d/build/room_sleep.glb,
assets/previews/3d/rooms/sleep/*.png (review renders, base x LIGHT and base x LIGHT_OFF, with a
0.5 m lying baby stand-in at anchor_bed that is never exported).

Scene contract (ART_3D §8, brief A4.R1):
  cam_main     9:16, vertical FOV 38 deg, looking down at the crib ~78 deg below the horizontal
               from the foot end; the head end (+Y) is at the top of the frame. The lying baby
               fills ~50 % of the frame height.
  anchor_bed   top of the crib mattress under the middle of the lying baby's back. The crib's long
               axis is Y (Blender) = Z (glTF); the head is toward +Y Blender = -Z glTF (the wall).
               Custom property head_dir. anchor_baby is the same point (default anchor name).
  lamp_shade   glowing shade of the night lamp on the wall shelf (emissive material), child
               hit_lamp (collider). anchor_lamp = bulb centre (for a game point light).
  window_main  night window glass with moon and stars, unlit.
Lighting is baked: COLOR_0 = LIGHT ("lamp on": warm evening ceiling light); COLOR_1 = LIGHT_OFF ("lamp
off": moonlight + the warm pool of the night light, blue-violet, ~40 % of the lamp-on brightness).
The night light (lamp_shade) keeps glowing in both states. The game draws
the room unlit as base colour x COLOR_0; for "lamp off" swap to (or blend toward) COLOR_1 instead of
the bedroom's extra night multiplier, which would darken this room twice.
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

NAME, KEY = "room_sleep", "sleep"
VFOV = 38.0
BACK, FRONT = 1.2, -1.8
LEFT, RIGHT = -1.8, 1.8
WALL_H = 2.6
CRIB = Vector((0.0, BACK - 0.62, 0.0))   # crib footprint centre
INNER = (0.54, 1.0)                      # inner size (x, y): newborn mini crib
MATTRESS_Z = 0.52                        # top of the mattress
RAIL_Z = 0.95                            # top of the rails
LAMP = Vector((0.21, 0.0, 0.0))  # night light in the head corner of the crib (y, z set from the crib)
WIN = (-0.78, 1.45, 0.62, 0.7)
CAM_PITCH, CAM_DIST = 80.0, 1.86

WOOD, WOOD_D = "fff4e0", "e6c79c"
WALL, WALL_LOW = "c9b6f0", "fbd3dc"
FLOOR_A, FLOOR_B = "e6c79c", "f3e3cf"
SHEET, SHEET_DOT = "ffffff", "b8e0ff"


def build_shell(mb):
    w = RIGHT - LEFT
    K.grid(mb, "floor", (LEFT, FRONT, 0), (w, 0, 0), (0, BACK - FRONT, 0), 18, 30,
           lambda i, j: FLOOR_A if (i // 2) % 2 == 0 else FLOOR_B)
    K.grid(mb, "wall_back", (LEFT, BACK, 0), (w, 0, 0), (0, 0, WALL_H), 36, 26,
           lambda i, j: WALL_LOW if j < 8 else WALL)
    for x0, s in ((LEFT, 1), (RIGHT, -1)):
        K.grid(mb, "wall_side", (x0, FRONT if s > 0 else BACK, 0), (0, (BACK - FRONT) * s, 0), (0, 0, WALL_H),
               15, 8, lambda i, j: WALL_LOW if j < 3 else WALL)
    K.grid(mb, "ceiling", (LEFT, BACK, WALL_H), (w, 0, 0), (0, FRONT - BACK, 0), 6, 6, lambda i, j: "ffffff")
    mb.box("rail", "7e6bb0", (0, BACK - 0.015, 0.8), (w, 0.03, 0.03))
    mb.box("skirt", "7e6bb0", (0, BACK - 0.01, 0.035), (w, 0.02, 0.07))
    # wall stars above the crib and a bunting line
    y = BACK - 0.006
    for k, (x, z, s) in enumerate(((-0.3, 1.25, 1.0), (0.05, 1.45, 0.7), (0.62, 1.3, 0.8), (-0.05, 1.12, 0.6),
                                   (0.25, 1.62, 1.0), (-0.45, 1.7, 0.7), (0.75, 1.75, 0.6))):
        mb.ellipsoid("star_%d" % k, "ffd966", (x, y, z), (0.035 * s, 0.006, 0.035 * s), segs=10, rings=4)
    for k in range(9):
        t = k / 8
        x = -0.55 + 1.1 * t
        z = 1.42 - 0.12 * math.sin(math.pi * t)
        mb.cylinder("flag_%d" % k, ("ffb3c7", "ffffff", "bfe8c8")[k % 3], (x, y - 0.004, z - 0.05), 0.045, 0.004,
                    segs=3, axis="Y")
    # window frame (glass = window_main)
    wx, wz, ww, wh = WIN
    yy = BACK - 0.02
    for n, c, s in (("win_top", (wx, yy, wz + wh / 2), (ww + 0.1, 0.07, 0.06)),
                    ("win_sill", (wx, yy - 0.04, wz - wh / 2), (ww + 0.16, 0.12, 0.05)),
                    ("win_l", (wx - ww / 2, yy, wz), (0.06, 0.07, wh)),
                    ("win_r", (wx + ww / 2, yy, wz), (0.06, 0.07, wh)),
                    ("win_mull", (wx, yy - 0.01, wz), (0.035, 0.045, wh))):
        mb.box(n, WOOD, c, s)
    for s in (-1, 1):  # drawn curtains on both sides
        mb.ellipsoid("curtain", "7e6bb0", (wx + s * (ww / 2 + 0.07), yy - 0.1, wz), (0.09, 0.05, wh / 2 + 0.08),
                     segs=14, rings=10)


def build_crib(atlas):
    """Crib: corner posts, top and bottom rails, round slats on all sides, mattress, sheet with
    dots, head bumper, folded blanket at the foot end. Long axis Y, head end at +Y."""
    cx, cy = CRIB.x, CRIB.y
    ix, iy = INNER
    ox, oy = ix / 2 + 0.03, iy / 2 + 0.03
    obs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            obs.append(K.rounded_box("post", WOOD, (cx + sx * ox, cy + sy * oy, (RAIL_Z + 0.06) / 2),
                                     (0.05, 0.05, RAIL_Z + 0.06), 0.015, atlas, segs=2, cell=0.2))
    for sx in (-1, 1):
        for z in (RAIL_Z - 0.02, MATTRESS_Z - 0.14):
            obs.append(K.rounded_box("rail_long", WOOD, (cx + sx * ox, cy, z), (0.045, iy + 0.04, 0.04), 0.014,
                                     atlas, segs=2, cell=0.2))
    for sy in (-1, 1):
        top = RAIL_Z + (0.12 if sy > 0 else 0.0)
        obs.append(K.rounded_box("rail_end", WOOD, (cx, cy + sy * oy, top - 0.02), (ix + 0.04, 0.045, 0.05), 0.016,
                                 atlas, segs=2, cell=0.2))
        obs.append(K.rounded_box("rail_end_low", WOOD, (cx, cy + sy * oy, MATTRESS_Z - 0.14),
                                 (ix + 0.04, 0.045, 0.04), 0.014, atlas, segs=2, cell=0.2))
    mb = C.MeshBuilder()
    z0, z1 = MATTRESS_Z - 0.14, RAIL_Z - 0.02
    n_long = 11
    for sx in (-1, 1):
        for k in range(n_long):
            y = cy - iy / 2 + 0.05 + (iy - 0.1) * k / (n_long - 1)
            mb.cylinder("slat", WOOD, (cx + sx * ox, y, (z0 + z1) / 2), 0.012, z1 - z0, segs=8, caps=False)
    for sy in (-1, 1):
        top = z1 + (0.12 if sy > 0 else 0.0)
        for k in range(7):
            x = cx - ix / 2 + 0.05 + (ix - 0.1) * k / 6
            mb.cylinder("slat_end", WOOD, (x, cy + sy * oy, (z0 + top) / 2), 0.012, top - z0, segs=8, caps=False)
    # sheet dots and little moons on the mattress
    for j in range(7):
        for i in range(4):
            x = cx - ix / 2 + 0.08 + (ix - 0.16) * i / 3 + (0.03 if j % 2 else -0.03)
            y = cy - iy / 2 + 0.08 + (iy - 0.16) * j / 6
            mb.ellipsoid("dot", SHEET_DOT if (i + j) % 3 else "ffd966", (x, y, MATTRESS_Z + 0.001),
                         (0.018, 0.018, 0.003), segs=10, rings=3)
    slats = mb.build("crib_slats", atlas)
    obs.append(slats)
    obs.append(K.rounded_box("mattress", SHEET, (cx, cy, MATTRESS_Z - 0.06), (ix - 0.01, iy - 0.01, 0.12), 0.035,
                             atlas, cell=0.06))
    obs.append(K.rounded_box("bumper", "ffb3c7", (cx, cy + iy / 2 - 0.035, MATTRESS_Z + 0.09), (ix - 0.02, 0.05, 0.18),
                             0.024, atlas, cell=0.08))
    # thin folded blanket at the foot end, thin pillow under the head (anchor_bed + 0.12..0.26 m)
    obs.append(K.rounded_box("blanket", "fbd3dc", (cx, cy - iy / 2 + 0.1, MATTRESS_Z + 0.012), (ix - 0.05, 0.13, 0.024),
                             0.01, atlas, cell=0.06))
    obs.append(K.rounded_box("blanket_fold", "ffb3c7", (cx, cy - iy / 2 + 0.163, MATTRESS_Z + 0.026),
                             (ix - 0.05, 0.022, 0.008), 0.004, atlas, cell=0.1))
    obs.append(K.rounded_box("pillow", "ffe9f0", (cx, cy + 0.02 + 0.19, MATTRESS_Z + 0.008), (0.22, 0.14, 0.016), 0.007,
                             atlas, cell=0.05))
    return obs


def build_mobile(atlas):
    """Musical mobile clamped to the left rail at chest level: pole, arm, ring and four hanging
    toys (star, moon, cloud, heart) off to the side of the baby so they never cover the face."""
    cx, cy = CRIB.x, CRIB.y
    ix, iy = INNER
    px, py = cx - ix / 2 - 0.03, cy - 0.1
    hx, hy, hz = cx - 0.175, cy - 0.1, MATTRESS_Z + 0.5
    mb = C.MeshBuilder()
    mb.box("clamp", "ffffff", (px, py, RAIL_Z - 0.01), (0.07, 0.06, 0.08))
    K_pts = [Vector((px, py, RAIL_Z + 0.02)), Vector((px, py, hz - 0.08)), Vector((px + 0.02, py, hz)),
             Vector((hx - 0.05, hy, hz + 0.01)), Vector((hx, hy, hz - 0.02))]
    arm = C.tube("mobile_arm", K_pts, 0.011, "ffffff", segs=8, smooth_pts=4)
    mb.cylinder("hub", "ffd966", (hx, hy, hz - 0.04), 0.025, 0.04, segs=14)
    ring_r = 0.055
    mb.torus("ring", "ffffff", (hx, hy, hz - 0.07), ring_r, 0.005, segs=32, tsegs=6)
    toys = (("star", "ffd966"), ("moon", "fff4e0"), ("cloud", "ffffff"), ("heart", "ff8faf"))
    for k, (kind, col) in enumerate(toys):
        a = 2 * math.pi * k / 4 + 0.4
        tx, ty = hx + ring_r * math.cos(a), hy + ring_r * math.sin(a)
        drop = 0.1 + 0.035 * (k % 2)
        tz = hz - 0.07 - drop
        mb.cylinder("string", "ffffff", (tx, ty, hz - 0.07 - drop / 2), 0.0018, drop, segs=4, caps=False)
        if kind == "star":
            mb.ellipsoid("toy_star", col, (tx, ty, tz), (0.036, 0.032, 0.036), segs=5, rings=4)
        elif kind == "moon":
            mb.ellipsoid("toy_moon", col, (tx, ty, tz), (0.032, 0.03, 0.04), segs=14, rings=8)
        elif kind == "cloud":
            for dx in (-0.025, 0.0, 0.025):
                mb.ellipsoid("toy_cloud", col, (tx + dx, ty, tz - abs(dx) * 0.4), (0.026, 0.022, 0.022), segs=12,
                             rings=6)
        else:
            for s in (-1, 1):
                mb.ellipsoid("toy_heart", col, (tx + s * 0.014, ty, tz + 0.006), (0.02, 0.016, 0.02), segs=12,
                             rings=6)
            mb.ellipsoid("toy_heart_tip", col, (tx, ty, tz - 0.012), (0.018, 0.015, 0.02), segs=12, rings=6)
    toys_ob = mb.build("mobile", atlas)
    if not arm.data.materials:
        arm.data.materials.append(atlas)
    K.paint_all(arm, "ffffff", atlas)
    return [toys_ob, arm]


def shape_night(ob, target):
    """Scale LIGHT_OFF so its mean luminance is 'target' x that of LIGHT, then push it toward
    blue-violet except where the night light's warm pool is (warm, saturated samples)."""
    import numpy as np
    ca = ob.data.color_attributes
    n = len(ob.data.vertices)
    on, off = np.zeros(n * 4), np.zeros(n * 4)
    ca["LIGHT"].data.foreach_get("color", on)
    ca["LIGHT_OFF"].data.foreach_get("color", off)
    on, off = on.reshape(n, 4), off.reshape(n, 4)
    W3 = np.array([0.2126, 0.7152, 0.0722])
    warm = np.clip((off[:, 0] - off[:, 2]) / np.maximum(off[:, :3].max(1), 1e-4) * 2.0, 0, 1)
    blue = np.array([0.62, 0.62, 1.0])
    rgb = off[:, :3] * (blue[None, :] * (1 - warm[:, None]) + warm[:, None])
    base = np.full(n, 0.0)
    for _ in range(2):  # two passes: scale, clip, rescale
        k = target * (on[:, :3] @ W3).mean() / max((rgb @ W3).mean(), 1e-6)
        rgb = np.clip(rgb * k, 0, 1)
    off[:, :3] = rgb
    off[:, 3] = 1
    ca["LIGHT_OFF"].data.foreach_set("color", off.ravel())
    return float((rgb @ W3).mean() / (on[:, :3] @ W3).mean())


def main():
    paths, previews = C.parse_args()
    sc = C.reset_scene()
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280
    img = C.palette_image(paths["src"])
    atlas = C.palette_material("room_atlas", img)
    glow = C.emissive_material("lamp_glow", "ffd966", strength=1.0)

    mb = C.MeshBuilder()
    build_shell(mb)
    shell = mb.build("shell", atlas)
    crib = build_crib(atlas)
    mobile = build_mobile(atlas)
    mobile_pts = [p for p in (mobile[0].matrix_world @ v.co for v in mobile[0].data.vertices)
                  if p.x > CRIB.x - INNER[0] / 2 + 0.02][::5]  # ring + toys (not the rail clamp)
    arm_pts = [mobile[1].matrix_world @ v.co for v in mobile[1].data.vertices][::5]
    lx, ly, lz = CRIB.x + 0.17, CRIB.y + INNER[1] / 2 - 0.13, MATTRESS_Z
    nl = C.MeshBuilder()  # soft silicone night light: white base, glowing dome (lamp_shade)
    nl.cylinder("nightlight_base", "ffffff", (lx, ly, lz + 0.012), 0.068, 0.024, segs=24, radius_top=0.062)
    nl.ellipsoid("nightlight_ear_l", "ffffff", (lx - 0.045, ly, lz + 0.1), (0.018, 0.014, 0.022), segs=10, rings=6)
    nl.ellipsoid("nightlight_ear_r", "ffffff", (lx + 0.045, ly, lz + 0.1), (0.018, 0.014, 0.022), segs=10, rings=6)
    nightlight = nl.build("nightlight", atlas)
    props = [
        nightlight,
        K.kenney("bear", atlas, (-1.0, BACK - 0.3, 0.62), rot_z=200,
                 dims=(None, None, 0.2), colours={"fur": "e6c79c", "wood": "f1b99a", "metalDark": "5a3b3a"},
                 bevel=0.004, split=0),
        K.kenney("sideTableDrawers", atlas, (-1.15, BACK - 0.28, 0), dims=(0.7, 0.45, 0.62),
                 colours={"wood": WOOD, "woodDark": WOOD_D, "metal": "c9b6f0"}, bevel=0.008),
        K.kenney("rugRound", atlas, (0.0, CRIB.y - 0.95, 0.002), dims=(1.2, 0.9, 0.012),
                 colours={"carpet": "7e6bb0", "carpetDarker": "c9b6f0"}, bevel=0, split=0.15),
        K.kenney("books", atlas, (-1.32, BACK - 0.28, 0.62), dims=(0.2, None, None),
                 colours={"carpetDarker": "ffb3c7", "carpetWhite": "ffffff", "plant": "bfe8c8", "metal": "b8e0ff"},
                 bevel=0, split=0),
    ]
    sm = C.MeshBuilder()
    sm.ellipsoid("dome", "ffd966", (lx, ly, lz + 0.022), (0.058, 0.052, 0.075), segs=24, rings=12)
    for i in range(len(sm.verts)):
        x, y, z = sm.verts[i]
        sm.verts[i] = (x, y, max(z, lz + 0.022))
    shade = sm.build("lamp_shade", glow)
    shade["toggle"] = "lamp"
    print("PARTS", {o.name: C.tri_count(o)[0] for o in [shell] + crib + mobile + props})
    static = K.join([shell] + crib + mobile + props, "room_static")

    wm = C.MeshBuilder()
    wm.box("glass", "4f86c6", (0, 0, 0), (WIN[2] - 0.04, 0.01, WIN[3] - 0.04))
    wm.ellipsoid("moon", "fff4e0", (0.1, -0.008, 0.16), (0.07, 0.005, 0.07), segs=16, rings=4)
    wm.ellipsoid("moon_cut", "4f86c6", (0.135, -0.011, 0.18), (0.062, 0.005, 0.062), segs=16, rings=4)
    for k, (x, z) in enumerate(((-0.17, 0.2), (-0.08, -0.05), (0.15, -0.18), (-0.2, -0.22), (0.02, 0.05))):
        wm.ellipsoid("wstar", "ffd966", (x, -0.009, z), (0.012, 0.004, 0.012), segs=6, rings=3)
    window = wm.build("window_main", atlas, smooth=False)
    window.location = (WIN[0], BACK - 0.012, WIN[1])

    bpy.context.view_layer.update()
    sh_bb = [shade.matrix_world @ Vector(c) for c in shade.bound_box]
    sh_c = sum(sh_bb, Vector()) / 8
    sh_r = max((p - sh_c).length for p in sh_bb)
    hit = C.lowpoly_sphere("hit_lamp", (0, 0, 0), (sh_r * 0.95, sh_r * 0.95, sh_r * 1.1))
    hit.location = sh_c
    a_lamp = K.empty("anchor_lamp", sh_c, "SPHERE", size=0.03)
    bed_pt = Vector((CRIB.x, CRIB.y + 0.02, MATTRESS_Z))
    a_bed = K.empty("anchor_bed", bed_pt, head_dir="+Y blender / -Z gltf")
    a_baby = K.empty("anchor_baby", bed_pt, head_dir="+Y blender / -Z gltf")
    aim = bed_pt + Vector((0, -0.03, 0.0))
    cam = K.camera("cam_main", aim, CAM_PITCH, CAM_DIST, VFOV)
    sc.camera = cam
    bpy.context.view_layer.update()

    lit = [static]
    wx, wz, ww, wh = WIN
    moon = ("area", "bake_moon", (wx, BACK - 0.1, wz), (wx + 0.8, 0.0, 0.2), (ww, wh), 45, (0.62, 0.7, 1.0))
    nl_light = ("point", "bake_nightlight", sh_c + Vector((0, -0.02, 0.1)), 4.0, (1.0, 0.68, 0.38), 0.04)
    # lamp on: warm ceiling light (evening), soft, like the other rooms
    on = [("area", "bake_ceiling", (0.0, 0.3, WALL_H - 0.05), (0.0, 0.3, 0.0), (2.2, 2.2), 300, (1.0, 0.9, 0.8)),
          ("area", "bake_front", (0.0, -1.4, 1.8), (0.0, 0.5, 0.5), (2.0, 1.4), 120, (0.95, 0.92, 1.0)), moon,
          nl_light]
    ref, lmin, lmax = K.bake_light(lit, [window], on, world=((0.9, 0.86, 0.95), 0.4), layer="LIGHT", floor=0.55,
                                   tint_keep=0.55, gamma=0.85, grade=(1.0, 0.97, 0.97), ref_pct=92,
                                   unlit_value=(0.85, 0.87, 1.0))
    # lamp off: moonlight + the warm pool of the night light only, blue-violet, ~40 % as bright
    off = [moon, nl_light]
    ref2, _, _ = K.bake_light(lit, [window], off, world=((0.42, 0.42, 0.9), 0.12), layer="LIGHT_OFF", floor=0.3,
                              tint_keep=0.95, gamma=0.6, grade=(1.0, 1.0, 1.0), ref_pct=97,
                              unlit_value=(0.55, 0.57, 0.85))
    off_ratio = shape_night(static, 0.40)
    for ob in (shade,):
        for layer, v in (("LIGHT", 1.0), ("LIGHT_OFF", 1.0)):
            a = ob.data.color_attributes.new(layer, "FLOAT_COLOR", "POINT")
            a.data.foreach_set("color", [c for _ in range(len(ob.data.vertices)) for c in (v, v, v, 1.0)])

    tri, vtx, total, calls, hit_tris = K.stats(sc)
    vf = math.degrees(cam.data.angle_y)
    assert 35 <= vf <= 40, vf
    req = ("cam_main", "anchor_bed", "anchor_baby", "anchor_lamp", "lamp_shade", "hit_lamp", "window_main",
           "room_static")
    frame = {n: K.view(sc, cam, p) for n, p in (
        ("anchor_bed", bed_pt), ("head_end (+0.25 m)", bed_pt + Vector((0, 0.25, 0))),
        ("feet_end (-0.25 m)", bed_pt + Vector((0, -0.25, 0))), ("lamp_shade", sh_c),
        ("window_main", window.location))}
    lying = frame["feet_end (-0.25 m)"][1] - frame["head_end (+0.25 m)"][1]
    ox, oy = INNER[0] / 2 + 0.055, INNER[1] / 2 + 0.055
    corners = [K.view(sc, cam, Vector((CRIB.x + sx * ox, CRIB.y + sy * oy, z))) for sx in (-1, 1) for sy in (-1, 1)
               for z in (MATTRESS_Z, RAIL_Z)]
    crib_frame = "x %.2f..%.2f, y %.2f..%.2f" % (min(c[0] for c in corners), max(c[0] for c in corners),
                                                 min(c[1] for c in corners), max(c[1] for c in corners))
    mob = bpy.data.objects["room_static"]
    mob_pts = [K.view(sc, cam, Vector(p)) for p in mobile_pts]
    mob_box = (min(p[0] for p in mob_pts), max(p[0] for p in mob_pts), min(p[1] for p in mob_pts),
               max(p[1] for p in mob_pts))
    print("MOBILE frame box", [round(v, 3) for v in mob_box])
    ap = [K.view(sc, cam, Vector(p)) for p in arm_pts]
    print("MOBILE arm box", [round(v, 3) for v in (min(p[0] for p in ap), max(p[0] for p in ap), min(p[1] for p in ap), max(p[1] for p in ap))])
    print("CRIB frame", crib_frame)
    assert mob_box[0] > 0.02 and mob_box[2] > 0.08, ("mobile cut by the frame", mob_box)
    hit_targets = [("anchor_bed", bed_pt, 0.001), ("hit_lamp", sh_c, 0.002), ("lamp_shade", sh_c, 0.005)]

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = K.export_glb(os.path.join(paths["build"], NAME + ".glb"), extra_layers=("LIGHT_OFF",))
    g = C.glb_stats(glb)
    for n in req:
        assert n in g["nodes"], "missing node in glb: " + n
    assert g["cameras"] == 1
    assert g["color_layers"] == ["COLOR_0", "COLOR_1"], g["color_layers"]
    C.report(NAME, [
        ("triangles per mesh", tri), ("vertices per mesh", vtx), ("total triangles", total),
        ("draw calls", calls), ("colliders", hit_tris), ("cam vfov", "%.1f deg" % vf),
        ("cam_main", "loc %s pitch %.1f deg" % (tuple(round(v, 3) for v in cam.location), CAM_PITCH)),
        ("anchor_bed", tuple(round(v, 3) for v in bed_pt)), ("anchor_lamp", tuple(round(v, 3) for v in sh_c)),
        ("framing (x, y top)", {k: tuple(round(v, 3) for v in xy) for k, xy in frame.items()}),
        ("lying baby (0.5 m)", "%.0f %% of the frame height" % (lying * 100)),
        ("bake", "on ref %.3f (raw %.3f..%.3f), off ref %.3f" % (ref, lmin, lmax, ref2)),
        ("lamp off / on brightness", "%.2f" % off_ratio), ("crib in frame", crib_frame),
        ("glb bytes", g["bytes"]), ("glb triangles", g["tris"]), ("glb materials", g["materials"]),
        ("glb colour attrs", g["color_layers"]), ("glb extensions", g["extensions"]),
    ])
    if previews:
        out = os.path.join(paths["previews"], "rooms", KEY)
        os.makedirs(out, exist_ok=True)
        unlit = [o for o in sc.objects if o.type == "MESH"]
        K.dummy_baby("dummy", bed_pt, "lie")
        side = C.add_camera("prev_34", (1.5, -1.5, 1.8), (-0.1, 0.5, 0.6), lens=16)
        shots = [(cam, "room_sleep_cam_main.png", 720, 1280), (side, "room_sleep_34.png", 960, 720)]
        p = K.render_set(sc, shots, out, unlit)
        K.framing_overlay(p[0], os.path.join(out, "room_sleep_cam_main_guides.png"))
        for ob in unlit:  # lamp-off variant
            if ob.data.color_attributes.get("LIGHT_OFF"):
                ob.data.color_attributes["LIGHT"].data.foreach_set(
                    "color", [c for d in ob.data.color_attributes["LIGHT_OFF"].data for c in d.color])
        shade_mat = bpy.data.materials.get("unlit_lamp_glow")
        if shade_mat:
            for nd in shade_mat.node_tree.nodes:
                if nd.type == "EMISSION":
                    nd.inputs["Strength"].default_value = 1.0
        C.render_still(sc, cam, os.path.join(out, "room_sleep_cam_main_lamp_off.png"), 720, 1280, samples=16)
    C.report(NAME + " glb anchor check", C.check_glb_points(glb, hit_targets))


main()
