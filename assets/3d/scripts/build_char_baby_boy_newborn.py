"""A3.0b: newborn boy v2 (char_baby_boy_newborn), soft-3D, built entirely by script.

Run (from the repo root):
  flatpak run org.blender.Blender -b --factory-startup \
      -P assets/3d/scripts/build_char_baby_boy_newborn.py -- --out .

Outputs (paths relative to --out, default = repo root):
  assets/3d/src/char_baby_boy_newborn.blend      source scene (re-generated, never hand-edited)
  assets/3d/src/char_baby_boy_newborn_base.png   1024 px base-colour atlas (painted by this script)
  assets/3d/build/char_baby_boy_newborn.glb      raw export (Principled, no Draco, no meshopt)
  assets/previews/3d/char_baby_boy_newborn_*     review renders (EEVEE soft shading, no outlines)

How the body is made (organic, seamless, deterministic):
  1. An implicit surface: smooth-union (polynomial smin) of soft primitives -- ellipsoids and
     round cones for head, jowls, cheeks, torso, chubby limbs, mitten hands, feet, ears and the
     hair tuft. Small blend radii give the newborn creases (neck, wrists, ankles); extra ring
     terms add knee / thigh-roll grooves and the romper hems. The eye sockets and the mouth
     (slit + inner cavity + tongue) are carved into the same field.
  2. The field is sampled on a 1.15 mm grid and polygonised with OpenVDB (bundled with
     Blender), decimated with the face protected, then relaxed and projected back onto the
     exact surface (smooth normals, no faceting).
  3. UVs: the face is a planar front projection (25 % of the atlas), the rest is smart
     projected and shelf packed; the eye texture gets its own quadrant. The base colour is
     painted per texel from the same 3D region functions (palette colours, soft edges).
  4. Face morphs are displacement fields (eyelids rotate over the eyeball, the mouth opens
     into the cavity, cheeks squash), AO is sampled against the implicit surface and stored
     as the vertex colour layer "AO" (exported as COLOR_0).

Conventions (ART_3D §2, owner decision 2026-11-30): metres, +Z up, face toward -Y, baby's
left = +X (suffix _L). Bind pose = upright, arms in an A, hips and knees softly bent
("sitting-ready"). Origin = seat contact point (bottom of the diaper). pose_bouncer reclines
the baby about that point; pose_bassinet lays it on its back with the root offset so the
lying contact patch is centred on the origin (anchor_bassinet = mattress top).
"""
import math
import os
import sys
import time

sys.dont_write_bytecode = True  # keep __pycache__ out of the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import openvdb  # noqa: E402  (bundled with Blender)
from mathutils import Euler, Matrix, Vector  # noqa: E402

import bl_common as C  # noqa: E402

NAME = "char_baby_boy_newborn"

# ---------------------------------------------------------------- SDF toolkit (numpy)
def _len(v):
    return np.sqrt(np.einsum("ij,ij->i", v, v))


def sd_ellipsoid(P, c, r, rot=None):
    """Approximate signed distance to an ellipsoid (iq). rot: 3x3, columns = local axes."""
    q = P - np.asarray(c, dtype=np.float64)
    if rot is not None:
        q = q @ rot
    r = np.asarray(r, dtype=np.float64)
    k0 = _len(q / r)
    k1 = _len(q / (r * r))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-12)


