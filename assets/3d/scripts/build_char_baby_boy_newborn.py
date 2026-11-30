"""A3.0 blockout: newborn boy (char_baby_boy_newborn), built entirely by script.

Run (from the repo root):
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_char_baby_boy_newborn.py -- --out .

Outputs (paths relative to --out, default = repo root):
  assets/3d/src/char_baby_boy_newborn.blend    source scene (re-generated, never hand-edited)
  assets/3d/src/palette_atlas.png              8x4 px base-colour atlas from assets/palette.hex
  assets/3d/build/char_baby_boy_newborn.glb    raw export (Principled, no Draco, no meshopt)
  assets/previews/3d/char_baby_boy_newborn_*   review renders (EEVEE toon look, ART_3D §12/§13.1)

Conventions (ART_3D §2): metres, +Z up. Newborn bind pose = lying on the back:
head toward +Y, face toward +Z (up), arms in an A of 30 deg, legs slightly bent.
Origin = centre of the contact patch (lowest point, middle of the body length).
Baby's left = +X (suffix _L).
"""
import math
import os
import sys

sys.dont_write_bytecode = True  # keep __pycache__ out of the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import bl_common as C  # noqa: E402

NAME = "char_baby_boy_newborn"
FPS = 30

SKIN, SKIN_D = "f8dec8", "f1b99a"
CLOTH, CLOTH_D = "b8e0ff", "85c1f2"
EYE, WHITE, CHEEK, MOUTH, HAIR = "5a3b3a", "ffffff", "ffb3c7", "7a3e3a", "f6d27a"

# ---------------------------------------------------------------- proportions (design space)
HEAD_C = Vector((0.0, 0.392, 0.03))
HEAD_R = Vector((0.108, 0.100, 0.098))
TORSO_C = Vector((0.0, 0.225, 0.0))
TORSO_R = (0.084, 0.098, 0.070)
SHOULDER = 0.30
ARM_DIR = Vector((math.sin(math.radians(30)), -math.cos(math.radians(30)), 0.0))


def head_point(x, y, lift=0.0):
    """Point on the front (face, +Z) of the head ellipsoid + tangent frame (right, up, normal)."""
    dx, dy = (x - HEAD_C.x) / HEAD_R.x, (y - HEAD_C.y) / HEAD_R.y
    dz = math.sqrt(max(0.0, 1 - dx * dx - dy * dy))
    p = Vector((x, y, HEAD_C.z + HEAD_R.z * dz))
    n = Vector((dx / HEAD_R.x, dy / HEAD_R.y, dz / HEAD_R.z)).normalized()
    up = (Vector((0, 1, 0)) - n * n.y).normalized()
    right = up.cross(n).normalized()
    return p + n * lift, (right, up, n)


