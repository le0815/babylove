"""A3.T3: density-aware decimation of an unrigged Tripo HD baby (~45k tris -> <= 14k).

No modelling: Blender's Decimate (Collapse) only removes edges; UVs are interpolated on the
kept vertices and UV-seam borders stay (split vertices are mesh borders, which collapse keeps
in place), so the original 2048^2 texture is reused as is and nothing has to be re-baked.
Hands, feet, ears and the face are protected with a vertex group "keep_detail" (W_* per
region, smooth falloff); the modifier runs with the group inverted, so the rest of the body
pays for the triangle budget. UV-seam splits are welded first (UVs stay on face corners) so the
islands cannot crack apart, the HD normals are transferred as custom normals, and the base
colour is re-baked from the HD surface into the kept UV layout at 1024^2 (Cycles EMIT,
selected -> active), because the old texture sampled over the big collapsed triangles turns
small prints into shards.

Regions (unrigged Tripo export: face +X, +Z up; fractions of the bbox height H):
  hands  connected part within HAND_LEN of the outermost |Y| vertex on each side (below the ear)
  feet   z < zmin + FOOT_H
  head   z > zmin + HEAD_Z; face = head front (x > head centre + FACE_X), ears = head |y| > EAR_Y x
         head half width
Output: assets/3d/build/tripo/<tag>.glb (no meshopt, texture embedded) and a stats line.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_decimate.py -- --in <hi.glb> --out <out.glb> \
      [--target 13900] [--factor 8]
"""
import json
import os
import sys

sys.dont_write_bytecode = True
import bpy  # noqa: E402
import numpy as np  # noqa: E402

HAND_LEN, FOOT_H, HEAD_Z, FACE_X, EAR_Y = 0.09, 0.07, 0.56, 0.0, 0.82
FALLOFF = 0.025  # smooth edge of each region, fraction of H
KEEP_MAX = 1.0
TRANSFER_NORMALS = True
BAKE, BAKE_RES, BAKE_THREADS = True, 1024, 4
BAKE_CAGE, BAKE_RAY = 0.02, 0.08  # 0.01 / 0.03 missed the HD surface in the armpits / crotch
SKULL_Z = 0.50  # below the chin: the whole head keeps a round silhouette
W_HAND, W_FOOT, W_SKULL, W_EAR, W_FACE = 0.99, 0.5, 0.3, 0.8, 0.85  # protection per region
# tried: all 0.95 / factor 20 -> hands 448+476 tris (budget spent on the skull); 0.98..0.4 / 10
# -> 715+810; these / 5 -> 809+929 with a still round head


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"target": "13900", "factor": "5", "keep": "1.0"}
    for i in range(0, len(a), 2):
        o[a[i][2:]] = a[i + 1]
    global KEEP_MAX
    KEEP_MAX = float(o["keep"])
    return o["in"], o["out"], int(o["target"]), float(o["factor"])


def coords(me):
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def tris_of(me):
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", t)
    return t.reshape(-1, 3)


def ramp(x):
    return np.clip(x, 0, 1)


def regions(co, tris):
    H = float(np.ptp(co[:, 2]))
    z0 = co[:, 2].min()
    w = np.zeros(len(co))
    info = {}
    # hands, connected from the fingertip (weld-free: positions rounded so seam splits join)
    key = np.round(co / 1e-5).astype(np.int64)
    _, wid = np.unique(key, axis=0, return_inverse=True)
    wid = wid.ravel()
    for s, sg in (("L", 1), ("R", -1)):
        y = co[:, 1] * sg
        tip = int(np.argmax(y))
        yw = y[tip] - HAND_LEN * H
        ok = (y > yw - FALLOFF * H) & (co[:, 2] < co[tip, 2] + 0.12 * H)
        adj = {}
        for t in tris:
            g = wid[t]
            for a, b in ((g[0], g[1]), (g[1], g[2]), (g[2], g[0])):
                adj.setdefault(a, set()).add(b)
                adj.setdefault(b, set()).add(a)
        okw = np.zeros(wid.max() + 1, bool)
        okw[wid[ok]] = True
        seen = {wid[tip]}
        st = [wid[tip]]
        while st:
            x = st.pop()
            for n in adj.get(x, ()):
                if okw[n] and n not in seen:
                    seen.add(n)
                    st.append(n)
        m = np.isin(wid, list(seen))
        hw = m * ramp((y - (yw - FALLOFF * H)) / (FALLOFF * H))
        w = np.maximum(w, hw)
        info["hand_" + s] = int((hw > 0.5).sum())
    fw = ramp((z0 + FOOT_H * H - co[:, 2]) / (FALLOFF * H) + 1)
    info["feet"] = int((fw > 0.5).sum())
    head = co[:, 2] > z0 + HEAD_Z * H
    hc = co[head].mean(0)
    half = np.abs(co[head, 1] - hc[1]).max()
    hz = ramp((co[:, 2] - (z0 + HEAD_Z * H)) / (FALLOFF * H))
    face = hz * ramp((co[:, 0] - (hc[0] + FACE_X * H)) / (FALLOFF * H))
    ears = hz * ramp((np.abs(co[:, 1] - hc[1]) - EAR_Y * half) / (FALLOFF * H))
    # the whole head (incl. chin, back of the skull) keeps a round silhouette
    skull = ramp((co[:, 2] - (z0 + SKULL_Z * H)) / (FALLOFF * H))
    w = w * W_HAND
    w = np.maximum(w, fw * W_FOOT)
    w = np.maximum(w, skull * W_SKULL)
    w = np.maximum(w, ears * W_EAR)
    w = np.maximum(w, face * W_FACE)
    info["face"] = int((face > 0.5).sum())
    info["ears"] = int((ears > 0.5).sum())
    return w, info