def sd_round_cone(P, a, b, r1, r2):
    """Exact signed distance to a round cone (capsule with radius r1 at a, r2 at b)."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    ba = b - a
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2
    pa = P - a
    y = pa @ ba
    z = y - l2
    xv = pa * l2 - y[:, None] * ba
    x2 = np.einsum("ij,ij->i", xv, xv)
    y2 = y * y * l2
    z2 = z * z * l2
    k = math.copysign(1.0, rr) * rr * rr * x2 if rr != 0 else np.zeros_like(x2)
    d1 = np.sqrt(x2 + z2) * il2 - r2
    d2 = np.sqrt(x2 + y2) * il2 - r1
    d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0.0)) + y * rr) * il2 - r1
    return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3))


def sd_sphere(P, c, r):
    return _len(P - np.asarray(c, dtype=np.float64)) - r


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def frame_from_z(z, up=(0, 0, 1)):
    """3x3 with columns (x, y, z): z = given direction."""
    z = Vector(z).normalized()
    h = Vector(up) if abs(z.dot(Vector(up))) < 0.95 else Vector((0, 1, 0))
    x = h.cross(z).normalized()
    y = z.cross(x).normalized()
    return np.array([[x[i], y[i], z[i]] for i in range(3)])


def ring(P, centre, axis, depth, width, reach):
    """Groove (depth > 0) or bump (depth < 0) around a limb: gaussian in the axial
    coordinate, limited to points within 'reach' of the axis."""
    c = np.asarray(centre, dtype=np.float64)
    ax = np.asarray(Vector(axis).normalized(), dtype=np.float64)
    q = P - c
    t = q @ ax
    rad = _len(q - t[:, None] * ax)
    return depth * np.exp(-(t / width) ** 2) * sstep(reach, reach * 0.75, rad)


V = lambda *a: Vector(a)


class BabyShape:
    """Implicit newborn body: smooth-union of soft primitives (design space = final space:
    metres, +Z up, face toward -Y, origin at the seat contact point, baby's left = +X)."""

    def __init__(self):
        self.HEAD_C, self.HEAD_R = V(0, 0.0, 0.292), (0.099, 0.094, 0.093)
        self.JOWL_C, self.JOWL_R = V(0, -0.036, 0.252), (0.064, 0.050, 0.040)
        self.CHEEK_R = (0.039, 0.035, 0.034)
        self.k_neck = 0.010
        # torso (romper + diaper volume)
        self.PELVIS = (V(0, 0.006, 0.056), (0.077, 0.069, 0.058))
        self.BELLY = (V(0, -0.008, 0.110), (0.081, 0.075, 0.068))
        self.CHEST = (V(0, 0.004, 0.168), (0.066, 0.058, 0.046))
        self.NECK = (V(0, 0.008, 0.188), V(0, 0.008, 0.226), 0.044, 0.040)
        self.COLLAR_Z = 0.203
        # arms (A-pose, 35 deg from vertical, a little forward)
        self.arm = {}
        for s, side in ((1, "L"), (-1, "R")):
            S = V(s * 0.062, 0.006, 0.180)
            dA = V(s * 0.72, -0.20, -0.66).normalized()
            E = S + dA * 0.047
            dF = V(s * 0.55, -0.50, -0.67).normalized()
            W = E + dF * 0.041
            Hc = W + dF * 0.021
            inward = V(-s, 0, 0)
            ta = W + dF * 0.010 + inward * 0.008 + V(0, -0.011, 0)
            tb = ta + inward * 0.004 + V(0, -0.008, -0.010)
            self.arm[side] = dict(S=S, E=E, W=W, H=Hc, dA=dA, dF=dF, ta=ta, tb=tb, s=s)
        # legs (hip flexed 35 deg forward, splayed, knees soft)
        self.leg = {}
        for s, side in ((1, "L"), (-1, "R")):
            Hp = V(s * 0.040, -0.012, 0.050)
            dT = V(s * 0.30, -0.55, -0.78).normalized()
            K = Hp + dT * 0.058
            dS = V(s * 0.12, -0.22, -0.968).normalized()
            A = K + dS * 0.050
            F = A + V(s * 0.004, -0.022, -0.011)
            toe = A + V(s * 0.006, -0.050, -0.014)
            self.leg[side] = dict(H=Hp, K=K, A=A, F=F, toe=toe, dT=dT, dS=dS, s=s)
        self.TUFT = [(V(0, 0.004, 0.379), (0.025, 0.020, 0.009)),
                     (V(0, 0.005, 0.383), V(0, -0.003, 0.409), 0.0105, 0.0048),
                     (V(0, -0.003, 0.409), V(0, -0.016, 0.415), 0.0048, 0.0028)]
        self._features()

    # ---- groups (each evaluated on its own bounding box, then smooth-unioned)
    def g_torso(self, P):
        d = sd_ellipsoid(P, *self.PELVIS)
        d = smin(d, sd_ellipsoid(P, *self.BELLY), 0.03)
        d = smin(d, sd_ellipsoid(P, *self.CHEST), 0.03)
        a, b, r1, r2 = self.NECK
        d = smin(d, sd_round_cone(P, a, b, r1, r2), 0.02)
        return d

    def g_head_base(self, P):
        d = sd_ellipsoid(P, self.HEAD_C, self.HEAD_R)
        d = smin(d, sd_ellipsoid(P, self.JOWL_C, self.JOWL_R), 0.025)
        for s in (1, -1):
            d = smin(d, sd_ellipsoid(P, V(s * 0.049, -0.047, 0.256), self.CHEEK_R), 0.02)
            # temples: wrap the face around the outer side of the big eyeballs
            d = smin(d, sd_ellipsoid(P, V(s * 0.060, -0.058, 0.288), (0.020, 0.025, 0.027)), 0.02)
        return d

    def g_head(self, P):
        return smin(self.g_head_only(P), self.g_tuft(P), 0.004)

    def g_head_only(self, P):
        d = self.g_head_base(P)
        d = smin(d, sd_ellipsoid(P, self.NOSE_C, (0.0085, 0.006, 0.0062)), 0.005)
        for s in (1, -1):
            ec = V(s * 0.095, 0.012, 0.281)
            e = sd_ellipsoid(P, ec, (0.0135, 0.018, 0.023))
            d = smin(d, e, 0.006)
            d = smax(d, -self.ear_bowl(P, s), 0.002)
        return d

    def ear_bowl(self, P, s):
        return sd_ellipsoid(P, V(s * 0.1055, 0.008, 0.281), (0.0065, 0.011, 0.015))

    def g_tuft(self, P):
        c, r = self.TUFT[0]
        d = sd_ellipsoid(P, c, r)
        for a, b, r1, r2 in self.TUFT[1:]:
            d = smin(d, sd_round_cone(P, a, b, r1, r2), 0.004)
        return d

    def g_arm(self, P, side):
        a = self.arm[side]
        d = sd_round_cone(P, a["S"], a["E"], 0.0295, 0.027)
        d = smin(d, sd_round_cone(P, a["E"], a["W"], 0.0265, 0.0215), 0.010)
        rot = frame_from_z(a["dF"])
        d = smin(d, sd_ellipsoid(P, a["H"], (0.023, 0.0195, 0.026), rot), 0.006)
        d = smin(d, sd_round_cone(P, a["ta"], a["tb"], 0.0075, 0.006), 0.004)
        return d

    def g_leg(self, P, side):
        l = self.leg[side]
        d = sd_round_cone(P, l["H"], l["K"], 0.039, 0.031)
        d = smin(d, sd_round_cone(P, l["K"], l["A"], 0.0295, 0.0215), 0.012)
        rot = frame_from_z(l["toe"] - l["A"], up=(0, 0, 1))
        d = smin(d, sd_ellipsoid(P, l["F"], (0.022, 0.0195, 0.033), frame_from_z(V(0, -1, -0.25))), 0.006)
        return d

    def groups(self):
        """(name, bbox lo, bbox hi, fn, k). The first entry (torso) is the base; every other
        group is smooth-blended with the torso only (radius k) and hard-unioned with the rest,
        so limbs that come close (hand by a thigh) never grow webbing."""
        def bb(pts, pad):
            pts = [Vector(p) for p in pts]
            lo = [min(p[i] for p in pts) - pad for i in range(3)]
            hi = [max(p[i] for p in pts) + pad for i in range(3)]
            return lo, hi
        out = []
        lo, hi = bb([V(0, 0, 0.0), V(0, 0, 0.23)], 0.10)
        out.append(("torso", lo, hi, self.g_torso, 0.0))
        lo, hi = bb([self.HEAD_C], 0.13)
        out.append(("head", lo, hi, self.g_head, self.k_neck))  # head + tuft
        for side in "LR":
            a = self.arm[side]
            lo, hi = bb([a["S"], a["E"], a["W"], a["H"], a["tb"]], 0.06)
            out.append(("arm_" + side, lo, hi, lambda P, s=side: self.g_arm(P, s), 0.016))
        for side in "LR":
            l = self.leg[side]
            lo, hi = bb([l["H"], l["K"], l["A"], l["F"], l["toe"]], 0.07)
            out.append(("leg_" + side, lo, hi, lambda P, s=side: self.g_leg(P, s), 0.018))
        return out

    # ---- face features (placed on the base head surface)
    def surface_y(self, x, z, fn=None):
        fn = fn or self.g_head_base
        lo, hi = -0.16, 0.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if fn(np.array([[x, mid, z]]))[0] > 0:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def _features(self):
        self.NOSE_C = V(0, self.surface_y(0, 0.263) + 0.0026, 0.263)
        self.EYE_R, self.EYE_M, self.EYE_DEPTH = 0.0205, 0.0006, 0.0112
        self.eye = {}
        for s, side in ((1, "L"), (-1, "R")):
            x, z = s * 0.041, 0.284
            self.eye[side] = V(x, self.surface_y(x, z) + self.EYE_DEPTH, z)
        mz = 0.241
        self.MOUTH_C = V(0, self.surface_y(0, mz), mz)
        self.MOUTH_HW = 0.0088
        self.MOUTH_K = 28.0
        self.BUBBLE = (self.MOUTH_C + V(0, 0.014, -0.003), (0.016, 0.011, 0.011))
        self.TONGUE = (self.MOUTH_C + V(0, 0.012, -0.0102), (0.0105, 0.008, 0.0042))
        self.CHEEK_PT = {}
        for s, side in ((1, "L"), (-1, "R")):
            x, z = s * 0.057, 0.262
            self.CHEEK_PT[side] = V(x, self.surface_y(x, z), z)

    def mouth_space(self, P):
        m = self.MOUTH_C
        u = P[:, 0] - m.x
        v = P[:, 2] - m.z - self.MOUTH_K * u * u
        w = P[:, 1] - m.y
        return u, v, w

    def sd_mouth(self, P):
        u, v, w = self.mouth_space(P)
        q = np.stack([u, w - 0.0025, v], axis=1)
        slit = sd_ellipsoid(q, (0, 0, 0), (self.MOUTH_HW, 0.0075, 0.00125))
        return smin(slit, sd_ellipsoid(P, *self.BUBBLE), 0.004)

    def details(self):
        """(lo, hi, op(P, d) -> d) applied after the union, in order."""
        out = []
        pad = lambda c, r: ([c[i] - r for i in range(3)], [c[i] + r for i in range(3)])
        R = self.EYE_R + self.EYE_M
        for side in "LR":
            c = self.eye[side]
            out.append((*pad(c, R + 0.01), lambda P, d, c=c: smax(d, -sd_sphere(P, c, R), 0.0025)))
        mlo, mhi = pad(self.MOUTH_C + V(0, 0.01, -0.004), 0.034)
        out.append((mlo, mhi, lambda P, d: smax(d, -self.sd_mouth(P), 0.0009)))
        out.append((mlo, mhi, lambda P, d: smin(d, sd_ellipsoid(P, *self.TONGUE), 0.002)))
        for side in "LR":
            a, l = self.arm[side], self.leg[side]
            Lu = (a["E"] - a["S"]).length
            Lt = (l["K"] - l["H"]).length
            items = [
                (a["W"] + a["dF"] * 0.002, a["dF"], 0.0016, 0.0019, 0.03),          # wrist crease
                (a["E"], (a["dA"] + a["dF"]).normalized(), 0.0008, 0.003, 0.032),   # elbow
                (a["S"] + a["dA"] * (0.55 * Lu), a["dA"], -0.0010, 0.0016, 0.036),  # sleeve hem
                (l["A"] + l["dS"] * 0.002, l["dS"], 0.0016, 0.0021, 0.034),         # ankle crease
                (l["K"], (l["dT"] + l["dS"]).normalized(), 0.0014, 0.0030, 0.042),  # knee
                (l["H"] + l["dT"] * (0.74 * Lt), l["dT"], 0.0011, 0.0022, 0.045),  # thigh roll
                (l["H"] + l["dT"] * (0.40 * Lt), l["dT"], -0.0011, 0.0017, 0.05),  # shorts hem
            ]
            for c, ax, dep, wid, reach in items:
                lo, hi = pad(c, reach + 0.01)
                out.append((lo, hi, lambda P, d, c=c, ax=ax, dep=dep, wid=wid, reach=reach:
                            d + ring(P, c, ax, dep, wid, reach)))
        c = V(0, 0.008, self.COLLAR_Z)
        lo, hi = pad(c, 0.07)
        out.append((lo, hi, lambda P, d: d + ring(P, c, (0, 0, 1), -0.0010, 0.0017, 0.058)))
        return out

    # ---- evaluation
    def eval_points(self, P, want_groups=False):
        P = np.asarray(P, dtype=np.float64)
        gd = {}
        base = None
        for name, lo, hi, fn, k in self.groups():
            m = np.all((P >= lo) & (P <= hi), axis=1)
            g = np.full(len(P), 0.05)
            if m.any():
                g[m] = fn(P[m])
            if base is None:
                base, d = g, g.copy()
            elif m.any():
                d[m] = np.minimum(d[m], smin(base[m], g[m], k))
            gd[name] = g
        if want_groups:
            for name, fn in (("head", self.g_head_only), ("tuft", self.g_tuft)):
                gd[name] = fn(P)
        for lo, hi, op in self.details():
            m = np.all((P >= lo) & (P <= hi), axis=1)
            if m.any():
                d[m] = op(P[m], d[m])
        return (d, gd) if want_groups else d

    def eval_grid(self, vs):
        lo = np.array([-0.17, -0.15, -0.12])
        hi = np.array([0.17, 0.12, 0.43])
        n = np.ceil((hi - lo) / vs).astype(int) + 1
        n[0] += (n[0] + 1) % 2  # odd count -> x = 0 is a grid plane (mirror symmetric)
        lo[0] = -vs * (n[0] - 1) / 2
        D = np.full(tuple(n), 0.05, dtype=np.float32)
        axes = [lo[i] + vs * np.arange(n[i]) for i in range(3)]

        def block(blo, bhi):
            i0 = [max(0, int(math.floor((blo[i] - lo[i]) / vs))) for i in range(3)]
            i1 = [min(n[i], int(math.ceil((bhi[i] - lo[i]) / vs)) + 1) for i in range(3)]
            g = np.meshgrid(*[axes[i][i0[i]:i1[i]] for i in range(3)], indexing="ij")
            P = np.stack([a.ravel() for a in g], axis=1)
            sl = tuple(slice(i0[i], i1[i]) for i in range(3))
            return sl, P, tuple(i1[i] - i0[i] for i in range(3))

        T = None
        for name, blo, bhi, fn, k in self.groups():
            sl, P, shp = block(blo, bhi)
            g = fn(P).reshape(shp)
            if T is None:
                D[sl] = np.minimum(D[sl], g)
                T = D.copy()
                continue
            D[sl] = np.minimum(D[sl], smin(T[sl].astype(np.float64), g, k)).astype(np.float32)
        del T
        for blo, bhi, op in self.details():
            sl, P, shp = block(blo, bhi)
            cur = D[sl].astype(np.float64).ravel()
            D[sl] = op(P, cur).reshape(shp).astype(np.float32)
        return D, lo, vs


def polygonize(shape, vs, name):
    D, lo, vs = shape.eval_grid(vs)
    g = openvdb.FloatGrid(0.05)
    g.copyFromArray(D)
    pts, tris, quads = g.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    pts = pts.astype(np.float64) * vs + lo
    me = bpy.data.meshes.new(name)
    faces = [tuple(q) for q in quads.tolist()] + [tuple(t) for t in tris.tolist()]
    me.from_pydata(pts.tolist(), [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=vs * 0.05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def sdf_gradient(shape, P, h=0.0003):
    g = np.zeros_like(P)
    for i in range(3):
        e = np.zeros(3)
        e[i] = h
        g[:, i] = (shape.eval_points(P + e) - shape.eval_points(P - e)) / (2 * h)
    return g


def project_relax(ob, shape, iters=3, lam=0.35):
    """Tangential Laplacian relax + Newton projection back onto the implicit surface."""
    me = ob.data
    n = len(me.vertices)
    P = np.zeros(n * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    E = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    deg = np.bincount(E.ravel(), minlength=n).astype(np.float64)
    for it in range(iters + 1):
        for _ in range(2):
            d = shape.eval_points(P)
            g = sdf_gradient(shape, P)
            gg = np.maximum(np.einsum("ij,ij->i", g, g), 1e-12)
            P = P - (d / gg)[:, None] * g
        if it == iters:
            break
        acc = np.zeros_like(P)
        np.add.at(acc, E[:, 0], P[E[:, 1]])
        np.add.at(acc, E[:, 1], P[E[:, 0]])
        lap = acc / np.maximum(deg, 1)[:, None] - P
        nrm = g / np.sqrt(gg)[:, None]
        lap -= np.einsum("ij,ij->i", lap, nrm)[:, None] * nrm
        P = P + lam * lap
    me.vertices.foreach_set("co", P.ravel())
    me.update()


def detail_weights(shape, P):
    """Decimation protection: face features 1, hands/ears/feet less, body 0."""
    w = 0.35 * sstep(0.17, 0.21, P[:, 2])  # whole head: keep the silhouette round
    f = np.exp(-(((P[:, 0]) / 0.075) ** 2 + ((P[:, 2] - 0.27) / 0.055) ** 2)) * (P[:, 1] < -0.02)
    w = np.maximum(w, f)
    for side in "LR":
        c = shape.eye[side]
        w = np.maximum(w, np.exp(-(_len(P - np.asarray(c)) / 0.03) ** 2))
    w = np.maximum(w, np.exp(-(_len(P - np.asarray(shape.MOUTH_C + V(0, 0.008, -0.003))) / 0.022) ** 2))
    for side in "LR":
        w = np.maximum(w, 0.5 * np.exp(-(_len(P - np.asarray(shape.arm[side]["H"])) / 0.035) ** 2))
    return np.clip(w, 0, 1)


def decimate_to(ob, shape, target_tris, factor=6.0):
    me = ob.data
    n = len(me.vertices)
    P = np.zeros(n * 3)
    me.vertices.foreach_get("co", P)
    w = detail_weights(shape, P.reshape(n, 3))
    vg = ob.vertex_groups.new(name="detail")
    for i in np.nonzero(w > 0.01)[0]:
        vg.add([int(i)], float(w[i]), "REPLACE")
    bpy.context.view_layer.objects.active = ob
    tris0 = sum(len(p.vertices) - 2 for p in me.polygons)
    ratio = target_tris / tris0
    for attempt in range(4):
        m = ob.modifiers.new("dec", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = ratio
        m.vertex_group = "detail"
        m.vertex_group_factor = factor
        m.invert_vertex_group = True  # group weight 1 = keep detail
        m.use_collapse_triangulate = True
        t = C.tri_count(ob)[0]
        if abs(t - target_tris) <= target_tris * 0.006 or attempt == 3:
            break
        ob.modifiers.remove(m)
        ratio *= target_tris / t
    bpy.ops.object.modifier_apply(modifier="dec")
    if "detail" in ob.vertex_groups:
        ob.vertex_groups.remove(ob.vertex_groups["detail"])


# ---------------------------------------------------------------- UV layout
FACE_UV = (0.0, 0.5, 0.5, 1.0)   # planar front projection of the face (25 % of the atlas)
EYE_UV = (0.5, 0.5, 1.0, 1.0)    # eyeball texture (shared by both eyes)
REST_UV = (0.0, 0.0, 1.0, 0.5)   # everything else (smart project, shelf packed)
FACE_X, FACE_Z = (-0.097, 0.097), (0.186, 0.38)


def face_planar_mask(shape, cent, nrm, gd_head, gd_other):
    m = (nrm[:, 1] < -0.30) & (np.abs(cent[:, 0]) < 0.086)
    m &= (cent[:, 2] > FACE_Z[0] + 0.012) & (cent[:, 2] < FACE_Z[1] - 0.008)
    m &= gd_head < gd_other
    for side in "LR":  # drop the hidden socket wall behind the rim (it would fold under the lid)
        e = np.asarray(shape.eye[side])
        behind = -(cent[:, 1] - e[1]) < shape.EYE_DEPTH - 0.0004
        m &= ~(behind & (_len(cent - e) < shape.EYE_R + shape.EYE_M + 0.0015))
    m &= shape.sd_mouth(cent) > 0.0025
    m &= sd_ellipsoid(cent, *shape.TONGUE) > 0.002
    return m


def shelf_pack(islands, box):
    """islands: list of (face indices, uv array view getter). Packs bounding boxes into
    box=(u0, v0, u1, v1) with one uniform scale (largest that fits)."""
    u0, v0, u1, v1 = box
    W, H = u1 - u0, v1 - v0
    sizes = [(i, bb[2] - bb[0], bb[3] - bb[1]) for i, bb in enumerate(islands)]
    order = sorted(sizes, key=lambda s: -s[2])
    pad = 0.006

    def place(scale):
        x = y = row_h = 0.0
        pos = {}
        for i, w, h in order:
            w, h = w * scale + pad, h * scale + pad
            if x + w > W:
                x, y = 0.0, y + row_h
                row_h = 0.0
            pos[i] = (x, y)
            x += w
            row_h = max(row_h, h)
        return pos, y + row_h

    lo, hi = 0.01, 10.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if place(mid)[1] <= H:
            lo = mid
        else:
            hi = mid
    pos, _ = place(lo)
    return lo, {i: (u0 + p[0] + pad / 2, v0 + p[1] + pad / 2) for i, p in pos.items()}


def uv_overlaps(faces, uv, size=512):
    """Faces whose UV triangles cover texels already covered by another face."""
    owner = -np.ones((size, size), dtype=np.int64)
    bad = set()
    for f in faces:
        pts = np.array([l[uv].uv[:] for l in f.loops]) * size
        for k in range(1, len(pts) - 1):
            a, b, c = pts[0], pts[k], pts[k + 1]
            x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
            x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
            xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1, size)), np.arange(max(y0, 0), min(y1, size)))
            px = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if not len(px) or abs(den) < 1e-12:
                continue
            l1 = ((b[1] - c[1]) * (px[:, 0] - c[0]) + (c[0] - b[0]) * (px[:, 1] - c[1])) / den
            l2 = ((c[1] - a[1]) * (px[:, 0] - c[0]) + (a[0] - c[0]) * (px[:, 1] - c[1])) / den
            m = (l1 > 0.01) & (l2 > 0.01) & (1 - l1 - l2 > 0.01)
            p = px[m].astype(int)
            prev = owner[p[:, 1], p[:, 0]]
            hit = prev[(prev >= 0) & (prev != f.index)]
            if len(hit):
                bad.add(f.index)
                bad.update(int(h) for h in hit)
            owner[p[:, 1], p[:, 0]] = f.index
    return bad


def layout_uvs(ob, shape):
    me = ob.data
    n = len(me.polygons)
    cent = np.zeros(n * 3)
    nrm = np.zeros(n * 3)
    me.polygons.foreach_get("center", cent)
    me.polygons.foreach_get("normal", nrm)
    cent, nrm = cent.reshape(n, 3), nrm.reshape(n, 3)
    _, gd = shape.eval_points(cent, want_groups=True)
    other = np.minimum.reduce([gd[g] for g in gd if g not in ("head",)])
    planar = face_planar_mask(shape, cent, nrm, gd["head"], other)
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    # smart project the rest
    me.polygons.foreach_set("select", (~planar).tolist())
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.002, area_weight=0.0,
                             correct_aspect=False, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    fu0, fv0, fu1, fv1 = FACE_UV
    for f in bm.faces:
        if planar[f.index]:
            for l in f.loops:
                x, z = l.vert.co.x, l.vert.co.z
                l[uv].uv = (fu0 + (x - FACE_X[0]) / (FACE_X[1] - FACE_X[0]) * (fu1 - fu0),
                            fv0 + (z - FACE_Z[0]) / (FACE_Z[1] - FACE_Z[0]) * (fv1 - fv0))
    # islands of the rest (faces connected through edges with matching UVs); faces whose
    # smart-project UVs fold over other faces become their own islands
    rest = [f for f in bm.faces if not planar[f.index]]
    lone = uv_overlaps(rest, uv)
    parent = {f.index: f.index for f in rest}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for f in rest:
        for l in f.loops:
            o = l.link_loop_radial_next
            g = o.face
            if g is f or planar[g.index] or f.index in lone or g.index in lone:
                continue
            a1, a2 = l[uv].uv, l.link_loop_next[uv].uv
            b1, b2 = o.link_loop_next[uv].uv, o[uv].uv
            if (a1 - b1).length < 1e-6 and (a2 - b2).length < 1e-6:
                ra, rb = find(f.index), find(g.index)
                if ra != rb:
                    parent[ra] = rb
    groups = {}
    for f in rest:
        groups.setdefault(find(f.index), []).append(f)
    isl = list(groups.values())
    bbs = []
    for fs in isl:
        us = [l[uv].uv.x for f in fs for l in f.loops]
        vs_ = [l[uv].uv.y for f in fs for l in f.loops]
        bbs.append((min(us), min(vs_), max(us), max(vs_)))
    scale, pos = shelf_pack(bbs, REST_UV)
    for i, fs in enumerate(isl):
        bx, by = bbs[i][0], bbs[i][1]
        px, py = pos[i]
        for f in fs:
            for l in f.loops:
                u_, v_ = l[uv].uv
                l[uv].uv = (px + (u_ - bx) * scale, py + (v_ - by) * scale)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("select", [False] * n)
    return int(planar.sum()), len(isl), len(lone)


# ---------------------------------------------------------------- texture painting
def hexc(h):
    return np.array(C.hex_to_srgb(C.PALETTE[C.pal_index(h)]))


SKIN, SKIN_D, CLOTH, CLOTH_D = "f8dec8", "f1b99a", "b8e0ff", "85c1f2"
HAIR, CHEEK, BROW, LASH = "f6d27a", "ffb3c7", "c98a68", "5a3b3a"
MOUTH_IN, TONGUE, WHITE = "b23e4b", "ff8faf", "ffffff"
IRIS_RING, IRIS_TOP, IRIS_LOW, SCLERA_SH = "5a3b3a", "5a3b3a", "9c6248", "c9b6f0"


def mix(a, b, w):
    w = np.clip(w, 0, 1)[:, None]
    return a * (1 - w) + b * w


def limb_t(P, a, b):
    ab = np.asarray(b - a)
    return (P - np.asarray(a)) @ ab / float(ab @ ab)


def paint_colour(shape, P):
    """sRGB base colour at rest-space points (palette colours, soft antialiased edges)."""
    n = len(P)
    _, gd = shape.eval_points(P, want_groups=True)
    names = list(gd)
    G = np.stack([gd[k] for k in names], 1)
    grp = np.array(names)[np.argmin(G, 1)]
    col = np.tile(hexc(SKIN), (n, 1))
    cloth = np.zeros(n)
    trim = np.zeros(n)
    tor = grp == "torso"
    z = P[:, 2]
    # neck opening: skin only above the collar line AND inside the neck ring (the shoulders
    # stay cloth even where they rise above the collar height)
    rn = np.sqrt(P[:, 0] ** 2 + ((P[:, 1] - 0.008) / 0.9) ** 2)
    neck = sstep(shape.COLLAR_Z - 0.0006, shape.COLLAR_Z + 0.0006, z) * sstep(0.0525, 0.0505, rn)
    cloth = np.where(tor, 1 - neck, cloth)
    rim = np.maximum(sstep(shape.COLLAR_Z - 0.0072, shape.COLLAR_Z - 0.0062, z) * sstep(0.058, 0.054, rn),
                     sstep(0.0455, 0.0475, rn) * sstep(0.0585, 0.0565, rn) * sstep(shape.COLLAR_Z - 0.007, shape.COLLAR_Z, z))
    trim = np.where(tor, rim * (1 - neck), trim)
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        m = grp == "arm_" + side
        t = limb_t(P, a["S"], a["E"])
        cloth = np.where(m, sstep(0.565, 0.545, t), cloth)
        trim = np.where(m, sstep(0.455, 0.475, t) * sstep(0.565, 0.545, t), trim)
        m = grp == "leg_" + side
        t = limb_t(P, l["H"], l["K"])
        cloth = np.where(m, sstep(0.415, 0.395, t), cloth)
        trim = np.where(m, sstep(0.315, 0.335, t) * sstep(0.415, 0.395, t), trim)
    # romper: light blue with soft white dots, darker blue piping at the hems
    q = P / 0.024
    dots = _len(q - np.round(q)) * 0.024
    body = mix(np.tile(hexc(CLOTH), (n, 1)), np.tile(hexc(WHITE), (n, 1)), sstep(0.0042, 0.0034, dots) * 0.85)
    body = mix(body, np.tile(hexc(CLOTH_D), (n, 1)), trim)
    col = mix(col, body, cloth)
    # hair tuft
    hair = sstep(-0.0008, 0.0008, gd["head"] - gd["tuft"]) * (z > 0.36)
    col = mix(col, np.tile(hexc(HAIR), (n, 1)), hair)
    head = (grp == "head") | (grp == "tuft")
    hw = head.astype(np.float64)
    # face paint
    for s, side in ((1, "L"), (-1, "R")):
        cp = np.asarray(shape.CHEEK_PT[side])
        r = _len((P - cp) / np.array([0.0175, 0.02, 0.0125]))
        col = mix(col, np.tile(hexc(CHEEK), (n, 1)), sstep(1.0, 0.45, r) * 0.9 * hw)
        e = np.asarray(shape.eye[side])
        bcx, bcz = e[0] + s * 0.002, e[2] + 0.0295
        xn = (P[:, 0] - bcx) / 0.0115
        zc = bcz + 0.0042 * (1 - xn ** 2)
        thick = 0.0014 * np.sqrt(np.clip(1 - xn ** 2, 0, 1)) + 1e-5
        brow = sstep(thick, thick * 0.4, np.abs(z - zc)) * (np.abs(xn) < 1) * (P[:, 1] < e[1])
        col = mix(col, np.tile(hexc(BROW), (n, 1)), brow * 0.78 * hw)
        dist = _len(P - e) - (shape.EYE_R + shape.EYE_M)
        lim = np.where(z > e[2] - 0.003, 0.0024, 0.0010)
        lash = sstep(lim, lim * 0.75, dist) * (P[:, 1] < e[1] + 0.006)
        col = mix(col, np.tile(hexc(LASH), (n, 1)), lash * hw)
        eb = shape.ear_bowl(P, s)
        col = mix(col, np.tile(hexc(SKIN_D), (n, 1)), sstep(0.0016, 0.0004, eb) * 0.85 * hw)
    nt = _len(P - np.asarray(shape.NOSE_C + V(0, -0.005, 0.001)))
    col = mix(col, np.tile(hexc(CHEEK), (n, 1)), sstep(0.0065, 0.002, nt) * 0.35 * hw)
    sm = shape.sd_mouth(P)
    col = mix(col, np.tile(hexc(MOUTH_IN), (n, 1)), sstep(0.0011, 0.0003, sm) * hw)
    tg = sd_ellipsoid(P, *shape.TONGUE)
    col = mix(col, np.tile(hexc(TONGUE), (n, 1)), sstep(0.0009, 0.0002, tg) * hw)
    return col


def paint_eye(img_px, size):
    """Eye texture in EYE_UV: sclera (lid shadow on the upper half), big iris with a dark
    rim and a lighter lower half, round pupil, one big + one small catchlight (upper left)."""
    u0, v0, u1, v1 = EYE_UV
    w = int((u1 - u0) * size)
    a = (np.arange(w) + 0.5) / w * 2 - 1
    A, B = np.meshgrid(a, a, indexing="xy")  # A = x/R, B = z/R
    R = 1.0
    ri = 0.78
    rp = 0.46 * ri
    rho = np.sqrt(A * A + B * B)
    flat = lambda h: np.tile(hexc(h), (A.size, 1))
    aa = 1.6 / w
    col = flat(WHITE)
    col = mix(col, flat(SCLERA_SH), (0.55 * sstep(-0.35, 0.95, B)).ravel())
    iris = mix(flat(IRIS_TOP), flat(IRIS_LOW), sstep(-0.05, -0.72, B).ravel() * 0.75)
    iris = mix(iris, flat("7a3e3a"), (sstep(rp, rp * 1.6, rho) * sstep(ri * 0.95, ri * 0.7, rho)
                                      * sstep(0.3, -0.2, B)).ravel() * 0.6)
    iris = mix(iris, flat(IRIS_RING), sstep(ri * 0.8, ri * 0.97, rho).ravel())
    iris = mix(iris, flat(IRIS_RING), sstep(rp + aa, rp - aa, rho).ravel())
    col = mix(col, iris, sstep(ri + aa, ri - aa, rho).ravel())
    for cx, cz, cr in ((-0.30 * ri, 0.34 * ri, 0.24 * ri), (0.32 * ri, -0.36 * ri, 0.09 * ri)):
        d = np.sqrt((A - cx) ** 2 + (B - cz) ** 2)
        col = mix(col, flat(WHITE), sstep(cr + aa, cr - aa, d).ravel())
    ox, oy = int(u0 * size), int(v0 * size)
    img_px[oy:oy + w, ox:ox + w, :3] = col.reshape(w, w, 3)
    return ri


def bake_texture(ob, shape, size, path):
    """Rasterise every triangle into the atlas at 'size' px, evaluating paint_colour() at
    the texel's rest-space position; the eye quadrant is painted procedurally."""
    me = ob.data
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tri_v = np.zeros(nt * 3, dtype=np.int64)
    tri_l = np.zeros(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tri_v)
    me.loop_triangles.foreach_get("loops", tri_l)
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    uvs = np.zeros(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uvs)
    uvs = uvs.reshape(-1, 2) * size
    tri_v, tri_l = tri_v.reshape(nt, 3), tri_l.reshape(nt, 3)
    pix, pos = [], []
    for t in range(nt):
        uv = uvs[tri_l[t]]
        p3 = co[tri_v[t]]
        x0, y0 = np.floor(uv.min(0) - 1).astype(int)
        x1, y1 = np.ceil(uv.max(0) + 1).astype(int)
        xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1, size)), np.arange(max(y0, 0), min(y1, size)))
        px = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
        if not len(px):
            continue
        a, b, c = uv
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (px[:, 0] - c[0]) + (c[0] - b[0]) * (px[:, 1] - c[1])) / den
        l2 = ((c[1] - a[1]) * (px[:, 0] - c[0]) + (a[0] - c[0]) * (px[:, 1] - c[1])) / den
        l3 = 1 - l1 - l2
        e = -0.9 / max(np.abs(uv.max(0) - uv.min(0)).max(), 1.0)  # ~1 px conservative edge
        m = (l1 >= e) & (l2 >= e) & (l3 >= e)
        if not m.any():
            continue
        L = np.clip(np.stack([l1[m], l2[m], l3[m]], 1), 0, 1)
        L /= L.sum(1, keepdims=True)
        pix.append(px[m].astype(int))
        pos.append(L @ p3)
    pix = np.concatenate(pix)
    pos = np.concatenate(pos)
    colr = paint_colour(shape, pos)
    img = np.zeros((size, size, 4))
    filled = np.zeros((size, size), bool)
    img[pix[:, 1], pix[:, 0], :3] = colr
    filled[pix[:, 1], pix[:, 0]] = True
    # dilate 8 px so mip levels and seams never sample black
    for _ in range(8):
        acc = np.zeros((size, size, 3))
        cnt = np.zeros((size, size))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(img[:, :, :3] * filled[:, :, None], dx, 1), dy, 0)
            cnt += np.roll(np.roll(filled, dx, 1), dy, 0)
        grow = (~filled) & (cnt > 0)
        img[grow, :3] = acc[grow] / cnt[grow][:, None]
        filled |= grow
    img[~filled, :3] = hexc(SKIN)
    paint_eye(img, size)
    img[:, :, 3] = 1.0
    im = bpy.data.images.new(NAME + "_base", size, size, alpha=False)
    im.pixels.foreach_set(img.astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    im.filepath = path
    im.source = "FILE"
    im.reload()
    return im


# ---------------------------------------------------------------- eyes
def build_eyeball(shape, side, mat):
    R = shape.EYE_R
    me = bpy.data.meshes.new("%s_eye_%s" % (NAME, side))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=R)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
    uv = bm.loops.layers.uv.new("UVMap")
    u0, v0, u1, v1 = EYE_UV
    for f in bm.faces:
        for l in f.loops:
            x, z = l.vert.co.x / R, l.vert.co.z / R
            l[uv].uv = (u0 + (x * 0.97 + 1) / 2 * (u1 - u0), v0 + (z * 0.97 + 1) / 2 * (v1 - v0))
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = shape.eye[side]
    return ob


