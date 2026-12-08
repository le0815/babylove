"""A3.T4: clean a rigged Tripo HD baby before decimation (boy-v1-img).

Mesh cleanup (approved): needle spikes on the fingertips are put back onto their 1-ring
(despike), and the flat base plate Tripo built from the reference image's floor
shadow is fused to the soles. Everything below PLATE_Z (fraction of the height) is deleted,
loose leftovers dropped, and each open sole loop is closed with a beauty-triangulated cap
(no new vertices: the cap reuses the cut loop, so skin weights stay). The cap loops get one
sole-coloured UV point.

Texture (2048^2, texture only):
  - curl: faces standing out of the fitted scalp sphere on top of the head are repainted with
    the reference brown, keeping the texture's own shading;
  - cheeks: the blush exists on one cheek only; the pale cheek gets the blushed one mirrored
    (texel -> 3D point -> mirrored across the face midplane -> nearest HD surface -> texture),
    blended with a soft radial mask;
  - colour match: the preview render (front, same lights as the reviews) is compared with
    the reference thumb per region (skin / onesie / hair: mean saturation and value) and the
    texture is scaled in HSV per region (soft hue masks) until they match (MATCH_ITERS passes).

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_cleanup.py -- --in <rigged.glb> --ref <thumb.png> \
      --out <clean.glb> [--previews <dir>] [--mesh-only 1]
  --mesh-only 1 (A3.T5, boy-v1-tex: Tripo re-textured from the reference with delight): plate,
      sole caps and despike only; the texture is exported untouched (no curl, cheeks or match).
  second pass on the finished file: ... -- --match-only <final.glb> --ref <thumb.png> \
      --out <final.glb> --previews <dir>
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

PLATE_Z = 0.0085
SPIKE_K = 1.2
LOOP_RELAX = 4
SOLE_R = 0.06
CURL_OUT = 0.012  # curl = more than this (x H) outside the scalp sphere, above its centre
CHEEK_R = 0.11  # 0.075 left the pale cheek 34 % less red than the blushed one  # blend radius around the cheek centre (x H)
MATCH_ITERS = 3
REF_TOP_HAIR = 0.17  # hair in the reference = warm, dark pixels in the top 17 % of the figure


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"previews": None}
    for i in range(0, len(a), 2):
        o[a[i][2:]] = a[i + 1]
    return o


# ---------------------------------------------------------------- colour helpers
def rgb2hsv(c):
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mx = c.max(-1)
    mn = c.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rm = m & (mx == r)
    gm = m & (mx == g) & ~rm
    bm = m & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6
    h[gm] = (b - r)[gm] / d[gm] + 2
    h[bm] = (r - g)[bm] / d[bm] + 4
    h /= 6
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return np.stack([h, s, mx], -1)


def hsv2rgb(c):
    h, s, v = c[..., 0] * 6, c[..., 1], c[..., 2]
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    out = np.zeros(c.shape)
    for k, (a, b, cc) in enumerate(((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))):
        m = i == k
        out[..., 0][m], out[..., 1][m], out[..., 2][m] = a[m], b[m], cc[m]
    return out


def classify(rgb, alpha, top_rows):
    """Masks (skin, onesie, hair) of a lit render / reference picture."""
    r, b = rgb[..., 0], rgb[..., 2]
    hsv = rgb2hsv(rgb)
    s, v = hsv[..., 1], hsv[..., 2]
    fg = alpha > 0.9
    blue = fg & (b > r + 0.05)
    warm = fg & (r > b) & ~blue
    top = np.zeros(alpha.shape, bool)
    top[:top_rows] = True
    hair = warm & top & (v < 0.75) & (s > 0.3)
    skin = warm & ~hair & (s < 0.6)
    return {"skin": skin, "onesie": blue, "hair": hair}, s, v


def region_stats(rgb, alpha):
    ys = np.nonzero((alpha > 0.9).any(1))[0]
    top_rows = int(ys.min() + REF_TOP_HAIR * (ys.max() - ys.min()))
    masks, s, v = classify(rgb, alpha, top_rows)
    return {k: {"n": int(m.sum()), "s": float(s[m].mean()) if m.any() else 0.0,
                "v": float(v[m].mean()) if m.any() else 0.0} for k, m in masks.items()}


def load_png(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float64).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    return px


# ---------------------------------------------------------------- mesh
def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    for o in list(bpy.data.objects):
        if o not in (arm, body):
            bpy.data.objects.remove(o)
    return arm, body


def remove_plate(body, tex_px):
    me = body.data
    H = body.dimensions.z
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    zc = min(v.co.z for v in bm.verts) + PLATE_Z * H
    cut = [v for v in bm.verts if v.co.z < zc]
    bmesh.ops.delete(bm, geom=cut, context="VERTS")
    # loose leftovers
    bm.verts.ensure_lookup_table()
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, comp = [v], []
        seen.add(v.index)
        while st:
            x = st.pop()
            comp.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    st.append(y)
        parts.append(comp)
    parts.sort(key=len, reverse=True)
    dropped = sum(len(p) for p in parts[1:])
    for p in parts[1:]:
        bmesh.ops.delete(bm, geom=p, context="VERTS")
    # sole caps
    uv = bm.loops.layers.uv.active
    bnd = [e for e in bm.edges if e.is_boundary]
    loops, done = [], set()
    for e in bnd:
        if e in done:
            continue
        st, comp = [e], []
        done.add(e)
        while st:
            x = st.pop()
            comp.append(x)
            for v in x.verts:
                for y in v.link_edges:
                    if y.is_boundary and y not in done:
                        done.add(y)
                        st.append(y)
        loops.append(comp)
    caps = []
    h, wd = tex_px.shape[:2]
    zmin = min(v.co.z for v in bm.verts)
    for comp in loops:
        lv = {v for ed in comp for v in ed.verts}
        # the cut edge is serrated (plate and sole were fused): flatten the loop to one height
        # and relax it along itself before capping
        ztop = max(v.co.z for v in lv)
        for v in lv:
            v.co.z = ztop
        for _ in range(LOOP_RELAX):
            new = {}
            for v in lv:
                nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
                if len(nb) == 2:
                    new[v] = v.co * 0.5 + (nb[0].co + nb[1].co) * 0.25
            for v, c in new.items():
                v.co = c
        # sole colour: the median skin texel of the lower foot sides (the sole underside is
        # baked dark red in the texture)
        cx = sum((v.co for v in lv), Vector()) / len(lv)
        cols = []
        for f in bm.faces:
            fc = f.calc_center_median()
            if (fc.xy - cx.xy).length < SOLE_R * H and zmin + 0.02 * H < fc.z < zmin + 0.06 * H:
                for lp in f.loops:
                    u, w = lp[uv].uv
                    cols.append((tex_px[min(h - 1, int(w * h)), min(wd - 1, int(u * wd)), :3].sum(), tuple(lp[uv].uv)))
        cols.sort()
        sole_uv = cols[len(cols) // 2][1]
        res = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=comp)
        faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
        for f in faces:
            f.smooth = True
            for lp in f.loops:
                lp[uv].uv = sole_uv
        # caps must face down
        for f in faces:
            f.normal_update()
            if f.normal.z > 0:
                f.normal_flip()
        caps.append(len(faces))
    left = sum(1 for e in bm.edges if e.is_boundary)
    spikes = despike(bm, H)
    bm.to_mesh(me)
    bm.free()
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active = body
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    me.shade_smooth()
    return {"verts_before": n0, "cut_verts": len(cut), "loose_dropped": dropped,
            "cap_faces": caps, "open_edges_after": left, "spikes_flattened": spikes}


def despike(bm, H):
    """Tripo leaves needle-thin spikes on some fingertips: a vertex standing out of its 1-ring
    by more than SPIKE_K x the mean ring edge length goes back onto the ring average."""
    total = 0
    for _ in range(3):
        moved = []
        for v in bm.verts:
            nb = [e.other_vert(v).co for e in v.link_edges]
            if len(nb) < 2:
                continue
            avg = sum(nb, Vector()) / len(nb)
            ring = sum(((a - avg).length for a in nb)) / len(nb)
            if ring > 0 and (v.co - avg).length > SPIKE_K * ring:
                moved.append((v, avg))
        for v, avg in moved:
            v.co = avg
        total += len(moved)
        if not moved:
            break
    return total


# ---------------------------------------------------------------- texture lookups
def mesh_arrays(me):
    me.calc_loop_triangles()
    lt = me.loop_triangles
    tv = np.empty(len(lt) * 3, dtype=np.int64)
    lt.foreach_get("vertices", tv)
    tl = np.empty(len(lt) * 3, dtype=np.int64)
    lt.foreach_get("loops", tl)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    return co.reshape(-1, 3), tv.reshape(-1, 3), tl.reshape(-1, 3), uv.reshape(-1, 2)


def raster(tri_uv, size, keep=None):
    """Texels covered by UV triangles: (rows, cols, tri index, barycentrics)."""
    R, C, I, B = [], [], [], []
    for i, t in enumerate(tri_uv):
        if keep is not None and not keep[i]:
            continue
        p = t * size - 0.5
        x0, y0 = np.floor(p.min(0)).astype(int)
        x1, y1 = np.ceil(p.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0)
        x1, y1 = min(x1, size - 1), min(y1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        xs, ys = xs.ravel(), ys.ravel()
        (ax, ay), (bx, by), (cx, cy) = p
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
        l3 = 1 - l1 - l2
        m = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        if not m.any():
            continue
        R.append(ys[m])
        C.append(xs[m])
        I.append(np.full(m.sum(), i))
        B.append(np.stack([l1[m], l2[m], l3[m]], 1))
    if not R:
        return (np.zeros(0, int),) * 3 + (np.zeros((0, 3)),)
    return np.concatenate(R), np.concatenate(C), np.concatenate(I), np.concatenate(B)


def sample(px, uv):
    """Bilinear texture sample, px rows = v (bottom row first, Blender order)."""
    h, w = px.shape[:2]
    x = np.clip(uv[:, 0] * w - 0.5, 0, w - 1.001)
    y = np.clip(uv[:, 1] * h - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    a = px[y0, x0] * (1 - fx) + px[y0, x0 + 1] * fx
    b = px[y0 + 1, x0] * (1 - fx) + px[y0 + 1, x0 + 1] * fx
    return a * (1 - fy) + b * fy


def nearest_uv(bvh, tris_v, tris_l, co, uv, pts):
    """UV of the nearest point on the mesh for each query point."""
    out = np.zeros((len(pts), 2))
    for k, p in enumerate(pts):
        loc, _, idx, _ = bvh.find_nearest(Vector(p))
        a, b, c = co[tris_v[idx]]
        v0, v1, v2 = b - a, c - a, np.array(loc) - a
        d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
        d20, d21 = v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        w1 = (d11 * d20 - d01 * d21) / den if den else 0
        w2 = (d00 * d21 - d01 * d20) / den if den else 0
        out[k] = uv[tris_l[idx]].T @ np.array([1 - w1 - w2, w1, w2])
    return out


# ---------------------------------------------------------------- texture fixes
def sphere_fit(p):
    A = np.c_[2 * p, np.ones(len(p))]
    f = (p ** 2).sum(1)
    c, *_ = np.linalg.lstsq(A, f, rcond=None)
    ctr = c[:3]
    return ctr, math.sqrt(c[3] + ctr @ ctr)


def curl_faces(co, tv, H):
    top = co[:, 2].max()
    scalp = co[(co[:, 2] > top - 0.32 * H) & (co[:, 0] < co[:, 0].mean() + 0.02 * H)]
    ctr, R = sphere_fit(scalp)
    d = np.linalg.norm(co - ctr, axis=1) - R
    out = (d > CURL_OUT * H) & (co[:, 2] > ctr[2] + 0.35 * R)
    return out[tv].sum(1) >= 2, {"scalp_r": round(R / H, 4), "curl_verts": int(out.sum())}


def repaint_curl(px, co, tv, tl, uv, H, brown):
    sel, info = curl_faces(co, tv, H)
    size = px.shape[0]
    r, c, _, _ = raster(uv[tl], size, sel)
    mask = np.zeros(px.shape[:2])
    mask[r, c] = 1
    # feather 3 texels
    for _ in range(3):
        m2 = mask.copy()
        m2[1:] = np.maximum(m2[1:], mask[:-1] * 0.7)
        m2[:-1] = np.maximum(m2[:-1], mask[1:] * 0.7)
        m2[:, 1:] = np.maximum(m2[:, 1:], mask[:, :-1] * 0.7)
        m2[:, :-1] = np.maximum(m2[:, :-1], mask[:, 1:] * 0.7)
        mask = m2
    lum = px[..., :3].mean(-1)
    ml = lum[mask > 0.99].mean()
    shade = np.clip(lum / ml, 0.55, 1.35)[..., None]
    target = np.clip(np.array(brown)[None, None, :] * shade, 0, 1)
    px[..., :3] = px[..., :3] * (1 - mask[..., None]) + target * mask[..., None]
    info["texels"] = int((mask > 0.5).sum())
    return mask > 0.5, info


def cheeks(px, co, tv, tl, uv, H, bvh):
    """Mirror the blushed cheek onto the pale one."""
    top = co[:, 2].max()
    fx = co[:, 0].max()
    # per-vertex colour from the texture (first loop of each vertex)
    vl = np.zeros(len(co), dtype=np.int64)
    vl[tv.ravel()] = tl.ravel()
    col = sample(px, uv[vl])[:, :3]
    red = col[:, 0] - (col[:, 1] + col[:, 2]) / 2
    face = (co[:, 0] > fx - 0.12 * H) & (co[:, 2] > top - 0.50 * H) & (co[:, 2] < top - 0.30 * H)
    ymid = float(np.median(co[face & (np.abs(co[:, 1]) < 0.03 * H), 1])) if (face & (np.abs(co[:, 1]) < 0.03 * H)).any() else 0.0
    base = np.median(red[face])
    info = {"ymid": round(ymid, 4)}
    side = {}
    for s, sg in (("L", 1), ("R", -1)):
        m = face & ((co[:, 1] - ymid) * sg > 0.04 * H)
        w = np.clip(red[m] - base, 0, None)
        side[s] = (float(w.sum()), (co[m] * w[:, None]).sum(0) / max(w.sum(), 1e-9))
        info["blush_" + s] = round(side[s][0], 2)
    good, pale = ("L", "R") if side["L"][0] > side["R"][0] else ("R", "L")
    gc = side[good][1]
    pc = gc.copy()
    pc[1] = 2 * ymid - gc[1]
    info.update({"blushed": good, "pale": pale, "centre": [round(x, 4) for x in gc]})
    size = px.shape[0]
    tc = co[tv].mean(1)
    near = np.linalg.norm(tc - pc, axis=1) < CHEEK_R * H * 1.2
    r, c, ti, bc = raster(uv[tl], size, near)
    p3 = np.einsum("nk,nkj->nj", bc, co[tv[ti]])
    d = np.linalg.norm(p3 - pc, axis=1) / (CHEEK_R * H)
    f = np.clip(1 - d, 0, 1)
    f = f * f * (3 - 2 * f)
    keep = f > 0
    r, c, p3, f = r[keep], c[keep], p3[keep], f[keep]
    mp = p3.copy()
    mp[:, 1] = 2 * ymid - mp[:, 1]
    muv = nearest_uv(bvh, tv, tl, co, uv, mp)
    mc = sample(px, muv)[:, :3]
    px[r, c, :3] = px[r, c, :3] * (1 - f[:, None]) + mc * f[:, None]
    info["texels"] = int(len(r))
    return info


def texture_classes(px, curl_mask):
    rgb = px[..., :3]
    blue = np.clip(((rgb[..., 2] - rgb[..., 0]) - 0.0) / 0.1, 0, 1)
    hair = curl_mask.astype(float)
    skin = np.clip(1 - blue - hair, 0, 1)
    blue = blue * (1 - hair)
    return {"skin": skin, "onesie": blue, "hair": hair}


def scale_hsv(px, masks, gains):
    hsv = rgb2hsv(px[..., :3])
    sg = np.ones(px.shape[:2])
    vg = np.ones(px.shape[:2])
    for k, m in masks.items():
        sg += m * (gains[k][0] - 1)
        vg += m * (gains[k][1] - 1)
    hsv[..., 1] = np.clip(hsv[..., 1] * sg, 0, 1)
    hsv[..., 2] = np.clip(hsv[..., 2] * vg, 0, 1)
    px[..., :3] = hsv2rgb(hsv)


# ---------------------------------------------------------------- preview render
def setup_render(body, ref_shape, front=(1, 0, 0)):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    h, w = ref_shape
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    wd = bpy.data.worlds.new("w")
    sc.world = wd
    wd.use_nodes = True
    wd.node_tree.nodes["Background"].inputs[0].default_value = (0.93, 0.93, 0.95, 1)
    wd.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    for name, rot, e in (("key", (math.radians(50), 0, math.radians(30)), 2.6),
                         ("fill", (math.radians(60), 0, math.radians(200)), 1.0)):
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = e
        ld.use_shadow = False
        ob = bpy.data.objects.new(name, ld)
        ob.rotation_euler = rot
        sc.collection.objects.link(ob)
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    co = np.array([v.co for v in body.data.vertices])
    c = Vector(((co.min(0) + co.max(0)) / 2).tolist())
    d = (Vector(front) + Vector((0, 0, 0.12))).normalized()
    cam.location = c + d * 3
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cd.ortho_scale = float(np.ptp(co[:, 2])) * 1.25 * max(1, w / h)
    return sc


def render_stats(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    p = load_png(path)
    return region_stats(p[..., :3], p[..., 3])


def match_only(o):
    """Second colour pass on the finished game file (after decimation + texture transfer the
    render comes out brighter than the cleaned HD mesh did): same per-region HSV match, the
    rest of the file (skin, shape keys) is exported unchanged."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=o["match-only"])
    arm = next(x for x in bpy.data.objects if x.type == "ARMATURE")
    body = next(x for x in bpy.data.objects if x.type == "MESH" and x.modifiers)
    for x in list(bpy.data.objects):
        if x not in (arm, body):
            bpy.data.objects.remove(x)
    left = arm.data.bones["L_Thigh"].head_local - arm.data.bones["R_Thigh"].head_local
    left.z = 0
    front = left.normalized().cross(Vector((0, 0, 1)))
    img = next(n for n in body.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE").image
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float64).reshape(h, w, 4)
    hsv = rgb2hsv(px[..., :3])
    hair = ((hsv[..., 0] < 0.06) | (hsv[..., 0] > 0.97)) & (hsv[..., 1] > 0.45) & (hsv[..., 2] < 0.62)
    ref = load_png(o["ref"])
    ref_stats = region_stats(ref[..., :3], ref[..., 3])
    prev = o["previews"]
    os.makedirs(prev, exist_ok=True)
    sc = setup_render(body, ref.shape[:2], front)
    hist = []
    for it in range(MATCH_ITERS + 1):
        img.pixels[:] = px.ravel()
        img.update()
        st = render_stats(sc, os.path.join(prev, "final_colour_match_%d.png" % it))
        hist.append({k: {"s": round(v["s"], 3), "v": round(v["v"], 3)} for k, v in st.items()})
        if it == MATCH_ITERS:
            break
        gains = {k: (float(np.clip(ref_stats[k]["s"] / max(st[k]["s"], 1e-3), 0.7, 1.6)),
                     float(np.clip(ref_stats[k]["v"] / max(st[k]["v"], 1e-3), 0.8, 1.25))) for k in st if st[k]["n"] > 50}
        scale_hsv(px, texture_classes(px, hair), gains)
    img.pixels[:] = px.ravel()
    img.update()
    img.pack()
    sc.render.film_transparent = False
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.gltf(filepath=o["out"], export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_morph=True, export_morph_normal=True, export_yup=True)
    print("MATCH_JSON", json.dumps({"reference": {k: {"s": round(v["s"], 3), "v": round(v["v"], 3)} for k, v in ref_stats.items()},
                                    "render_per_pass": hist}))