def bake_texture(body, src_me):
    """Re-bake the base colour from the HD surface onto the decimated mesh, in its own (kept)
    UV layout: across the big collapsed triangles the old texture would be sampled with a
    different interpolation and small prints (onesie dots) turn into shards. Cycles, EMIT pass,
    selected -> active, BAKE_RES^2 (ART_3D section 3: 1 x 1024^2 for a baby)."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    sc.render.threads_mode = "FIXED"
    sc.render.threads = BAKE_THREADS
    src_mat = body.data.materials[0]
    tex = next(n for n in src_mat.node_tree.nodes if n.type == "TEX_IMAGE")
    hd = bpy.data.objects.new("hd_bake", src_me)
    sc.collection.objects.link(hd)
    em = bpy.data.materials.new("bake_src")
    em.use_nodes = True
    nt = em.node_tree
    nt.nodes.clear()
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = tex.image
    e = nt.nodes.new("ShaderNodeEmission")
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(t.outputs[0], e.inputs[0])
    nt.links.new(e.outputs[0], o.inputs[0])
    hd.data.materials.clear()
    hd.data.materials.append(em)
    img = bpy.data.images.new("baby_basecolor", BAKE_RES, BAKE_RES, alpha=False)
    tgt = body.data.materials[0].copy()
    body.data.materials[0] = tgt
    tn = tgt.node_tree.nodes.new("ShaderNodeTexImage")
    tn.image = img
    tgt.node_tree.nodes.active = tn
    bpy.ops.object.select_all(action="DESELECT")
    hd.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    H = body.dimensions.z
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=True, cage_extrusion=BAKE_CAGE * H,
                        max_ray_distance=BAKE_RAY * H, margin=8)
    # the baked image replaces the 2K texture in the exported material
    old = next(n for n in tgt.node_tree.nodes if n.type == "TEX_IMAGE" and n is not tn)
    for l in list(old.outputs[0].links):
        tgt.node_tree.links.new(tn.outputs[0], l.to_socket)
    tgt.node_tree.nodes.remove(old)
    img.pack()
    bpy.data.objects.remove(hd)
    sc.render.engine = "BLENDER_EEVEE"
    return {"res": BAKE_RES}


def main():
    src, dst, target, factor = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    body = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    assert not body.modifiers and body.parent is None, "expects the unrigged Tripo mesh"
    me = body.data
    # weld the UV-seam splits first (UVs live on face corners, so they survive): collapsing the
    # split borders independently opens cracks between UV islands
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    nv = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    welded = nv - len(bm.verts)
    bm.to_mesh(me)
    bm.free()
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active = body
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    me.shade_smooth()
    src_me = me.copy()
    co = coords(me)
    tris = tris_of(me)
    n0 = len(tris)
    w, info = regions(co, tris)
    w = w * KEEP_MAX  # inverted weight 0 would freeze a vertex completely (no budget left)
    vg = body.vertex_groups.new(name="keep_detail")
    for i in np.nonzero(w > 0)[0]:
        vg.add([int(i)], float(w[i]), "REPLACE")
    bpy.context.view_layer.objects.active = body
    md = body.modifiers.new("dec", "DECIMATE")
    md.decimate_type = "COLLAPSE"
    md.use_collapse_triangulate = True
    md.vertex_group = "keep_detail"
    md.invert_vertex_group = True
    md.vertex_group_factor = factor

    def count(r):
        """Apply the modifier on a throw-away copy (the evaluated mesh is not refreshed
        reliably when only the ratio changes in background mode)."""
        tmp = body.copy()
        tmp.data = body.data.copy()
        bpy.context.scene.collection.objects.link(tmp)
        tmp.modifiers["dec"].ratio = r
        bpy.context.view_layer.objects.active = tmp
        bpy.ops.object.modifier_apply(modifier="dec")
        k = len(tris_of(tmp.data))
        me_tmp = tmp.data
        bpy.data.objects.remove(tmp)
        bpy.data.meshes.remove(me_tmp)
        bpy.context.view_layer.objects.active = body
        return k

    lo, hi = 0.0, min(1.0, 2.0 * target / n0)  # bisect: collapse does not land on the ratio
    ratio, best = lo, 0
    for _ in range(14):
        r = (lo + hi) / 2
        n = count(r)
        print("  ratio %.4f -> %d tris" % (r, n))
        if n <= target:
            lo = r
            if n == best:
                break
            if n > best:
                ratio, best = r, n
            if n > target * 0.99:
                break
        else:
            hi = r
    md.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=md.name)
    if TRANSFER_NORMALS:
        # shading only: copy the HD surface normals onto the kept vertices as custom normals so
        # the collapsed onesie / body does not read faceted (positions are not touched)
        src_ob = bpy.data.objects.new("hd_src", src_me)
        bpy.context.scene.collection.objects.link(src_ob)
        dt = body.modifiers.new("nrm", "DATA_TRANSFER")
        dt.object = src_ob
        dt.use_loop_data = True
        dt.data_types_loops = {"CUSTOM_NORMAL"}
        dt.loop_mapping = "POLYINTERP_NEAREST"
        bpy.ops.object.modifier_apply(modifier=dt.name)
        bpy.data.objects.remove(src_ob)
    n = len(tris_of(me))
    assert n <= target, n
    baked = bake_texture(body, src_me) if BAKE else None
    body.vertex_groups.clear()
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_yup=True)
    print("DECIMATE_JSON", json.dumps({"in_tris": n0, "out_tris": n, "ratio": round(ratio, 4),
                                       "factor": factor, "welded_seam_verts": welded, "baked": baked,
                                       "protected_verts": info}))


main()