def build_geometry(mb):
    parts = {}
    P = lambda p: parts.setdefault(p["name"], p)
    # head + ears + hair
    P(mb.ellipsoid("head", SKIN, HEAD_C, HEAD_R, segs=40, rings=22, bones=["head"]))
    for s, side in ((1, "L"), (-1, "R")):
        P(mb.ellipsoid("ear_" + side, SKIN_D, (s * 0.104, 0.392, 0.02), (0.014, 0.024, 0.020),
                       segs=14, rings=8, bones=["head"]))
    top = HEAD_C + Vector((0, HEAD_R.y * 0.96, 0.012))
    # little flame-shaped tuft (mẫu A): soft base hugging the crown + curled tip
    P(mb.ellipsoid("hair_cap", HAIR, top + Vector((0, -0.006, 0.022)), (0.030, 0.016, 0.022),
                   segs=18, rings=8, bones=["head"]))
    tuft_a = top + Vector((0, 0.002, 0.026))
    tuft_b = tuft_a + Vector((0, 0.030, 0.022))
    P(mb.limb("hair_tuft", HAIR, tuft_a, tuft_b, 0.0125, segs=12, rings=8, overlap=0.55,
              bones=["head", "hair_tuft"]))
    # face features (morph targets act on these)
    for s, side in ((1, "L"), (-1, "R")):
        c, f = head_point(s * 0.043, 0.392, -0.003)
        P(mb.ellipsoid("eye_" + side, EYE, c, (0.0175, 0.0215, 0.010), frame=f, segs=20, rings=10,
                       bones=["head"]))
        hc = c + f[0] * (-0.0055) + f[1] * 0.0075 + f[2] * 0.0085
        P(mb.ellipsoid("eyehl_" + side, WHITE, hc, (0.0055, 0.0055, 0.0025), frame=f, segs=10, rings=6,
                       bones=["head"], eye=c))
        hc2 = c + f[0] * 0.0065 + f[1] * (-0.008) + f[2] * 0.0078
        P(mb.ellipsoid("eyehl2_" + side, WHITE, hc2, (0.0026, 0.0026, 0.0015), frame=f, segs=8, rings=5,
                       bones=["head"], eye=c))
        c, f = head_point(s * 0.070, 0.362, -0.002)
        P(mb.ellipsoid("cheek_" + side, CHEEK, c, (0.020, 0.012, 0.0045), frame=f, segs=16, rings=8,
                       bones=["head"]))
    c, f = head_point(0.0, 0.346, -0.0015)
    P(mb.ellipsoid("mouth", MOUTH, c, (0.010, 0.0038, 0.004), frame=f, segs=20, rings=8,
                   bones=["head"]))
    # torso (onesie) + diaper bump
    P(mb.ellipsoid("torso", CLOTH, TORSO_C, TORSO_R, segs=32, rings=16, bones=["hips", "spine", "chest"]))
    P(mb.ellipsoid("collar", CLOTH_D, (0, 0.312, 0.005), (0.050, 0.020, 0.042), segs=24, rings=8,
                   bones=["chest"]))
    # arms
    joints = {}
    for s, side in ((1, "L"), (-1, "R")):
        d = Vector((s * ARM_DIR.x, ARM_DIR.y, 0))
        sh = Vector((s * 0.072, SHOULDER, 0.004))
        el = sh + d * 0.068 + Vector((0, 0, 0.004))
        wr = el + d * 0.060 + Vector((0, 0, 0.006))
        hand = wr + d * 0.022
        joints[side] = dict(sh=sh, el=el, wr=wr, hand=hand, d=d)
        P(mb.limb("upperarm_" + side, CLOTH, sh, el, 0.031, segs=16, rings=10,
                  bones=["chest", "shoulder_" + side, "upperarm_" + side, "forearm_" + side]))
        P(mb.limb("forearm_" + side, SKIN, el, wr, 0.027, segs=16, rings=10,
                  bones=["upperarm_" + side, "forearm_" + side, "hand_" + side]))
        P(mb.ellipsoid("hand_" + side, SKIN, hand, (0.031, 0.031, 0.027), segs=18, rings=10,
                       bones=["forearm_" + side, "hand_" + side, "finger_" + side]))
        P(mb.ellipsoid("cuff_" + side, CLOTH_D, el - d * 0.004, (0.030, 0.030, 0.030), segs=16, rings=8,
                       bones=["upperarm_" + side, "forearm_" + side]))
        # legs (slightly bent: knees up toward +Z)
        hip = Vector((s * 0.044, 0.158, 0.0))
        kn = Vector((s * 0.054, 0.104, 0.034))
        an = Vector((s * 0.056, 0.056, 0.016))
        toe = an + Vector((0, -0.004, 0.046))
        joints[side].update(hip=hip, kn=kn, an=an, toe=toe)
        P(mb.limb("thigh_" + side, CLOTH, hip, kn, 0.040, segs=16, rings=10,
                  bones=["hips", "thigh_" + side, "shin_" + side]))
        P(mb.limb("shin_" + side, CLOTH, kn, an, 0.034, segs=16, rings=10,
                  bones=["thigh_" + side, "shin_" + side, "foot_" + side]))
        P(mb.ellipsoid("foot_" + side, SKIN, an + Vector((0, -0.004, 0.020)), (0.027, 0.025, 0.040),
                       segs=16, rings=10, bones=["shin_" + side, "foot_" + side]))
    return parts, joints