# ---------------------------------------------------------------- materials
def export_material(name, img, roughness):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.5
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


# ---------------------------------------------------------------- skeleton
def bone_layout(shape):
    B = {}  # name: (head, tail, parent, deform)
    B["root"] = (V(0, 0, 0), V(0, 0, 0.05), None, False)
    B["hips"] = (V(0, 0.004, 0.030), V(0, 0.004, 0.085), "root", True)
    B["spine"] = (V(0, 0.004, 0.085), V(0, 0.002, 0.140), "hips", True)
    B["chest"] = (V(0, 0.002, 0.140), V(0, 0.006, 0.192), "spine", True)
    B["neck"] = (V(0, 0.006, 0.192), V(0, 0.006, 0.222), "chest", True)
    B["head"] = (V(0, 0.006, 0.222), V(0, 0.0, 0.385), "neck", True)
    m = shape.MOUTH_C
    B["jaw"] = (V(0, m.y + 0.055, m.z + 0.012), V(0, m.y + 0.008, m.z - 0.012), "head", True)
    for side in "LR":
        c = shape.eye[side]
        B["eye_" + side] = (c, c + V(0, -0.025, 0), "head", False)
    tb = shape.TUFT[1][0]
    B["hair_tuft"] = (tb, shape.TUFT[2][1], "head", True)
    for side in "LR":
        a, l, s = shape.arm[side], shape.leg[side], shape.arm[side]["s"]
        B["shoulder_" + side] = (V(s * 0.020, 0.006, 0.180), a["S"], "chest", True)
        B["upperarm_" + side] = (a["S"], a["E"], "shoulder_" + side, True)
        B["forearm_" + side] = (a["E"], a["W"], "upperarm_" + side, True)
        hand_end = a["W"] + a["dF"] * 0.024
        B["hand_" + side] = (a["W"], hand_end, "forearm_" + side, True)
        B["finger_" + side] = (hand_end, hand_end + a["dF"] * 0.018, "hand_" + side, True)
        B["thumb_" + side] = (a["ta"], a["tb"], "hand_" + side, True)
        B["thigh_" + side] = (l["H"], l["K"], "hips", True)
        B["shin_" + side] = (l["K"], l["A"], "thigh_" + side, True)
        B["foot_" + side] = (l["A"], l["toe"], "shin_" + side, True)
    return B


