"""A3.0b review: newborn boy seated in the bouncer, seen through cam_main (ART_3D §12).

Run after build_char_baby_boy_newborn.py and build_room_bedroom.py:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/preview_baby_in_room.py -- --out <repo root>

Loads assets/3d/src/room_bedroom.blend, appends char_baby_boy_newborn.blend, puts the baby
origin on anchor_baby in pose_bouncer (smiling) and renders through cam_main at 720x1280,
390x844 and 360x640, plus a 720x1280 copy with the HUD (0-13 %) and tray/nav (78-100 %)
bands tinted; then the sleeping baby (pose_bassinet, eyes_closed) on anchor_bassinet through
cam_sleep. The room is drawn unlit (base x baked LIGHT, as in game), the baby soft-lit with a
fake contact shadow. Asserts the framing: baby 40-50 % of the frame height, centre 48-60 %
from the top, inside the free band. Writes nothing but PNGs into assets/previews/3d/.
"""
import os
import sys

sys.dont_write_bytecode = True  # keep __pycache__ out of the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

import bl_common as C  # noqa: E402

BABY, ROOM = "char_baby_boy_newborn", "room_bedroom"


def baby_frame(sc, cam, body):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mw = body.matrix_world
    ys, xs = [], []
    for v in me.vertices:
        p = world_to_camera_view(sc, cam, mw @ v.co)
        ys.append(1 - p.y)
        xs.append(p.x)
    ev.to_mesh_clear()
    return min(ys), max(ys), min(xs), max(xs)


def main():
    paths, _ = C.parse_args()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(paths["src"], ROOM + ".blend"))
    sc = bpy.context.scene
    with bpy.data.libraries.load(os.path.join(paths["src"], BABY + ".blend"), link=False) as (src, dst):
        dst.objects = list(src.objects)
    for ob in dst.objects:
        sc.collection.objects.link(ob)
    rig = bpy.data.objects[BABY]
    body = bpy.data.objects[BABY + "_body"]
    eyes = [bpy.data.objects[BABY + "_eye_" + s] for s in "LR"]
    keys = body.data.shape_keys.key_blocks

    def face(**w):
        for k in keys[1:]:
            k.value = w.get(k.name, 0.0)

    def pose(anchor, clip, frame=0):
        rig.matrix_world = bpy.data.objects[anchor].matrix_world.copy()
        rig.animation_data.action = bpy.data.actions[clip]
        sc.frame_set(frame)
        bpy.context.view_layer.update()

    room_meshes = [o for o in sc.objects if o.type == "MESH" and o.parent is None or
                   (o.type == "MESH" and o.parent and o.parent.type != "ARMATURE")]
    C.apply_unlit_preview([o for o in room_meshes if not o.name.startswith(BABY)])
    C.apply_soft_preview([body] + eyes)
    C.soft_world(sc, ambient=0.55)
    C.soft_character_lights()
    # as in game: no realtime cast shadows (the blob shadow stands in); no EEVEE ray tracing
    sc.eevee.use_raytracing = False
    for o in sc.objects:
        if o.type == "LIGHT":
            o.data.use_shadow = False
    out = paths["previews"]
    f = lambda n: os.path.join(out, "%s_in_%s_%s.png" % (BABY, ROOM, n))

    # ---- awake, in the bouncer
    pose("anchor_baby", "pose_bouncer")
    face(smile=0.7)
    a = bpy.data.objects["anchor_baby"].matrix_world.translation
    shadow = C.blob_shadow("contact_shadow", a + Vector((0, 0.03, 0.004)), (0.13, 0.17), strength=0.42)
    cam = bpy.data.objects["cam_main"]
    top, bot, left, right = baby_frame(sc, cam, body)
    h, cy = bot - top, (top + bot) / 2
    print("FRAMING baby top %.3f bottom %.3f height %.3f centre %.3f x %.3f-%.3f" % (top, bot, h, cy, left, right))
    for w, hh in ((720, 1280), (390, 844), (360, 640)):
        C.render_still(sc, cam, f("%dx%d" % (w, hh)), w, hh, samples=24)
    img = bpy.data.images.load(f("720x1280"))
    W, Hh = img.size
    px = np.array(img.pixels[:]).reshape(Hh, W, 4)
    t = 1.0 - (np.arange(Hh) + 0.5) / Hh  # 0 at the top of the frame
    band = (t < 0.13) | (t > 0.78)
    px[band, :, :3] = px[band, :, :3] * 0.55 + 0.45 * np.array([0.49, 0.42, 0.69])
    for edge in (0.13, 0.78):  # thin guide lines
        r = int(round((1 - edge) * Hh))
        px[max(r - 1, 0):r + 1, :, :3] = (0.36, 0.28, 0.55)
    img.pixels.foreach_set(px.astype(np.float32).ravel())
    img.filepath_raw = f("720x1280_hud_bands")
    img.file_format = "PNG"
    img.save()
    print("PREVIEW", img.filepath_raw)
    # ---- asleep, in the bassinet
    bpy.data.objects.remove(shadow)
    pose("anchor_bassinet", "pose_bassinet")
    face(eyes_closed=1.0, smile=0.2)
    b = bpy.data.objects["anchor_bassinet"].matrix_world.translation
    C.blob_shadow("contact_shadow_bed", b + Vector((0, 0.04, 0.002)), (0.17, 0.27), strength=0.35)
    C.render_still(sc, bpy.data.objects["cam_sleep"], f("sleep_720x1280"), 720, 1280, samples=24)
    assert 0.40 <= h <= 0.50, "baby height %.3f of the frame (want ~0.45)" % h
    assert 0.48 <= cy <= 0.60, "baby centre %.3f from the top (want a little below the middle)" % cy
    assert top > 0.13 and bot < 0.80, "baby reaches into the HUD bands (%.3f-%.3f)" % (top, bot)


main()