def bone_layout(joints):
    B = {}  # name: (head, tail, parent, deform)
    B["root"] = (Vector((0, 0.25, -0.07)), Vector((0, 0.25, -0.02)), None, False)
    B["hips"] = (Vector((0, 0.150, 0)), Vector((0, 0.195, 0)), "root", True)
    B["spine"] = (Vector((0, 0.195, 0)), Vector((0, 0.250, 0)), "hips", True)
    B["chest"] = (Vector((0, 0.250, 0)), Vector((0, 0.305, 0)), "spine", True)
    B["neck"] = (Vector((0, 0.305, 0)), Vector((0, 0.330, 0.006)), "chest", True)
    B["head"] = (Vector((0, 0.330, 0.006)), Vector((0, 0.470, 0.03)), "neck", True)
    B["jaw"] = (Vector((0, 0.360, 0.03)), Vector((0, 0.338, 0.10)), "head", True)
    for s, side in ((1, "L"), (-1, "R")):
        j = joints[side]
        c, f = head_point(s * 0.043, 0.392, 0.0)
        B["eye_" + side] = (c - f[2] * 0.03, c, "head", True)
        d = j["d"]
        B["shoulder_" + side] = (Vector((s * 0.022, SHOULDER - 0.004, 0)), j["sh"], "chest", True)
        B["upperarm_" + side] = (j["sh"], j["el"], "shoulder_" + side, True)
        B["forearm_" + side] = (j["el"], j["wr"], "upperarm_" + side, True)
        B["hand_" + side] = (j["wr"], j["wr"] + d * 0.032, "forearm_" + side, True)
        B["finger_" + side] = (j["wr"] + d * 0.032, j["wr"] + d * 0.052, "hand_" + side, True)
        tdir = (Vector((-s * 0.6, 0.0, 0.8))).normalized()
        B["thumb_" + side] = (j["wr"] + d * 0.012, j["wr"] + d * 0.018 + tdir * 0.02, "hand_" + side, True)
        B["thigh_" + side] = (j["hip"], j["kn"], "hips", True)
        B["shin_" + side] = (j["kn"], j["an"], "thigh_" + side, True)
        B["foot_" + side] = (j["an"], j["toe"], "shin_" + side, True)
    hb = HEAD_C + Vector((0, HEAD_R.y * 0.96 + 0.002, 0.038))
    B["hair_tuft"] = (hb, hb + Vector((0, 0.030, 0.022)), "head", True)
    return B


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def skin_weights(ob, parts, B):
    vg = {n: ob.vertex_groups.new(name=n) for n, b in B.items() if b[3]}
    verts = ob.data.vertices
    for p in parts.values():
        for i in range(p["v0"], p["v1"]):
            co = verts[i].co
            w = {}
            if p["name"] == "head":
                # rigid head; the lower front of the face follows the jaw a little
                jw = smoothstep(0.37, 0.33, co.y) * smoothstep(0.06, 0.10, co.z) * 0.6
                w = {"head": 1 - jw, "jaw": jw} if jw > 0.01 else {"head": 1.0}
            elif p["name"] == "hair_tuft":
                t = smoothstep(B["hair_tuft"][0].y - 0.005, B["hair_tuft"][0].y + 0.02, co.y)
                w = {"head": 1 - t, "hair_tuft": t}
            elif len(p["bones"]) == 1:
                w = {p["bones"][0]: 1.0}
            else:
                for bn in p["bones"]:
                    h, t, _, _ = B[bn]
                    w[bn] = 1.0 / (seg_dist(co, h, t) + 0.004) ** 4
            items = sorted(w.items(), key=lambda kv: -kv[1])[:4]
            tot = sum(v for _, v in items)
            for bn, v in items:
                if v / tot > 0.002:
                    vg[bn].add([i], v / tot, "REPLACE")


