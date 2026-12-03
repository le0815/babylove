"""A3.T7: test clips baked into a processed Tripo baby GLB (bone rotations only, 30 fps, every
frame keyed) and a stretch / clearance check on every frame.

  wave_arms    60 f (2 s, loops): arms rise from the bouncer arms (f0-12) to up and out,
               wave between WAVE_MIN..WAVE_MAX (from vertical, outward) with the forearm
               swinging and tilted FOREARM_FWD forward (2 waves, f12-48), come back down (f48-60)
  grasp        31 f (1 s): open f0, closed around the 16 mm adult finger at f9 (tripo_grasp),
               held to f22, open again at f30 (both hands). A3.T9: the arms reach out in front
               of the chest on the same schedule (OFFER, blended with the closure) so that the
               grip axis (+Y of hand_*_grip) points at the room's cam_main and the thumb is on top
  idle_bounce  96 f (3.2 s, seamless loop): bouncer sit, two breaths (Spine01/02, clavicles)
               and two soft bounces (pelvis down BOUNCE_MM, hips / knees give, head lags)

Per frame: edges stretched > 1.5x / > 2x (posed / rest length, all edges), worst frame per clip,
and for wave_arms the smallest distance from the arm skin (upper arm .. fingertips) to the
head skin (ears included) plus a BVH overlap test.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_clips.py -- --in <weights.glb> --out <with-clips.glb> \
      [--sheet <dir>] [--wave <preset | centre deg>]   (presets: WAVE_PRESETS, default 55fwd)
Also writes the hand_L_grip / hand_R_grip empties (add_grips) into the exported GLB.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402

import tripo_grasp as GR  # noqa: E402
import tripo_pose_test as PT  # noqa: E402
import tripo_skin as SK  # noqa: E402

FPS = 30
# upper arm angle from vertical (deg, outward) and forward lean (0.15 put the hands on the ears).
# A3.T8: at 35-45 deg the forearm / hand grazed the cheeks (the cheeks are wider than the
# shoulders). Measured with FOREARM_FWD 12 (smallest arm-to-cheek distance / BVH overlap frames):
# centre 55 (50-60) 0.88 mm, 39 frames; 65 (60-70) 2.33 mm, 8 frames; 70 (65-75) 5.08 mm, none.
# A3.T9 "55fwd": keep the 55 deg upper arm (50-60) and clear the cheek at the elbow instead
# (the contact was the elbow skin, Forearm/Upperarm blend, against the lower outer cheek; a
# forearm tilted further forward alone made it worse). Shoulder not lifted (CLAV_UP -0.1),
# upper arm less forward (0.15), forearm opened 20 deg past the upper arm and tilted 20 deg
# forward of it. Surface distance forearm/hand skin to head skin (BVH, both ways): 2.89 mm at
# f25, no overlap in 61 frames (the T8 vertex metric over-read 65 as 2.33 mm; surface: 1.36 mm).
WAVE_PRESETS = {
    "55": dict(WAVE_CENTER=55.0, WAVE_FWD=0.3, FOREARM_FWD=12.0, FOREARM_OFF=15.0, CLAV_UP=0.35),
    "65": dict(WAVE_CENTER=65.0, WAVE_FWD=0.3, FOREARM_FWD=12.0, FOREARM_OFF=15.0, CLAV_UP=0.35),
    "70": dict(WAVE_CENTER=70.0, WAVE_FWD=0.3, FOREARM_FWD=12.0, FOREARM_OFF=15.0, CLAV_UP=0.35),
    "55fwd": dict(WAVE_CENTER=55.0, WAVE_FWD=0.15, FOREARM_FWD=20.0, FOREARM_OFF=20.0, CLAV_UP=-0.1),
}
WAVE_DEFAULT = "55fwd"
WAVE_CENTER, WAVE_HALF, WAVE_FWD = 55.0, 5.0, 0.15
WAVE_MIN, WAVE_MAX = WAVE_CENTER - WAVE_HALF, WAVE_CENTER + WAVE_HALF
FOREARM_FWD = 20.0  # forearm (and hand) tilted this much further forward than the upper arm (deg)
FOREARM_OFF = 20.0  # forearm angle from vertical = upper arm angle + this + swing
FOREARM_SWING = 10.0
CLAV_UP, CLAV_FWD = -0.1, 0.0  # shoulder lift / protraction while the arms are up
HAND_OUT = 10.0  # the hand tilts this much further out than the forearm (fingers off the cheek)
BOUNCE_MM, HIP_GIVE, KNEE_GIVE, HEAD_LAG = 4.0, 3.0, 4.0, 1.5
BREATH_SPINE1, BREATH_SPINE2, BREATH_CLAV = 1.5, 0.8, 1.0
# A3.T9 grasp arms. cam_main of room_bedroom.glb seen from the seated Tripo baby (Bedroom.ts:
# anchor_baby, seatScale 0.86, seatOffset -0.0322, seatDepth -0.05, seatPitch -10) is at
# (forward 1.545, left 0, up 0.247) m in the rig. The grip cylinder lies across the palm
# (perpendicular to the hand), so it can point at the camera only with the forearm across the
# front of the body; with these short arms the hands clear the chest only when the arms reach
# straight forward: shoulders protracted (clavicle forward), upper arm forward and a little
# out, forearm forward-inward and down, forearm rolled (supination, SPLIT of it on the forearm,
# the rest on the hand), then the wrist bends at most OFFER_WRIST deg toward the camera.
GRASP_CAM = (1.545, 0.0, 0.247)
OFFER = dict(clav=(0.4, 0.9, 0.1), upper=(1.0, 0.45, 0.05), fore=(0.821, -0.383, -0.423), roll=-45.0,
             split=0.6)
OFFER_WRIST = 35.0
ARM_BONES = ("Clavicle", "Upperarm", "Forearm", "Hand")


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def forward(f, l, u, deg):
    """Rig-basis direction (forward, left, up) tilted deg further forward than its own lean."""
    side = math.hypot(l, u)
    lean = math.atan2(f, side) + math.radians(deg)
    return PT.V(math.sin(lean), math.cos(lean) * l / side, math.cos(lean) * u / side)


def arms_up(arm, out_deg, swing):
    for s in "LR":
        sg = PT.side_sign(s)
        a = math.radians(out_deg)
        PT.aim(PT.P(arm, s + "_Clavicle"), PT.V(CLAV_FWD, 0.9 * sg, CLAV_UP))
        up = PT.V(WAVE_FWD, math.sin(a) * sg, math.cos(a))
        PT.aim(PT.P(arm, s + "_Upperarm"), up)
        b = math.radians(out_deg + FOREARM_OFF + swing)
        PT.aim(PT.P(arm, s + "_Forearm"), forward(WAVE_FWD, math.sin(b) * sg, math.cos(b), FOREARM_FWD))
        c = b + math.radians(HAND_OUT)
        PT.aim(PT.P(arm, s + "_Hand"), forward(WAVE_FWD, math.sin(c) * sg, math.cos(c), FOREARM_FWD))


def blend_pose(arm, A, Bq, t):
    """Per-bone slerp between two captured local pose states."""
    for pb in arm.pose.bones:
        qa, la = A[pb.name]
        qb, lb = Bq[pb.name]
        pb.rotation_quaternion = qa.slerp(qb, t)
        pb.location = la.lerp(lb, t)
    PT.upd()


def capture(arm):
    return {pb.name: (pb.rotation_quaternion.copy(), pb.location.copy()) for pb in arm.pose.bones}


LEGS = ("Thigh", "Calf", "Foot", "Toe")


def bouncer_arms(arm):
    """The bouncer test pose with the legs left at rest (wave_arms is an upper-body clip)."""
    PT.pose_bouncer(arm)
    for pb in arm.pose.bones:
        if pb.name[2:].startswith(LEGS):
            pb.rotation_quaternion = (1, 0, 0, 0)
    PT.upd()


def pose_bounce_low(arm):
    bounce_frame(arm, 24, {})


def pose_offer(arm):
    PT.pose_bouncer(arm)
    GR.grasp(arm, 1.0)
    offer_arms(arm)


PT.POSE_FN.update({"g_offer": pose_offer, "w_wave_in": lambda arm: arms_up(arm, WAVE_MIN, -FOREARM_SWING),
                   "w_wave_out": lambda arm: arms_up(arm, WAVE_MAX, FOREARM_SWING),
                   "i_bounce_low": pose_bounce_low})


def wave_frame(arm, f, cache):
    PT.clear(arm)
    bouncer_arms(arm)
    down = capture(arm)
    if 12 <= f <= 48:
        ph = (f - 12) / 36.0 * 2 * 2 * math.pi  # two waves
        out = (WAVE_MIN + WAVE_MAX) / 2 + (WAVE_MAX - WAVE_MIN) / 2 * math.sin(ph)
        PT.clear(arm)
        arms_up(arm, out, FOREARM_SWING * math.sin(ph))
        return
    PT.clear(arm)
    arms_up(arm, (WAVE_MIN + WAVE_MAX) / 2, 0.0)
    up = capture(arm)
    t = smoothstep(f / 12.0) if f < 12 else smoothstep((60 - f) / 12.0)
    blend_pose(arm, down, up, t)


def grip_frame(arm, s):
    """Posed centre / +axis (index side, = glTF +Y of hand_<s>_grip) of the grasp cylinder."""
    cc, ax, _ = GR.cylinders(arm)[s]
    pb = arm.pose.bones
    a = Vector(ax).normalized()
    if a.dot(arm.data.bones[s + "_Index1"].head_local - arm.data.bones[s + "_Pinky1"].head_local) < 0:
        a = -a
    M = pb[s + "_Hand"].matrix @ arm.data.bones[s + "_Hand"].matrix_local.inverted()
    return M @ Vector(cc), (M.to_3x3() @ a).normalized()


def grip_cam_deg(arm, s):
    p, a = grip_frame(arm, s)
    return math.degrees(a.angle(PT.V(*GRASP_CAM) - p))


def offer_arms(arm):
    """Arms forward, grip axes toward cam_main (on top of the bouncer pose and the grasp)."""
    for s in "LR":
        sg = PT.side_sign(s)
        c, u, fo = OFFER["clav"], OFFER["upper"], OFFER["fore"]
        PT.aim(PT.P(arm, s + "_Clavicle"), PT.V(c[0], c[1] * sg, c[2]))
        PT.aim(PT.P(arm, s + "_Upperarm"), PT.V(u[0], u[1] * sg, u[2]))
        PT.aim(PT.P(arm, s + "_Forearm"), PT.V(fo[0], fo[1] * sg, fo[2]))
        PT.aim(PT.P(arm, s + "_Hand"), PT.V(fo[0], fo[1] * sg, fo[2]))
        fb, hb = PT.P(arm, s + "_Forearm"), PT.P(arm, s + "_Hand")
        ax = (fb.tail - fb.head).normalized()
        PT.rot_about(fb, ax, OFFER["roll"] * OFFER["split"] * sg)
        PT.rot_about(hb, ax, OFFER["roll"] * (1 - OFFER["split"]) * sg)
        used = 0.0
        for _ in range(3):  # the wrist pivot moves the grip centre: re-aim twice
            p, a = grip_frame(arm, s)
            d = PT.V(*GRASP_CAM) - p
            ang = math.degrees(a.angle(d))
            if ang < 1.0 or used >= OFFER_WRIST:
                break
            step = min(ang, OFFER_WRIST - used)
            PT.rot_about(hb, a.cross(d).normalized(), step)
            used += step


def grasp_frame(arm, f, cache):
    if f <= 9:
        c = smoothstep(f / 9.0)
    elif f <= 22:
        c = 1.0
    else:
        c = smoothstep((30 - f) / 8.0)
    if "offer" not in cache:  # arm bones only, bouncer base (idle_bounce has the same arms)
        PT.clear(arm)
        PT.pose_bouncer(arm)
        GR.grasp(arm, 1.0)
        cache["down"] = capture(arm)
        offer_arms(arm)
        cache["offer"] = capture(arm)
    PT.clear(arm)
    PT.pose_bouncer(arm)
    for pb in arm.pose.bones:
        if pb.name[2:] in ARM_BONES:
            qa, _ = cache["down"][pb.name]
            qb, _ = cache["offer"][pb.name]
            pb.rotation_quaternion = qa.slerp(qb, c)
    PT.upd()
    GR.grasp(arm, c)
    cache["closure"] = c


def bounce_frame(arm, f, cache):
    PT.clear(arm)
    PT.pose_bouncer(arm)
    t = f / 96.0
    br = math.sin(2 * math.pi * 2 * t)  # two breaths per loop
    bo = 0.5 - 0.5 * math.cos(2 * math.pi * 2 * t)  # two bounces, 0 = top
    lat = PT.V(0, 1, 0)
    PT.rot_about(PT.P(arm, "Spine01"), lat, -BREATH_SPINE1 * br)
    PT.rot_about(PT.P(arm, "Spine02"), lat, -BREATH_SPINE2 * br)
    for s in "LR":
        PT.rot_about(PT.P(arm, s + "_Clavicle"), PT.V(1, 0, 0), BREATH_CLAV * br * PT.side_sign(s))
    pel = arm.pose.bones["Pelvis"]
    pel.matrix = Matrix.Translation(PT.V(0, 0, -BOUNCE_MM / 1000.0 * bo)) @ pel.matrix
    PT.upd()
    for s in "LR":
        PT.rot_about(PT.P(arm, s + "_Thigh"), lat, -HIP_GIVE * bo)
        PT.rot_about(PT.P(arm, s + "_Calf"), lat, KNEE_GIVE * bo)
    lag = 0.5 - 0.5 * math.cos(2 * math.pi * 2 * t - 0.6)
    PT.rot_about(PT.P(arm, "Head"), lat, HEAD_LAG * (lag - 0.5))


def sit_keys(body, v):
    """fix_hip_sit / fix_belly_sit (tripo_fix_sit): 1.0 in the bouncer sit, as in the game."""
    ks = body.data.shape_keys.key_blocks if body.data.shape_keys else {}
    for k in ("fix_hip_sit", "fix_belly_sit"):
        if k in ks:
            ks[k].value = v


def shots(arm, body, baked, out, H):
    """Contact sheets (tiles 384, 4 per row), fix_*_sit keys at 1:
      wave_arms_front / _side / _cam_sheet   every 4th frame; cam = perspective from cam_main's
                                              position in the rig (GRASP_CAM), aimed at the chest
      idle_bounce_sheet                       every 12th frame (8): row 1-2 cam view of the body,
                                              row 3-4 hips / groin close-up from the front-left
      grasp_cam_sheet                         f0 f5 f9 f15 f22 f26 f30 + f15 side, with a 16 mm x
                                              172 mm adult finger along +Y of the grip"""
    for tr in arm.animation_data.nla_tracks:
        tr.mute = True
    sc = bpy.context.scene
    os.makedirs(out, exist_ok=True)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = 384
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("bg")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.93, 0.93, 0.95, 1)
    sc.world = w
    for name, rot, e in (("key", (math.radians(50), 0, math.radians(30)), 2.6), ("fill", (math.radians(60), 0, math.radians(200)), 1.0)):
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = e
        ob = bpy.data.objects.new(name, ld)
        ob.rotation_euler = rot
        sc.collection.objects.link(ob)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sit_keys(body, 1.0)
    camp = arm.matrix_world @ PT.V(*GRASP_CAM)
    W_ = lambda n: arm.matrix_world @ arm.pose.bones[n].head

    def set_pose(st):
        for pb in arm.pose.bones:
            pb.rotation_quaternion, pb.location = st[pb.name]
        PT.upd()

    def view(kind, t, vd=None, scale=None, lens=110.0):
        if kind == "cam":
            cd.type, cd.sensor_fit, cd.lens = "PERSP", "VERTICAL", lens
            cam.location = camp
            cam.rotation_euler = (t - camp).to_track_quat("-Z", "Y").to_euler()
            cd.clip_start, cd.clip_end = 0.05, 10
        else:
            cd.type = "ORTHO"
            PT.look(cam, t, vd, scale)

    def render(p):
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        return p

    for vname in ("front", "side", "cam"):
        tiles = []
        for f in range(0, len(baked["wave_arms"]), 4):
            set_pose(baked["wave_arms"][f])
            t = W_("Head") + PT.V(0, 0, 0.08 * H)
            if vname == "cam":
                view("cam", W_("Head") + PT.V(0, 0, 0.05 * H), lens=85.0)
            else:
                view("o", t, PT.V(1, 0.3, 0.1) if vname == "front" else PT.V(0.15, 1, 0.1), 0.95 * H)
            tiles.append(render(os.path.join(out, "wave_%s_f%02d.png" % (vname, f))))
        make_sheet(tiles, os.path.join(out, "wave_arms_%s_sheet.png" % vname))
    tiles = []
    for row in ("cam", "hips"):
        for f in range(0, 96, 12):
            set_pose(baked["idle_bounce"][f])
            if row == "cam":
                view("cam", (W_("Head") + W_("Pelvis")) / 2 + PT.V(0, 0, 0.06 * H), lens=68.0)
            else:
                view("o", (W_("L_Thigh") + W_("R_Thigh")) / 2 + PT.V(0.06 * H, 0.02 * H, 0.0), PT.V(0.85, 0.45, 0.1), 0.5 * H)
            tiles.append(render(os.path.join(out, "bounce_%s_f%02d.png" % (row, f))))
    make_sheet(tiles, os.path.join(out, "idle_bounce_sheet.png"))
    fingers = []
    mat = bpy.data.materials.new("adult_finger")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.95, 0.72, 0.62, 1)
    for s in "LR":
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.172, vertices=24)
        cy = bpy.context.active_object
        cy.data.materials.append(mat)
        fingers.append((s, cy))
    tiles = []
    for f, vname in ((0, "cam"), (5, "cam"), (9, "cam"), (15, "cam"), (22, "cam"), (26, "cam"), (30, "cam"), (15, "side")):
        set_pose(baked["grasp"][f])
        for s, cy in fingers:  # +Y of the grip: tip 32 mm behind the centre, 140 mm toward the player
            p, a = grip_frame(arm, s)
            cy.matrix_world = Matrix.Translation(arm.matrix_world @ (p + a * 0.054)) @ a.to_track_quat("Z", "Y").to_matrix().to_4x4()
            cy.hide_render = f in (0, 30)  # open hand
        if vname == "cam":
            view("cam", (W_("Head") + W_("Spine02")) / 2, lens=95.0)
        else:
            view("o", W_("Spine02"), PT.V(0.1, 1, 0.15), 0.8 * H)
        tiles.append(render(os.path.join(out, "grasp_%s_f%02d.png" % (vname, f))))
    make_sheet(tiles, os.path.join(out, "grasp_cam_sheet.png"))
    for _, cy in fingers:
        bpy.data.objects.remove(cy)
    sit_keys(body, 0.0)
    for tr in arm.animation_data.nla_tracks:
        tr.mute = False
    PT.clear(arm)


def make_sheet(tiles, path):
    T, cols = 384, 4
    rows = (len(tiles) + cols - 1) // cols
    big = np.ones((rows * T, cols * T, 4), dtype=np.float32)
    for k, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(T, T, 4)
        r, c = divmod(k, cols)
        big[(rows - 1 - r) * T:(rows - r) * T, c * T:(c + 1) * T] = px
        bpy.data.images.remove(img)
    im = bpy.data.images.new("sheet", cols * T, rows * T, alpha=True)
    im.pixels[:] = big.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()


CLIPS = [("wave_arms", 60, wave_frame), ("grasp", 30, grasp_frame), ("idle_bounce", 96, bounce_frame)]


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    src = a[a.index("--in") + 1]
    dst = a[a.index("--out") + 1] if "--out" in a else None
    sheet_dir = a[a.index("--sheet") + 1] if "--sheet" in a else None
    wave = a[a.index("--wave") + 1] if "--wave" in a else WAVE_DEFAULT
    if wave in WAVE_PRESETS:
        globals().update(WAVE_PRESETS[wave])
    else:  # a bare centre (deg) with the T8 arm settings
        globals().update(WAVE_PRESETS["65"], WAVE_CENTER=float(wave))
    global WAVE_MIN, WAVE_MAX
    WAVE_MIN, WAVE_MAX = WAVE_CENTER - WAVE_HALF, WAVE_CENTER + WAVE_HALF
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=src)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    for o in list(bpy.data.objects):  # importer's bone shape, grip empties of an earlier run
        if o not in (arm, body):
            bpy.data.objects.remove(o)
    if arm.animation_data:  # re-run on a GLB that already has the clips: start clean
        for tr in list(arm.animation_data.nla_tracks):
            arm.animation_data.nla_tracks.remove(tr)
        arm.animation_data.action = None
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    PT.clear(arm)
    names, W = SK.weights(body)
    rest = SK.rest_coords(body)
    H = float(np.ptp(rest[:, 2]))
    PT.set_axes(arm, H)
    e = np.empty(len(body.data.edges) * 2, dtype=np.int64)
    body.data.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    me = body.data
    me.calc_loop_triangles()
    tris = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tris)
    tris = tris.reshape(-1, 3)
    dom = np.array(names)[W.argmax(1)]
    armv = np.isin(dom, [n for n in names if n[2:].startswith(("Forearm",) + GR.HAND_BONES)])
    headv = dom == "Head"
    top = rest[:, 2].max()
    hd = headv & (rest[:, 2] > top - 0.45 * H)
    earv = hd & (np.abs(rest[:, 0]) > 0.85 * np.abs(rest[hd, 0]).max())  # outermost head skin = ears
    arm_t = tris[armv[tris].any(1)]
    head_t = tris[headv[tris].all(1)]

    def overlaps(X):
        ba = BVHTree.FromPolygons([tuple(p) for p in X], [tuple(t) for t in arm_t])
        bh = BVHTree.FromPolygons([tuple(p) for p in X], [tuple(t) for t in head_t])
        return {(i, j) for i, j in ba.overlap(bh) if not set(arm_t[i]) & set(head_t[j])}

    rest_pairs = overlaps(rest)
    arm_all = tris[armv[tris].all(1)]
    ai, hi = np.nonzero(armv)[0], np.nonzero(headv)[0]

    def surf_dist(X):
        """Smallest skin-to-skin distance forearm/hand <-> head (nearest point on the other
        surface, both ways), mm."""
        ba = BVHTree.FromPolygons([tuple(p) for p in X], [tuple(t) for t in arm_all])
        bh = BVHTree.FromPolygons([tuple(p) for p in X], [tuple(t) for t in head_t])
        d = min(bh.find_nearest(Vector(X[i]))[3] for i in ai)
        d = min(d, min(ba.find_nearest(Vector(X[i]))[3] for i in hi))
        return round(d * 1000, 2)

    def min_dist(X, A, Bm):
        kd = KDTree(int(Bm.sum()))
        for i, p in enumerate(X[Bm]):
            kd.insert(p, i)
        kd.balance()
        return round(min(kd.find(Vector(p))[2] for p in X[A]) * 1000, 2)
    GR.solve(arm, body)
    PT.clear(arm)
    if arm.animation_data is None:
        arm.animation_data_create()
    rep = {"edges": int(len(e))}
    baked = {}
    for clip, last, fn in CLIPS:
        frames = []
        cache = {}
        poses = []
        for f in range(last + 1):
            fn(arm, f, cache)
            M = SK.bone_mats(arm, names)
            X = SK.lbs(rest, W, M)
            r, _ = SK.ratio(rest, X, e)
            fr = {"f": f, "over_1_5x": int((r > 1.5).sum()), "over_2x": int((r > 2).sum()), "max": round(float(r.max()), 2)}
            if "closure" in cache:
                fr["closure"] = round(cache["closure"], 3)
            if clip == "wave_arms":
                fr["hand_ear_mm"] = min_dist(X, armv, earv)
                fr["hand_head_mm"] = min_dist(X, armv, headv)
                fr["hand_cheek_mm"] = min_dist(X, armv, headv & ~earv)
                fr["arm_head_overlap"] = len(overlaps(X) - rest_pairs)
                fr["surface_mm"] = surf_dist(X)
            if clip == "grasp":
                fr["grip_cam_deg"] = {s: round(grip_cam_deg(arm, s), 1) for s in "LR"}
            frames.append(fr)
            poses.append(capture(arm))
        baked[clip] = poses
        worst = max(frames, key=lambda x: (x["over_1_5x"], x["max"]))
        rep[clip] = {"frames": last + 1, "worst_frame": worst, "pct_over_1_5x_worst": round(100.0 * worst["over_1_5x"] / len(e), 3),
                     "per_frame_over_1_5x": [x["over_1_5x"] for x in frames]}
        if clip == "wave_arms":
            rep[clip]["min_hand_ear_mm"] = min(x["hand_ear_mm"] for x in frames)
            rep[clip]["min_forearm_hand_to_head_mm"] = min(x["hand_head_mm"] for x in frames)
            rep[clip]["min_hand_cheek_mm"] = min(x["hand_cheek_mm"] for x in frames)
            rep[clip]["wave_deg"] = [WAVE_MIN, WAVE_MAX]
            rep[clip]["preset"] = wave
            ms = min(frames, key=lambda x: x["surface_mm"])
            rep[clip]["min_surface_mm"] = [ms["surface_mm"], ms["f"]]
            rep[clip]["frames_with_overlap"] = [x["f"] for x in frames if x["arm_head_overlap"]]
        if clip == "grasp":
            rep[clip]["hold_frames"] = [x["f"] for x in frames if x.get("closure") == 1.0]
            rep[clip]["grip_cam_deg_f15"] = frames[15]["grip_cam_deg"]
            rep[clip]["pct_over_1_5x_hold_max"] = round(100.0 * max(x["over_1_5x"] for x in frames[9:23]) / len(e), 3)
        PT.clear(arm)
    print("CLIPS_JSON", json.dumps(rep))
    # keys after all measuring (an NLA strip already on the armature would otherwise be evaluated
    # into the pose while the next clip is posed); quaternion signs kept continuous between keys
    tracks = []
    for clip, poses in baked.items():
        act = bpy.data.actions.new(clip)
        arm.animation_data.action = act
        prev = {}
        for f, st in enumerate(poses):
            for pb in arm.pose.bones:
                q, loc = st[pb.name]
                q = q.copy()
                if pb.name in prev and prev[pb.name].dot(q) < 0:
                    q.negate()
                prev[pb.name] = q
                pb.rotation_quaternion = q
                pb.location = loc
                pb.keyframe_insert("rotation_quaternion", frame=f)
                pb.keyframe_insert("location", frame=f)
        arm.animation_data.action = None
        tracks.append((clip, act))
    for clip, act in tracks:
        tr = arm.animation_data.nla_tracks.new()
        tr.name = clip
        tr.strips.new(clip, 0, act)
    PT.clear(arm)
    if sheet_dir:
        shots(arm, body, baked, sheet_dir, H)
    rep_grips = add_grips(arm)
    print("GRIPS_JSON", json.dumps(rep_grips))
    if dst:
        sc.frame_start, sc.frame_end = 0, 96
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        body.select_set(True)
        for s in "LR":
            bpy.data.objects["hand_%s_grip" % s].select_set(True)
        bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_skins=True,
                                  export_morph=True, export_yup=True, export_animations=True,
                                  export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                                  export_frame_range=False)
        print("QUAT_SIGN_FIXES", quat_sign_fix(dst))


def add_grips(arm):
    """Empties hand_L_grip / hand_R_grip, children of the L_Hand / R_Hand bones, at the centre of
    the 16 mm adult-finger cylinder of the grasp pose (tripo_grasp.cylinders; the cylinder does
    not move with the fingers, so the rest pose places it). Axes, glTF (Y-up) node space:
      +Y  along the cylinder axis, pointing from the pinky side to the index / thumb side
      +X  along the palm toward the fingers (wrist -> knuckles, made orthogonal to +Y)
      +Z  = X x Y (right-handed)
    In Blender that is local +Z = cylinder axis, +X = fingers, +Y = -glTF Z (the exporter turns
    Blender Z-up into glTF Y-up)."""
    PT.clear(arm)
    pb = arm.pose.bones
    mw = arm.matrix_world
    out = {}
    for s, (cc, ax, r) in GR.cylinders(arm).items():
        a = Vector(ax).normalized()
        if a.dot(pb[s + "_Index1"].head - pb[s + "_Pinky1"].head) < 0:
            a = -a
        K = sum((pb[s + "_%s1" % f].head for f in GR.FINGERS), Vector()) / 4
        d = K - pb[s + "_Hand"].head
        x = (d - a * d.dot(a)).normalized()
        y = a.cross(x)
        m = Matrix((x, y, a)).transposed().to_4x4()
        m.translation = Vector(cc)
        name = "hand_%s_grip" % s
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_type = "ARROWS"
        ob.empty_display_size = r
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = arm
        ob.parent_type = "BONE"
        ob.parent_bone = s + "_Hand"
        bpy.context.view_layer.update()
        ob.matrix_world = mw @ m
        bpy.context.view_layer.update()
        out[name] = {"centre_m": [round(v, 5) for v in (mw @ Vector(cc))], "axis": [round(v, 4) for v in (mw.to_3x3() @ a)],
                     "radius_mm": round(r * 1000, 2)}
    return out


def quat_sign_fix(path):
    """The glTF exporter re-derives the rotation keys and can flip a quaternion's sign between two
    frames (seen on R_Forearm in wave_arms). Rewrite the rotation outputs in place so consecutive
    keys have a positive dot product (engines that lerp the raw components would spin otherwise)."""
    import struct
    with open(path, "rb") as fh:
        b = bytearray(fh.read())
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(bytes(b[20:20 + jl]))
    base = 20 + jl + 8
    fixes = 0
    for an in j.get("animations", []):
        for c in an["channels"]:
            if c["target"]["path"] != "rotation":
                continue
            a = j["accessors"][an["samplers"][c["sampler"]]["output"]]
            bv = j["bufferViews"][a["bufferView"]]
            o = base + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
            v = np.frombuffer(bytes(b[o:o + a["count"] * 16]), dtype="<f4").reshape(-1, 4).copy()
            for k in range(1, len(v)):
                if (v[k] * v[k - 1]).sum() < 0:
                    v[k] = -v[k]
                    fixes += 1
            b[o:o + a["count"] * 16] = v.astype("<f4").tobytes()
    with open(path, "wb") as fh:
        fh.write(b)
    return fixes


if __name__ == "__main__":
    main()
