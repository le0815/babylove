"""A3.0b: bedroom (room_bedroom) v2 -- soft 3D, baby bouncer, baked lighting. Script-built.
A4.R1: + anchor_stand / cam_stand for the home screen (baby standing on the rug left of the bouncer).

Run:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_room_bedroom.py -- --out <repo root>

Outputs (relative to --out, default = repo root):
  assets/3d/src/room_bedroom.blend     source scene (re-generated, never hand-edited)
  assets/3d/build/room_bedroom.glb     raw export (Principled, cameras on, no lights, no Draco)
  assets/previews/3d/room_bedroom_*    review renders (EEVEE, unlit = what the game draws)

Scene contract (ART_3D §8 + owner decisions 2026-11-30):
  cam_main         9:16, vertical FOV 38 deg, eye level of the seated baby, looking down ~9 deg;
                   frames the baby in the bouncer at ~45 % of the frame height, centre a little
                   below the middle; HUD bands (top 0-13 %, bottom 78-100 %) hold no key detail.
  cam_sleep        9:16, frames the bassinet from above (sleep view).
  cam_stand        9:16, vertical FOV 38 deg, looking down 8 deg at the standing baby (home screen);
                   the 0.52 m baby fills ~55 % of the frame height.
  anchor_stand     floor (rug top) under the feet of the standing baby, left of the bouncer; local axes
                   = world (baby faces -Y, toward cam_stand).
  anchor_baby      seat contact point of the bouncer (baby origin goes here; local axes =
                   world: baby faces -Y, toward cam_main). Play pose_bouncer / idle there.
  anchor_bassinet  top of the mattress, centre of the lying baby (pose_bassinet / sleep).
  anchor_tray, window_main, lamp + lamp_shade + hit_lamp as before.
Lighting is baked with Cycles into the vertex colour layer "LIGHT" (exported as COLOR_0):
the game draws the room unlit as base colour x LIGHT. Soft, warm, lower contrast than the baby.
"""
import math
import os
import sys

sys.dont_write_bytecode = True  # keep __pycache__ out of the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import bl_common as C  # noqa: E402

NAME = "room_bedroom"
CAM_VFOV = 38.0
ROOM = 3.2           # floor is ROOM x ROOM metres, centred on the origin
WALL_H = 2.7
H = ROOM / 2
BOUNCER = Vector((0.0, 0.30, 0.0))   # bouncer footprint centre, on the rug
SEAT = Vector((0.0, 0.0, 0.125))     # seat contact point relative to BOUNCER
RECLINE = 38.0                       # matches the baby's pose_bouncer root recline
BASSINET = Vector((1.02, 0.92, 0.0))
BASSINET_Z = 0.34                    # top of the stand
CAM_PITCH = 9.0                      # cam_main looks down a little (eye level of the baby)
CAM_DIST = 1.32                      # metres from the aim point (baby ~45 % of the frame)
AIM_UP = 0.135                       # aim point above the seat contact
AIM_FWD = 0.075                      # aim point behind the seat contact (+Y)
FRAME_SHIFT = 0.071                  # raise the aim so the baby sits a little below centre
STAND = Vector((-0.66, -0.06, 0.010))   # anchor_stand: feet of the standing baby, on the rug (home screen)
STAND_H = 0.52                          # standing baby height in game (0.6 m model x 0.86)
STAND_PITCH = 8.0                       # cam_stand looks down a little
STAND_DIST = 1.38                       # baby ~55 % of the frame height
STAND_AIM_UP = 0.255                    # aim point above the feet (baby centred a little below the middle)
FLOOR_A, FLOOR_B = "f3e3cf", "fff4e0"
WALL, WALL_TRIM, WALL_LOW = "fbd3dc", "d9a0b0", "ffe9f0"
WOOD, WOOD_D = "c99a6b", "a9714f"
RATTAN, RATTAN_D = "e6c79c", "c99a6b"
SEAT_COL, SEAT_RIM, FRAME_COL = "bfe8c8", "ffffff", "fff4e0"


def add_bevel(ob, width=0.012, segs=2):
    m = ob.modifiers.new("soft_edges", "BEVEL")
    m.width = width
    m.segments = segs
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(40)
    m.harden_normals = False
    return m


