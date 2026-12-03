"""A5.PF review: the Tripo baby GLB posed in its real room (anchor_baby, scale 0.86 like
src/config/character.ts seatScale) and rendered from the room's cam_main, to check that the tray slaps
and water splashes read from the game camera.

  flatpak run org.blender.Blender -b --factory-startup -P tripo_posefix_room.py -- \
      --baby <boy-v1-tex.glb> --room <room_kitchen.glb> --out <png> --shots clip:frame,clip:frame,...
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

SEAT_SCALE = 0.86
T_W, T_H = 360, 640


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k: a[a.index(k) + 1]
    shots = [(s.split(":")[0], int(s.split(":")[1])) for s in opt("--shots").split(",")]
    out = opt("--out")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=opt("--room"))
    cam = bpy.data.objects["cam_main"]
    anchor = bpy.data.objects["anchor_baby"].matrix_world.translation.copy()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=opt("--baby"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.parent is None:
            o.matrix_world = Matrix.Translation(anchor) @ Matrix.Scale(SEAT_SCALE, 4) @ o.matrix_world
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = T_W, T_H
    sc.view_settings.view_transform = "Standard"
    sc.eevee.taa_render_samples = 16
    w = bpy.data.worlds.new("bg")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.9, 0.92, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w
    ld = bpy.data.lights.new("key", "SUN")
    ld.energy = 3.0
    ob = bpy.data.objects.new("key", ld)
    ob.rotation_euler = (math.radians(40), 0, math.radians(20))
    sc.collection.objects.link(ob)
    water = bpy.data.objects.get("tub_water")
    if water:  # translucent water like the game (screens.ts water opacity 0.55)
        m = bpy.data.materials.new("water")
        m.use_nodes = True
        bs = m.node_tree.nodes["Principled BSDF"]
        bs.inputs[0].default_value = (0.72, 0.88, 1.0, 1)
        bs.inputs["Alpha"].default_value = 0.55
        m.surface_render_method = "BLENDED"
        water.data.materials.clear()
        water.data.materials.append(m)
    ad = arm.animation_data or arm.animation_data_create()
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    tiles = []
    for clip, f in shots:
        act = next(a for a in bpy.data.actions if a.name == clip or a.name.startswith(clip + "_"))
        ad.action = act
        if hasattr(ad, "action_slot") and act.slots:
            ad.action_slot = act.slots[0]
        sc.frame_set(int(act.frame_range[0]) + f)
        p = os.path.join(os.path.dirname(out), "_room_%s_%03d.png" % (clip, f))
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        tiles.append(p)
    big = np.ones((T_H, T_W * len(tiles), 4), dtype=np.float32)
    for k, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        big[:, k * T_W:(k + 1) * T_W] = np.array(img.pixels[:], dtype=np.float32).reshape(T_H, T_W, 4)
        bpy.data.images.remove(img)
        os.remove(p)
    im = bpy.data.images.new("sheet", T_W * len(tiles), T_H, alpha=True)
    im.pixels[:] = big.ravel()
    im.filepath_raw = out
    im.file_format = "PNG"
    im.save()


if __name__ == "__main__":
    main()
