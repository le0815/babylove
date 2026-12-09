"""Motion review 3 (ART): baked game-evaluated clips in their real rooms, orbiting 3D cameras.
flock /tmp/babylove-blender.lock flatpak run org.blender.Blender -b --factory-startup -P render_review.py -- \
   --bake <bake_x.glb> --rooms <assets/3d/build> --out <dir> --items name:pose,... [--engine WORKBENCH|EEVEE] [--res 256] [--sheet 1] [--orbit 1] [--times 8]
Writes <out>/frames/<name>/ (tiles + orbit frames). Assembly is done by ffmpeg afterwards.
"""
import math, os, sys, time
import bpy
from mathutils import Matrix, Vector

SCALE = 0.86
VIEW = {"stand": ("room_bedroom", "anchor_stand"), "seat": ("room_kitchen", "anchor_baby"),
        "tub": ("room_bathroom", "anchor_baby"), "lie": ("room_bathroom", "anchor_changing"), "bed": ("room_sleep", "anchor_bed")}
# (label, azimuth deg from the baby's front (+Y in Blender = glTF +Z... set below), elevation deg)
VIEWS = [("front", 0, 8), ("back", 180, 8), ("left", 90, 8), ("right", -90, 8), ("34_top", 40, 40), ("34_low", -40, -12), ("top", 0, 85)]