def make_armature(B):
    ad = bpy.data.armatures.new(NAME + "_rig")
    arm = bpy.data.objects.new(NAME, ad)  # armature object carries the asset name
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for n, (h, t, par, deform) in B.items():
        eb = ad.edit_bones.new(n)
        eb.head, eb.tail = h, t
        eb.use_deform = deform
        d = (t - h).normalized()
        eb.align_roll(Vector((0, -1, 0)) if abs(d.y) < 0.9 else Vector((0, 0, 1)))
        ebs[n] = eb
    for n, (h, t, par, _) in B.items():
        if par:
            ebs[n].parent = ebs[par]
            ebs[n].use_connect = (B[par][1] - h).length < 1e-6
    bpy.ops.object.mode_set(mode="OBJECT")
    ad.display_type = "STICK"
    return arm


def seg_param(P, a, b):
    a, b = np.asarray(a), np.asarray(b)
    ab = b - a
    t = (P - a) @ ab / float(ab @ ab)
    tc = np.clip(t, 0, 1)
    return t, _len(P - (a + tc[:, None] * ab))


def chain_weights(P, segs, sharp=4.0, eps=0.003):
    """Inverse-distance blend over bone segments: {bone: weight array}."""
    w = {}
    for bone, a, b in segs:
        _, d = seg_param(P, a, b)
        w[bone] = 1.0 / (d + eps) ** sharp
    tot = sum(w.values())
    return {k: v / tot for k, v in w.items()}


def compute_weights(shape, B, P):
    _, gd = shape.eval_points(P, want_groups=True)
    names = list(gd)
    G = np.stack([gd[k] for k in names], 1)
    gmin = G.min(1)
    Wg = np.exp(-(G - gmin[:, None]) / 0.004)
    Wg /= Wg.sum(1, keepdims=True)
    out = {}

    def add(bone, w):
        out[bone] = out.get(bone, 0.0) + w

    z = P[:, 2]
    # torso: hips -> spine -> chest -> neck by height (smooth tents)
    knots = [("hips", 0.050), ("spine", 0.110), ("chest", 0.166), ("neck", 0.214)]
    tw = {}
    for i, (bn, zc) in enumerate(knots):
        lo = knots[i - 1][1] if i else -1.0
        hi = knots[i + 1][1] if i + 1 < len(knots) else 1.0
        up = sstep(lo, zc, z) if i else np.ones_like(z)
        dn = sstep(hi, zc, z) if i + 1 < len(knots) else np.ones_like(z)
        tw[bn] = up * dn
    tot = sum(tw.values())
    for bn in tw:
        add(bn, Wg[:, names.index("torso")] * tw[bn] / tot)
    # head (+ neck blend under the chin, jaw on the lower lip / chin, tuft)
    u, v, w = shape.mouth_space(P)
    headw = sstep(0.200, 0.226, z)
    jaw = 0.85 * sstep(0.0008, -0.0015, v) * sstep(0.058, 0.040, np.abs(u)) \
        * sstep(0.050, 0.030, w) * sstep(0.204, 0.214, z)
    hg = Wg[:, names.index("head")]
    add("neck", hg * (1 - headw))
    add("head", hg * headw * (1 - jaw))
    add("jaw", hg * headw * jaw)
    tg = Wg[:, names.index("tuft")]
    tuftw = sstep(0.386, 0.402, z)
    add("hair_tuft", tg * tuftw)
    add("head", tg * (1 - tuftw))
    for side in "LR":
        ga = Wg[:, names.index("arm_" + side)]
        segs = [(b + side, B[b + side][0], B[b + side][1])
                for b in ("upperarm_", "forearm_", "hand_", "finger_", "thumb_")]
        cw = chain_weights(P, segs, sharp=5.0)
        t, _ = seg_param(P, B["upperarm_" + side][0], B["upperarm_" + side][1])
        sh = sstep(0.30, -0.15, t)
        for bn, wv in cw.items():
            add(bn, ga * wv * (1 - sh))
        add("shoulder_" + side, ga * sh * 0.65)
        add("chest", ga * sh * 0.35)
        gl = Wg[:, names.index("leg_" + side)]
        segs = [(b + side, B[b + side][0], B[b + side][1]) for b in ("thigh_", "shin_", "foot_")]
        cw = chain_weights(P, segs, sharp=5.0)
        t, _ = seg_param(P, B["thigh_" + side][0], B["thigh_" + side][1])
        hp = sstep(0.22, -0.12, t)
        for bn, wv in cw.items():
            add(bn, gl * wv * (1 - hp))
        add("hips", gl * hp)
    bones = list(out)
    Wm = np.stack([out[b] for b in bones], 1)
    idx = np.argsort(-Wm, 1)[:, :4]
    top = np.take_along_axis(Wm, idx, 1)
    top[top < 0.01] = 0
    top /= top.sum(1, keepdims=True)
    return bones, idx, top


def skin(ob, arm, shape, B):
    n = len(ob.data.vertices)
    P = np.zeros(n * 3)
    ob.data.vertices.foreach_get("co", P)
    bones, idx, top = compute_weights(shape, B, P.reshape(n, 3))
    vg = {b: ob.vertex_groups.new(name=b) for b in bones}
    for i in range(n):
        for j in range(4):
            if top[i, j] > 0:
                vg[bones[idx[i, j]]].add([i], float(top[i, j]), "REPLACE")
    ob.parent = arm
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm


# ---------------------------------------------------------------- morph targets (displacement fields)
def open_eye_holes(ob, shape, keep=0.0013):
    """Delete the hidden socket wall that lies more than 'keep' inside the uncarved head
    (so a thin lid lining stays behind the rim), so each eye opening becomes a mesh
    boundary: the lid edge the blink morphs slide shut."""
    R = shape.EYE_R + shape.EYE_M
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    kill = set()
    faces = list(bm.faces)
    cen = np.array([f.calc_center_median()[:] for f in faces])
    dbase = shape.g_head_base(cen)
    for side in "LR":
        c = np.asarray(shape.eye[side])
        m = (_len(cen - c) < R + 0.0012) & (dbase < -keep)
        kill.update(faces[i] for i in np.nonzero(m)[0])
    # tidy the cut so the lid edge is a smooth loop: fill notches (a removed face with two kept
    # neighbours) and drop spikes (a kept face with two removed neighbours)
    region = set(f for f in faces if min((f.calc_center_median() - shape.eye[s]).length for s in "LR") < R + 0.004)

    def nb(f):
        return [g for e in f.edges for g in e.link_faces if g is not f]
    for _ in range(3):
        back = [f for f in kill if sum(g not in kill for g in nb(f)) >= 2]
        kill.difference_update(back)
    for _ in range(2):
        spikes = [f for f in region if f not in kill and sum(g in kill for g in nb(f)) >= 2]
        kill.update(spikes)
    bmesh.ops.delete(bm, geom=list(kill), context="FACES")
    # drop any small piece left floating behind the eyes
    bm.faces.ensure_lookup_table()
    seen, comps = set(), []
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        stack, comp = [f0], []
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    extra = [f for comp in comps[1:] for f in comp]
    bmesh.ops.delete(bm, geom=extra, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    kill |= set(extra)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return len(set(kill))


def refine_lids(ob, shape, radius=0.0115):
    """Split every triangle of the lids once (4 -> 1), so the lid edge has ~twice the
    vertices and the skin that slides over the eyeball has enough rows to bend smoothly;
    new vertices are projected back onto the implicit surface."""
    R = shape.EYE_R + shape.EYE_M
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    sel = set()
    for side in "LR":
        c = shape.eye[side]
        for f in bm.faces:
            if all((v.co - c).length < R + radius and -(v.co.y - c.y) > -0.002 for v in f.verts):
                sel.add(f)
    edges = list({e for f in sel for e in f.edges})
    old = len(bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.verts.ensure_lookup_table()
    new = [v for v in bm.verts[old:]]
    P = np.array([v.co[:] for v in new])
    for _ in range(2):
        d = shape.eval_points(P)
        gr = sdf_gradient(shape, P)
        P = P - (d / np.maximum(np.einsum("ij,ij->i", gr, gr), 1e-12))[:, None] * gr
    for v, p in zip(new, P):
        v.co = p
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return len(sel)


def lid_edges(ob, shape, reach=0.016):
    """Per eye: the hole boundary split into upper / lower lid edge (smoothed elevation per x),
    and for every vertex near the eye its surface (graph) distance to the nearest edge
    vertex plus that vertex's id -- the lid morphs follow the edge rigidly near it and fade
    out with that distance, so neighbouring vertices always move alike (no tearing)."""
    import heapq
    me = ob.data
    n = len(me.vertices)
    co = np.array([v.co[:] for v in me.vertices])
    E = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    boundary = np.array([v.is_boundary for v in bm.verts])
    bm.free()
    adj = [[] for _ in range(n)]
    for a, b in E:
        L = float(np.linalg.norm(co[a] - co[b]))
        adj[a].append((b, L))
        adj[b].append((a, L))
    shape.lid = {}
    for side in "LR":
        c = np.asarray(shape.eye[side])
        near = _len(co - c) < shape.EYE_R + 0.006
        bidx = np.nonzero(boundary & near)[0]
        assert len(bidx) > 12, "eye hole boundary not found (%s)" % side
        assert (shape.g_head_base(co[bidx]) > -0.004).all(), "eye hole boundary is not one clean ring"
        q = co[bidx] - c
        x, phi = q[:, 0], np.arctan2(q[:, 2], -q[:, 1])
        i0, i1 = np.argmin(x), np.argmax(x)
        t = (x - x[i0]) / max(x[i1] - x[i0], 1e-9)
        chord = phi[i0] + (phi[i1] - phi[i0]) * t
        up = phi >= chord
        chains = {}
        for nm, m in (("up", up | (np.arange(len(x)) == i0) | (np.arange(len(x)) == i1)),
                      ("lo", ~up | (np.arange(len(x)) == i0) | (np.arange(len(x)) == i1))):
            o = np.argsort(x[m])
            xs, ps = x[m][o], phi[m][o]
            ps = np.convolve(np.pad(ps, 1, mode="edge"), np.ones(3) / 3, mode="valid")
            chains[nm] = (xs, ps)
        def flood(sources):
            dist = np.full(n, np.inf)
            src = np.full(n, -1, dtype=np.int64)
            heap = []
            for k in sources:
                b = int(bidx[k])
                dist[b] = 0.0
                src[b] = k
                heapq.heappush(heap, (0.0, b))
            while heap:
                d, a = heapq.heappop(heap)
                if d > dist[a] or d > reach:
                    continue
                for b, L in adj[a]:
                    nd = d + L
                    if nd < dist[b]:
                        dist[b] = nd
                        src[b] = src[a]
                        heapq.heappush(heap, (nd, b))
            return dist, src
        k_all = np.arange(len(bidx))
        d_up, s_up = flood(k_all[up | (k_all == i0) | (k_all == i1)])
        d_lo, s_lo = flood(k_all[~up | (k_all == i0) | (k_all == i1)])
        shape.lid[side] = dict(x0=float(x[i0]), x1=float(x[i1]), up=chains["up"], lo=chains["lo"],
                               d_up=d_up, s_up=s_up, d_lo=d_lo, s_lo=s_lo, src_x=x, src_phi=phi)


def lid_field(shape, P, side, a_up, a_lo, lam, comp=0.25):
    """Eyelids slide over the eyeball by rotating about the eye's horizontal axis. Each lid
    edge vertex travels to the closure line (slightly past it, so closed lids overlap and no
    sliver of eyeball shows); skin follows its nearest edge vertex, fading out over 9.5 mm
    (upper) / 6.5 mm (lower) of surface distance. a_up / a_lo: travel (1 = closed, < 0 = opens
    wider); lam(xn): closure line as a fraction from the lower edge (0) to the upper (1)."""
    R = shape.EYE_R + shape.EYE_M
    c = np.asarray(shape.eye[side])
    L = shape.lid[side]
    q = P - c
    x, f, z = q[:, 0], -q[:, 1], q[:, 2]
    rho = np.sqrt(f * f + z * z)
    phi = np.arctan2(z, f)
    # upper / lower lid by the vertex's own elevation against the opening's mid line
    mid = (np.interp(x, *L["up"]) + np.interp(x, *L["lo"])) / 2
    upper = phi > mid
    src = np.where(upper, L["s_up"], L["s_lo"])
    ok = src >= 0
    sx = np.where(ok, L["src_x"][np.maximum(src, 0)], 0.0)
    sphi = np.where(ok, L["src_phi"][np.maximum(src, 0)], 0.0)
    phu = np.interp(sx, *L["up"])
    phl = np.interp(sx, *L["lo"])
    xm, hw = (L["x0"] + L["x1"]) / 2, (L["x1"] - L["x0"]) / 2
    xn = np.clip((sx - xm) / hw, -1, 1)
    phc = phl + (phu - phl) * lam(xn)
    ov = math.radians(1.2)
    # skin moves with the smoothed edge; within 1.5 mm of the edge a correction makes every
    # edge vertex land exactly on the closure line (clean lash line, no sawtooth)
    dist0 = np.where(ok, np.where(upper, L["d_up"], L["d_lo"]), 1.0)
    corr = np.where(upper, phu - sphi, phl - sphi) * (1 - sstep(0.0, 0.0015, dist0))
    d_up = (phc - ov * max(a_up - 0.5, 0) * 2 - phu + corr) * a_up
    d_lo = (phc + ov * max(a_lo - 0.5, 0) * 2 - phl + corr) * a_lo
    dist = dist0
    # linear fall-off spreads the stretch evenly over the band (no long chords that could
    # dip into the eyeball); the moving skin also puffs out a little, like a real lid
    g = np.where(upper, np.clip(dist / 0.0105, 0, 1), np.clip(dist / 0.0078, 0, 1))
    dphi = np.where(upper, d_up, d_lo) * (1 - g) * ok
    s = np.clip(np.where(upper, a_up, a_lo) * (1 - g), 0, 1) * ok
    outer = rho > R + 0.0012
    # the upper lid rides slightly in front of the lower one so its lash line stays visible
    puff = np.where(upper, 0.0024, 0.0012) * 4 * s * (1 - s) * (np.abs(dphi) > math.radians(8))
    rfloor = np.where(upper, R + 0.0018, R + 0.0012)
    rho2 = np.where(outer, np.maximum(R + (rho - R) * (1 - comp * s), rfloor) + puff, rho)
    phi2 = phi + dphi
    new = np.stack([x, -rho2 * np.cos(phi2), rho2 * np.sin(phi2)], 1) + c
    return (new - P) * ok[:, None]


def mouth_field(shape, P, hw, open_=0.0, up=0.0, corner_z=0.0, corner_x=0.0, pucker=0.0,
                lip_fwd=0.0, lower_fwd=0.0, lower_up=0.0, wide=1.15, cheek_up=0.0, cheek_out=0.0, square=0.0):
    u, v, w = shape.mouth_space(P)
    D = np.zeros_like(P)
    hwm = shape.MOUTH_HW
    near = sstep(0.045, 0.022, w)
    lo = 1.0 / (1.0 + np.exp(np.clip(v / 0.0007, -50, 50)))
    upw = 1.0 - lo
    un = np.clip(np.abs(u) / (hwm * wide), 0, 1)
    g = np.cos(np.pi / 2 * un) ** 0.8 if square <= 0 else np.clip(1 - un ** (2 + 4 * square), 0, 1) ** 0.5
    fx = sstep(0.050, 0.022, np.abs(u))
    fl = sstep(-0.042, -0.008, v)
    fu = sstep(0.016, 0.002, v)
    D[:, 2] += -open_ * lo * fl * (0.30 * fx + 0.70 * g)
    D[:, 2] += up * upw * fu * g
    lipl = lo * np.exp(-(u / 0.012) ** 2 - (v / 0.006) ** 2)
    D[:, 1] += -lower_fwd * lipl
    D[:, 2] += lower_up * lipl
    cw = np.exp(-((np.abs(u) - hwm) / 0.0055) ** 2 - (v / 0.0065) ** 2)
    D[:, 2] += corner_z * cw
    D[:, 0] += corner_x * np.sign(u) * cw
    pk = np.exp(-(v / 0.008) ** 2) * sstep(0.022, 0.008, np.abs(u))
    D[:, 0] += -pucker * np.clip(u / hwm, -1.3, 1.3) * pk
    lw = np.exp(-(u / 0.013) ** 2 - (v / 0.007) ** 2)
    D[:, 1] += -lip_fwd * lw
    # keep the field on the mouth / chin (the slit parabola would otherwise reach the eyes)
    dz = P[:, 2] - shape.MOUTH_C.z
    region = sstep(1.0, 0.7, np.sqrt((u / 0.042) ** 2 + (dz / np.where(dz < 0, 0.05, 0.03)) ** 2))
    D *= (near * hw * region)[:, None]
    for s, side in ((1, "L"), (-1, "R")):
        cp = np.asarray(shape.CHEEK_PT[side])
        cwt = np.exp(-(_len(P - cp) / 0.017) ** 2) * hw
        D[:, 2] += cheek_up * cwt
        D[:, 0] += s * cheek_out * cwt
        D[:, 1] += -0.5 * cheek_out * cwt
    return D


def brow_field(shape, P, hw, inner=0.0, outer=0.0, lift=0.0):
    D = np.zeros_like(P)
    for s, side in ((1, "L"), (-1, "R")):
        e = np.asarray(shape.eye[side])
        bx, bz = e[0] + s * 0.002, e[2] + 0.031
        r = (P[:, 0] - bx) * s / 0.0125
        bw = np.exp(-((P[:, 0] - bx) / 0.019) ** 2 - ((P[:, 2] - bz) / 0.012) ** 2) * (P[:, 1] < e[1] + 0.004) * hw
        D[:, 2] += (inner * sstep(0.7, -0.9, r) + outer * sstep(0.1, 1.0, r) + lift) * bw
    return D


def squish_field(shape, P, hw, side):
    cp = np.asarray(shape.CHEEK_PT[side])
    g = sdf_gradient(shape, cp[None, :])[0]
    nrm = g / np.linalg.norm(g)
    r = _len(P - cp)
    amt = -0.0085 * np.exp(-(r / 0.0135) ** 2) + 0.0024 * np.exp(-((r - 0.021) / 0.0065) ** 2)
    return nrm[None, :] * (amt * hw)[:, None]


MORPHS = ["blink", "blink_L", "blink_R", "eyes_happy", "eyes_sleepy", "eyes_closed", "eyes_wide",
          "smile", "smile_open", "frown", "pout", "cry", "mouth_open", "mouth_o", "mouth_suck", "chew",
          "brows_sad", "brows_up", "cheek_squish_L", "cheek_squish_R"]


def morph_fields(shape, P):
    _, gd = shape.eval_points(P, want_groups=True)
    hw = sstep(-0.0015, 0.0025, gd["torso"] - gd["head"])
    lid = lambda side, au, al, lam, comp=0.5: lid_field(shape, P, side, au, al, lam, comp)
    both = lambda au, al, lam, comp=0.5: lid("L", au, al, lam, comp) + lid("R", au, al, lam, comp)
    flat = lambda k: (lambda xn: np.full_like(xn, k))
    F = {}
    F["blink"] = both(1, 1, flat(0.30))
    F["blink_L"] = lid("L", 1, 1, flat(0.30))
    F["blink_R"] = lid("R", 1, 1, flat(0.30))
    F["eyes_happy"] = both(1, 1, lambda xn: 0.42 - 0.20 * xn ** 2, 0.35) + mouth_field(shape, P, hw, cheek_up=0.0028)
    F["eyes_sleepy"] = both(0.55, 0.12, flat(0.32))
    F["eyes_closed"] = both(1, 1, lambda xn: 0.20 + 0.14 * xn ** 2, 0.6)
    F["eyes_wide"] = both(-0.22, -0.18, flat(0.4))
    F["smile"] = mouth_field(shape, P, hw, open_=0.0010, corner_z=0.0058, corner_x=0.0032, cheek_up=0.0030,
                             cheek_out=0.0010)
    F["smile_open"] = mouth_field(shape, P, hw, open_=0.0160, up=0.0010, corner_z=0.0062, corner_x=0.0050,
                                  wide=1.35, square=0.5, cheek_up=0.0045, cheek_out=0.0014)
    F["frown"] = mouth_field(shape, P, hw, corner_z=-0.0062, up=0.0016, lower_up=0.0014, lower_fwd=0.0016,
                             corner_x=-0.0008)
    F["pout"] = mouth_field(shape, P, hw, corner_z=-0.0042, pucker=0.0030, lower_fwd=0.0060, lower_up=0.0032,
                            lip_fwd=0.0016)
    F["cry"] = mouth_field(shape, P, hw, open_=0.0215, up=0.0050, corner_z=-0.0045, corner_x=0.0058, wide=1.4,
                           square=1.0, cheek_up=0.0050, cheek_out=0.0012) \
        + both(1, 1, lambda xn: 0.40 - 0.18 * xn ** 2, 0.6)
    F["mouth_open"] = mouth_field(shape, P, hw, open_=0.0165, up=0.0030, corner_x=0.0012, wide=1.45, square=0.45)
    F["mouth_o"] = mouth_field(shape, P, hw, open_=0.0115, up=0.0034, pucker=0.0024, lip_fwd=0.0022, wide=1.35,
                               square=0.3)
    F["mouth_suck"] = mouth_field(shape, P, hw, open_=0.0025, pucker=0.0060, lip_fwd=0.0060, cheek_out=-0.0030)
    F["chew"] = mouth_field(shape, P, hw, open_=0.0070, pucker=0.0010, cheek_out=0.0030, cheek_up=0.0012)
    F["brows_sad"] = brow_field(shape, P, hw, inner=0.0060, outer=-0.0022)
    F["brows_up"] = brow_field(shape, P, hw, lift=0.0060) + both(-0.10, 0, flat(0.4))
    F["cheek_squish_L"] = squish_field(shape, P, hw, "L")
    F["cheek_squish_R"] = squish_field(shape, P, hw, "R")
    assert list(F) == MORPHS
    return F


def close_mouth_basis(ob, shape, amount=0.6):
    """The carved slit is kept >= 2 voxels tall so the mouth stays a real opening; in the
    basis the lips are drawn together so the neutral face reads as a soft line."""
    me = ob.data
    n = len(me.vertices)
    P = np.zeros(n * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    u, v, w = shape.mouth_space(P)
    k = amount * np.exp(-(v / 0.0026) ** 2) * sstep(shape.MOUTH_HW * 1.25, shape.MOUTH_HW * 0.6, np.abs(u)) \
        * sstep(0.010, 0.004, w)
    P[:, 2] -= v * k
    me.vertices.foreach_set("co", P.ravel())
    me.update()


OPEN_MOUTH = {"smile_open", "cry", "mouth_open", "mouth_o", "chew"}


def add_shape_keys(ob, shape, P0):
    """P0: rest positions before close_mouth_basis(); fields are evaluated there (lips well
    apart) and the open-mouth morphs also undo the basis closing."""
    me = ob.data
    n = len(me.vertices)
    P = np.zeros(n * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    ob.shape_key_add(name="Basis", from_mix=False)
    fields = morph_fields(shape, P0)
    for name in MORPHS:
        kb = ob.shape_key_add(name=name, from_mix=False)
        D = fields[name] + ((P0 - P) if name in OPEN_MOUTH else 0.0)
        D[_len(D) < 2e-5] = 0.0  # exact zeros outside the face -> sparse morph accessors
        kb.data.foreach_set("co", (P + D).ravel())
        kb.slider_min, kb.slider_max, kb.value = 0.0, 1.0, 0.0
    return MORPHS, {k: float(np.abs(v).max()) for k, v in fields.items()}


# ---------------------------------------------------------------- soft AO (from the implicit surface)
def bake_ao(obs, shape, layer="AO"):
    """Ambient occlusion per vertex, sampled along the normal against the body SDF plus
    the two eyeballs; remapped to [0.55, 1] (soft, never black), stored as colour 'AO'."""
    eyes = [(np.asarray(shape.eye[s]), shape.EYE_R) for s in "LR"]

    def sdf(Q):
        d = shape.eval_points(Q)
        for c, r in eyes:
            d = np.minimum(d, sd_sphere(Q, c, r))
        return d
    hs = np.array([0.0015, 0.003, 0.005, 0.008, 0.012, 0.018, 0.027, 0.04])
    ws = np.array([1.0, 1.0, 0.9, 0.8, 0.6, 0.45, 0.3, 0.2])
    ws /= ws.sum()
    out = {}
    for ob in obs:
        me = ob.data
        n = len(me.vertices)
        P = np.zeros(n * 3)
        N = np.zeros(n * 3)
        me.vertices.foreach_get("co", P)
        me.vertices.foreach_get("normal", N)
        mw = np.array(ob.matrix_world)
        P = P.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
        N = N.reshape(n, 3) @ mw[:3, :3].T
        N /= np.maximum(_len(N), 1e-9)[:, None]
        self_eye = ob.get("eye_side")
        occ = np.zeros(n)
        for h, wv in zip(hs, ws):
            Q = P + N * h
            d = shape.eval_points(Q)
            for s, (c, r) in zip("LR", eyes):
                if s != self_eye:
                    d = np.minimum(d, sd_sphere(Q, c, r))
            occ += wv * np.clip((h - d) / h, 0, 1)
        ao = 1.0 - np.clip(occ, 0, 1) ** 0.9
        ao = 0.55 + 0.45 * ao
        if self_eye:  # eyeballs: soft lid shadow only (low-res sphere -> blur, keep it light)
            E = np.zeros(len(me.edges) * 2, dtype=np.int64)
            me.edges.foreach_get("vertices", E)
            E = E.reshape(-1, 2)
            deg = np.bincount(E.ravel(), minlength=n).astype(np.float64)
            for _ in range(4):
                acc = np.zeros(n)
                np.add.at(acc, E[:, 0], ao[E[:, 1]])
                np.add.at(acc, E[:, 1], ao[E[:, 0]])
                ao = 0.5 * ao + 0.5 * acc / np.maximum(deg, 1)
            ao = 0.72 + 0.28 * (ao - ao.min()) / max(ao.max() - ao.min(), 1e-6)
        attr = me.color_attributes.new(layer, "FLOAT_COLOR", "POINT")
        col = np.stack([ao, ao, ao, np.ones(n)], 1)
        attr.data.foreach_set("color", col.ravel())
        me.color_attributes.active_color = attr
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
        out[ob.name] = (float(ao.min()), float(ao.mean()))
    return out


# ---------------------------------------------------------------- empties + colliders
def parent_to_bone(ob, arm, bone, world_loc):
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = Matrix.Translation(world_loc)


def surface_point(shape, p, direction):
    """Walk from p along direction until the SDF crosses zero (bisection)."""
    p, dvec = np.asarray(p, dtype=np.float64), np.asarray(Vector(direction).normalized())
    lo, hi = 0.0, 0.2
    inside0 = shape.eval_points(p[None])[0] < 0
    for _ in range(50):
        mid = (lo + hi) / 2
        if (shape.eval_points((p + dvec * mid)[None])[0] < 0) == inside0:
            lo = mid
        else:
            hi = mid
    return Vector(p + dvec * (lo + hi) / 2)


def add_empties_and_hits(arm, shape):
    sc = bpy.context.scene
    made, spec = [], {}

    def empty(name, bone, loc, size=0.015):
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "PLAIN_AXES"
        e.empty_display_size = size
        sc.collection.objects.link(e)
        parent_to_bone(e, arm, bone, Vector(loc))
        made.append(e)

    def hit(name, bone, loc, radii):
        h = C.lowpoly_sphere(name, loc, radii)
        parent_to_bone(h, arm, bone, Vector(loc))
        made.append(h)
        spec[name] = (Vector(loc), radii)

    belly_front = surface_point(shape, (0, 0.0, 0.108), (0, -1, 0))
    empty("mouth", "head", shape.MOUTH_C + V(0, -0.006, 0))
    for side in "LR":
        a = shape.arm[side]
        empty("hand_%s_grip" % side, "hand_" + side, a["H"] + V(-a["s"] * 0.004, -0.010, 0.0))
    empty("head_top", "head", shape.HEAD_C + V(0, 0, shape.HEAD_R[2] + 0.045))
    empty("belly_center", "spine", belly_front)
    hit("hit_head", "head", shape.HEAD_C + V(0, 0.0, 0.012), (0.108, 0.102, 0.102))
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        hit("hit_cheek_" + side, "head", shape.CHEEK_PT[side] + V(0, 0.006, 0), (0.024, 0.02, 0.022))
        hit("hit_hand_" + side, "hand_" + side, a["H"], (0.033, 0.031, 0.034))
        hit("hit_foot_" + side, "foot_" + side, l["F"], (0.030, 0.042, 0.028))
    hit("hit_chest", "chest", V(0, -0.012, 0.166), (0.075, 0.055, 0.042))
    hit("hit_belly", "spine", V(0, -0.024, 0.098), (0.080, 0.058, 0.050))
    return made, spec, belly_front


# ---------------------------------------------------------------- clips
class Poser:
    """Pose deltas are given in armature rest axes (deg / metres), relative to the parent."""

    def __init__(self, arm):
        self.arm = arm
        self.B = {b.name: b.matrix_local.to_3x3() for b in arm.data.bones}
        self.prev = {}

    def apply(self, pose):
        for pb in self.arm.pose.bones:
            sp = pose.get(pb.name, {})
            r = sp.get("r", (0, 0, 0))
            Rw = Euler([math.radians(a) for a in r], "XYZ").to_matrix()
            B = self.B[pb.name]
            q = (B.transposed() @ Rw @ B).to_quaternion()
            p = self.prev.get(pb.name)
            if p is not None and p.dot(q) < 0:
                q.negate()
            self.prev[pb.name] = q
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            pb.location = B.transposed() @ Vector(sp.get("t", (0, 0, 0)))
            pb.scale = sp.get("s", (1, 1, 1))

    def key(self, frame):
        for pb in self.arm.pose.bones:
            for path in ("rotation_quaternion", "location", "scale"):
                pb.keyframe_insert(path, frame=frame)


def mirror(spec):
    r = spec.get("r", (0, 0, 0))
    t = spec.get("t", (0, 0, 0))
    out = dict(spec)
    out["r"] = (r[0], -r[1], -r[2])
    out["t"] = (-t[0], t[1], t[2])
    return out


def P(**bones):
    """P(head=dict(r=...), upperarm=dict(...)) -> pose; '<bone>' without side = both sides
    (R mirrored); '<bone>_L' / '<bone>_R' as given."""
    out = {}
    sided = {"shoulder", "upperarm", "forearm", "hand", "finger", "thumb", "thigh", "shin", "foot", "eye"}
    for k, v in bones.items():
        if k in sided:
            out[k + "_L"] = v
            out[k + "_R"] = mirror(v)
        else:
            out[k] = v
    return out


def compose(*poses):
    out = {}
    for p in poses:
        for b, sp in p.items():
            o = out.setdefault(b, {"r": (0, 0, 0), "t": (0, 0, 0), "s": (1, 1, 1)})
            o["r"] = tuple(a + c for a, c in zip(o["r"], sp.get("r", (0, 0, 0))))
            o["t"] = tuple(a + c for a, c in zip(o["t"], sp.get("t", (0, 0, 0))))
            o["s"] = tuple(a * c for a, c in zip(o["s"], sp.get("s", (1, 1, 1))))
    return out


R_ = lambda x=0, y=0, z=0: {"r": (x, y, z)}
S_ = lambda x=1, y=1, z=1: {"s": (x, y, z)}


def RS(r=(0, 0, 0), s=(1, 1, 1)):
    return {"r": r, "s": s}


BOUNCER = P(root=R_(-38), spine=R_(8), chest=R_(6), neck=R_(4), head=R_(14),
            shoulder=R_(0, 4, 0), upperarm=R_(-34, 14, -6), forearm=R_(-62, 10, 0), hand=R_(-10, 0, 0),
            thigh=R_(-44, 0, 14), shin=R_(38, 0, 0), foot=R_(-12, 0, 0))
BASSINET = P(root=R_(-90), spine=R_(2), head=R_(4, 0, 14),
             upperarm=R_(-12, -58, 0), forearm=R_(-20, -48, 0), hand=R_(-8, 0, 0),
             thigh=R_(-32, 0, 24), shin=R_(46, 0, 0), foot=R_(-6, 0, 0))


def side_pose(side, **bones):
    out = {}
    for k, v in bones.items():
        out[k + "_" + side] = v if side == "L" else mirror(v)
    return out


def clip_specs():
    """name: (base, [(frame, delta pose)], loop)."""
    breathe = lambda a: P(spine=S_(1 + 0.012 * a, 1, 1 + 0.018 * a), chest=S_(1 + 0.024 * a, 1 + 0.006 * a, 1 + 0.034 * a))
    c = {}
    c["pose_bouncer"] = (BOUNCER, [(0, {})], False)
    c["idle"] = (BOUNCER, [
        (0, {}),
        (26, compose(breathe(0.5), P(head=R_(1.2, 0, 1.4), upperarm=R_(-1.5)))),
        (52, compose(breathe(1.0), P(head=R_(2.6, 0, 0), upperarm=R_(-3, 0, 0), forearm=R_(-3), thigh=R_(-1.5)))),
        (79, compose(breathe(0.45), P(head=R_(1.0, 0, -1.4), upperarm=R_(-1.5)))),
        (105, {})], True)
    arms_up = P(upperarm=R_(-58, -12, 0), forearm=R_(-30), hand=R_(-14))
    c["laugh"] = (BOUNCER, [
        (0, {}),
        (3, P(chest=R_(6), head=R_(5), spine=RS((2, 0, 0), (1.03, 0.965, 1.03)))),
        (8, compose(arms_up, P(head=R_(-17), chest=R_(-9), spine=RS((-4, 0, 0), (0.97, 1.055, 0.97)),
                               thigh=R_(-18), shin=R_(-12)))),
        (13, compose(arms_up, P(head=R_(-10, 0, 5), chest=R_(-4), spine=S_(1.025, 0.975, 1.025), thigh=R_(-10)))),
        (18, compose(arms_up, P(head=R_(-15, 0, -5), chest=R_(-8), spine=S_(0.985, 1.02, 0.985), thigh=R_(-18)))),
        (23, compose(arms_up, P(head=R_(-9, 0, 3), chest=R_(-4), spine=S_(1.02, 0.98, 1.02), thigh=R_(-10)))),
        (28, compose(P(upperarm=R_(-44, -8, 0), forearm=R_(-24)), P(head=R_(-12, 0, -2), chest=R_(-6), thigh=R_(-14)))),
        (34, P(head=R_(-4), chest=R_(-2), upperarm=R_(-18), forearm=R_(-10), thigh=R_(-5))),
        (39, P(head=R_(3), chest=R_(2), spine=S_(1.012, 0.988, 1.012))),
        (45, {})], False)
    curl = P(spine=RS((12, 0, 0), (1.035, 0.955, 1.035)), chest=R_(10), head=R_(8, 0, 6),
             upperarm=R_(-36, 16, 0), forearm=R_(-58), thigh=R_(-30, 0, -6), shin=R_(-22))
    wig = lambda a: compose(curl, P(chest=R_(3 * a), head=R_(0, 0, 4 * a)),
                            side_pose("L", thigh=R_(-6 * a)), side_pose("R", thigh=R_(6 * a)))
    c["giggle"] = (BOUNCER, [
        (0, {}), (6, curl), (10, wig(1)), (14, wig(-1)), (18, wig(1)), (22, wig(-1)), (26, wig(1)),
        (30, wig(-0.6)),
        (36, P(spine=R_(4), chest=R_(3), head=R_(2, 0, 2), upperarm=R_(-12), forearm=R_(-20), thigh=R_(-8))),
        (41, P(chest=R_(-3), head=R_(-3), spine=S_(0.99, 1.012, 0.99))),
        (45, {})], False)
    cry_base = P(head=R_(-7), chest=R_(-2), shoulder=R_(0, -9, 0), upperarm=R_(-26), forearm=R_(-38),
                 thigh=R_(-18), shin=R_(-14))
    sob = lambda a: compose(cry_base, P(shoulder=R_(0, 10, 0), head=R_(4, 0, 3 * a), chest=S_(1.03, 1.01, 1.045)),
                            side_pose("L", upperarm=R_(-14 * a), thigh=R_(-8 * a)),
                            side_pose("R", upperarm=R_(14 * a), thigh=R_(8 * a)))
    c["cry"] = (BOUNCER, [(0, cry_base), (7, sob(1)), (15, cry_base), (22, sob(-1)), (30, cry_base),
                          (37, sob(1)), (45, cry_base), (52, sob(-1)), (60, cry_base)], True)
    tilt = lambda a: compose(P(head=R_(5 + 2 * a, 14 + 4 * a, 4 + 2 * a), neck=R_(0.5 * a, 5 + 2 * a, 0),
                               chest=RS((a, 3 + a, 0), (1 + 0.015 * a, 1, 1 + 0.02 * a))),
                             side_pose("L", shoulder=R_(0, -6 - 2 * a, 0)))
    c["pet"] = (BOUNCER, [(0, tilt(0)), (22, tilt(1)), (45, tilt(0))], True)
    pull = dict(thigh=R_(-32, 0, -4), shin=R_(14))
    kick = dict(thigh=R_(-16), shin=R_(-40), foot=R_(-12))
    kp = lambda a, b: compose(side_pose("L", **a), side_pose("R", **b),
                              P(upperarm=R_(-22), forearm=R_(-12), head=R_(-3), hips=S_(1.02, 0.98, 1.02)))
    c["kick"] = (BOUNCER, [(0, {}), (4, kp(pull, kick)), (9, kp(kick, pull)), (14, kp(pull, kick)),
                           (19, kp(kick, pull)), (24, kp(pull, kick)),
                           (30, P(thigh=R_(-8), shin=R_(-6), head=R_(-1))), (36, {})], False)
    up = dict(upperarm=R_(-78, -26, 0), forearm=R_(-28), hand=R_(-15))
    down = dict(upperarm=R_(-14, 4, 0), forearm=R_(-12))
    wv = lambda a, b, h: compose(side_pose("L", **a), side_pose("R", **b),
                                 P(head=R_(-3, 0, 4 * h), spine=S_(1 - 0.015 * abs(h), 1 + 0.02 * abs(h), 1)))
    c["wave_arms"] = (BOUNCER, [(0, {}), (8, wv(up, down, 1)), (15, wv(down, up, -1)), (23, wv(up, down, 1)),
                                (30, wv(down, up, -1)), (38, wv(up, down, 1)), (45, wv(down, up, -1)),
                                (52, P(upperarm=R_(-24), forearm=R_(-12))), (60, {})], False)
    eyes = lambda z, x=0: {"eye_L": R_(x, 0, z), "eye_R": R_(x, 0, z)}
    c["look_around"] = (BOUNCER, [
        (0, {}), (8, eyes(18)), (16, compose(eyes(10), P(head=R_(-2, 0, 32), neck=R_(0, 0, 6)))),
        (34, compose(eyes(12, 4), P(head=R_(-4, 0, 30), neck=R_(0, 0, 6)))),
        (40, compose(eyes(-20), P(head=R_(-2, 0, 24), neck=R_(0, 0, 5)))),
        (50, compose(eyes(-10), P(head=R_(0, 0, -30), neck=R_(0, 0, -6)))),
        (66, compose(eyes(-12, -3), P(head=R_(2, 0, -28), neck=R_(0, 0, -6)))),
        (74, compose(eyes(0), P(head=R_(0, 0, -10)))), (84, P(head=R_(0, 0, 3))), (90, {})], False)
    stretch = P(head=R_(-18), neck=R_(-4), chest=RS((-8, 0, 0), (1.04, 1.03, 1.06)), spine=R_(-4),
                upperarm=R_(-66, -22, 0), forearm=R_(-18), hand=R_(-10), thigh=R_(-10), shin=R_(-22), foot=R_(10))
    c["yawn"] = (BOUNCER, [(0, {}), (10, P(head=R_(4), chest=R_(4))), (24, stretch),
                           (36, compose(stretch, P(head=R_(-2)))), (48, P(head=R_(5), chest=R_(3))),
                           (54, P(head=R_(-1))), (60, {})], False)
    shake = lambda a: P(head=R_(-4, 0, 24 * a), chest=R_(-5, 0, 6 * a), upperarm=R_(-28), forearm=R_(-18))
    c["refuse"] = (BOUNCER, [(0, {}), (5, shake(1)), (11, shake(-1)), (17, shake(0.9)), (23, shake(-0.75)),
                             (29, P(head=R_(-2, 0, 5))), (36, {})], False)
    c["pose_bassinet"] = (BASSINET, [(0, {})], False)
    c["sleep"] = (BASSINET, [(0, {}), (60, compose(breathe(0.8), P(head=R_(1.5)))), (90, P(hand=R_(-6))),
                             (120, {})], True)
    return c


def bassinet_lift(arm, body, poser):
    """Translate root so that in pose_bassinet the lying body's contact patch is centred on
    the origin with its lowest point at z = 0 (anchor_bassinet = mattress top centre)."""
    poser.apply(BASSINET)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.array([v.co[:] for v in me.vertices])
    ev.to_mesh_clear()
    mw = np.array(body.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    low = co[co[:, 2] < co[:, 2].min() + 0.01]
    lift = (-float((co[:, 0].min() + co[:, 0].max()) / 2), -float((co[:, 1].min() + co[:, 1].max()) / 2), -float(co[:, 2].min()))
    BASSINET["root"]["t"] = lift
    return lift, (co[:, 1].max() - co[:, 1].min())


def add_clips(arm, body):
    sc = bpy.context.scene
    poser = Poser(arm)
    lift, lying_len = bassinet_lift(arm, body, poser)
    arm.animation_data_create()
    ad = arm.animation_data
    names = []
    for name, (base, keys, loop) in clip_specs().items():
        if loop:
            assert keys[0][1] == keys[-1][1], name + ": loop clips need first == last"
        act = bpy.data.actions.new(name)
        ad.action = act
        poser.prev = {}
        for fr, delta in keys:
            poser.apply(compose(base, delta))
            poser.key(fr)
        for fc in C.action_fcurves(act):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        ad.action = None
        tr = ad.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, int(keys[0][0]), act)
        st.name = name
        names.append(name)
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location, pb.scale = (0, 0, 0), (1, 1, 1)
    sc.frame_start, sc.frame_end = 0, 120
    sc.frame_set(0)
    return names, lift, lying_len


def show_clip(arm, name, frame):
    """Preview helper: the active action overrides the NLA stack (every clip keys every bone)."""
    arm.animation_data.action = bpy.data.actions[name]
    bpy.context.scene.frame_set(frame)


# ---------------------------------------------------------------- main
VOXEL = 0.00115
BODY_TRIS = 10000
TEX = 1024


def main():
    paths, previews = C.parse_args()
    t0 = time.time()
    sc = C.reset_scene()
    shape = BabyShape()
    body = polygonize(shape, VOXEL, NAME + "_body")
    dense = len(body.data.polygons)
    decimate_to(body, shape, BODY_TRIS, factor=1.5)
    project_relax(body, shape, iters=3)
    n_wall = open_eye_holes(body, shape)
    n_lid = refine_lids(body, shape)
    lid_edges(body, shape)
    body.data.polygons.foreach_set("use_smooth", [True] * len(body.data.polygons))
    n_planar, n_islands, n_lone = layout_uvs(body, shape)
    img = bake_texture(body, shape, TEX, os.path.join(paths["src"], NAME + "_base.png"))
    P0 = np.array([v.co[:] for v in body.data.vertices])
    close_mouth_basis(body, shape)  # after painting: colours follow the original surface
    mat_skin = export_material("baby_skin", img, 0.62)
    mat_eye = export_material("baby_eye", img, 0.12)
    body.data.materials.append(mat_skin)
    eyes = {s: build_eyeball(shape, s, mat_eye) for s in "LR"}
    for s, e in eyes.items():
        e["eye_side"] = s
    B = bone_layout(shape)
    arm = make_armature(B)
    skin(body, arm, shape, B)
    morphs, morph_max = add_shape_keys(body, shape, P0)
    ao = bake_ao([body] + list(eyes.values()), shape)
    for s, e in eyes.items():
        del e["eye_side"]
        parent_to_bone(e, arm, "eye_" + s, shape.eye[s])
        e["look_at"] = "eye_" + s
    extras, hit_spec, belly_front = add_empties_and_hits(arm, shape)
    clips, lift, lying_len = add_clips(arm, body)
    arm["asset"] = NAME
    arm["pose_bassinet_root_offset"] = lift
    body["skin"] = "baby"

    # ---- stats + budget asserts (ART_3D §3-§6)
    tris_body, verts_body = C.tri_count(body)
    tris_eyes = sum(C.tri_count(e)[0] for e in eyes.values())
    hits = [o for o in extras if o.name.startswith("hit_")]
    hit_tris = {o.name: C.tri_count(o)[0] for o in hits}
    total_tris = tris_body + tris_eyes + sum(hit_tris.values())
    empties = [o.name for o in extras if o.type == "EMPTY"]
    max_infl = max(sum(1 for g in v.groups if g.weight > 0) for v in body.data.vertices)
    mats = sorted({m.name for o in [body] + list(eyes.values()) for m in o.data.materials})
    assert total_tris <= 12000, total_tris
    assert verts_body <= 65535, verts_body
    assert len(mats) <= 3, mats
    assert len(arm.data.bones) <= 40, len(arm.data.bones)
    assert max_infl <= 4, max_infl
    assert len(morphs) <= 24, len(morphs)
    assert all(t <= 64 for t in hit_tris.values()), hit_tris
    req_bones = ["root", "hips", "spine", "chest", "neck", "head", "jaw", "eye_L", "eye_R", "hair_tuft"] + [
        b + "_" + s for s in "LR" for b in ("shoulder", "upperarm", "forearm", "hand", "finger", "thumb",
                                               "thigh", "shin", "foot")]
    missing = [b for b in req_bones if b not in arm.data.bones]
    assert not missing, missing
    p0 = ["blink", "eyes_happy", "eyes_sleepy", "eyes_closed", "smile", "smile_open", "frown", "pout", "cry",
          "mouth_open", "mouth_suck", "chew", "brows_sad"]
    assert all(m in morphs for m in p0 + ["cheek_squish_L", "cheek_squish_R", "blink_L", "blink_R"])
    assert all(v > 0.002 for v in morph_max.values()), morph_max  # every morph visibly moves
    req_empties = ["mouth", "hand_L_grip", "hand_R_grip", "head_top", "belly_center"]
    assert all(e in empties for e in req_empties)
    req_hits = ["hit_head", "hit_cheek_L", "hit_cheek_R", "hit_chest", "hit_belly", "hit_hand_L",
                "hit_hand_R", "hit_foot_L", "hit_foot_R"]
    assert sorted(req_hits) == sorted(hit_tris)
    req_clips = ["pose_bouncer", "idle", "laugh", "giggle", "cry", "pet", "kick", "wave_arms", "look_around",
                 "yawn", "refuse", "pose_bassinet", "sleep"]
    assert clips == req_clips, clips
    # colliders must sit on the body part they stand for (rest pose, design space): centre
    # inside the body (head/chest/belly/hands/feet) or within 1 cm of the cheek surface
    for name, (c, _) in hit_spec.items():
        d = float(shape.eval_points(np.array([c[:]]))[0])
        if name.startswith("hit_cheek"):
            assert abs(d) < 0.01, (name, d)
        else:
            assert d < 0, (name, d)
    assert abs(float(shape.eval_points(np.array([belly_front[:]]))[0])) < 0.001
    height = max(v.co.z for v in body.data.vertices)
    low = min(v.co.z for v in body.data.vertices)
    arm.data.pose_position = "REST"  # placement targets are rest-pose (the re-import is checked in rest)
    bpy.context.view_layer.update()
    targets = [(o.name, o.matrix_world.translation.copy(), 0.001) for o in extras]
    targets += [("hit_cheek_" + s, shape.CHEEK_PT[s] + V(0, 0.006, 0), 0.002) for s in "LR"]
    targets += [(e.name, shape.eye[s], 0.001) for s, e in eyes.items()]
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = C.export_glb(os.path.join(paths["build"], NAME + ".glb"), vertex_color="AO")
    g = C.glb_stats(glb)
    assert g["morphs"] == sorted(morphs), g["morphs"]
    assert sorted(g["clips"]) == sorted(clips), g["clips"]
    for n in req_bones + req_empties + req_hits + [NAME + "_body", NAME + "_eye_L", NAME + "_eye_R"]:
        assert n in g["nodes"], "missing node in glb: " + n
    assert g["tris"] <= 12000, g["tris"]
    assert "AO" in g["color_layers"] or g["color_layers"], g
    C.report(NAME, [
        ("seated height (m)", "%.3f (head top above the seat contact)" % height),
        ("standing length (m)", "%.3f" % (height - low)),
        ("dense SDF mesh", "%d faces (voxel %.2f mm)" % (dense, VOXEL * 1000)),
        ("body", "%d verts, %d tris (%d hidden socket faces removed, %d lid faces split)" % (verts_body, tris_body, n_wall, n_lid)),
        ("eyes", "%d tris (2 meshes)" % tris_eyes), ("hit_* tris", sum(hit_tris.values())),
        ("total tris", total_tris), ("uv", "%d planar face polys, %d other islands (%d split for overlap)" % (n_planar, n_islands, n_lone)),
        ("materials", mats), ("bones", "%d (%d deform)" % (len(arm.data.bones), sum(b.use_deform for b in arm.data.bones))),
        ("max influences/vert", max_infl), ("morphs (%d)" % len(morphs), ", ".join(morphs)),
        ("clips", ", ".join(clips)), ("empties", ", ".join(empties)),
        ("pose_bassinet root offset", "(%.3f, %.3f, %.3f), lying length %.3f m" % (lift + (lying_len,))),
        ("AO min/mean", ao), ("glb bytes", g["bytes"]), ("glb triangles", g["tris"]),
        ("glb materials", g["materials"]), ("glb colour attrs", g["color_layers"]),
        ("glb extensions", g["extensions"]), ("build time (s)", "%.0f" % (time.time() - t0)),
    ])
    if previews:
        render_previews(sc, arm, body, eyes, shape, paths["previews"], quick="--quick" in sys.argv)
    rows = C.check_glb_points(glb, targets)
    C.report(NAME + " glb collider/empty check", rows)


# ---------------------------------------------------------------- previews (EEVEE, soft shading)
def render_previews(sc, arm, body, eyes, shape, out, quick=False):
    f = lambda n, ext="png": os.path.join(out, "%s_%s.%s" % (NAME, n, ext))
    C.soft_world(sc)
    C.soft_character_lights()
    C.apply_soft_preview([body] + list(eyes.values()))
    keys = body.data.shape_keys.key_blocks

    def face(**w):
        for k in keys[1:]:
            k.value = w.get(k.name, 0.0)
    # model sheet in bind pose, gentle smile
    face(smile=0.5)
    arm.data.pose_position = "REST"
    sc.frame_set(0)
    for n, loc, tgt, ortho in (("front", (0, -2, 0.16), (0, 0, 0.16), 0.62),
                               ("side", (2, 0, 0.16), (0, 0, 0.16), 0.62),
                               ("34", (1.15, -1.6, 0.62), (0, 0, 0.15), 0.62)):
        cam = C.add_camera("prev_" + n, loc, tgt, ortho_scale=ortho)
        C.render_still(sc, cam, f(n), 720, 720, samples=32)
    if quick:
        fcam = C.add_camera("prev_face", (0, -2, 0.272), (0, 0, 0.272), ortho_scale=0.2)
        C.render_still(sc, fcam, f("face"), 720, 720, samples=32)
        return
    arm.data.pose_position = "POSE"
    # morph contact sheets (face close-ups, label baked into each tile)
    fcam = C.add_camera("prev_face", (0, -2, 0.272), (0, 0, 0.272), ortho_scale=0.2)
    arm.data.pose_position = "REST"
    p1 = ["blink_L", "blink_R", "eyes_wide", "mouth_o", "brows_up", "cheek_squish_L", "cheek_squish_R"]
    p0 = [m for m in MORPHS if m not in p1]
    for sheet, names, cols in (("morphs_p0", ["neutral"] + p0, 4), ("morphs_p1", ["neutral"] + p1, 4)):
        tiles = []
        for name in names:
            face(**({name: 1.0} if name != "neutral" else {}))
            tiles.append(C.render_tile(sc, fcam, name, 180, os.path.join(out, "_tile_%s.png" % name)))
        C.contact_sheet(tiles, cols, f(sheet))
    face()
    arm.data.pose_position = "POSE"
    # one mid-clip pose per clip
    ccam = C.add_camera("prev_clip", (0.75, -1.25, 0.55), (0, 0.02, 0.12), ortho_scale=0.72)
    tiles = []
    for tr in arm.animation_data.nla_tracks:
        act = tr.strips[0].action
        lo, hi = act.frame_range
        mid = {"laugh": 8, "giggle": 10, "cry": 7, "pet": 22, "kick": 9, "wave_arms": 8, "look_around": 16,
               "yawn": 24, "refuse": 5, "sleep": 60, "idle": 52}.get(tr.name, int(lo))
        show_clip(arm, tr.name, mid)
        face(**{"laugh": dict(smile_open=1, eyes_happy=1), "giggle": dict(smile_open=0.8, eyes_happy=1),
                "cry": dict(cry=1, brows_sad=1), "pet": dict(eyes_closed=1, smile=0.7),
                "kick": dict(smile_open=0.6), "wave_arms": dict(smile=1), "yawn": dict(mouth_open=1, eyes_closed=1),
                "refuse": dict(pout=1, brows_sad=0.5), "sleep": dict(eyes_closed=1),
                "pose_bassinet": dict(eyes_closed=1), "idle": dict(smile=0.4)}.get(tr.name, {}))
        tiles.append(C.render_tile(sc, ccam, tr.name, 144, os.path.join(out, "_tile_%s.png" % tr.name)))
    C.contact_sheet(tiles, 5, f("clips"))
    face(smile=0.4)
    arm.animation_data.action = None
    if "--sheets" in sys.argv:
        return
    # turntable: bind pose, 4 s
    C.render_turntable(sc, (0, 0, 0.16), 2.0, 0.55, f("turntable", "mp4"), size=400, seconds=4, lens=None,
                       ortho_scale=0.62, target=(0, 0, 0))


main()