def make_armature(B):
    ad = bpy.data.armatures.new(NAME + "_rig")
    arm = bpy.data.objects.new(NAME, ad)  # armature object carries the asset name
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for n, (h, t, par, deform) in B.items():
        eb = ad.edit_bones.new(n)
        eb.head, eb.tail = h, t
        eb.use_deform = deform
        # roll: keep bone local Z pointing toward +Z (face/up) where possible
        eb.align_roll(Vector((0, 0, 1)) if abs((t - h).normalized().z) < 0.9 else Vector((0, 1, 0)))
        ebs[n] = eb
    for n, (h, t, par, _) in B.items():
        if par:
            ebs[n].parent = ebs[par]
            ebs[n].use_connect = (B[par][1] - h).length < 1e-6
    bpy.ops.object.mode_set(mode="OBJECT")
    ad.display_type = "STICK"
    return arm


def add_shape_keys(ob, parts):
    me = ob.data
    ob.shape_key_add(name="Basis", from_mix=False)
    base = [v.co.copy() for v in me.vertices]

    def local(p, co):
        c = p["center"]
        r, u, n = p["frame"]
        d = co - c
        return d.dot(r), d.dot(u), d.dot(n), c, r, u, n

    def key(name, fn):
        kb = ob.shape_key_add(name=name, from_mix=False)
        for pname, p in parts.items():
            for i in range(p["v0"], p["v1"]):
                new = fn(pname, p, base[i])
                if new is not None:
                    kb.data[i].co = new
        kb.slider_min, kb.slider_max = 0.0, 1.0
        kb.value = 0.0  # default weight 0 in the glb (neutral face)
        return kb

    def eyes_closed_arc(p, co, depth=0.006, up=0.0, sign=1.0, squash=0.12):
        a, b, c, C0, r, u, n = local(p, co)
        ra = p["radii"][0]
        arc = sign * depth * (a / ra) ** 2  # sign=+1: lid line curves like a smile (U)
        return C0 + r * (a * 1.05) + u * (b * squash + up - sign * depth * 0.6 + arc) + n * (c * 0.7)

    def hide_highlight(p, co):
        return p["eye"] - p["frame"][2] * 0.016 + (co - p["center"]) * 0.2

    def blink(pname, p, co):
        if pname.startswith("eye_"):
            return eyes_closed_arc(p, co, depth=0.006, up=-0.004, sign=1.0)
        if pname.startswith("eyehl"):
            return hide_highlight(p, co)
        return None

    def smile(pname, p, co):
        if pname == "mouth":
            a, b, c, C0, r, u, n = local(p, co)
            aw = p["radii"][0]
            a2 = a * 1.45
            # crescent: thin line whose ends curl up
            bb = b * 0.85 + 0.0085 * (a / aw) ** 2 - 0.004
            return C0 + r * a2 + u * bb + n * (c * 0.9)
        if pname.startswith("cheek_"):
            a, b, c, C0, r, u, n = local(p, co)
            return C0 + r * a * 1.05 + u * (b + 0.004) + n * c
        return None

    def cry(pname, p, co):
        if pname == "mouth":
            a, b, c, C0, r, u, n = local(p, co)
            aw, bw = p["radii"][0], p["radii"][1]
            # wide, squarish open mouth with corners pulled down
            sa, sb = a / aw, b / bw
            sq = 1.0 + 0.25 * (1 - abs(sa)) * (1 - abs(sb))
            return C0 + r * (a * 1.55 * sq) + u * (b * 3.4 * sq - 0.0045 - 0.004 * sa * sa) + n * (c * 0.6)
        if pname.startswith("eye_"):
            # squeezed shut, lid line arched the other way
            return eyes_closed_arc(p, co, depth=0.006, up=0.002, sign=-1.0, squash=0.18)
        if pname.startswith("eyehl"):
            return hide_highlight(p, co)
        if pname.startswith("cheek_"):
            a, b, c, C0, r, u, n = local(p, co)
            return C0 + r * a * 1.12 + u * (b * 1.1 + 0.009) + n * (c * 1.2 + 0.001)
        return None

    key("blink", blink)
    key("smile", smile)
    key("cry", cry)
    return [k.name for k in me.shape_keys.key_blocks[1:]]


