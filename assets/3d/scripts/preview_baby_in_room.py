"""A3.0 review: newborn boy inside the bedroom, seen through cam_main (ART_3D §12).

Run after build_char_baby_boy_newborn.py and build_room_bedroom.py:
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/preview_baby_in_room.py -- --out <repo root>

Loads assets/3d/src/room_bedroom.blend, appends char_baby_boy_newborn.blend, puts the baby
origin on anchor_baby and renders through cam_main at 720x1280, 390x844 and 360x640, plus a
copy with the HUD (0-13 %) and tray/nav (78-100 %) bands tinted for the layout check (§8).
Writes nothing but PNGs into assets/previews/3d/.
"""
import os
import sys

sys.dont_write_bytecode = True  # keep __pycache__ out of the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402

import bl_common as C  # noqa: E402

BABY, ROOM = "char_baby_boy_newborn", "room_bedroom"


def main():
    paths, _ = C.parse_args()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(paths["src"], ROOM + ".blend"))
    sc = bpy.context.scene
    with bpy.data.libraries.load(os.path.join(paths["src"], BABY + ".blend"), link=False) as (src, dst):
        dst.objects = list(src.objects)
    for ob in dst.objects:
        sc.collection.objects.link(ob)
    rig = bpy.data.objects[BABY]
    anchor = bpy.data.objects["anchor_baby"]
    rig.matrix_world = anchor.matrix_world.copy()
    for k in bpy.data.objects[BABY + "_body"].data.shape_keys.key_blocks[1:]:
        k.value = 1.0 if k.name == "smile" else 0.0
    cam = bpy.data.objects["cam_main"]
    C.setup_world(sc, ambient=0.3)
    C.add_sun("key", (-0.45, -0.8, 1.0), 3.0)
    meshes = [o for o in sc.objects if o.type == "MESH"]
    C.apply_toon_preview([o for o in meshes if o.parent is None or o.parent.type != "ARMATURE"
                          or o.name == BABY + "_body"], outline_scale=1.0)
    out = paths["previews"]
    for w, h in ((720, 1280), (390, 844), (360, 640)):
        C.render_still(sc, cam, os.path.join(out, "%s_in_%s_%dx%d.png" % (BABY, ROOM, w, h)), w, h, samples=24)
    # HUD / tray band overlay (review aid only)
    img = bpy.data.images.load(os.path.join(out, "%s_in_%s_720x1280.png" % (BABY, ROOM)))
    W, H = img.size
    px = list(img.pixels[:])
    for y in range(H):
        t = 1.0 - (y + 0.5) / H  # 0 at the top of the frame
        if t < 0.13 or t > 0.78:
            for x in range(W):
                o = (y * W + x) * 4
                px[o] = px[o] * 0.55 + 0.45 * 0.49
                px[o + 1] = px[o + 1] * 0.55 + 0.45 * 0.42
                px[o + 2] = px[o + 2] * 0.55 + 0.45 * 0.69
    img.pixels[:] = px
    img.filepath_raw = os.path.join(out, "%s_in_%s_720x1280_hud_bands.png" % (BABY, ROOM))
    img.file_format = "PNG"
    img.save()
    print("PREVIEW", img.filepath_raw)


main()
