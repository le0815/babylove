"""A4.G4-C review: the Meshy-all clips on the game baby in their real rooms, through the game cameras
(screens.ts: home = room_bedroom cam_stand anchor_stand, seat = room_kitchen cam_main anchor_baby,
tub = room_bathroom cam_main anchor_baby, lie = room_bathroom cam_changing anchor_changing; scale 0.86).
One PNG per clip: N frames side by side, 360x640 each.

  flock /tmp/claude-1000/blender.lock flatpak run org.blender.Blender -b --factory-startup -P meshy_room_review.py -- \
      --baby <boy-v1-tex.glb> --anim <animation GLB> --rooms <assets/3d/build> --out <dir> --clips name:pose,... [--n 5]
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

SCALE = 0.86
T_W, T_H = 360, 640
VIEW = {"stand": ("room_bedroom", "cam_stand", "anchor_stand"), "seat": ("room_kitchen", "cam_main", "anchor_baby"),
        "tub": ("room_bathroom", "cam_main", "anchor_baby"), "lie": ("room_bathroom", "cam_changing", "anchor_changing")}


def setup(rooms, pose, baby, anim):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    room, camn, anc = VIEW[pose]
    bpy.ops.import_scene.gltf(filepath=os.path.join(rooms, room + ".glb"))
    for o in bpy.data.objects:
        if o.name.startswith("hit_"):
            o.hide_render = True
    cam = bpy.data.objects[camn]
    anchor = bpy.data.objects[anc].matrix_world.translation.copy()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=baby)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.parent is None:
            o.matrix_world = Matrix.Translation(anchor) @ Matrix.Scale(SCALE, 4) @ o.matrix_world
    acts = set(bpy.data.actions)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=anim)
    for a in bpy.data.actions:
        if a not in acts:
            a.use_fake_user = True
    for o in [o for o in bpy.data.objects if o not in before]:
        bpy.data.objects.remove(o, do_unlink=True)
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = T_W, T_H
    sc.view_settings.view_transform = "Standard"
    sc.eevee.taa_render_samples = 8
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
    if water:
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
    return sc, arm, ad


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    out = opt("--out")
    n = int(opt("--n", "5"))
    os.makedirs(out, exist_ok=True)
    clips = [tuple(s.split(":")) for s in opt("--clips").split(",")]
    cur = None
    for k, (clip, pose) in enumerate(clips):
        if pose != cur:
            sc, arm, ad = setup(opt("--rooms"), pose, opt("--baby"), opt("--anim"))
            cur = pose
        act = next(x for x in bpy.data.actions if x.name == clip or x.name.startswith(clip + "_"))
        ad.action = act
        if hasattr(ad, "action_slot") and act.slots:
            ad.action_slot = act.slots[0]
        f0, f1 = [int(v) for v in act.frame_range]
        tiles = []
        for i in range(n):
            f = f0 + round((f1 - f0) * i / (n - 1))
            sc.frame_set(f)
            p = os.path.join(out, "_t_%s_%d.png" % (clip, i))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tiles.append(p)
        big = np.ones((T_H, T_W * n, 4), dtype=np.float32)
        for i, p in enumerate(tiles):
            img = bpy.data.images.load(p)
            big[:, i * T_W:(i + 1) * T_W] = np.array(img.pixels[:], dtype=np.float32).reshape(T_H, T_W, 4)
            bpy.data.images.remove(img)
            os.remove(p)
        im = bpy.data.images.new("sheet", T_W * n, T_H, alpha=True)
        im.pixels[:] = big.ravel()
        im.filepath_raw = os.path.join(out, "%02d_%s.png" % (k, clip))
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        print("SHEET", clip, f0, f1, flush=True)


if __name__ == "__main__":
    main()