def parent_to_bone(ob, arm, bone, world_loc):
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = Matrix.Translation(world_loc)


def add_empties_and_hits(arm, B, parts, joints, shift):
    """Empties + hit_* colliders. Literal coordinates below are in design space (before the
    recentre in main()), so they go through D() / hp(); points derived from the already
    shifted HEAD_C / joints are used as they are."""
    sc = bpy.context.scene
    made = []
    D = lambda v: Vector(v) + shift
    hp = lambda x, y, lift=0.0: head_point(x, y + shift.y, lift)

    def empty(name, bone, loc, size=0.015):
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "PLAIN_AXES"
        e.empty_display_size = size
        sc.collection.objects.link(e)
        parent_to_bone(e, arm, bone, loc)
        made.append(e)
        return e

    mouth_c, f = hp(0.0, 0.346, 0.006)
    empty("mouth", "head", mouth_c)
    for side in ("L", "R"):
        empty("hand_%s_grip" % side, "hand_" + side, joints[side]["hand"] + Vector((0, 0, 0.02)))
    empty("head_top", "head", HEAD_C + Vector((0, HEAD_R.y + 0.03, 0.05)))
    empty("belly_center", "spine", D((0, 0.215, TORSO_R[2] + 0.002)))

    def hit(name, bone, loc, radii):
        h = C.lowpoly_sphere(name, loc, radii)
        parent_to_bone(h, arm, bone, Vector(loc))
        made.append(h)

    hit("hit_head", "head", HEAD_C + Vector((0, 0.02, 0)), (0.115, 0.095, 0.10))
    for s, side in ((1, "L"), (-1, "R")):
        c, f = hp(s * 0.070, 0.362, 0.0)
        hit("hit_cheek_" + side, "head", c, (0.028, 0.024, 0.02))
        hit("hit_hand_" + side, "hand_" + side, joints[side]["hand"], (0.038, 0.038, 0.034))
        hit("hit_foot_" + side, "foot_" + side, joints[side]["an"] + Vector((0, -0.004, 0.022)),
            (0.034, 0.032, 0.046))
    hit("hit_chest", "chest", D((0, 0.275, 0.02)), (0.085, 0.04, 0.06))
    hit("hit_belly", "spine", D((0, 0.195, 0.025)), (0.08, 0.045, 0.055))
    return made


def add_idle_clip(arm):
    """idle: 3 s breathing loop (body only, no face morphs), first == last key."""
    sc = bpy.context.scene
    pb = arm.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"
    frames = [0, 45, 90]

    def k(bone, path, values):
        b = pb[bone]
        for fr, v in zip(frames, values):
            setattr(b, path, v)
            b.keyframe_insert(path, frame=fr)
        setattr(b, path, values[0])

    one = (1, 1, 1)
    k("chest", "scale", [one, (1.035, 1.0, 1.045), one])
    k("spine", "scale", [one, (1.025, 1.0, 1.04), one])
    k("hips", "location", [(0, 0, 0), (0, 0.0015, 0), (0, 0, 0)])
    k("head", "rotation_euler", [(0, 0, 0), (math.radians(-2.5), 0, 0), (0, 0, 0)])
    for side, s in (("L", 1), ("R", -1)):
        k("upperarm_" + side, "rotation_euler", [(0, 0, 0), (math.radians(4), 0, math.radians(-3 * s)), (0, 0, 0)])
        k("forearm_" + side, "rotation_euler", [(0, 0, 0), (math.radians(5), 0, 0), (0, 0, 0)])
        k("thigh_" + side, "rotation_euler", [(0, 0, 0), (math.radians(2), 0, 0), (0, 0, 0)])
    act = arm.animation_data.action
    act.name = "idle"
    for fc in C.action_fcurves(act):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "AUTO"
    ad = arm.animation_data
    tr = ad.nla_tracks.new()
    tr.name = "idle"
    st = tr.strips.new("idle", 0, act)
    st.name = "idle"
    ad.action = None
    for b in pb:
        b.location, b.rotation_euler, b.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    sc.frame_start, sc.frame_end = 0, 90
    sc.frame_set(0)
    return ["idle"]


