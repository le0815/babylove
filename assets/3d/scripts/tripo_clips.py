"""A3.T7: test clips baked into a processed Tripo baby GLB (bone rotations only, 30 fps, every
frame keyed) and a stretch / clearance check on every frame.

  wave_arms    60 f (2 s, loops): arms rise from the bouncer arms (f0-12) to up and out,
               wave between WAVE_MIN..WAVE_MAX (from vertical, outward) with the forearm
               swinging and tilted FOREARM_FWD forward (2 waves, f12-48), come back down (f48-60)
  grasp        31 f (1 s): open f0, closed around the 16 mm adult finger at f9 (tripo_grasp),
               held to f22, open again at f30; finger bones only, both hands
  idle_bounce  96 f (3.2 s, seamless loop): bouncer sit, two breaths (Spine01/02, clavicles)
               and two soft bounces (pelvis down BOUNCE_MM, hips / knees give, head lags)

Per frame: edges stretched > 1.5x / > 2x (posed / rest length, all edges), worst frame per clip,
and for wave_arms the smallest distance from the arm skin (upper arm .. fingertips) to the
head skin (ears included) plus a BVH overlap test.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_clips.py -- --in <weights.glb> --out <with-clips.glb> \
      [--sheet <dir>] [--wave <centre deg>]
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
# Default 70 (no contact); --wave C exports another centre for comparison
WAVE_CENTER, WAVE_HALF, WAVE_FWD = 70.0, 5.0, 0.3
WAVE_MIN, WAVE_MAX = WAVE_CENTER - WAVE_HALF, WAVE_CENTER + WAVE_HALF
FOREARM_FWD = 12.0  # forearm (and hand) tilted this much further forward than the upper arm (deg)
FOREARM_OFF = 15.0  # forearm angle from vertical = upper arm angle + this + swing
FOREARM_SWING = 10.0
CLAV_UP, CLAV_FWD = 0.35, 0.0  # shoulder lift / protraction while the arms are up
HAND_OUT = 10.0  # the hand tilts this much further out than the forearm (fingers off the cheek)
BOUNCE_MM, HIP_GIVE, KNEE_GIVE, HEAD_LAG = 4.0, 3.0, 4.0, 1.5
BREATH_SPINE1, BREATH_SPINE2, BREATH_CLAV = 1.5, 0.8, 1.0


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


PT.POSE_FN.update({"w_wave_in": lambda arm: arms_up(arm, WAVE_MIN, -FOREARM_SWING),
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


def grasp_frame(arm, f, cache):
    PT.clear(arm)
    if f <= 9:
        c = smoothstep(f / 9.0)
    elif f <= 22:
        c = 1.0
    else:
        c = smoothstep((30 - f) / 8.0)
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


def shots(arm, body, poses, out, H):
    """Contact sheet of wave_arms: every 4th frame, front 3/4 view (tiles 384, 4 x 4)."""
    for tr in arm.animation_data.nla_tracks:
        tr.mute = True
    sc, cam = bpy.context.scene, None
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
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    for view, vd in (("front", PT.V(1, 0.3, 0.1)), ("side", PT.V(0.15, 1, 0.1))):
        tiles = []
        for f in range(0, len(poses), 4):
            for pb in arm.pose.bones:
                pb.rotation_quaternion, pb.location = poses[f][pb.name]
            PT.upd()
            t = arm.pose.bones["Head"].head + PT.V(0, 0, 0.08 * H)
            PT.look(cam, t, vd, 0.95 * H)
            p = os.path.join(out, "wave_%s_f%02d.png" % (view, f))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tiles.append(p)
        make_sheet(tiles, os.path.join(out, "wave_arms_%s_sheet.png" % view))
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
    global WAVE_CENTER, WAVE_MIN, WAVE_MAX
    if "--wave" in a:
        WAVE_CENTER = float(a[a.index("--wave") + 1])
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
            rep[clip]["frames_with_overlap"] = [x["f"] for x in frames if x["arm_head_overlap"]]
        if clip == "grasp":
            rep[clip]["hold_frames"] = [x["f"] for x in frames if x.get("closure") == 1.0]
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
        shots(arm, body, baked["wave_arms"], sheet_dir, H)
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
