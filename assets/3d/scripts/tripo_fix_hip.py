"""A3.T4: corrective shape key "fix_hip_sit" for the bouncer pose (approved).

Poses the legs exactly as the A3.T1 bouncer test (thighs flexed HIP_DEG about the rig's left
axis, knees KNEE_DEG, feet -10), relaxes the posed hip / crotch / buttock skin inside a soft
mask around the hip joints (spring relaxation toward the rest edge lengths + a light Taubin
pass; plain Taubin smoothing alone did not change the stretch at all), and stores the difference,
carried back through each vertex's skinning matrix, as a shape key on the rest mesh.
Full strength (1.0) belongs to HIP_DEG of hip flexion; the game should drive it linearly from
0 at 0 deg to 1 at HIP_DEG (average of both thighs), clamped.

Run (Blender 5.3 flatpak, absolute paths):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_fix_hip.py -- --in <processed.glb> --out <final.glb>
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix  # noqa: E402

import tripo_pose_test as PT  # noqa: E402

KEY = "fix_hip_sit"
HIP_DEG, KNEE_DEG = 80, 75
MASK_R = 0.13  # around each hip joint (x H)
MASK_ZMIN = -0.02  # below the hip joints the mask fades over the thigh (x H)
ITERS, LAM, MU = 60, 0.1, -0.11  # tried 120 / mask 0.16 (more stretch) and relax 1.5 / 0.10
RELAX = 1.0


def args():
    a = sys.argv[sys.argv.index("--") + 1:]
    return a[a.index("--in") + 1], a[a.index("--out") + 1]


def evald(body):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    m = ev.to_mesh()
    co = np.empty(len(m.vertices) * 3)
    m.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return co.reshape(-1, 3)


def pose_legs(arm):
    for s in "LR":
        PT.rot_about(PT.P(arm, s + "_Thigh"), PT.V(0, 1, 0), -HIP_DEG)
        PT.rot_about(PT.P(arm, s + "_Calf"), PT.V(0, 1, 0), KNEE_DEG)
        PT.rot_about(PT.P(arm, s + "_Foot"), PT.V(0, 1, 0), -10)


def main():
    src, dst = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    for o in list(bpy.data.objects):
        if o not in (arm, body):
            bpy.data.objects.remove(o)
    me = body.data
    rest = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", rest)
    rest = rest.reshape(-1, 3)
    H = float(np.ptp(rest[:, 2]))
    PT.set_axes(arm, H)
    PT.clear(arm)
    e = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    # weld seams for the smoothing graph
    _, first, wid = np.unique(np.round(rest / 1e-6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    wid = wid.ravel()
    ew = np.unique(np.sort(wid[e], 1), axis=0)
    ew = ew[ew[:, 0] != ew[:, 1]]
    nw = len(first)
    deg = np.bincount(ew.ravel(), minlength=nw).astype(float)

    pose_legs(arm)
    P = evald(body)
    Pw = P[first]
    hips = [np.array(arm.data.bones[s + "_Thigh"].head_local) for s in "LR"]
    f = np.zeros(nw)
    for h in hips:
        d = np.linalg.norm(rest[first] - h, axis=1) / (MASK_R * H)
        f = np.maximum(f, np.clip(1 - d, 0, 1))
    f = f * f * (3 - 2 * f)
    k = f[:, None]
    X = Pw.copy()
    L0 = np.linalg.norm(rest[first][ew[:, 0]] - rest[first][ew[:, 1]], axis=1)
    for _ in range(ITERS):
        # spring relaxation toward the rest edge lengths (removes the stretch at the back of
        # the hip and the squash in the front crease), then a light Taubin pass against noise
        dv = X[ew[:, 1]] - X[ew[:, 0]]
        ln = np.maximum(np.linalg.norm(dv, axis=1), 1e-12)
        c = ((ln - L0) / ln)[:, None] * dv * 0.5
        acc = np.zeros_like(X)
        np.add.at(acc, ew[:, 0], c)
        np.add.at(acc, ew[:, 1], -c)
        X = X + RELAX * k * acc / np.maximum(deg, 1)[:, None]
        for w in (LAM, MU):
            avg = np.zeros_like(X)
            np.add.at(avg, ew[:, 0], X[ew[:, 1]])
            np.add.at(avg, ew[:, 1], X[ew[:, 0]])
            avg /= np.maximum(deg, 1)[:, None]
            X = X + w * k * (avg - X)
    dpose = (X - Pw)[wid]
    # back to rest space through the linear part of each vertex's skinning matrix
    names = [g.name for g in body.vertex_groups]
    mats = {}
    for n in names:
        pb = arm.pose.bones.get(n)
        mats[n] = np.array(pb.matrix @ arm.data.bones[n].matrix_local.inverted())[:3, :3] if pb else np.eye(3)
    drest = np.zeros_like(dpose)
    for v in me.vertices:
        if not np.any(dpose[v.index]):
            continue
        M = np.zeros((3, 3))
        tw = 0
        for g in v.groups:
            M += g.weight * mats[names[g.group]]
            tw += g.weight
        M /= max(tw, 1e-9)
        drest[v.index] = np.linalg.solve(M, dpose[v.index])
    body.shape_key_add(name="Basis")
    sk = body.shape_key_add(name=KEY)
    sk.data.foreach_set("co", (rest + drest).ravel())
    # check
    def stretch(val):
        sk.value = val
        bpy.context.view_layer.update()
        Q = evald(body)
        lr = np.linalg.norm(rest[e[:, 0]] - rest[e[:, 1]], axis=1)
        lp = np.linalg.norm(Q[e[:, 0]] - Q[e[:, 1]], axis=1)
        r = lp[lr > 1e-7] / lr[lr > 1e-7]
        return {"max": round(float(r.max()), 2), "over_1_5x": int((r > 1.5).sum()), "over_2x": int((r > 2).sum()),
                "under_0_5x": int((r < 0.5).sum())}
    before, after = stretch(0.0), stretch(1.0)
    sk.value = 0.0
    PT.clear(arm)
    mv = np.linalg.norm(drest, axis=1)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_morph=True, export_morph_normal=True, export_yup=True)
    print("HIP_JSON", json.dumps({"key": KEY, "full_at_hip_flexion_deg": HIP_DEG, "knee_deg": KNEE_DEG,
                                  "verts_moved": int((mv > 1e-5).sum()),
                                  "max_move_mm_per_H": round(float(mv.max()) / H * 1000, 2),
                                  "legs_only_bouncer_stretch": {"key_0": before, "key_1": after}}))


main()