def main():
    paths, previews = C.parse_args()
    sc = C.reset_scene()
    img = C.palette_image(paths["src"])
    mat = C.palette_material("baby_atlas", img)

    mb = C.MeshBuilder()
    parts, joints = build_geometry(mb)
    B = bone_layout(joints)

    # recentre: origin = middle of body length, lowest point at z = 0
    ys = [v[1] for v in mb.verts]
    zs = [v[2] for v in mb.verts]
    shift = Vector((0, -(min(ys) + max(ys)) / 2, -min(zs)))
    mb.verts = [tuple(Vector(v) + shift) for v in mb.verts]
    for p in parts.values():
        for key in ("center", "a", "b", "eye"):
            if key in p:
                p[key] = p[key] + shift
    global HEAD_C, TORSO_C
    HEAD_C = HEAD_C + shift
    TORSO_C = TORSO_C + shift
    for side in joints:
        for kk, v in list(joints[side].items()):
            if kk != "d":
                joints[side][kk] = v + shift
    B = {n: (h + shift, t + shift, par, d) for n, (h, t, par, d) in B.items()}
    B["root"] = (Vector((0, 0, 0)), Vector((0, 0, 0.05)), None, False)
    length = max(ys) - min(ys)

    body = mb.build(NAME + "_body", mat)
    arm = make_armature(B)
    skin_weights(body, parts, B)
    body.parent = arm
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    morphs = add_shape_keys(body, parts)
    # TORSO_R z used for belly empty -> account for shift
    extras = add_empties_and_hits(arm, B, {k: v for k, v in parts.items()}, joints, shift)
    clips = add_idle_clip(arm)
    arm["asset"] = NAME
    body["skin"] = "baby"

    # ---- stats + budget asserts (ART_3D §3, §4, §5)
    tris, verts = C.tri_count(body)
    deform = [b for b in arm.data.bones if b.use_deform]
    max_infl = max(sum(1 for g in v.groups if g.weight > 0) for v in body.data.vertices)
    hits = [o for o in extras if o.name.startswith("hit_")]
    hit_tris = {o.name: C.tri_count(o)[0] for o in hits}
    empties = [o.name for o in extras if o.type == "EMPTY"]
    n_mats = len(body.data.materials)
    assert tris <= 12000, tris
    assert verts <= 65535, verts
    assert n_mats <= 3, n_mats
    assert len(arm.data.bones) <= 40, len(arm.data.bones)
    assert max_infl <= 4, max_infl
    assert len(morphs) <= 24
    assert all(t <= 64 for t in hit_tris.values()), hit_tris
    req_bones = ["root", "hips", "spine", "chest", "neck", "head", "jaw", "eye_L", "eye_R"] + [
        b + "_" + s for s in "LR" for b in ("shoulder", "upperarm", "forearm", "hand", "finger", "thumb",
                                               "thigh", "shin", "foot")]
    missing = [b for b in req_bones if b not in arm.data.bones]
    assert not missing, missing
    req_empties = ["mouth", "hand_L_grip", "hand_R_grip", "head_top", "belly_center"]
    assert all(e in empties for e in req_empties)
    req_hits = ["hit_head", "hit_cheek_L", "hit_cheek_R", "hit_chest", "hit_belly", "hit_hand_L",
                "hit_hand_R", "hit_foot_L", "hit_foot_R"]
    assert sorted(req_hits) == sorted(hit_tris)
    assert abs(length - 0.50) < 0.02, length
    # placement targets, checked on the re-imported glb (world space, Blender Z-up, rest pose):
    # each hit_* / empty must sit on the body part it stands for (bone head/tail midpoint or
    # the mesh part it covers). The pre-fix export missed these by ~0.28 m.
    mid = lambda bn: (B[bn][0] + B[bn][1]) / 2
    targets = [
        ("hit_head", mid("head"), 0.03), ("hit_chest", mid("chest"), 0.03),
        ("hit_belly", mid("spine"), 0.05),
        ("mouth", parts["mouth"]["center"], 0.01),
        ("belly_center", parts["torso"]["center"] + Vector((0, 0, TORSO_R[2])), 0.015),
    ]
    for side in "LR":
        targets += [("hit_cheek_" + side, parts["cheek_" + side]["center"], 0.01),
                    ("hit_hand_" + side, mid("hand_" + side), 0.01),
                    ("hit_foot_" + side, mid("foot_" + side), 0.01)]
    assert sorted(t[0] for t in targets if t[0].startswith("hit_")) == sorted(req_hits)
    # and every exported hit_* / empty must land where it was authored (export round-trip, 1 mm)
    bpy.context.view_layer.update()
    targets += [(o.name, o.matrix_world.translation.copy(), 0.001) for o in extras]

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = C.export_glb(os.path.join(paths["build"], NAME + ".glb"))
    g = C.glb_stats(glb)
    assert g["morphs"] == sorted(morphs), g["morphs"]
    assert g["clips"] == clips, g["clips"]
    for n in req_bones + req_empties + req_hits:
        assert n in g["nodes"], "missing node in glb: " + n
    C.report(NAME, [
        ("length (m)", "%.3f" % length),
        ("body vertices", verts), ("body triangles", tris),
        ("hit_* triangles", "%d total, max %d each" % (sum(hit_tris.values()), max(hit_tris.values()))),
        ("materials", n_mats), ("bones (deform)", "%d (%d)" % (len(arm.data.bones), len(deform))),
        ("max influences/vert", max_infl), ("morphs", ", ".join(morphs)), ("clips", ", ".join(clips)),
        ("empties", ", ".join(empties)), ("glb bytes", g["bytes"]), ("glb triangles", g["tris"]),
        ("glb joints", g["joints"]), ("glb materials", g["materials"]), ("glb extensions", g["extensions"]),
    ])
    if previews:
        render_previews(sc, arm, body, paths["previews"])
    rows = C.check_glb_points(glb, targets)
    C.report(NAME + " glb collider/empty check", rows)