def setup(rooms, pose, bake, engine, res):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30  # before import: the glTF importer converts seconds to frames at the scene rate
    room, anc = VIEW[pose]
    bpy.ops.import_scene.gltf(filepath=os.path.join(rooms, room + ".glb"))
    for o in bpy.data.objects:
        if o.name.startswith("hit_") or o.name.startswith("cam_") or o.name == "tub_water" or o.type == "LIGHT":
            o.hide_render = True
    for m in bpy.data.materials:
        m.use_backface_culling = True
    anchor = bpy.data.objects[anc].matrix_world.translation.copy()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=bake)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.parent is None:
            o.matrix_world = Matrix.Translation(anchor) @ Matrix.Scale(SCALE, 4) @ o.matrix_world
    for a in bpy.data.actions:
        a.use_fake_user = True
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.fps = 30
    sc.view_settings.view_transform = "Standard"
    if engine == "EEVEE":
        sc.render.engine = "BLENDER_EEVEE"
        sc.eevee.taa_render_samples = 4
        w = bpy.data.worlds.new("bg"); w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.9, 0.92, 1)
        sc.world = w
        ld = bpy.data.lights.new("key", "SUN"); ld.energy = 3.0
        ob = bpy.data.objects.new("key", ld); ob.rotation_euler = (math.radians(40), 0, math.radians(20)); sc.collection.objects.link(ob)
    else:
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light = "STUDIO"; sh.color_type = "TEXTURE"; sh.show_backface_culling = True
        sh.show_cavity = False; sh.show_shadows = False
        sc.display.render_aa = os.environ.get("REV_AA", "FXAA")
        w = bpy.data.worlds.new("bg"); w.color = (0.55, 0.55, 0.58); sc.world = w
    sc.render.use_stamp = True
    for k in dir(sc.render):
        if k.startswith("use_stamp_") and k not in ("use_stamp_note", "use_stamp_labels"):
            try: setattr(sc.render, k, False)
            except Exception: pass
    sc.render.use_stamp_note = True
    sc.render.use_stamp_labels = False
    sc.render.stamp_font_size = max(10, res // 18)
    sc.render.stamp_background = (0, 0, 0, 0.6)
    cam_data = bpy.data.cameras.new("rev"); cam_data.lens = 50; cam_data.clip_start = 0.02
    cam = bpy.data.objects.new("rev", cam_data); sc.collection.objects.link(cam); sc.camera = cam
    ad = arm.animation_data or arm.animation_data_create()
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    return sc, arm, ad, cam, anchor


def center_of(arm):
    pb = arm.pose.bones
    pts = [arm.matrix_world @ pb[n].head for n in ("Pelvis", "Spine02", "Head") if n in pb]
    c = sum(pts, Vector()) / len(pts)
    head = arm.matrix_world @ pb["Head"].head
    pel = arm.matrix_world @ pb["Pelvis"].head
    return c, head, pel


def place(cam, target, az, el, dist):
    # Baby front = glTF +Z = Blender -Y.
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = target + d * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    out = opt("--out"); res = int(opt("--res", "256")); engine = opt("--engine", "WORKBENCH")
    ntimes = int(opt("--times", "8")); ostep = int(opt("--ostep", "2")); do_sheet = opt("--sheet", "1") == "1"; do_orbit = opt("--orbit", "1") == "1"
    if opt("--spikes"):
        spikes(opt, out, res, engine)
        return
    items = [tuple(s.split(":")) for s in opt("--items").split(",")]
    cur = None
    for name, pose in items:
        t0 = time.time()
        if pose != cur:
            sc, arm, ad, cam, anchor = setup(opt("--rooms"), pose, opt("--bake"), engine, res)
            cur = pose
        act = bpy.data.actions.get(name) or next(x for x in bpy.data.actions if x.name.startswith(name))
        ad.action = act
        if hasattr(ad, "action_slot") and act.slots:
            ad.action_slot = act.slots[0]
        f0, f1 = [int(round(v)) for v in act.frame_range]
        sc.frame_start, sc.frame_end = f0, f1
        sc.frame_set(f0)
        bpy.context.view_layer.update()
        c, head, pel = center_of(arm)
        dist = 0.95 if pose in ("stand",) else 0.85
        d = os.path.join(out, "frames", name.replace("@", "_at_"))
        os.makedirs(d, exist_ok=True)
        t_r = time.time()
        if do_sheet:
            k = 0
            for (vl, az, el) in VIEWS:
                for i in range(ntimes):
                    f = f0 + round((f1 - f0) * i / (ntimes - 1))
                    sc.frame_set(f)
                    place(cam, c, az, el, dist)
                    sc.render.stamp_note_text = "%s t=%.2fs" % (vl, (f - f0) / 30.0)
                    sc.render.filepath = os.path.join(d, "s_%03d.png" % k); k += 1
                    bpy.ops.render.render(write_still=True)
        if do_orbit:
            n = f1 - f0 + 1
            for j, f in enumerate(range(f0, f1 + 1, ostep)):
                sc.frame_set(f)
                place(cam, c, 360.0 * (f - f0) / n, 18, dist)
                sc.render.stamp_note_text = "%s  t=%.2fs" % (name, (f - f0) / 30.0)
                sc.render.filepath = os.path.join(d, "o_%04d.png" % j)
                bpy.ops.render.render(write_still=True)
        print("TIMING setup %.1fs renders %.1fs" % (t_r - t0, time.time() - t_r), name, flush=True)
        print("DONE", name, f0, f1, "%.1fs" % (time.time() - t0), flush=True)


def spikes(opt, out, res, engine):
    """--spikes name:pose:t0:az:el;...  12 consecutive 30 fps frames from t0, fixed camera."""
    cur = None
    for spec in opt("--spikes").split(";"):
        name, pose, t0, az, el = spec.split(":")
        if pose != cur:
            sc, arm, ad, cam, anchor = setup(opt("--rooms"), pose, opt("--bake"), engine, res)
            cur = pose
        act = bpy.data.actions.get(name) or next(x for x in bpy.data.actions if x.name.startswith(name))
        ad.action = act
        if hasattr(ad, "action_slot") and act.slots:
            ad.action_slot = act.slots[0]
        f0 = int(round(act.frame_range[0]))
        sc.frame_set(f0); bpy.context.view_layer.update()
        c, head, pel = center_of(arm)
        d = os.path.join(out, "spikes", name.replace("@", "_at_") + "_" + t0)
        os.makedirs(d, exist_ok=True)
        fs = f0 + int(round(float(t0) * 30))
        for j in range(12):
            sc.frame_set(fs + j)
            place(cam, c, float(az), float(el), 0.75)
            sc.render.stamp_note_text = "%s t=%.3fs" % (name, (fs + j - f0) / 30.0)
            sc.render.filepath = os.path.join(d, "k_%02d.png" % j)
            bpy.ops.render.render(write_still=True)
        print("SPIKE", name, t0, flush=True)


if __name__ == "__main__":
    main()