def grid(mb, name, origin, u, v, nu, nv, colour):
    """Quad grid (one-sided, facing u x v) into a MeshBuilder; colour(i, j) -> palette hex.
    Dense enough for per-vertex baked light."""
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


def disc(mb, name, centre, radius, rings, segs, colour, z_bump=None):
    """Polar grid disc facing +Z; colour(ring, seg)."""
    mb._begin(name, colour(0, 0))
    cx, cy, cz = centre
    b = len(mb.verts)
    mb.verts.append((cx, cy, cz))
    for r in range(1, rings + 1):
        rr = radius * r / rings
        for k in range(segs):
            th = 2 * math.pi * k / segs
            z = cz + (z_bump(r / rings) if z_bump else 0.0)
            mb.verts.append((cx + rr * math.cos(th), cy + rr * math.sin(th), z))
    ring = lambda r, k: b + 1 + (r - 1) * segs + (k % segs)
    for k in range(segs):
        mb._face((b, ring(1, k), ring(1, k + 1)), colour(0, k))
    for r in range(1, rings):
        for k in range(segs):
            mb._face((ring(r, k), ring(r + 1, k), ring(r + 1, k + 1), ring(r, k + 1)), colour(r, k))
    return mb._end()


def build_static(mb):
    # floor: 0.1 m grid, planks of 0.4 m along Y in two cream tones
    grid(mb, "floor", (-H, -H, 0), (ROOM, 0, 0), (0, ROOM, 0), 32, 32,
         lambda i, j: FLOOR_A if (i // 4) % 2 == 0 else FLOOR_B)
    # back wall (+Y) and left wall (-X): wainscot below 0.7 m
    nz = 27
    wall_col = lambda i, j: WALL_LOW if j < 7 else WALL
    grid(mb, "wall_back", (-H, H, 0), (ROOM, 0, 0), (0, 0, WALL_H), 32, nz, wall_col)
    grid(mb, "wall_left", (-H, -H, 0), (0, ROOM, 0), (0, 0, WALL_H), 32, nz, wall_col)
    mb.box("rail_back", WALL_TRIM, (0, H - 0.02, 0.71), (ROOM, 0.04, 0.04))
    mb.box("rail_left", WALL_TRIM, (-H + 0.02, 0, 0.71), (0.04, ROOM, 0.04))
    mb.box("skirt_back", "c85a82", (0, H - 0.015, 0.04), (ROOM, 0.03, 0.08))
    mb.box("skirt_left", "c85a82", (-H + 0.015, 0, 0.04), (0.03, ROOM, 0.08))
    # window frame on the back wall, left of the bouncer (glass = separate window_main)
    wx, wz, ww, wh = WIN
    y = H - 0.02
    for name, c, s in (
        ("win_top", (wx, y, wz + wh / 2), (ww + 0.12, 0.08, 0.07)),
        ("win_bottom", (wx, y - 0.03, wz - wh / 2), (ww + 0.2, 0.14, 0.07)),
        ("win_left", (wx - ww / 2, y, wz), (0.07, 0.08, wh)),
        ("win_right", (wx + ww / 2, y, wz), (0.07, 0.08, wh)),
        ("win_mull_v", (wx, y - 0.01, wz), (0.04, 0.05, wh)),
        ("win_mull_h", (wx, y - 0.01, wz + 0.08), (ww, 0.05, 0.04)),
    ):
        mb.box(name, WOOD, c, s)
    # one curtain, gathered and tied back on the window's outer (left) side: nothing hangs over
    # the middle of the frame (A3.0 review), rod above the window
    mb.cylinder("curtain_rod", WOOD_D, (wx - 0.1, y - 0.12, wz + wh / 2 + 0.12), 0.018, ww + 0.4, axis="X", segs=10)
    for s in (-1,):
        cx = wx + s * (ww / 2 + 0.08)
        mb.ellipsoid("curtain_top_%d" % s, "ff8faf", (cx, y - 0.12, wz + 0.22), (0.10, 0.045, 0.36), segs=16, rings=10)
        mb.ellipsoid("curtain_low_%d" % s, "ff8faf", (cx + s * 0.02, y - 0.12, wz - 0.32), (0.12, 0.05, 0.2),
                     segs=16, rings=8)
        mb.torus("tieback_%d" % s, "c85a82", (cx, y - 0.12, wz - 0.14), 0.1, 0.02, segs=16, tsegs=6,
                 scale=(1.0, 0.5, 0.3))
    # low toy shelf on the back wall (far right) with toys
    sx_, sz_ = 1.0, 0.52
    mb.box("shelf", WOOD, (sx_, y - 0.12, sz_), (0.62, 0.22, 0.035))
    mb.box("shelf_low", WOOD, (sx_, y - 0.12, 0.05), (0.62, 0.22, 0.035))
    for s in (-1, 1):
        mb.box("shelf_side_%d" % s, WOOD_D, (sx_ + s * 0.3, y - 0.12, 0.28), (0.035, 0.22, 0.56))
    mb.box("book_a", "c9b6f0", (sx_ - 0.2, y - 0.12, sz_ + 0.11), (0.05, 0.14, 0.19))
    mb.box("book_b", "bfe8c8", (sx_ - 0.14, y - 0.12, sz_ + 0.095), (0.05, 0.14, 0.16))
    mb.box("toy_block", "ffd966", (sx_ + 0.0, y - 0.12, sz_ + 0.072), (0.1, 0.1, 0.1))
    mb.ellipsoid("toy_ball", "ff7a7a", (sx_ + 0.18, y - 0.12, sz_ + 0.085), (0.068, 0.068, 0.068), segs=16, rings=8)
    mb.box("toy_block2", "85c1f2", (sx_ - 0.05, y - 0.1, 0.12), (0.1, 0.1, 0.1))
    mb.ellipsoid("plush", "ffb3c7", (sx_ + 0.15, y - 0.12, 0.155), (0.085, 0.075, 0.09), segs=14, rings=8)
    for s in (-1, 1):
        mb.ellipsoid("plush_ear_%d" % s, "ffb3c7", (sx_ + 0.15 + s * 0.055, y - 0.12, 0.25), (0.028, 0.022, 0.035),
                     segs=10, rings=6)
    # picture frame + wall stars
    px, pz = 0.95, 1.12
    mb.box("frame", WOOD, (px, y, pz), (0.5, 0.05, 0.4))
    mb.box("picture", "bfe8c8", (px, y - 0.03, pz), (0.4, 0.02, 0.3))
    mb.ellipsoid("pic_sun", "ffd966", (px + 0.1, y - 0.045, pz + 0.05), (0.045, 0.01, 0.045), segs=12, rings=6)
    hill = mb.ellipsoid("pic_hill", "8fd0a4", (px - 0.03, y - 0.042, pz - 0.15), (0.18, 0.006, 0.12), segs=16, rings=6)
    for i in range(hill["v0"], hill["v1"]):
        x, yy, z = mb.verts[i]
        mb.verts[i] = (min(max(x, px - 0.19), px + 0.19), yy, max(z, pz - 0.145))
    for i, (sx, sz) in enumerate(((0.12, 0.98), (0.22, 0.86), (0.05, 1.3), (0.62, 0.95), (1.3, 1.8), (-1.25, 2.0),
                                  (0.55, 1.6))):
        mb.ellipsoid("star_%d" % i, "ffd966", (sx, y - 0.005, sz), (0.032, 0.008, 0.032), segs=8, rings=4)
    # rug under the bouncer (polar grid so the baked contact shadow reads)
    rc = (BOUNCER.x, BOUNCER.y + 0.05, 0.010)
    disc(mb, "rug", rc, 0.92, 12, 48, lambda r, k: "c9b6f0" if r not in (8, 9) else "ffe9f0")
    mb.torus("rug_edge", "7e6bb0", (rc[0], rc[1], 0.012), 0.92, 0.018, segs=48, tsegs=6, scale=(1, 1, 0.45))
    # bedside table behind the bouncer on the right (the lamp on it shows above the baby's
    # shoulder in cam_main)
    tx, ty, th = 0.36, 1.3, 0.40
    mb.cylinder("table_top", WOOD, (tx, ty, th - 0.02), 0.19, 0.04, segs=24)
    mb.cylinder("table_leg", WOOD_D, (tx, ty, th / 2), 0.04, th - 0.04, segs=12)
    mb.cylinder("table_foot", WOOD_D, (tx, ty, 0.02), 0.13, 0.03, segs=20)
    # toy box at the left
    bx_, by_ = -0.95, 1.0
    mb.box("toybox", "85c1f2", (bx_, by_, 0.2), (0.5, 0.4, 0.4))
    mb.box("toybox_lid", "4f86c6", (bx_, by_, 0.42), (0.54, 0.44, 0.05))
    return (tx, ty, th)


WIN = (-0.34, 0.70, 0.62, 0.52)  # window centre x, centre z, width, height (low nursery window)


def catmull(pts, n):
    pts = [Vector(p) for p in pts]
    P = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return out


SEAT_PROFILE = [(-0.21, 0.045), (-0.12, 0.004), (-0.02, -0.018), (0.07, -0.012), (0.14, 0.045),
                (0.21, 0.13), (0.27, 0.215), (0.31, 0.29)]
SEAT_HALF_W = [0.10, 0.135, 0.15, 0.155, 0.16, 0.165, 0.16, 0.14]


def build_bouncer(mat):
    """Soft fabric baby bouncer: padded mint seat (concave sling, raised padded sides, white
    piping) on a light wire frame. Built around the seat contact point (anchor_baby)."""
    prof = catmull(SEAT_PROFILE, 6)
    hw = np.interp(np.linspace(0, len(SEAT_HALF_W) - 1, len(prof)), np.arange(len(SEAT_HALF_W)), SEAT_HALF_W)
    nu = 18
    rows = []
    for i, p in enumerate(prof):
        a = prof[max(i - 1, 0)]
        b = prof[min(i + 1, len(prof) - 1)]
        t = Vector((0, b[0] - a[0], b[1] - a[1])).normalized()  # along the seat (y, z)
        nrm = Vector((0, -t.z, t.y))                            # toward the baby
        rise = 0.05 + 0.025 * (i / (len(prof) - 1))
        row = []
        for j in range(nu + 1):
            u = -1 + 2 * j / nu
            off = nrm * (rise * u ** 4) + Vector((0, 0, 0))
            q = Vector((u * hw[i] * (1 - 0.08 * u ** 4), p[0], p[1])) + off
            row.append(q + SEAT)
        rows.append(row)
    me = bpy.data.meshes.new("bouncer")
    bm = bmesh.new()
    vs = [[bm.verts.new(q) for q in row] for row in rows]
    for i in range(len(rows) - 1):
        for j in range(nu):
            bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # make normals face the baby (up/forward)
    if sum(f.normal.z for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    seat = bpy.data.objects.new("bouncer_seat_tmp", me)
    bpy.context.scene.collection.objects.link(seat)
    sol = seat.modifiers.new("pad", "SOLIDIFY")
    sol.thickness = 0.028
    sol.offset = -1.0
    sol.use_rim = True
    bpy.context.view_layer.objects.active = seat
    for m in list(seat.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    C.paint_faces(seat, lambda f: SEAT_COL)
    # piping along the seat border + the frame, as tubes
    border = [rows[i][0] for i in range(len(rows))] + [rows[-1][j] for j in range(nu + 1)] + \
             [rows[i][nu] for i in reversed(range(len(rows)))] + [rows[0][j] for j in reversed(range(nu + 1))]
    pipe = C.tube("bouncer_piping", border[::2], 0.016, SEAT_RIM, cyclic=True, segs=8)
    frame_pts = []
    fz = 0.012
    loop = [(-0.19, -0.29), (0.19, -0.29), (0.21, 0.0), (0.19, 0.29), (-0.19, 0.29), (-0.21, 0.0)]
    base = C.tube("bouncer_base", [BOUNCER * 0 + Vector((x, y, fz)) for x, y in loop], 0.011, FRAME_COL,
                  cyclic=True, segs=8, smooth_pts=6)
    rails = []
    for s in (-1, 1):
        pts = [Vector((s * 0.19, -0.27, fz)), Vector((s * 0.17, -0.22, 0.09))]
        for k in (1, 3, 5, 7):
            p = SEAT_PROFILE[k]
            pts.append(Vector((s * (SEAT_HALF_W[k] - 0.02), p[0], p[1] - 0.03)) + SEAT)
        pts.append(Vector((s * 0.17, 0.27, 0.12)))
        pts.append(Vector((s * 0.19, 0.29, fz)))
        rails.append(C.tube("bouncer_rail_%d" % s, pts, 0.011, FRAME_COL, segs=8, smooth_pts=5))
    obs = [seat, pipe, base] + rails
    for o in obs:
        if not o.data.materials:
            o.data.materials.append(mat)
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = seat
    bpy.ops.object.join()
    seat.name = seat.data.name = "bouncer"
    seat.location = BOUNCER
    return seat


def build_bassinet(mb):
    """Rattan bassinet (noi may) on a small wooden stand, pillow at the +Y (head) end."""
    rx, ry, hgt = 0.33, 0.47, 0.2
    z0 = BASSINET_Z
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.limb("stand_leg", WOOD_D, (sx * 0.24, sy * 0.33, 0.0), (sx * 0.2, sy * 0.29, z0), 0.022,
                    segs=10, rings=6, overlap=0.3)
    mb.box("stand_frame", WOOD, (0, 0, z0 - 0.01), (0.46, 0.64, 0.03))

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
    mb.torus("basket_rim", RATTAN_D, (0, 0, z0 + hgt), 1.0, 0.03, segs=48, tsegs=8,
             scale=(rx - 0.015, ry - 0.015, 1.0))
    mz = z0 + 0.085
    disc(mb, "mattress", (0, 0, mz), 1.0, 5, 32, lambda r, k: "ffe9f0")
    part = mb.parts[-1]
    for i in range(part["v0"], part["v1"]):
        x, y, z = mb.verts[i]
        rr = math.hypot(x, y)
        mb.verts[i] = (x * (rx - 0.045), y * (ry - 0.045), z - 0.012 * rr ** 4)
    mb.ellipsoid("pillow", "ffffff", (0, 0.27, mz + 0.012), (0.15, 0.085, 0.028), segs=24, rings=10)
    return Vector((0, -0.02, mz))  # anchor_bassinet: mattress top, centre of the lying baby


def build_lamp(mat, glow, base):
    bx, by, bz = base
    mb = C.MeshBuilder()
    mb.cylinder("lamp_base", "fff4e0", (0, 0, 0.03), 0.095, 0.06, segs=20, radius_top=0.075)
    mb.cylinder("lamp_stem", "c99a6b", (0, 0, 0.16), 0.018, 0.22, segs=10)
    lamp = mb.build("lamp", mat)
    lamp.location = (bx, by, bz)
    sh = C.MeshBuilder()
    sh.ellipsoid("lamp_shade", "ffd966", (0, 0, 0.0), (0.19, 0.19, 0.14), segs=24, rings=12)
    for i in range(len(sh.verts)):
        x, y, z = sh.verts[i]
        sh.verts[i] = (x, y, max(z, -0.02))
    shade = sh.build("lamp_shade", glow)
    shade.parent = lamp
    shade.location = (0, 0, 0.29)
    shade["toggle"] = "lamp"
    hit = C.lowpoly_sphere("hit_lamp", shade.location, (0.23, 0.23, 0.29))
    hit.parent = lamp
    return lamp, shade, hit


# ---------------------------------------------------------------- baked lighting
def bake_light(objs, unlit, lamp_pos, samples=96):
    """Cycles DIFFUSE (direct + indirect, no colour) into the colour layer LIGHT, then a soft
    remap: warm, never darker than ~0.6 (low contrast, the baby stays the brightest thing)."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    w = bpy.data.worlds.new("bake_world")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (1.0, 0.93, 0.9, 1)
    bg.inputs["Strength"].default_value = 0.65
    made = []

    def area(name, loc, target, size, power, col):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size
        ld.energy = power
        ld.color = col
        ob = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(ob)
        ob.location = loc
        C.look_at(ob, target)
        made.append(ob)
    wx, wz, ww, wh = WIN
    area("bake_window", (wx, H - 0.12, wz), (wx + 0.4, 0.0, 0.2), (ww, wh), 260, (1.0, 0.95, 0.86))
    area("bake_ceiling", (0.0, 0.4, 2.6), (0.0, 0.4, 0.0), (2.6, 2.6), 420, (1.0, 0.94, 0.9))
    area("bake_front", (0.3, -2.4, 1.6), (0.0, 0.6, 0.4), (2.0, 1.5), 260, (1.0, 0.96, 0.93))
    pl = bpy.data.lights.new("bake_lamp", "POINT")
    pl.energy = 14
    pl.color = (1.0, 0.8, 0.55)
    pl.shadow_soft_size = 0.12
    po = bpy.data.objects.new("bake_lamp", pl)
    sc.collection.objects.link(po)
    po.location = lamp_pos
    made.append(po)
    for ob in objs + unlit:
        me = ob.data
        a = me.color_attributes.new("LIGHT", "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = a
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="VERTEX_COLORS",
                        margin=0)
    cols = {}
    for ob in objs:
        n = len(ob.data.vertices)
        c = np.zeros(n * 4)
        ob.data.color_attributes["LIGHT"].data.foreach_get("color", c)
        cols[ob.name] = c.reshape(n, 4)
    lum = np.concatenate([(c[:, :3] @ np.array([0.2126, 0.7152, 0.0722])) for c in cols.values()])
    ref = float(np.percentile(lum, 92))
    for ob in objs:
        c = cols[ob.name]
        l = c[:, :3] @ np.array([0.2126, 0.7152, 0.0722])
        tint = c[:, :3] / np.maximum(l, 1e-6)[:, None]
        tint = 0.55 + 0.45 * tint                     # keep only a hint of the light colour
        lv = 0.6 + 0.4 * np.clip(l / ref, 0, 1) ** 0.85
        out = np.clip(tint * lv[:, None], 0, 1)
        c[:, :3] = out
        c[:, 3] = 1
        ob.data.color_attributes["LIGHT"].data.foreach_set("color", c.ravel())
    for ob in unlit:
        n = len(ob.data.vertices)
        ob.data.color_attributes["LIGHT"].data.foreach_set("color", [1.0] * (n * 4))
    for ob in made:
        bpy.data.objects.remove(ob)
    return ref, float(lum.min()), float(lum.max())


def main():
    paths, previews = C.parse_args()
    sc = C.reset_scene()
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280  # cam aspect 9:16 in the glb
    img = C.palette_image(paths["src"])
    mat = C.palette_material("room_atlas", img)
    glow = C.emissive_material("lamp_glow", "ffd966", strength=1.0)

    mb = C.MeshBuilder()
    lamp_base = build_static(mb)
    static = mb.build("room_static", mat)
    curtain_parts = [p for p in mb.parts if p["name"].startswith(("curtain", "tieback"))]
    curtain_pts = [Vector(mb.verts[i]) for p in curtain_parts for i in range(p["v0"], p["v1"])]

    bb = C.MeshBuilder()
    a_bass = build_bassinet(bb)
    bassinet = bb.build("bassinet", mat)
    bassinet.location = BASSINET
    add_bevel(bassinet, 0.008)
    a_bass = a_bass + BASSINET

    bouncer = build_bouncer(mat)

    wm = C.MeshBuilder()
    wm.box("glass", "b8e0ff", (0, 0, 0), (WIN[2] - 0.04, 0.01, WIN[3] - 0.04))
    wm.ellipsoid("cloud_a", "ffffff", (-0.16, -0.008, 0.22), (0.11, 0.005, 0.045), segs=12, rings=4)
    wm.ellipsoid("cloud_b", "ffffff", (0.14, -0.008, -0.1), (0.09, 0.005, 0.04), segs=12, rings=4)
    window = wm.build("window_main", mat, smooth=False)
    window.location = (WIN[0], H - 0.005, WIN[1])

    lamp, shade, hit = build_lamp(mat, glow, lamp_base)
    for ob in (static, bassinet):  # bake needs the final topology
        bpy.context.view_layer.objects.active = ob
        for m in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)

    def empty(name, loc, kind="PLAIN_AXES"):
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = kind
        e.empty_display_size = 0.1
        sc.collection.objects.link(e)
        e.location = loc
        return e

    seat_pt = BOUNCER + SEAT
    a_baby = empty("anchor_baby", seat_pt, "ARROWS")
    a_bassinet = empty("anchor_bassinet", a_bass, "ARROWS")
    a_tray = empty("anchor_tray", (0.0, BOUNCER.y - 0.55, 0.42))
    a_stand = empty("anchor_stand", STAND, "ARROWS")  # home screen: baby stands here, faces -Y
    aim = seat_pt + Vector((0, AIM_FWD, AIM_UP + FRAME_SHIFT))
    p = math.radians(CAM_PITCH)
    cam = C.add_camera("cam_main", aim + Vector((0, -math.cos(p), math.sin(p))) * CAM_DIST, aim, vfov_deg=CAM_VFOV)
    sp = math.radians(52)
    s_aim = a_bass + Vector((0, 0.04, 0.06))
    cam_sleep = C.add_camera("cam_sleep", s_aim + Vector((0, -math.cos(sp), math.sin(sp))) * 1.25, s_aim,
                             vfov_deg=CAM_VFOV)
    st = math.radians(STAND_PITCH)
    st_aim = STAND + Vector((0, 0, STAND_AIM_UP))
    cam_stand = C.add_camera("cam_stand", st_aim + Vector((0, -math.cos(st), math.sin(st))) * STAND_DIST, st_aim,
                             vfov_deg=CAM_VFOV)
    for c in (cam, cam_sleep, cam_stand):
        c.data.dof.use_dof = False
    sc.camera = cam
    bpy.context.view_layer.update()

    # ---- baked lighting (vertex colours "LIGHT")
    lit = [static, bassinet, bouncer, lamp]
    ref, lmin, lmax = bake_light(lit, [window, shade], shade.matrix_world.translation.copy())

    # ---- stats + budget asserts (ART_3D §3, §8)
    meshes = [o for o in sc.objects if o.type == "MESH" and not o.name.startswith("hit_")]
    tri = {o.name: C.tri_count(o)[0] for o in meshes}
    vtx = {o.name: C.tri_count(o)[1] for o in meshes}
    hit_tris = C.tri_count(hit)[0]
    mats = sorted({m.name for o in meshes for m in o.data.materials})
    total = sum(tri.values()) + hit_tris
    lamp_tris = tri["lamp"] + tri["lamp_shade"]
    assert total <= 40000, total
    assert len(mats) <= 4, mats
    assert lamp_tris <= 3000, lamp_tris
    assert hit_tris <= 64, hit_tris
    assert all(v <= 65535 for v in vtx.values()), vtx
    for c in (cam, cam_sleep, cam_stand):
        vf = math.degrees(c.data.angle_y)
        assert 35 <= vf <= 40, vf
    req = ("cam_main", "cam_sleep", "cam_stand", "anchor_stand", "anchor_baby", "anchor_bassinet", "anchor_tray", "window_main", "lamp",
           "lamp_shade", "hit_lamp", "bouncer", "bassinet")
    for n in req:
        assert n in sc.objects, n
    # framing checks through cam_main (fractions from the top / left of the 9:16 frame)
    from bpy_extras.object_utils import world_to_camera_view as w2c
    view = lambda pnt: (lambda v: (v.x, 1 - v.y))(w2c(sc, cam, Vector(pnt)))
    frame, frame_bad = {}, []
    for n, pnt in (("lamp_shade", shade.matrix_world.translation), ("window_main", window.matrix_world.translation),
                   ("anchor_baby", seat_pt)):
        frame[n] = view(pnt)
        x, y = frame[n]
        if not (0.04 < x < 0.96 and 0.13 < y < 0.78):
            frame_bad.append((n, round(x, 3), round(y, 3)))
    bad = [view(p) for p in curtain_pts if 0 <= view(p)[1] < 0.2 and 0.3 < view(p)[0] < 0.7]
    if bad:
        frame_bad.append(("curtain in the middle of the top band", len(bad)))
    bpy.context.view_layer.update()
    view_st = lambda pnt: (lambda v: (v.x, 1 - v.y))(w2c(sc, cam_stand, Vector(pnt)))
    stand_frame = {"feet": view_st(STAND), "head_top": view_st(STAND + Vector((0, 0, STAND_H)))}
    stand_frac = stand_frame["feet"][1] - stand_frame["head_top"][1]
    assert 0.5 <= stand_frac <= 0.6, stand_frac
    assert stand_frame["head_top"][1] > 0.13 and stand_frame["feet"][1] < 0.8, stand_frame
    hit_targets = [("anchor_stand", STAND, 0.001),
                   ("hit_lamp", shade.matrix_world.translation.copy(), 0.005),
                   ("hit_lamp", hit.matrix_world.translation.copy(), 0.001),
                   ("anchor_baby", seat_pt, 0.001), ("anchor_bassinet", a_bass, 0.001)]

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = C.export_glb(os.path.join(paths["build"], NAME + ".glb"), cameras=True, vertex_color="LIGHT")
    g = C.glb_stats(glb)
    for n in req:
        assert n in g["nodes"], "missing node in glb: " + n
    assert g["cameras"] == 3
    C.report(NAME, [
        ("objects", ", ".join(sorted(o.name for o in sc.objects))),
        ("triangles per mesh", tri), ("vertices per mesh", vtx),
        ("total triangles", total), ("lamp triangles", lamp_tris), ("hit_lamp triangles", hit_tris),
        ("materials", mats), ("cam vfov", "%.1f deg" % math.degrees(cam.data.angle_y)),
        ("cam_main", "loc %s pitch %.0f deg" % (tuple(round(v, 3) for v in cam.location), CAM_PITCH)),
        ("framing (x, y from top)", {k: tuple(round(v, 3) for v in xy) for k, xy in frame.items()}),
        ("anchor_baby", tuple(round(v, 3) for v in seat_pt)), ("anchor_bassinet", tuple(round(v, 3) for v in a_bass)),
        ("anchor_stand", tuple(round(v, 3) for v in STAND)),
        ("cam_stand", "loc %s pitch %.0f deg" % (tuple(round(v, 3) for v in cam_stand.location), STAND_PITCH)),
        ("cam_stand framing", {k: tuple(round(v, 3) for v in xy) for k, xy in stand_frame.items()}),
        ("standing baby (%.2f m)" % STAND_H, "%.0f %% of cam_stand" % (stand_frac * 100)),
        ("bake", "ref %.3f, raw min %.3f max %.3f" % (ref, lmin, lmax)),
        ("glb bytes", g["bytes"]), ("glb triangles", g["tris"]), ("glb materials", g["materials"]),
        ("glb colour attrs", g["color_layers"]), ("glb extensions", g["extensions"]),
    ])
    if previews:
        render_previews(sc, cam, cam_sleep, paths["previews"], cam_stand)
    assert not frame_bad, "cam_main framing: %s" % frame_bad
    C.report(NAME + " glb anchor/collider check", C.check_glb_points(glb, hit_targets))


def render_previews(sc, cam, cam_sleep, out, cam_stand):
    C.soft_world(sc, ambient=0.0)
    C.apply_unlit_preview([o for o in sc.objects if o.type == "MESH"])
    f = lambda n, ext="png": os.path.join(out, "%s_%s.%s" % (NAME, n, ext))
    C.render_still(sc, cam, f("cam_main"), 720, 1280, samples=16)
    C.render_still(sc, cam_sleep, f("cam_sleep"), 720, 1280, samples=16)
    side = C.add_camera("prev_side", (4.6, -0.4, 1.6), (0, 0.4, 0.6), lens=40)
    C.render_still(sc, side, f("side"), 720, 540)
    c34 = C.add_camera("prev_34", (3.0, -3.4, 2.6), (-0.1, 0.4, 0.5), lens=32)
    C.render_still(sc, c34, f("34"), 720, 540)
    front = C.add_camera("prev_front", (0, -5.6, 1.4), (0, 0.2, 1.0), lens=35)
    C.render_still(sc, front, f("front"), 720, 540)
    # home screen (A4.R1): cam_stand with a 0.5 m standing stand-in at anchor_stand (never exported)
    import room_kit as K
    home = os.path.join(out, "rooms", "home")
    os.makedirs(home, exist_ok=True)
    K.dummy_baby("dummy_stand", STAND, "stand", height=0.5)
    p = os.path.join(home, NAME + "_cam_stand.png")
    C.render_still(sc, cam_stand, p, 720, 1280, samples=16)
    K.framing_overlay(p, os.path.join(home, NAME + "_cam_stand_guides.png"))


main()
