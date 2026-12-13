"""A4.P2: closed-eye texture for sleep (expression by texture swap, owner's decision).

From the baby's own 2048 texture (same UVs): every texel of the face front is given its 3D rest
position (UV triangles rasterised), so the paint is defined on the surface, not on the UV
islands (the eyes are split over several islands). Per eye (mirrored centre / size, so both are
the same):
  1. cover  ellipse a little larger than the open eye (sclera, iris, outline); the fill colour is
            an inverse-distance blend of the skin texels in a ring around it (brow / dark / white
            texels left out), feathered into the original over FEATHER of the radius
  2. lid    a thin anti-aliased lash line curving down (U), tapering at both ends, in the brow
            colour darkened by LINE_DARK
Texels outside the triangles next to painted ones get the same change (GUTTER px) so mipmaps
and bilinear filtering do not show the old eye along island seams.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_eyes_closed.py -- --in <boy-v1-tex.glb> \
      --out <boy-v1-tex_eyes_closed.png> [--review <dir>] [--face-dz 0] [--face-dy 0]
--review renders face close-ups (front, 3/4 both sides, 3x) with the new texture next to the
original, and the sleep_idle pose seen from above (if the GLB has the clip).
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

EYE_BOX = dict(x=(0.012, 0.085), z=(0.322, 0.386), y_max=-0.045)  # rest pose, m (boy-v1)
# A7.G: --face-dz shifts every face height above (eyes, brows, mouth, review cameras) for another baby
# whose face sits higher (+) or lower (-) than boy-v1 at the same 0.5 m height (girl-v1: -0.005, see tripo_prepare.sh).
FACE_DZ = 0.0
FACE_DY = 0.0  # --face-dy: the same for depth (+ = the face sits further back than boy-v1's)
PAD_X, PAD_Z = 1.16, 1.28      # cover ellipse / open-eye extent
FEATHER = 0.30                 # feather band, fraction of the cover radius
RING = (1.38, 1.95)            # skin sample ring, in cover radii
IDW_POW = 2.0
# The eye is a socket with an eyeball bulge (geometry); a closed lid is drawn the way the
# geometry already reads: the lash line runs along the lower edge of the bulge (where the lower
# crease is), curving down, and the bulge above it is the lid (a touch rosier, a soft shadow
# toward the lashes).
LINE_DROP = 0.80               # lash line middle, below the eye centre (x eye half height)
LINE_CURVE = 0.46              # rise at the ends (x eye half height at |u| = 1)
LINE_U = 0.93                  # half length (x eye half width)
LINE_W = 0.0018                # line width at the middle, m
LINE_AA = 0.0008               # anti-aliasing ramp, m (about 2 texels)
LINE_DARK = 0.58
LID_TINT = (0.975, 0.945, 0.945)   # multiply on the lid (above the line, inside the bulge)
LID_SHADOW = 0.06              # extra darkening just above the lashes
GUTTER = 64


def lum(c):
    return c[..., :3].mean(-1)


def sat(c):
    return c[..., :3].max(-1) - c[..., :3].min(-1)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def raster(me, Wd, Ht, sel):
    co = np.array([v.co for v in me.vertices])
    uvl = np.array([d.uv for d in me.uv_layers.active.data])
    tv = np.array([t.vertices[:] for t in me.loop_triangles])
    tl = np.array([t.loops[:] for t in me.loop_triangles])
    P = np.full((Ht, Wd, 3), np.nan, np.float32)
    cen = co[tv].mean(1)
    for t in np.nonzero(sel(cen))[0]:
        uv = uvl[tl[t]] * [Wd, Ht]
        X = co[tv[t]]
        x0, y0 = np.floor(uv.min(0)).astype(int)
        x1, y1 = np.ceil(uv.max(0)).astype(int)
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a, b, c = uv
        v0, v1 = b - a, c - a
        d = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(d) < 1e-12:
            continue
        wx, wy = xs - a[0], ys - a[1]
        l1 = (wx * v1[1] - v1[0] * wy) / d
        l2 = (v0[0] * wy - wx * v0[1]) / d
        l0 = 1 - l1 - l2
        m = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        pts = l0[..., None] * X[0] + l1[..., None] * X[1] + l2[..., None] * X[2]
        yy, xx = (ys[m] - 0.5).astype(int), (xs[m] - 0.5).astype(int)
        ok = (yy >= 0) & (yy < Ht) & (xx >= 0) & (xx < Wd)
        P[yy[ok], xx[ok]] = pts[m][ok]
    return P


def measure_eyes(px, P):
    has = ~np.isnan(P[..., 0])
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    box = has & (np.abs(x) > EYE_BOX["x"][0]) & (np.abs(x) < EYE_BOX["x"][1]) & (z > EYE_BOX["z"][0] + FACE_DZ) \
        & (z < EYE_BOX["z"][1] + FACE_DZ) & (y < EYE_BOX["y_max"] + FACE_DY)
    eye = box & ((lum(px) < 0.38) | ((lum(px) > 0.84) & (sat(px) < 0.14)))
    out = {}
    for s, sg in (("L", 1), ("R", -1)):
        m = eye & (x * sg > 0)
        ax, az = np.abs(x[m]), z[m]
        x0, x1 = np.percentile(ax, [0.5, 99.5])
        z0, z1 = np.percentile(az, [0.5, 99.5])
        out[s] = dict(cx=(x0 + x1) / 2, cz=(z0 + z1) / 2, rx=(x1 - x0) / 2, rz=(z1 - z0) / 2, n=int(m.sum()))
    sym = {k: (out["L"][k] + out["R"][k]) / 2 for k in ("cx", "cz")}
    sym.update({k: max(out["L"][k], out["R"][k]) for k in ("rx", "rz")})
    brow = has & (z > 0.386 + FACE_DZ) & (z < 0.415 + FACE_DZ) & (np.abs(x) < 0.085) & (sat(px) > 0.3) & (lum(px) < 0.65) & (y < -0.03 + FACE_DY)
    return out, sym, np.median(px[brow][:, :3], 0), int(brow.sum())


def paint(px, P, E, brow_col):
    has = ~np.isnan(P[..., 0])
    ax, z = np.abs(P[..., 0]), P[..., 2]
    Rx, Rz = E["rx"] * PAD_X, E["rz"] * PAD_Z
    q = np.sqrt(((ax - E["cx"]) / Rx) ** 2 + ((z - E["cz"]) / Rz) ** 2)
    q[~has] = 99
    front = has & (P[..., 1] < -0.03 + FACE_DY)
    q[~front] = 99
    out = px.copy()
    cover = 1.0 - smooth(1.0, 1.0 + FEATHER, q)
    # skin samples in the ring, per side (blush differs a little)
    L = lum(px)
    S = sat(px)
    skin = (q > RING[0]) & (q < RING[1]) & (L > 0.55) & ~((L > 0.84) & (S < 0.14)) & ~((S > 0.32) & (L < 0.66))
    region = cover > 0
    info = {}
    for sg in (1, -1):
        side = P[..., 0] * sg > 0
        sm = skin & side
        rm = region & side
        sp = np.c_[ax[sm], z[sm]]
        sc = px[sm][:, :3]
        if len(sp) > 3000:
            k = np.linspace(0, len(sp) - 1, 3000).astype(int)
            sp, sc = sp[k], sc[k]
        tp = np.c_[ax[rm], z[rm]]
        col = np.empty((len(tp), 3))
        for i in range(0, len(tp), 4000):
            d = np.linalg.norm(tp[i:i + 4000, None, :] - sp[None], axis=2)
            w = 1.0 / np.maximum(d, 1e-5) ** IDW_POW
            col[i:i + 4000] = (w @ sc) / w.sum(1, keepdims=True)
        c = cover[rm][:, None]
        out[rm, :3] = px[rm, :3] * (1 - c) + col * c
        info["skin_samples_%s" % ("L" if sg > 0 else "R")] = int(sm.sum())
    # lash line
    u = (ax - E["cx"]) / E["rx"]
    zc = E["cz"] + E["rz"] * (-LINE_DROP + LINE_CURVE * u ** 2)
    slope = E["rz"] * LINE_CURVE * 2 * u / E["rx"]
    dist = np.abs(z - zc) / np.sqrt(1 + slope ** 2)
    taper = np.clip(1 - (np.abs(u) / LINE_U) ** 4, 0, 1) ** 0.5
    half = LINE_W / 2 * taper
    a = (1 - smooth(half - LINE_AA / 2, half + LINE_AA / 2, dist)) * (np.abs(u) <= LINE_U) * front * (taper > 0)
    # round the ends: fade over the last 4 % of the length
    a *= smooth(LINE_U, LINE_U * 0.96, np.abs(u))
    a = np.nan_to_num(a)  # texels outside the face triangles have no position
    # lid: inside the bulge ellipse and above the lash line, a soft rosier tint and a shadow
    # band toward the lashes
    v = (z - E["cz"]) / E["rz"]
    qe = np.sqrt(((ax - E["cx"]) / E["rx"]) ** 2 + v ** 2)
    above = smooth(-0.002, 0.004, z - zc)
    lid = np.nan_to_num((1 - smooth(0.92, 1.12, qe)) * above * front)
    shade = np.nan_to_num(LID_SHADOW * (1 - smooth(0.0, 0.007, z - zc)) * lid)
    tint = 1 - (1 - np.asarray(LID_TINT)) * lid[..., None]
    out[..., :3] = out[..., :3] * tint * (1 - shade[..., None])
    line_col = np.asarray(brow_col) * LINE_DARK
    out[..., :3] = out[..., :3] * (1 - a[..., None]) + line_col * a[..., None]
    changed = (np.abs(out - px).max(-1) > 1e-6)
    info.update(texels_changed=int(changed.sum()), line_col=[round(float(v), 3) for v in line_col])
    return out, changed, info


def gutter(px, out, P, changed, n):
    """Texels outside every triangle (island gutters, which still hold the old eye) within n
    rings of a changed texel take the mean final colour of their already-set neighbours
    (classic dilation), so filtering across island edges only ever sees the new paint."""
    has = ~np.isnan(P[..., 0])
    res = out.astype(np.float32)
    done = has.copy()
    near = changed.copy()
    for _ in range(n):
        acc = np.zeros_like(res)
        cnt = np.zeros(done.shape)
        nb = np.zeros(done.shape, bool)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh_m = np.roll(np.roll(done, dy, 0), dx, 1)
            acc += np.roll(np.roll(res, dy, 0), dx, 1) * sh_m[..., None]
            cnt += sh_m
            nb |= np.roll(np.roll(near, dy, 0), dx, 1)
        grow = (~done) & nb & (cnt > 0)
        res[grow] = acc[grow] / cnt[grow][:, None]
        done |= grow
        near |= grow
    return np.clip(res, 0, 1), int((near & ~changed).sum())


def review(src, tex_path, out_dir, E):
    import tripo_pose_test as PT
    from mathutils import Vector
    os.makedirs(out_dir, exist_ok=True)
    sc, cam = PT.reset()
    sc.render.fps = 30
    sc.render.resolution_x = sc.render.resolution_y = 1024
    sc.eevee.taa_render_samples = 32
    arm, body = PT.load(src)
    img = next(i for i in bpy.data.images if i.size[0] == 2048)
    orig_path = os.path.join(out_dir, "_orig.png")
    img.filepath_raw = orig_path
    img.file_format = "PNG"
    img.save()
    closed = bpy.data.images.load(tex_path)
    mat = body.data.materials[0]
    tex_nodes = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
    c = Vector((0, -0.05 + FACE_DY, E["cz"]))
    shots = [("front", (0, -1, 0.0), 0.16), ("q34_L", (0.6, -0.8, 0.05), 0.16), ("q34_R", (-0.6, -0.8, 0.05), 0.16),
             ("eyes", (0, -1, 0.0), 0.11), ("low", (0, -0.9, -0.35), 0.17), ("high", (0, -0.75, 0.65), 0.17)]
    files = []
    for which, im in (("open", img), ("closed", closed)):
        for n in tex_nodes:
            n.image = im
        for name, d, s in shots:
            PT.look(cam, c, d, s)
            p = os.path.join(out_dir, "face_%s_%s.png" % (which, name))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            files.append(p)
    # symmetric light (key straight above the camera, no fill): any left / right difference
    # left in these two is in the texture or the mesh, not the lighting
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            if ob.name.startswith("key"):
                ob.rotation_euler = (math.radians(35), 0, 0)
            else:
                ob.hide_render = True
    for which, im in (("open", img), ("closed", closed)):
        for n in tex_nodes:
            n.image = im
        for name, d, s in (("symlight_front", (0, -1, 0.0), 0.16), ("symlight_eyes", (0, -1, 0.0), 0.11)):
            PT.look(cam, c, d, s)
            p = os.path.join(out_dir, "face_%s_%s.png" % (which, name))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            files.append(p)
    # the sleep pose seen from above (crib camera), if the GLB has the clip
    act = bpy.data.actions.get("sleep_idle")
    if act and arm.animation_data:
        for ob in bpy.data.objects:
            if ob.type == "LIGHT":
                ob.hide_render = False
        for tr in arm.animation_data.nla_tracks:
            tr.mute = tr.name != "sleep_idle"
        sc.frame_set(30)
        bpy.context.view_layer.update()
        hd = arm.matrix_world @ arm.pose.bones["Head"].head
        for name, s in (("sleep_top", 0.42), ("sleep_top_face", 0.2)):
            PT.look(cam, hd + Vector((0, -0.03, 0.02)) if name == "sleep_top_face" else hd + Vector((0, -0.09, 0)),
                    (0, -0.12, 1), s)
            p = os.path.join(out_dir, "face_closed_%s.png" % name)
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            files.append(p)
    os.remove(orig_path)
    order = ["open_front", "closed_front", "closed_symlight_front", "closed_eyes",
             "closed_q34_L", "closed_q34_R", "closed_high", "closed_low",
             "open_symlight_eyes", "closed_symlight_eyes", "closed_sleep_top", "closed_sleep_top_face"]
    tiles = [os.path.join(out_dir, "face_%s.png" % k) for k in order]
    tiles = [t for t in tiles if os.path.exists(t)]
    sheet(tiles, os.path.join(out_dir, "eyes_closed_sheet.png"))
    for f in files:
        os.remove(f)
    return [os.path.join(out_dir, "eyes_closed_sheet.png")]


def sheet(tiles, path, cols=4, T=512):
    rows = (len(tiles) + cols - 1) // cols
    big = np.ones((rows * T, cols * T, 4), dtype=np.float32)
    for k, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        img.scale(T, T)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(T, T, 4)
        r, c = divmod(k, cols)
        big[(rows - 1 - r) * T:(rows - r) * T, c * T:(c + 1) * T] = px
        bpy.data.images.remove(img)
    im = bpy.data.images.new("sheet", cols * T, rows * T, alpha=True)
    im.pixels[:] = big.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    src, dst, rev = opt("--in"), opt("--out"), opt("--review")
    global FACE_DZ, FACE_DY
    FACE_DZ = float(opt("--face-dz", "0"))
    FACE_DY = float(opt("--face-dy", "0"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    img = next(i for i in bpy.data.images if i.size[0] == 2048)
    Wd, Ht = img.size
    px = np.array(img.pixels[:], dtype=np.float64).reshape(Ht, Wd, 4)
    me = body.data
    me.calc_loop_triangles()
    P = raster(me, Wd, Ht, lambda c: (c[:, 1] < -0.02 + FACE_DY) & (c[:, 2] > 0.29 + FACE_DZ) & (np.abs(c[:, 0]) < 0.14))
    per, E, brow, nb = measure_eyes(px, P)
    out, changed, info = paint(px, P, E, brow)
    out, ng = gutter(px, out, P, changed, GUTTER)
    im = bpy.data.images.new("eyes_closed", Wd, Ht, alpha=True)
    im.pixels[:] = out.astype(np.float32).ravel()
    im.filepath_raw = dst
    im.file_format = "PNG"
    im.save()
    rep = {"eyes_measured": {k: {kk: round(vv, 4) if isinstance(vv, float) else vv for kk, vv in v.items()} for k, v in per.items()},
           "eye_used": {k: round(v, 4) for k, v in E.items()}, "brow_col": [round(float(v), 3) for v in brow],
           "brow_texels": nb, "gutter_texels": ng, **info, "size": [Wd, Ht]}
    if rev:
        rep["review"] = review(src, dst, rev, E)
    print("EYES_JSON", json.dumps(rep))


if __name__ == "__main__":
    main()
