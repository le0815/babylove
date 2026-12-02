"""A3.T5 helpers: numpy linear-blend skinning of a processed Tripo baby (same result as
Blender's Armature modifier, checked against the evaluated mesh), weight matrix get/set, welded
edge graph and edge stretch per pose. Imported by tripo_fix_weights.py."""
import numpy as np
import bpy


def weights(body):
    names = [g.name for g in body.vertex_groups]
    W = np.zeros((len(body.data.vertices), len(names)))
    for v in body.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return names, W


def set_weights(body, names, W):
    for vg in list(body.vertex_groups):
        body.vertex_groups.remove(vg)
    groups = [body.vertex_groups.new(name=n) for n in names]
    for j, vg in enumerate(groups):
        idx = np.nonzero(W[:, j] > 0)[0]
        for i in idx:
            vg.add([int(i)], float(W[i, j]), "REPLACE")


def rest_coords(body):
    co = np.empty(len(body.data.vertices) * 3)
    body.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def bone_mats(arm, names):
    """4x4 skinning matrix per vertex group (pose @ rest^-1, armature space)."""
    M = np.zeros((len(names), 4, 4))
    for j, n in enumerate(names):
        pb = arm.pose.bones.get(n)
        M[j] = np.array(pb.matrix @ arm.data.bones[n].matrix_local.inverted()) if pb else np.eye(4)
    return M


def lbs(rest, W, M):
    h = np.c_[rest, np.ones(len(rest))]
    per = np.einsum("bij,vj->vbi", M[:, :3, :], h)  # V x B x 3
    s = W.sum(1, keepdims=True)
    return np.einsum("vb,vbi->vi", W / np.maximum(s, 1e-12), per)


def graph(rest, edges):
    """Welded graph: coincident seam vertices share one node."""
    _, first, wid = np.unique(np.round(rest / 1e-6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    wid = wid.ravel()
    ew = np.unique(np.sort(wid[edges], 1), axis=0)
    ew = ew[ew[:, 0] != ew[:, 1]]
    return first, wid, ew


def ratio(rest, posed, edges):
    lr = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
    lp = np.linalg.norm(posed[edges[:, 0]] - posed[edges[:, 1]], axis=1)
    return lp / np.maximum(lr, 1e-12), lr