def main():
    o = args()
    if o.get("match-only"):
        return match_only(o)
    arm, body = load(o["in"])
    me = body.data
    mat = me.materials[0]
    tn = next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE")
    img = tn.image
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float64).reshape(h, w, 4)
    rep = {"plate": remove_plate(body, px)}
    if o.get("mesh-only"):
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        body.select_set(True)
        bpy.ops.export_scene.gltf(filepath=o["out"], export_format="GLB", use_selection=True,
                                  export_animations=False, export_skins=True, export_yup=True)
        print("CLEANUP_JSON", json.dumps(rep))
        return
    co, tv, tl, uv = mesh_arrays(me)
    H = float(np.ptp(co[:, 2]))
    bvh = BVHTree.FromPolygons([tuple(p) for p in co], [tuple(t) for t in tv])
    ref = load_png(o["ref"])
    ref_stats = region_stats(ref[..., :3], ref[..., 3])
    # reference hair colour, de-lit: divide by the hair value ratio later matched in HSV
    rhm = classify(ref[..., :3], ref[..., 3], int(np.nonzero((ref[..., 3] > 0.9).any(1))[0].min() + REF_TOP_HAIR * np.ptp(np.nonzero((ref[..., 3] > 0.9).any(1))[0])))[0]["hair"]
    brown = ref[..., :3][rhm].mean(0)
    curl_mask, rep["curl"] = repaint_curl(px, co, tv, tl, uv, H, brown)
    rep["cheeks"] = cheeks(px, co, tv, tl, uv, H, bvh)
    prev = o["previews"] or os.path.dirname(o["out"])
    os.makedirs(prev, exist_ok=True)
    sc = setup_render(body, ref.shape[:2])
    hist = []
    for it in range(MATCH_ITERS + 1):
        img.pixels[:] = px.ravel()
        img.update()
        st = render_stats(sc, os.path.join(prev, "colour_match_%d.png" % it))
        hist.append({k: {"s": round(v["s"], 3), "v": round(v["v"], 3)} for k, v in st.items()})
        if it == MATCH_ITERS:
            break
        gains = {k: (ref_stats[k]["s"] / max(st[k]["s"], 1e-3), ref_stats[k]["v"] / max(st[k]["v"], 1e-3))
                 for k in st if st[k]["n"] > 50}
        gains = {k: (float(np.clip(a, 0.7, 1.6)), float(np.clip(b, 0.8, 1.25))) for k, (a, b) in gains.items()}
        scale_hsv(px, texture_classes(px, curl_mask), gains)
    rep["colour"] = {"reference": {k: {"s": round(v["s"], 3), "v": round(v["v"], 3)} for k, v in ref_stats.items()},
                     "render_per_pass": hist}
    img.pixels[:] = px.ravel()
    img.update()
    img.pack()
    sc.render.film_transparent = False
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.gltf(filepath=o["out"], export_format="GLB", use_selection=True,
                              export_animations=False, export_skins=True, export_yup=True)
    print("CLEANUP_JSON", json.dumps(rep))


if __name__ == "__main__":
    main()