def render_previews(sc, arm, body, out):
    C.setup_world(sc)
    C.add_sun("key", (-0.35, -0.55, 1.0), 3.3)
    C.apply_toon_preview([body])
    keys = body.data.shape_keys.key_blocks
    cen = Vector((0, 0.0, 0.07))
    f = lambda n: os.path.join(out, "%s_%s.png" % (NAME, n))
    # front = looking at the face (from above, head at the top of the image)
    cam = C.add_camera("prev_front", (0, 0.0, 1.5), (0, 0.0, 0), ortho_scale=0.58)
    cam.rotation_euler = (0, 0, 0)
    C.render_still(sc, cam, f("front"), 720, 720)
    cam = C.add_camera("prev_side", (1.5, 0.0, 0.08), (0, 0.0, 0.08), ortho_scale=0.58)
    C.render_still(sc, cam, f("side"), 720, 720)
    cam = C.add_camera("prev_34", (0.55, -0.75, 0.75), (0, 0.02, 0.06), lens=55)
    C.render_still(sc, cam, f("34"), 720, 720)
    # one image per morph (face close-up) + neutral
    fc = C.add_camera("prev_face", (0, 0.14, 1.2), (0, 0.14, 0), ortho_scale=0.26)
    fc.rotation_euler = (0, 0, 0)
    for name in ["neutral"] + [k.name for k in keys[1:]]:
        for k in keys[1:]:
            k.value = 1.0 if k.name == name else 0.0
        C.render_still(sc, fc, f("morph_" + name), 512, 512)
    for k in keys[1:]:
        k.value = 0.0
    # turntable: 6 s orbit at 30 fps, idle clip looping underneath
    for tr in arm.animation_data.nla_tracks:
        for st in tr.strips:
            st.repeat = 2.0
    C.render_turntable(sc, (0, 0, 0.06), 0.95, 0.55, os.path.join(out, NAME + "_turntable.mp4"),
                       size=480, lens=50)


main()
