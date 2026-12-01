"""A3.0c: newborn boy v3 (char_baby_boy_newborn), soft-3D, built entirely by script.
(v2 = A3.0b; v3 adds real hands with fingers + per-finger rig, feet with toes, modelled ears,
a closed soft mouth, a slimmer jaw / defined chin, exact left-right symmetry, a soft hair curl
with painted fuzz, and painted skin depth. Round 2: chubby short fingers with palm pads and a low
thumb, toes melted into the foot mass, smoother ears, a plump comma curl lying on the scalp, a
soft chin fold instead of the neck ledge, soft brow bulges, and triangles moved from the head /
torso to the hands, feet and ears. Round 3: a soft chin fold over a round, lower neckline,
rounder thighs / knees / arms, a solid raised curl, a two-bone thumb (thumb_*, thumb_tip_*) and a
closed fist with the fingers drawn together.)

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
     round cones for head, jowls, chin, cheeks, torso, chubby limbs, hands (palm, four
     two-segment fingers, thumb, knuckle dimples), feet (sole pads, five toes), ears (plate,
     helix rim, antihelix + crus, concha bowl, tragus, lobe); the comma-shaped hair curl
     (the one asymmetric part) is polygonised on its own and joined into the body mesh. Small blend radii give the newborn creases (neck, wrists, ankles); extra ring
     terms add knee / thigh-roll grooves and the romper hems. The eye sockets and the mouth
     (slit + inner cavity + tongue) are carved into the same field.
  2. The x >= 0 half of the field is sampled on a 0.9 mm grid and polygonised with OpenVDB
     (bundled with Blender), cut at x = 0, decimated with the face / hands / feet / ears
     protected, mirrored and welded (both sides exactly alike), then relaxed and projected
     back onto the exact surface (smooth normals, no faceting).
  3. UVs: the face is a planar front projection (25 % of the atlas), the rest is smart
     projected and packed by Blender's island packer; the eye texture gets its own quadrant.
     The base colour is painted per texel from the same 3D region functions (palette colours,
     soft edges), plus painted depth: crease shading from the implicit surface (fingers, toes,
     ears), highlights, warm subsurface tints, nails, a soft lip shape and scalp fuzz.
  4. Face morphs are displacement fields (eyelids rotate over the eyeball as a smooth shell,
     the mouth opens into the cavity, cheeks squash), AO is sampled against the implicit
     surface and stored as the vertex colour layer "AO" (exported as COLOR_0). The upper lash
     is a thin tapered tube inside the body mesh that rides the lid edge (one crisp dark curve
     when the eye closes); its UVs sit on a flat lash-coloured patch of the eye quadrant.
  5. The exported GLB is post-processed: morph-normal deltas below 1e-3 (Blender's float
     noise) are dropped from the sparse accessors.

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


def in_box(P, lo, hi):
    return np.all((P >= lo) & (P <= hi), axis=1)


def bbox_of(pts, pad):
    pts = [Vector(p) for p in pts]
    return ([min(p[i] for p in pts) - pad for i in range(3)], [max(p[i] for p in pts) + pad for i in range(3)])


def cols(*axes):
    """3x3 whose columns are the given axes (sd_ellipsoid's rot)."""
    return np.array([[ax[i] for ax in axes] for i in range(3)])


def turn(vec, target, deg):
    """vec rotated toward target by deg (about vec x target)."""
    ax = vec.cross(target)
    if ax.length < 1e-9:
        return vec.copy()
    return (Matrix.Rotation(math.radians(deg), 3, ax.normalized()) @ vec).normalized()


def chain_sd(P, pts, radii, k=0.0):
    """Tapered tube through pts (round cones, blended with radius k)."""
    d = sd_round_cone(P, pts[0], pts[1], radii[0], radii[1])
    for i in range(1, len(pts) - 1):
        e = sd_round_cone(P, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = smin(d, e, k) if k > 0 else np.minimum(d, e)
    return d


def masked(P, d, box, fn):
    """d with fn(P, d) applied where P lies inside box (lo, hi)."""
    m = in_box(P, *box)
    if m.any():
        d = d.copy()
        d[m] = fn(P[m], d[m])
    return d


# fingers, index -> pinky: (offset across the knuckle line, length, base / tip radius, splay deg)
FINGERS = ["finger_index", "finger_middle", "finger_ring", "finger_pinky"]
FINGER_SPEC = ((0.0158, 0.0138, 0.0057, 0.0051, 13), (0.0054, 0.0150, 0.0059, 0.0053, 4),
               (-0.0052, 0.0142, 0.0056, 0.0050, -5), (-0.0150, 0.0118, 0.0051, 0.0046, -15))
HAND_SCALE = 1.12
# toes, big -> little: (lateral offset (- = toward the midline), set-back, radius, lift)
TOE_SPEC = ((-0.0130, 0.0, 0.0068, 0.0034), (-0.0034, 0.0004, 0.0050, 0.0040), (0.0040, 0.0020, 0.0046, 0.0035),
            (0.0106, 0.0042, 0.0042, 0.0026), (0.0163, 0.0070, 0.0038, 0.0015))


class BabyShape:
    """Implicit newborn body: smooth-union of soft primitives (design space = final space:
    metres, +Z up, face toward -Y, origin at the seat contact point, baby's left = +X).
    The field is mirror symmetric in x (the mesh is built from the x >= 0 half)."""

    def __init__(self):
        self.HEAD_C, self.HEAD_R = V(0, 0.0, 0.290), (0.099, 0.094, 0.090)
        self.JOWL_C, self.JOWL_R = V(0, -0.033, 0.251), (0.055, 0.048, 0.038)
        self.CHEEK_C, self.CHEEK_R = (0.046, -0.050, 0.263), (0.034, 0.031, 0.030)
        self.CHIN = (V(0, -0.061, 0.226), (0.016, 0.011, 0.010))
        self.k_neck = 0.022
        # torso (romper + diaper volume)
        self.PELVIS = (V(0, 0.006, 0.056), (0.077, 0.069, 0.058))
        self.BELLY = (V(0, -0.008, 0.110), (0.081, 0.075, 0.068))
        self.CHEST = (V(0, 0.004, 0.168), (0.066, 0.058, 0.046))
        self.NECK = (V(0, 0.008, 0.188), V(0, 0.004, 0.226), 0.050, 0.047)
        self.CHIN_ROLL = (V(0, -0.012, 0.213), (0.058, 0.046, 0.016))  # soft chubby fold under the chin
        self.COLLAR_Z = 0.203
        # arms (A-pose, 35 deg from vertical, a little forward) + real hands
        self.arm = {}
        for s, side in ((1, "L"), (-1, "R")):
            S = V(s * 0.062, 0.006, 0.180)
            dA = V(s * 0.72, -0.20, -0.66).normalized()
            E = S + dA * 0.047
            dF = V(s * 0.55, -0.50, -0.67).normalized()
            W = E + dF * 0.041
            a = dF
            n0 = V(-s, -0.35, 0.0)
            n = (n0 - a * n0.dot(a)).normalized()  # palm normal (palm side faces the body)
            w = n.cross(a).normalized()
            if w.y > 0:
                w = -w                              # +w: thumb side (forward)
            hs = HAND_SCALE
            H = W + a * (0.0160 * hs)               # palm centre
            Kc = W + a * (0.0300 * hs)              # knuckle line centre
            fingers = []
            for off, L, r0, r1, spl in FINGER_SPEC:
                off, L, r0, r1 = off * hs, L * hs, r0 * hs, r1 * hs
                d = turn(a, w if spl > 0 else -w, abs(spl))
                b = Kc + w * off + n * (0.0006 * hs)
                m = b + d * (0.48 * L)
                d2 = turn(d, n, 20)                 # relaxed: a little curl at rest
                t = m + d2 * (0.52 * L - 0.3 * r1)
                fingers.append(dict(B=b, M=m, T=t, r0=r0, rm=0.5 * (r0 + r1), r1=r1, d=d, d2=d2, L=L))
            ta = W + (a * 0.0105 + w * 0.0145 + n * 0.0060) * hs
            dt = (a * 0.55 + w * 0.40 + n * 0.55).normalized()
            tm = ta + dt * (0.0086 * hs)
            dt2 = turn(dt, a, 10)
            tb = tm + dt2 * (0.0070 * hs)
            thenar = W + (a * 0.0105 + w * 0.0105 + n * 0.0070) * hs
            hbox = bbox_of([W, H, Kc, ta, tm, tb, thenar] + [f["T"] for f in fingers], 0.024)
            self.arm[side] = dict(S=S, E=E, W=W, H=H, dA=dA, dF=dF, n=n, w=w, Kc=Kc, fingers=fingers,
                                  ta=ta, tm=tm, tb=tb, dt=dt, dt2=dt2, s=s, thenar=thenar, rot=cols(w, n, a), hbox=hbox)
        # legs (hip flexed 35 deg forward, splayed, knees soft) + feet with toes
        self.leg = {}
        for s, side in ((1, "L"), (-1, "R")):
            Hp = V(s * 0.040, -0.012, 0.050)
            dT = V(s * 0.30, -0.55, -0.78).normalized()
            K = Hp + dT * 0.058
            dS = V(s * 0.12, -0.22, -0.968).normalized()
            A = K + dS * 0.050
            f = V(s * 0.10, -1.0, -0.22).normalized()
            u = (V(0, 0, 1) - f * f.z).normalized()
            l = f.cross(u).normalized()
            if l.x * s < 0:
                l = -l                              # lateral = away from the midline
            F = A + V(s * 0.003, -0.019, -0.012)
            heel = F - f * 0.016 - u * 0.001
            ball = F + f * 0.011 - u * 0.0055
            toes = [dict(c=F + f * (0.0216 - back) + l * lat + u * h, r=r) for lat, back, r, h in TOE_SPEC]
            toe = A + V(s * 0.006, -0.050, -0.014)
            fbox = bbox_of([A, F, heel] + [t["c"] for t in toes], 0.03)
            self.leg[side] = dict(H=Hp, K=K, A=A, F=F, toe=toe, dT=dT, dS=dS, s=s, f=f, u=u, l=l, heel=heel,
                                  ball=ball, toes=toes, rot=cols(l, u, f), fbox=fbox)
        # ears: plate + helix rim + antihelix (with superior crus) + concha bowl + tragus + lobe
        self.ear = {}
        for s in (1, -1):
            E = V(s * 0.1010, 0.009, 0.268)
            c = V(s, -0.32, 0.0).normalized()
            b0 = V(0, 0.25, 1.0)
            b = (b0 - c * b0.dot(c)).normalized()
            a = b.cross(c).normalized()
            if a.y > 0:
                a = -a                              # +a: toward the face
            pt = lambda ea, eb, ec=0.0, E=E, a=a, b=b, c=c: E + a * ea + b * eb + c * ec
            th = np.radians(np.linspace(62, 258, 29))
            helix = [pt(0.0104 * math.cos(t), 0.0152 * math.sin(t), 0.0016) for t in th]
            helix_r = list(np.interp(np.degrees(th), [62, 110, 200, 258], [0.0021, 0.0029, 0.0029, 0.0024]))
            th2 = np.radians(np.linspace(95, 235, 17))
            anti = [pt(-0.0006 + 0.0060 * math.cos(t), 0.0005 + 0.0090 * math.sin(t), 0.0016) for t in th2]
            anti_r = list(np.interp(np.degrees(th2), [95, 165, 235], [0.0016, 0.0021, 0.0016]))
            self.ear[s] = dict(
                E=E, a=a, b=b, c=c, rot=cols(a, b, c), helix=helix, helix_r=helix_r, anti=anti, anti_r=anti_r,
                crus=(helix[0], pt(0.0040, 0.0030, 0.0016), 0.0018, 0.0012),
                sup=(anti[0], pt(0.0048, 0.0118, 0.0016), 0.0015, 0.0011),
                concha=(pt(0.0022, -0.0016, 0.0046), (0.0054, 0.0068, 0.0040)),
                lobe=(pt(-0.0008, -0.0148, 0.0006), (0.0054, 0.0054, 0.0032)),
                tragus=(pt(0.0082, -0.0034, 0.0020), 0.0021),
                box=bbox_of([E], 0.026))
        # hair: one soft curl on the crown (hair_tuft bone) + fine wisps lying on the scalp
        self.CURL_R = [0.0066, 0.0068, 0.0064, 0.0058, 0.0052, 0.0046, 0.0041, 0.0037, 0.0033, 0.0029]
        self.HAIR_BOX = ([-0.07, -0.07, 0.33], [0.07, 0.075, 0.41])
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
        d = smin(d, sd_ellipsoid(P, *self.CHIN), 0.008)
        d = smin(d, sd_ellipsoid(P, *self.CHIN_ROLL), 0.012)
        cx, cy, cz = self.CHEEK_C
        for s in (1, -1):
            d = smin(d, sd_ellipsoid(P, V(s * cx, cy, cz), self.CHEEK_R), 0.02)
            # temples: wrap the face around the outer side of the big eyeballs
            d = smin(d, sd_ellipsoid(P, V(s * 0.060, -0.058, 0.288), (0.020, 0.025, 0.027)), 0.02)
        return d

    def g_head(self, P):
        # (the hair curl is asymmetric: it is not part of the mirrored body field, see build_curl)
        return self.g_head_only(P)

    def g_head_only(self, P):
        d = self.g_head_base(P)
        d = smin(d, sd_ellipsoid(P, self.NOSE_C, (0.0085, 0.006, 0.0062)), 0.005)
        for s in (1, -1):
            d = masked(P, d, self.ear[s]["box"], lambda Q, dq, s=s: smin(dq, self.g_ear(Q, s), 0.0048))
        return d

    def g_ear(self, P, s):
        e = self.ear[s]
        d = sd_ellipsoid(P, e["E"], (0.0118, 0.0168, 0.0032), e["rot"])
        d = smin(d, chain_sd(P, e["helix"], e["helix_r"], 0.0015), 0.0018)
        a_, b_, r1, r2 = e["crus"]
        d = smin(d, sd_round_cone(P, a_, b_, r1, r2), 0.0010)
        d = smin(d, sd_ellipsoid(P, e["lobe"][0], e["lobe"][1], e["rot"]), 0.003)
        d = smin(d, chain_sd(P, e["anti"], e["anti_r"], 0.001), 0.0010)
        a_, b_, r1, r2 = e["sup"]
        d = smin(d, sd_round_cone(P, a_, b_, r1, r2), 0.0010)
        d = smin(d, sd_sphere(P, *e["tragus"]), 0.0012)
        return smax(d, -sd_ellipsoid(P, e["concha"][0], e["concha"][1], e["rot"]), 0.0012)

    def ear_concha(self, P, s):
        e = self.ear[s]
        return sd_ellipsoid(P, e["concha"][0], e["concha"][1], e["rot"])

    def g_curl(self, P):
        """Main curl: a flattened ribbon (wider across the head than it is thick)."""
        c = np.asarray(self.CURL[0])
        return chain_sd(P, self.CURL, self.CURL_R, 0.003)

    def g_side_curls(self, P):
        d = np.full(len(P), 0.05)
        for pts, rr in self.SIDE_CURLS:
            d = np.minimum(d, chain_sd(P, pts, rr, 0.0015))
        return d

    def g_wisps(self, P):
        d = np.full(len(P), 0.05)
        for pts, rr in self.WISPS:
            d = np.minimum(d, chain_sd(P, pts, rr, 0.001))
        return d

    def g_tuft(self, P):
        return masked(P, np.full(len(P), 0.05), self.HAIR_BOX,
                      lambda Q, dq: np.minimum(np.minimum(self.g_curl(Q), self.g_side_curls(Q)), self.g_wisps(Q)))

    def sd_finger(self, P, f):
        return smin(sd_round_cone(P, f["B"], f["M"], f["r0"], f["rm"]),
                    sd_round_cone(P, f["M"], f["T"], f["rm"], f["r1"]), 0.0020)

    def sd_thumb(self, P, side):
        a = self.arm[side]
        hs = HAND_SCALE
        return smin(sd_round_cone(P, a["ta"], a["tm"], 0.0068 * hs, 0.0062 * hs),
                    sd_round_cone(P, a["tm"], a["tb"], 0.0062 * hs, 0.0055 * hs), 0.0020)

    def sd_palm(self, P, side):
        a = self.arm[side]
        return sd_ellipsoid(P, a["H"], tuple(r * HAND_SCALE for r in (0.0200, 0.0122, 0.0160)), a["rot"])

    def g_hand(self, P, d, side):
        a = self.arm[side]
        hs = HAND_SCALE
        dp = smin(d, self.sd_palm(P, side), 0.007)
        # fleshy pads: thenar (thumb base), hypothenar (heel on the pinky side), under the knuckles
        dp = smin(dp, sd_ellipsoid(P, a["thenar"], (0.0105 * hs, 0.0075 * hs, 0.0125 * hs), a["rot"]), 0.005)
        dp = smin(dp, sd_ellipsoid(P, a["W"] + (a["dF"] * 0.0120 - a["w"] * 0.0110 + a["n"] * 0.0055) * hs,
                                   (0.0090 * hs, 0.0065 * hs, 0.0120 * hs), a["rot"]), 0.005)
        dp = smin(dp, sd_ellipsoid(P, a["Kc"] + (a["n"] * 0.0045 - a["dF"] * 0.0035) * hs,
                                   (0.0185 * hs, 0.0062 * hs, 0.0060 * hs), a["rot"]), 0.004)
        out = smin(dp, self.sd_thumb(P, side), 0.0060)
        for f in a["fingers"]:
            out = np.minimum(out, smin(dp, self.sd_finger(P, f), 0.0034))
        for c in a.get("dimples", []):  # soft knuckle dimples on the back of the hand
            out = smax(out, -sd_sphere(P, c, 0.0016), 0.0014)
        return out

    def g_arm(self, P, side):
        a = self.arm[side]
        d = sd_round_cone(P, a["S"], a["E"], 0.0295, 0.027)
        d = smin(d, sd_round_cone(P, a["E"], a["W"], 0.0265, 0.0205), 0.010)
        return masked(P, d, a["hbox"], lambda Q, dq: self.g_hand(Q, dq, side))

    def sd_toe(self, P, side, t):
        L = self.leg[side]
        r = t["r"]
        return sd_ellipsoid(P, t["c"], (r * 0.94, r * 0.88, r * 1.32), L["rot"])

    def g_foot(self, P, d, side):
        L = self.leg[side]
        body = sd_ellipsoid(P, L["F"], (0.0205, 0.0160, 0.0195), L["rot"])
        body = smin(body, sd_ellipsoid(P, L["heel"], (0.0155, 0.0150, 0.0140), L["rot"]), 0.006)
        body = smin(body, sd_ellipsoid(P, L["ball"], (0.0185, 0.0110, 0.0120), L["rot"]), 0.006)
        # fat pad on top of the foot
        body = smin(body, sd_ellipsoid(P, L["F"] + L["u"] * 0.0060 + L["f"] * 0.0010, (0.0165, 0.0095, 0.0150), L["rot"]), 0.008)
        df = smin(d, body, 0.006)
        # big toe: its own soft lobe; the four small toes melt into one another (soft bumps of
        # the same mass, progressively smaller and tucked)
        t0 = L["toes"][0]
        out = np.minimum(df, smin(df, self.sd_toe(P, side, t0), 0.0034 + 0.22 * t0["r"]))
        small = self.sd_toe(P, side, L["toes"][1])
        for t in L["toes"][2:]:
            small = smin(small, self.sd_toe(P, side, t), 0.0026)
        out = np.minimum(out, smin(df, small, 0.0045))
        return out

    def g_leg(self, P, side):
        l = self.leg[side]
        d = sd_round_cone(P, l["H"], l["K"], 0.039, 0.031)
        d = smin(d, sd_round_cone(P, l["K"], l["A"], 0.0295, 0.0215), 0.012)
        return masked(P, d, l["fbox"], lambda Q, dq: self.g_foot(Q, dq, side))

    def groups(self):
        """(name, bbox lo, bbox hi, fn, k). The first entry (torso) is the base; every other
        group is smooth-blended with the torso only (radius k) and hard-unioned with the rest,
        so limbs that come close (hand by a thigh) never grow webbing."""
        out = []
        lo, hi = bbox_of([V(0, 0, 0.0), V(0, 0, 0.23)], 0.10)
        out.append(("torso", lo, hi, self.g_torso, 0.0))
        lo, hi = bbox_of([self.HEAD_C], 0.13)
        out.append(("head", lo, hi, self.g_head, self.k_neck))  # head + hair
        for side in "LR":
            a = self.arm[side]
            lo, hi = bbox_of([a["S"], a["E"], a["W"]] + list(a["hbox"]), 0.04)
            out.append(("arm_" + side, lo, hi, lambda P, s=side: self.g_arm(P, s), 0.016))
        for side in "LR":
            l = self.leg[side]
            lo, hi = bbox_of([l["H"], l["K"], l["A"]] + list(l["fbox"]), 0.045)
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


    def top_point(self, x, y, lift=0.0):
        """Point on the scalp above (x, y), raised by lift along +z."""
        lo, hi = self.HEAD_C.z, self.HEAD_C.z + 0.12
        for _ in range(40):
            mid = (lo + hi) / 2
            if self.g_head_base(np.array([[x, y, mid]]))[0] < 0:
                lo = mid
            else:
                hi = mid
        return V(x, y, (lo + hi) / 2 + lift)

    def _features(self):
        self.NOSE_C = V(0, self.surface_y(0, 0.263) + 0.0026, 0.263)
        self.EYE_R, self.EYE_M, self.EYE_DEPTH = 0.0205, 0.0006, 0.0112
        self.eye = {}
        for s, side in ((1, "L"), (-1, "R")):
            x, z = s * 0.041, 0.284
            self.eye[side] = V(x, self.surface_y(x, z) + self.EYE_DEPTH, z)
        mz = 0.241
        self.MOUTH_C = V(0, self.surface_y(0, mz), mz)
        self.MOUTH_HW = 0.0084
        self.MOUTH_K = 18.0
        us = np.linspace(-0.03, 0.03, 61)
        self.MOUTH_FRONT = (us, np.array([self.surface_y(u, mz + self.MOUTH_K * u * u) - self.MOUTH_C.y for u in us]))
        self.BUBBLE = (self.MOUTH_C + V(0, 0.0175, -0.002), (0.0145, 0.0105, 0.0098))
        self.TONGUE = (self.MOUTH_C + V(0, 0.0200, -0.0088), (0.0090, 0.0072, 0.0036))
        self.CHEEK_PT = {}
        for s, side in ((1, "L"), (-1, "R")):
            x, z = s * 0.057, 0.262
            self.CHEEK_PT[side] = V(x, self.surface_y(x, z), z)
        # hair wisps: mirrored pairs of fine strands swept out from the crown, half sunk in the scalp
        self.WISPS = []
        for s in (1, -1):
            for xy, r0 in ():  # (no raised strands: the scalp hair is painted)
                pts = [self.top_point(s * x, y, 0.0004) for x, y in xy]
                self.WISPS.append((pts, [r0, r0 * 0.85, r0 * 0.66, r0 * 0.45]))
        # one plump comma curl lying on the crown: a thick root mostly sunk in the scalp (only a
        # low soft ridge shows), sweeping forward and curling round to the baby's left. It is
        # the one asymmetric part: a separate closed piece joined into the body mesh (build_curl)
        self.CURL = [self.top_point(x, y, lift) for x, y, lift in
                     ((0.000, 0.025, -0.0020), (0.000, 0.016, -0.0006), (0.0010, 0.007, 0.0006),
                      (0.0030, -0.002, 0.0014), (0.0065, -0.0095, 0.0020), (0.0112, -0.0125, 0.0025),
                      (0.0152, -0.0102, 0.0029), (0.0164, -0.0058, 0.0048), (0.0146, -0.0030, 0.0072),
                      (0.0122, -0.0050, 0.0088))]  # the tip tucks into the middle: a solid curl, no hole
        self.SIDE_CURLS = []  # (no thin strands)
        # knuckle dimple centres: just outside the back of each knuckle
        for side in "LR":
            a = self.arm[side]
            a["dimples"] = []
            for f in a["fingers"]:
                p = f["B"] + f["d"] * 0.0005
                lo_, hi_ = 0.0, 0.02
                for _ in range(40):
                    mid = (lo_ + hi_) / 2
                    q = np.array([(p - a["n"] * mid)[:]])
                    din = self.g_hand(q, np.full(1, 0.05), side)[0]
                    if din < 0:
                        lo_ = mid
                    else:
                        hi_ = mid
                a["dimples"].append(p - a["n"] * ((lo_ + hi_) / 2 + 0.0012))

    def collar_dz(self, P):
        """Collar / fold height offset: a round neckline, ~9 mm lower at the front than at the
        sides and back, so the edge follows the curve of the chin instead of a straight line."""
        q = P[:, 1] - 0.008
        r = np.sqrt(P[:, 0] ** 2 + q ** 2)
        f = np.clip(-q / np.maximum(r, 1e-6), 0, 1)
        return -0.017 * f ** 3

    def fold_z(self, P):
        """Height of the chin fold (the soft crease where the jaw / chin roll meets the chest):
        just above the collar at the sides and back, under the chin at the front."""
        return self.COLLAR_Z + 0.004 + 0.6 * self.collar_dz(P)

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
        # forehead structure: very soft brow bulges over the eyes
        for s in (1, -1):
            bc = np.array([s * 0.036, self.surface_y(s * 0.036, 0.318), 0.318])
            lo, hi = pad(bc, 0.04)
            out.append((lo, hi, lambda P, d, bc=bc: d - 0.0015 * np.exp(-np.sum(((P - bc) / np.array([0.020, 0.012, 0.009])) ** 2, 1))))
        c = V(0, 0.008, self.COLLAR_Z)
        lo, hi = pad(c, 0.07)
        # the chin fold: a soft crease round the neck just above the (curved) collar line
        out.append((lo, hi, lambda P, d: d + 0.0022 * np.exp(-((P[:, 2] - self.fold_z(P)) / 0.0032) ** 2)
                    * sstep(0.074, 0.060, np.sqrt(P[:, 0] ** 2 + (P[:, 1] - 0.008) ** 2))))
        out.append((lo, hi, lambda P, d: d - 0.0010 * np.exp(-((P[:, 2] - self.collar_dz(P) - self.COLLAR_Z) / 0.0017) ** 2)
                    * sstep(0.074, 0.050, np.sqrt(P[:, 0] ** 2 + (P[:, 1] - 0.008) ** 2))))  # collar hem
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


    def eval_grid(self, vs, half=True, chunk=2_500_000):
        """Dense samples of the field. half: only x >= -3 voxels (x = 0 is a grid plane); the
        mesh is cut at x = 0 and mirrored, so both sides are exactly alike."""
        lo = np.array([-0.17, -0.15, -0.12])
        hi = np.array([0.17, 0.12, 0.43])
        if half:
            lo[0] = -3 * vs
        n = np.ceil((hi - lo) / vs).astype(int) + 1
        if not half:
            n[0] += (n[0] + 1) % 2  # odd count -> x = 0 is a grid plane (mirror symmetric)
            lo[0] = -vs * (n[0] - 1) / 2
        D = np.full(tuple(n), 0.05, dtype=np.float32)
        axes = [lo[i] + vs * np.arange(n[i]) for i in range(3)]

        def blocks(blo, bhi):
            i0 = [max(0, int(math.floor((blo[i] - lo[i]) / vs))) for i in range(3)]
            i1 = [min(n[i], int(math.ceil((bhi[i] - lo[i]) / vs)) + 1) for i in range(3)]
            if any(i1[i] <= i0[i] for i in range(3)):
                return
            nyz = (i1[1] - i0[1]) * (i1[2] - i0[2])
            step = max(1, chunk // nyz)
            for x0 in range(i0[0], i1[0], step):
                x1 = min(x0 + step, i1[0])
                g = np.meshgrid(axes[0][x0:x1], axes[1][i0[1]:i1[1]], axes[2][i0[2]:i1[2]], indexing="ij")
                P = np.stack([a.ravel() for a in g], axis=1)
                sl = (slice(x0, x1), slice(i0[1], i1[1]), slice(i0[2], i1[2]))
                yield sl, P, (x1 - x0, i1[1] - i0[1], i1[2] - i0[2])

        T = None
        for name, blo, bhi, fn, k in self.groups():
            if T is None:
                for sl, P, shp in blocks(blo, bhi):
                    D[sl] = np.minimum(D[sl], fn(P).reshape(shp))
                T = D.copy()
                continue
            for sl, P, shp in blocks(blo, bhi):
                g = fn(P).reshape(shp)
                D[sl] = np.minimum(D[sl], smin(T[sl].astype(np.float64), g, k)).astype(np.float32)
        del T
        for blo, bhi, op in self.details():
            for sl, P, shp in blocks(blo, bhi):
                cur = D[sl].astype(np.float64).ravel()
                D[sl] = op(P, cur).reshape(shp).astype(np.float32)
        return D, lo, vs


def polygonize(shape, vs, name):
    """Half body (x >= 0) from the dense field; cut exactly at x = 0 (open seam)."""
    D, lo, vs = shape.eval_grid(vs, half=True)
    g = openvdb.FloatGrid(0.05)
    g.copyFromArray(D)
    del D
    pts, tris, quads = g.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    pts = pts.astype(np.float64) * vs + lo
    me = bpy.data.meshes.new(name)
    faces = [tuple(q) for q in quads.tolist()] + [tuple(t) for t in tris.tolist()]
    me.from_pydata(pts.tolist(), [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=vs * 0.05)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, dist=vs * 0.01, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
    for v in bm.verts:
        if abs(v.co.x) < vs * 0.02:
            v.co.x = 0.0
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=vs * 0.05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


class _CurlField:
    """eval_points adapter so project_relax can pull the curl mesh onto the curl's own field."""

    def __init__(self, shape):
        self.shape = shape

    def eval_points(self, P):
        return self.shape.g_curl(np.asarray(P, dtype=np.float64))


def build_curl(shape, body, vs=0.0004, target_tris=440):
    """The hair curl: polygonised on its own (full x range, it curls to one side), decimated,
    projected onto its field, the part buried in the scalp removed, then joined into the body
    mesh (same material; the painted hair shadow round the root hides the junction)."""
    pts = np.array([p[:] for p in shape.CURL])
    lo = pts.min(0) - 0.010
    hi = pts.max(0) + 0.010
    n = np.ceil((hi - lo) / vs).astype(int) + 1
    axes = [lo[i] + vs * np.arange(n[i]) for i in range(3)]
    g = np.meshgrid(*axes, indexing="ij")
    P = np.stack([a.ravel() for a in g], axis=1)
    D = shape.g_curl(P).reshape(tuple(n)).astype(np.float32)
    grid = openvdb.FloatGrid(0.05)
    grid.copyFromArray(D)
    v, tris, quads = grid.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    v = v.astype(np.float64) * vs + lo
    me = bpy.data.meshes.new("curl")
    me.from_pydata(v.tolist(), [], [tuple(q) for q in quads.tolist()] + [tuple(t) for t in tris.tolist()])
    me.update()
    ob = bpy.data.objects.new("curl", me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=vs * 0.05)
    # (kept closed: an open skirt would be one more mesh boundary next to the eye-hole loops)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("dec", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.ratio = min(1.0, target_tris / max(1, sum(len(p.vertices) - 2 for p in me.polygons)))
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="dec")
    project_relax(ob, _CurlField(shape), iters=3)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    nt = C.tri_count(ob)[0]
    # join into the body
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    return nt


def mirror_x(ob):
    """Snap the open seam onto x = 0, mirror the half and weld: an exactly symmetric body."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seam = [v for v in bm.verts if v.is_boundary]
    off = max((abs(v.co.x) for v in seam), default=0.0)
    for v in seam:
        v.co.x = 0.0
    ret = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
    newv = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    newf = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMFace)]
    for v in newv:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=newf)
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.x == 0.0], dist=1e-7)
    nb = sum(1 for e in bm.edges if e.is_boundary)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return off, nb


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


DEC_FACTOR = 7.0
DW = dict(body=0.08, head=0.13, face=0.42, hand=0.7, foot=0.65, ear=0.9, tip=1.0, leg=0.32, arm=0.24, fold=0.35)


def detail_weights(shape, P):
    """Decimation protection: face features 1, hands/ears/feet less, body 0."""
    back = sstep(-0.01, 0.04, P[:, 1])  # back of the head / romper back (hidden by the bouncer): fewer
    w = np.maximum(DW["head"] * sstep(0.17, 0.21, P[:, 2]), DW["body"]) * (1 - 0.6 * back)  # head: round silhouette
    f = DW["face"] * np.exp(-(((P[:, 0]) / 0.075) ** 2 + ((P[:, 2] - 0.27) / 0.055) ** 2)) * (P[:, 1] < -0.02)
    w = np.maximum(w, f)
    for side in "LR":
        c = shape.eye[side]
        w = np.maximum(w, np.exp(-(_len(P - np.asarray(c)) / 0.03) ** 2))
    w = np.maximum(w, np.exp(-(_len(P - np.asarray(shape.MOUTH_C + V(0, 0.008, -0.003))) / 0.022) ** 2))
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        w = np.maximum(w, DW["hand"] * sstep(0.040, 0.026, _len(P - np.asarray(a["H"] + a["dF"] * 0.006))))
        w = np.maximum(w, DW["foot"] * sstep(0.034, 0.020, _len(P - np.asarray(l["F"] + l["f"] * 0.012))))
        for f in a["fingers"]:  # rounded fingertips: densest
            w = np.maximum(w, DW["tip"] * sstep(0.008, 0.004, _len(P - np.asarray(f["T"]))))
        w = np.maximum(w, DW["tip"] * sstep(0.008, 0.004, _len(P - np.asarray(a["tb"]))))
    for s in (1, -1):
        w = np.maximum(w, DW["ear"] * sstep(0.024, 0.016, _len(P - np.asarray(shape.ear[s]["E"]))))
    for side in "LR":  # round thighs, knees, calves and arms (no flat facets in the bouncer view)
        a, l = shape.arm[side], shape.leg[side]
        dl = np.minimum(seg_param(P, l["H"], l["K"])[1], seg_param(P, l["K"], l["A"])[1])
        w = np.maximum(w, DW["leg"] * sstep(0.050, 0.040, dl) * sstep(0.02, 0.05, _len(P - np.asarray(l["H"]))))
        da = np.minimum(seg_param(P, a["S"], a["E"])[1], seg_param(P, a["E"], a["W"])[1])
        w = np.maximum(w, DW["arm"] * sstep(0.036, 0.029, da) * sstep(0.01, 0.03, _len(P - np.asarray(a["S"]))))
    rxy = np.sqrt(P[:, 0] ** 2 + (P[:, 1] - 0.008) ** 2)
    zf = P[:, 2] - shape.fold_z(P)
    w = np.maximum(w, DW["fold"] * np.exp(-(zf / 0.008) ** 2) * sstep(0.085, 0.065, rxy))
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
    if tris0 > target_tris * 8:
        # uniform pre-pass (still ~4x denser than the target everywhere): the weighted pass
        # below then never has to collapse the unprotected areas by 99 % in one go
        m = ob.modifiers.new("pre", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = target_tris * 8 / tris0
        m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="pre")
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
REST_UV = (0.0, 0.0, 1.0, 0.5)   # everything else (smart project, island packer)
LONE_STRIP = 0.048               # bottom strip of REST_UV: one cell per folded face (4 rows)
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
    # smart project the rest (the angle limit is retried when an island folds over itself badly)
    for angle in (55, 50, 60, 45, 66):
        me.polygons.foreach_set("select", (~planar).tolist())
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.002, area_weight=0.0,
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
        # Blender's island packer fills the REST box (islands pre-stretched in v, packed into the unit
        # square without rotation, then squashed back); faces whose smart-project UVs fold over
        # other faces get one cell each in a strip at the bottom; the hidden lid lining samples one
        # flat skin patch (its tiny islands would bleed neighbouring colours at low mip levels)
        R = shape.EYE_R + shape.EYE_M

        def lining(f):
            c = f.calc_center_median()
            return any((c - shape.eye[s]).length < R + 0.0015 and -(c.y - shape.eye[s].y) < shape.EYE_DEPTH - 0.0004
                       for s in "LR")
        rest = [f for f in bm.faces if not planar[f.index]]
        lin = {f.index for f in rest if lining(f)}
        rest = [f for f in rest if f.index not in lin]
        lone = uv_overlaps(rest, uv)
        cap = 4 * int((REST_UV[2] - REST_UV[0]) / (LONE_STRIP / 4))
        if len(lone) <= cap:
            break
        print("uv: %d folded faces at %d deg, retrying" % (len(lone), angle))
        bm.free()
    u0, v0, u1, v1 = REST_UV
    H = v1 - v0 - LONE_STRIP
    packed = [f for f in rest if f.index not in lone]
    for f in packed:
        for l in f.loops:
            l[uv].uv = (l[uv].uv.x, l[uv].uv.y * (u1 - u0) / H)
    sel = np.zeros(n, bool)
    sel[[f.index for f in packed]] = True
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("select", sel.tolist())
    bpy.context.scene.tool_settings.use_uv_select_sync = False  # pack only the selected faces
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=False, margin=0.008)
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    for f in bm.faces:  # the face projection must not have moved
        if planar[f.index]:
            for l in f.loops:
                x, y = l[uv].uv
                assert FACE_UV[0] - 1e-6 <= x <= FACE_UV[2] + 1e-6 and FACE_UV[1] - 1e-6 <= y <= FACE_UV[3] + 1e-6, "pack moved the face"
    for i in sel.nonzero()[0]:
        for l in bm.faces[int(i)].loops:
            x, y = l[uv].uv
            l[uv].uv = (u0 + x * (u1 - u0), v0 + LONE_STRIP + y * H)
    cell = LONE_STRIP / 4
    ncol = int((u1 - u0) / cell)
    assert len(lone) <= 4 * ncol, ("too many folded faces for the strip", len(lone))
    for k, i in enumerate(sorted(lone)):
        f = bm.faces[i]
        r, c = divmod(k, ncol)
        pts = [l.vert.co for l in f.loops]
        e1 = (pts[1] - pts[0]).normalized()
        e2 = f.normal.cross(e1).normalized()
        q = np.array([((p - pts[0]).dot(e1), (p - pts[0]).dot(e2)) for p in pts])
        q -= q.min(0)
        q /= max(q.max(), 1e-9)
        pad = 0.18
        for l, (a, b) in zip(f.loops, q):
            l[uv].uv = (u0 + (c + pad + a * (1 - 2 * pad)) * cell, v0 + (r + pad + b * (1 - 2 * pad)) * cell)
    for i in lin:
        for l in bm.faces[i].loops:
            l[uv].uv = SKIN_UV
    isl = list(range(len(lone)))
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("select", [False] * n)
    return int(planar.sum()), len(isl), len(lone)


# ---------------------------------------------------------------- texture painting
def hexc(h):
    return np.array(C.hex_to_srgb(C.PALETTE[C.pal_index(h)]))


SKIN, SKIN_D, CLOTH, CLOTH_D = "f8dec8", "f1b99a", "b8e0ff", "85c1f2"
HAIR, CHEEK, BROW, LASH = "c99a6b", "ffb3c7", "c98a68", "5a3b3a"
HAIR_HI, FUZZ, HILITE, ROSE, NAIL, LIP = "e6c79c", "c99a6b", "fff4e0", "d9a0b0", "ffe9f0", "ffb3c7"
MOUTH_IN, TONGUE, WHITE = "b23e4b", "ff8faf", "ffffff"
IRIS_RING, IRIS_TOP, IRIS_LOW, SCLERA_SH = "5a3b3a", "5a3b3a", "9c6248", "c9b6f0"


def mix(a, b, w):
    w = np.clip(w, 0, 1)[:, None]
    return a * (1 - w) + b * w


def limb_t(P, a, b):
    ab = np.asarray(b - a)
    return (P - np.asarray(a)) @ ab / float(ab @ ab)


def vnoise(P, scale, seed=0):
    """Deterministic value noise in [0, 1] (trilinear over a hashed lattice)."""
    Q = P / scale + seed * 17.13
    i = np.floor(Q).astype(np.int64)
    f = Q - i
    f = f * f * (3 - 2 * f)

    def h(ix, iy, iz):
        k = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
        k = (k ^ (k >> 13)) * 1274126177
        return ((k ^ (k >> 16)) & 0xFFFF) / 65535.0
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                wgt = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + wgt * h(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return out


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
    q_ = P[:, 1] - 0.008
    front_ = np.clip(-q_ / np.maximum(np.sqrt(P[:, 0] ** 2 + q_ ** 2), 1e-6), 0, 1)
    thr = 0.062 + 0.014 * front_ ** 3  # neck opening: round neckline, lower and wider at the front
    zr = z - shape.collar_dz(P)  # height above the curved neckline
    neck = sstep(shape.COLLAR_Z - 0.0028, shape.COLLAR_Z + 0.0028, zr) * np.maximum(
        sstep(thr + 0.002, thr - 0.002, rn), sstep(shape.COLLAR_Z + 0.006, shape.COLLAR_Z + 0.010, zr))  # >= 2 texels
    cloth = np.where(tor, 1 - neck, cloth)
    # head-group texels right at the collar follow the same line (no per-texel group switch)
    cloth = np.where(grp == "head", (1 - neck) * sstep(shape.COLLAR_Z + 0.001, shape.COLLAR_Z - 0.002, zr), cloth)  # jaw underside stays skin
    rnn = rn * 0.062 / thr  # (the piping follows the wider front opening)
    rim = np.maximum(sstep(shape.COLLAR_Z - 0.0072, shape.COLLAR_Z - 0.0062, zr) * sstep(0.058, 0.054, rnn),
                     sstep(0.0455, 0.0475, rnn) * sstep(0.0585, 0.0565, rnn) * sstep(shape.COLLAR_Z - 0.007, shape.COLLAR_Z, zr))
    trim = np.where(tor | (grp == "head"), rim * (1 - neck), trim)
    # sleeves / shorts: hem by the limb parameter t; the limb's paint is blended with the
    # torso's across the arm-pit / groin crease (soft, ~3 texels), so the edge where a lifted
    # limb meets the romper is a clean line instead of a per-texel group switch
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        for g, (h0, h1), (r0, r1), t in (
                ("arm_" + side, (0.58, 0.53), (0.44, 0.485), limb_t(P, a["S"], a["E"])),
                ("leg_" + side, (0.43, 0.385), (0.30, 0.345), limb_t(P, l["H"], l["K"]))):
            lim = tor | (grp == g)
            w = sstep(-0.0035, 0.0035, gd["torso"] - gd[g]) * lim
            cl = sstep(h0, h1, t)
            tr = sstep(r0, r1, t) * cl
            base = np.where(grp == g, 1.0, cloth)  # the torso side of the crease is romper
            cloth = np.where(lim, base * (1 - w) + cl * w, cloth)
            trim = np.where(lim, trim * (1 - w) + tr * w, trim)
    # romper: light blue with soft white dots, darker blue piping at the hems
    q = P / 0.024
    dots = _len(q - np.round(q)) * 0.024
    body = mix(np.tile(hexc(CLOTH), (n, 1)), np.tile(hexc(WHITE), (n, 1)), sstep(0.0042, 0.0034, dots) * 0.85)
    body = mix(body, np.tile(hexc(CLOTH_D), (n, 1)), trim)
    col = mix(col, body, cloth)
    skin = 1 - cloth
    # ---- skin depth (value variation painted into the base colour, palette blends only)
    # texels lie on the decimated mesh (up to ~0.5 mm off the exact surface): project them onto
    # the implicit surface first, else the cavity term picks up the facets as ripples
    Ps = P.copy()
    for _ in range(2):
        gr = sdf_gradient(shape, Ps)
        Ps = Ps - (shape.eval_points(Ps) / np.maximum(np.einsum("ij,ij->i", gr, gr), 1e-12))[:, None] * gr
    N = sdf_gradient(shape, Ps)
    N /= np.maximum(_len(N), 1e-9)[:, None]
    occ = np.zeros(n)
    for h, wv in ((0.0010, 1.0), (0.0020, 0.9), (0.0035, 0.7), (0.0055, 0.5)):
        occ += wv * np.clip((h - shape.eval_points(Ps + N * h)) / h, 0, 1)
    occ /= 3.1
    hw = ((grp == "head") | (grp == "tuft")).astype(np.float64)
    R = shape.EYE_R + shape.EYE_M
    lidfree = np.ones(n)
    for side in "LR":  # lids slide over the eyes: no painted socket shadow on them
        lidfree = np.minimum(lidfree, sstep(0.0015, 0.0060, _len(P - np.asarray(shape.eye[side])) - R))
    sm = shape.sd_mouth(P)
    mouthfree = sstep(0.0008, 0.0040, sm)
    # crease paint only where the vertex AO is too coarse: hands, feet, ears, under the chin
    zone = np.zeros(n)
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        zone = np.maximum(zone, sstep(0.034, 0.024, _len(P - np.asarray(a["H"] + a["dF"] * 0.010))))
        zone = np.maximum(zone, 0.55 * sstep(0.042, 0.030, _len(P - np.asarray(l["F"]))))
    for s in (1, -1):
        zone = np.maximum(zone, sstep(0.028, 0.020, _len(P - np.asarray(shape.ear[s]["E"]))))
    rxy = np.sqrt(P[:, 0] ** 2 + (P[:, 1] - 0.008) ** 2)
    zf = P[:, 2] - shape.fold_z(P)
    fold = np.exp(-(zf / 0.0045) ** 2) * sstep(0.080, 0.062, rxy)  # the chin fold
    zone = np.maximum(zone, fold)
    o = np.clip(occ, 0, 1) ** 0.8 * lidfree * zone
    g = lambda c, r: np.exp(-np.sum(((P - np.asarray(c)) / np.asarray(r)) ** 2, 1))
    front = sstep(-0.2, -0.6, N[:, 1])  # faces the camera
    # highlights: forehead, nose bridge, cheekbones, chin; temples and face sides a touch darker
    fy = lambda x, z: shape.surface_y(x, z)
    hl = 0.40 * g((0, fy(0, 0.338), 0.338), (0.034, 0.03, 0.026)) * front
    hl = np.maximum(hl, 0.30 * g((0, fy(0, 0.272), 0.272), (0.006, 0.01, 0.012)))
    for s in (1, -1):
        hl = np.maximum(hl, 0.30 * g((s * 0.050, fy(s * 0.050, 0.274), 0.274), (0.012, 0.012, 0.007)) * lidfree)
        col = mix(col, hexc(SKIN_D)[None, :] * np.ones((n, 1)), 0.22 * g((s * 0.076, -0.045, 0.312), (0.02, 0.03, 0.03)) * hw * skin)
        # forehead structure: soft temple shading, a faint highlight on each brow bulge
        col = mix(col, hexc(SKIN_D)[None, :] * np.ones((n, 1)), 0.13 * g((s * 0.066, fy(s * 0.066, 0.322), 0.322), (0.012, 0.02, 0.022)) * hw * skin)
        hl = np.maximum(hl, 0.22 * g((s * 0.036, fy(s * 0.036, 0.321), 0.321), (0.014, 0.012, 0.006)) * front)
    hl = np.maximum(hl, 0.25 * g((0, fy(0, 0.226), 0.226), (0.008, 0.01, 0.005)))
    col = mix(col, np.tile(hexc(HILITE), (n, 1)), hl * hw * skin)
    # soft shadow tints: philtrum / under the nose, under the lower lip, eye-socket crease
    tint_d = np.zeros(n)
    nc = np.asarray(shape.NOSE_C)
    tint_d = np.maximum(tint_d, 0.30 * g(nc + np.array([0, 0.003, -0.0085]), (0.0055, 0.006, 0.004)))
    tint_d = np.maximum(tint_d, 0.25 * g(np.asarray(shape.MOUTH_C) + np.array([0, 0.004, -0.0072]), (0.008, 0.006, 0.0028)))
    for side in "LR":
        de = _len(P - np.asarray(shape.eye[side])) - R
        tint_d = np.maximum(tint_d, 0.16 * sstep(0.0025, 0.005, de) * sstep(0.011, 0.006, de) * (P[:, 2] > shape.eye[side].z + 0.004))
    col = mix(col, np.tile(hexc(SKIN_D), (n, 1)), tint_d * hw * skin)
    col = mix(col, np.tile(hexc(SKIN_D), (n, 1)), 0.45 * np.exp(-(zf / 0.0030) ** 2) * sstep(0.080, 0.062, rxy) * skin)  # soft AO in the chin fold
    zc_ = P[:, 2] - shape.collar_dz(P) - shape.COLLAR_Z
    col = mix(col, np.tile(hexc(SKIN_D), (n, 1)), 0.30 * sstep(0.006, 0.0, zc_) * sstep(0.080, 0.062, rxy) * skin)  # shade where the skin tucks into the collar
    # warm (subsurface) tints: ears, knuckles, fingertips, toes, heels, soles, knees, elbows
    warm = np.zeros(n)
    for s in (1, -1):
        e = shape.ear[s]
        warm = np.maximum(warm, 0.28 * sstep(0.004, 0.0, shape.g_ear(P, s) - gd["head"] + 0.002) * g(e["E"], (0.03, 0.03, 0.03)))
        warm = np.maximum(warm, 0.40 * sstep(0.0026, -0.0006, shape.ear_concha(P, s)) * g(e["E"], (0.02, 0.02, 0.02)))
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        for f in a["fingers"]:
            warm = np.maximum(warm, 0.30 * g(f["T"], (0.006, 0.006, 0.006)))
        for c in a["dimples"]:
            warm = np.maximum(warm, 0.22 * g(c, (0.004, 0.004, 0.004)))
        warm = np.maximum(warm, 0.18 * g(a["H"] + a["n"] * 0.012, (0.016, 0.016, 0.016)))  # palm
        warm = np.maximum(warm, 0.22 * g(a["E"] + (a["dA"] - a["dF"]).normalized() * 0.024, (0.012, 0.012, 0.012)))
        for t in l["toes"]:
            warm = np.maximum(warm, 0.18 * g(t["c"] + l["f"] * t["r"] * 0.6, (t["r"], t["r"], t["r"])))
        warm = np.maximum(warm, 0.30 * g(l["heel"] - l["f"] * 0.012, (0.012, 0.012, 0.012)))
        sole = sstep(-0.004, -0.010, (P - np.asarray(l["F"])) @ np.asarray(l["u"])) * g(l["F"], (0.035, 0.035, 0.035))
        warm = np.maximum(warm, 0.30 * sole)
        warm = np.maximum(warm, 0.22 * g(l["K"] + (l["dT"] - l["dS"]).normalized() * 0.028, (0.016, 0.016, 0.016)))
    col = mix(col, np.tile(hexc(CHEEK), (n, 1)), warm * skin)
    # nails (pale pink, soft rim) on the back of each fingertip / on top of each toe
    nail = np.zeros(n)
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        for f in a["fingers"]:
            q = P - np.asarray(f["T"])
            al = q @ np.asarray(f["d2"])
            bk = -(q @ np.asarray(a["n"]))
            sd_ = q @ np.asarray(f["d2"].cross(a["n"]).normalized())
            r = np.sqrt(((al + 0.0018) / 0.0034) ** 2 + (sd_ / (0.72 * f["r1"])) ** 2)
            nail = np.maximum(nail, sstep(1.0, 0.8, r) * sstep(0.2 * f["r1"], 0.6 * f["r1"], bk))
        for t in l["toes"]:
            q = P - np.asarray(t["c"])
            r0 = t["r"]
            fw, up, lat = q @ np.asarray(l["f"]), q @ np.asarray(l["u"]), q @ np.asarray(l["l"])
            r = np.sqrt(((fw - 0.45 * r0) / (0.62 * r0)) ** 2 + (lat / (0.58 * r0)) ** 2)
            nail = np.maximum(nail, 0.4 * sstep(1.0, 0.8, r) * sstep(0.15 * r0, 0.5 * r0, up))
    col = mix(col, np.tile(hexc(ROSE), (n, 1)), 0.22 * sstep(0.0, 0.5, nail) * sstep(1.0, 0.6, nail) * skin)
    col = mix(col, np.tile(hexc(NAIL), (n, 1)), 0.32 * sstep(0.55, 0.95, nail) * skin)
    # crease / cavity shading (fingers, toes, ear, neck, wrists, under the chin)
    col = mix(col, np.tile(hexc(SKIN_D), (n, 1)), np.clip(o * 1.6, 0, 1) * 0.85 * skin * np.maximum(mouthfree, 0.4))
    col = mix(col, np.tile(hexc(BROW), (n, 1)), np.clip(o * 1.6 - 0.55, 0, 1) * 0.45 * skin * mouthfree)
    col = mix(col, np.tile(hexc(CLOTH_D), (n, 1)), np.clip(o * 1.4, 0, 1) * 0.55 * cloth)
    # ---- hair: main curl + side curls + wisps (honey brown, lighter streaks), fuzzy scalp tint
    hair = sstep(-0.0018, 0.0008, gd["head"] - gd["tuft"]) * (z > 0.33)
    hc = np.asarray(shape.HEAD_C)
    # soft light-brown curl: a touch darker at the root, light (translucent-looking) toward the
    # tip and on the upper side, a broad low-frequency sheen (no fibre streaks)
    tip = sstep(0.026, -0.012, P[:, 1])
    sheen = vnoise(P, 0.008, 3)
    hcol = mix(np.tile(hexc(HAIR), (n, 1)), np.tile(hexc(HAIR_HI), (n, 1)), np.clip(0.25 + 0.45 * tip + 0.2 * sheen, 0, 1))
    col = mix(col, hcol, hair)
    r_ = _len(P - hc)
    el = np.arcsin(np.clip((z - hc[2]) / np.maximum(r_, 1e-9), -1, 1))
    az = np.arctan2(P[:, 0], -(P[:, 1] - hc[1]))
    el_h = 0.17 + 0.43 * np.cos(az) + 0.05 * np.cos(3 * az)
    edge = el - el_h + 0.06 * (vnoise(P, 0.006, 7) - 0.5)
    ear_out = np.ones(n)
    for s in (1, -1):
        ear_out = np.minimum(ear_out, sstep(0.012, 0.022, _len(P - np.asarray(shape.ear[s]["E"]))))
    fuzz = sstep(-0.02, 0.16, edge) * ear_out * hw * skin * (1 - hair)
    mott = vnoise(P, 0.012, 9)  # low-frequency mottling (a fine pattern would alias and bloat the PNG)
    col = mix(col, np.tile(hexc(FUZZ), (n, 1)), fuzz * (0.11 + 0.06 * mott))
    # ---- face paint
    head = hw * skin
    for s, side in ((1, "L"), (-1, "R")):
        cp = np.asarray(shape.CHEEK_PT[side])
        r = _len((P - cp) / np.array([0.0175, 0.02, 0.0125]))
        e = np.asarray(shape.eye[side])
        lidf = sstep(0.0015, 0.0050, _len(P - e) - R)  # lower lid travels
        col = mix(col, np.tile(hexc(CHEEK), (n, 1)), sstep(1.0, 0.45, r) * 0.85 * head * lidf)
        bcx, bcz = e[0] + s * 0.002, e[2] + 0.0295
        xn = (P[:, 0] - bcx) / 0.0115
        zc = bcz + 0.0042 * (1 - xn ** 2)
        thick = 0.0014 * np.sqrt(np.clip(1 - xn ** 2, 0, 1)) + 1e-5
        brow = sstep(thick, thick * 0.4, np.abs(z - zc)) * (np.abs(xn) < 1) * (P[:, 1] < e[1])
        col = mix(col, np.tile(hexc(BROW), (n, 1)), brow * 0.70 * head)
    nt = _len(P - np.asarray(shape.NOSE_C + V(0, -0.005, 0.001)))
    col = mix(col, np.tile(hexc(CHEEK), (n, 1)), sstep(0.0065, 0.002, nt) * 0.40 * head)
    # mouth: one soft pink lip shape (upper + lower, no separate pieces), a rose seam line,
    # the dark cavity only deep inside, the tongue only behind it
    u, v, w = shape.mouth_space(P)
    un = np.clip(np.abs(u) / (shape.MOUTH_HW * 1.08), 0, 1)
    depth = w - np.interp(u, *shape.MOUTH_FRONT)
    top = 0.0021 + 0.0022 * np.sqrt(1 - un ** 2) - 0.0005 * np.exp(-(u / 0.0016) ** 2)   # soft cupid's bow
    bot = -(0.0021 + 0.0030 * (1 - un ** 2) ** 0.6)
    near_m = sstep(0.030, 0.020, _len(P - np.asarray(shape.MOUTH_C))) * hw  # (the (u, v) frame wraps round the head)
    lip = sstep(top + 0.0007, top - 0.0005, v) * sstep(bot - 0.0007, bot + 0.0005, v) * sstep(1.0, 0.86, un) * near_m
    lip = np.maximum(lip, sstep(0.0012, 0.0002, sm) * near_m)  # the slit walls (hidden when closed) too
    col = mix(col, np.tile(hexc(LIP), (n, 1)), lip * 0.62 * hw)
    seam = np.exp(-(v / 0.0011) ** 2) * sstep(1.0, 0.75, un) * sstep(0.004, 0.0, depth) * near_m
    col = mix(col, np.tile(hexc(ROSE), (n, 1)), seam * 0.35 * hw)
    for s in (1, -1):  # tiny corner tucks
        col = mix(col, np.tile(hexc(ROSE), (n, 1)), 0.40 * np.exp(-((u - s * shape.MOUTH_HW) / 0.0012) ** 2 - (v / 0.0014) ** 2) * near_m)
    inside = sstep(0.0012, 0.0002, sm) * sstep(0.0012, 0.0030, depth)
    col = mix(col, np.tile(hexc(MOUTH_IN), (n, 1)), inside * hw)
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
    # flat lash colour in the unused lower-right corner (LASH_UV; outside the eyeball's disc)
    col = mix(col, flat(LASH), ((A > 0.72) & (B < -0.72)).ravel().astype(np.float64))
    col = mix(col, flat(LOW_LINE), ((A < -0.72) & (B < -0.72)).ravel().astype(np.float64))
    col = mix(col, flat(SKIN), ((A > 0.72) & (B > 0.72)).ravel().astype(np.float64))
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
    # dilate 12 px so mip levels and seams never sample black
    for _ in range(12):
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
    rgb = np.round(np.clip(img[::-1, :, :3], 0, 1) * 255).astype(np.uint8)  # top row first
    write_png(path, rgb)
    im = bpy.data.images.load(path, check_existing=False)
    im.name = NAME + "_base"
    return im


def write_png(path, rgb):
    """8-bit RGB PNG, adaptive row filters + zlib level 9 (a quarter or more smaller than
    Blender's own PNG writer at its default compression)."""
    import struct
    import zlib
    h, w, _ = rgb.shape
    a = rgb.astype(np.int16)
    left = np.zeros_like(a)
    left[:, 1:] = a[:, :-1]
    up = np.zeros_like(a)
    up[1:] = a[:-1]
    ul = np.zeros_like(a)
    ul[1:, 1:] = a[:-1, :-1]
    p = left + up - ul
    pa, pb, pc = np.abs(p - left), np.abs(p - up), np.abs(p - ul)
    paeth = np.where((pa <= pb) & (pa <= pc), left, np.where(pb <= pc, up, ul))
    # per row, the filter with the smallest sum of |signed residuals| (the usual heuristic)
    cands = [((a - pred) % 256).astype(np.uint8).reshape(h, w * 3)
             for pred in (np.zeros_like(a), left, up, (left + up) // 2, paeth)]
    cost = np.stack([np.abs(c.astype(np.int16) - 256 * (c > 127)).sum(1) for c in cands], 1)
    best = cost.argmin(1)
    filt = np.choose(best[:, None], cands)
    raw = np.concatenate([best.astype(np.uint8)[:, None], filt], 1).tobytes()
    outs = []
    for st in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED):
        co = zlib.compressobj(9, zlib.DEFLATED, 15, 9, st)
        outs.append(co.compress(raw) + co.flush())
    idat = min(outs, key=len)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                 + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


# ---------------------------------------------------------------- eyes
def build_eyeball(shape, side, mat):
    R = shape.EYE_R
    me = bpy.data.meshes.new("%s_eye_%s" % (NAME, side))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=13, radius=R)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
    # the back of the eyeball is never seen (looks stay within +-25 deg): drop it
    back = [f for f in bm.faces if all(v.co.y > 0.25 * R for v in f.verts)]
    bmesh.ops.delete(bm, geom=back, context="FACES")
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
    B["hair_tuft"] = (shape.CURL[1], shape.CURL[-1], "head", True)
    for side in "LR":
        a, l, s = shape.arm[side], shape.leg[side], shape.arm[side]["s"]
        B["shoulder_" + side] = (V(s * 0.020, 0.006, 0.180), a["S"], "chest", True)
        B["upperarm_" + side] = (a["S"], a["E"], "shoulder_" + side, True)
        B["forearm_" + side] = (a["E"], a["W"], "upperarm_" + side, True)
        B["hand_" + side] = (a["W"], a["Kc"], "forearm_" + side, True)
        # finger_*: the knuckle bone (curls the proximal segments of all four fingers about the
        # knuckle line); finger_<name>_*: one per finger from its middle joint to the tip
        B["finger_" + side] = (a["Kc"], a["Kc"] + a["dF"] * 0.0095, "hand_" + side, True)
        for nm, f in zip(FINGERS, a["fingers"]):
            B[nm + "_" + side] = (f["M"], f["T"], "finger_" + side, True)
        B["thumb_" + side] = (a["ta"], a["tm"], "hand_" + side, True)       # thumb base (metacarpal)
        B["thumb_tip_" + side] = (a["tm"], a["tb"], "thumb_" + side, True)  # distal thumb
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


def finger_t(P, f):
    """0 at the knuckle, 0.5 at the middle joint, 1 at the tip (piecewise along the finger)."""
    t1, _ = seg_param(P, f["B"], f["M"])
    t2, _ = seg_param(P, f["M"], f["T"])
    return np.where(t1 < 1.0, 0.5 * t1, 0.5 + 0.5 * t2)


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
    curl = np.zeros(len(P))
    hb = in_box(P, *shape.HAIR_BOX)
    if hb.any():
        dc = shape.g_curl(P[hb])
        do = np.minimum(shape.g_side_curls(P[hb]), shape.g_wisps(P[hb]))
        tc, _ = seg_param(P[hb], shape.CURL[0], shape.CURL[2])
        curl[hb] = sstep(0.0008, -0.0008, dc - do) * sstep(0.25, 0.75, tc)
    add("hair_tuft", tg * curl)
    add("head", tg * (1 - curl))
    for side in "LR":
        ga = Wg[:, names.index("arm_" + side)]
        a = shape.arm[side]
        segs = [(b + side, B[b + side][0], B[b + side][1]) for b in ("upperarm_", "forearm_", "hand_")]
        cw = chain_weights(P, segs, sharp=5.0)
        t, _ = seg_param(P, B["upperarm_" + side][0], B["upperarm_" + side][1])
        sh = sstep(0.30, -0.15, t)
        for bn in ("upperarm_", "forearm_"):
            add(bn + side, ga * cw[bn + side] * (1 - sh))
        hw_ = ga * cw["hand_" + side] * (1 - sh)
        # fingers / thumb: soft membership by distance to each digit, then a two-joint ramp
        # along the digit (knuckle -> finger_*, middle joint -> finger_<name>_*)
        Fd = np.stack([shape.sd_finger(P, f) for f in a["fingers"]] + [shape.sd_thumb(P, side)], 1)
        mem = np.exp(-(Fd - Fd.min(1, keepdims=True)) / 0.0006)
        mem /= mem.sum(1, keepdims=True)
        rest = np.ones(len(P))
        for i, (nm, f) in enumerate(zip(FINGERS, a["fingers"])):
            tf = finger_t(P, f)
            s1 = sstep(-0.14, 0.16, tf)
            s2 = sstep(0.36, 0.58, tf)
            add("finger_" + side, hw_ * mem[:, i] * s1 * (1 - s2))
            add(nm + "_" + side, hw_ * mem[:, i] * s1 * s2)
            rest -= mem[:, i] * s1
        tt, _ = seg_param(P, a["ta"], a["tb"])
        s1 = sstep(0.05, 0.50, tt)  # the thenar pad stays with the hand
        t2, _ = seg_param(P, a["tm"], a["tb"])
        s2 = sstep(-0.25, 0.20, t2)  # soft joint: the closed thumb bends in one smooth arc
        add("thumb_" + side, hw_ * mem[:, 4] * s1 * (1 - s2))
        add("thumb_tip_" + side, hw_ * mem[:, 4] * s1 * s2)
        rest -= mem[:, 4] * s1
        add("hand_" + side, hw_ * rest)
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
    return bones, np.stack([out[b] for b in bones], 1)


def smooth_weights(ob, Wm, mask, iters=8):
    """Laplacian smoothing of the weight matrix over the mesh edges, on the vertices in mask
    (body below the neck): the arm/torso and leg/torso blends follow the surface instead of
    the voxel-grid group boundary, so hems stay clean when the limbs are lifted."""
    me = ob.data
    E = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    n = len(me.vertices)
    deg = np.bincount(E.ravel(), minlength=n).astype(np.float64)[:, None]
    m = mask[:, None]
    for _ in range(iters):
        acc = np.zeros_like(Wm)
        np.add.at(acc, E[:, 0], Wm[E[:, 1]])
        np.add.at(acc, E[:, 1], Wm[E[:, 0]])
        Wm = np.where(m & (deg > 0), 0.5 * Wm + 0.5 * acc / np.maximum(deg, 1), Wm)
    return Wm


def top4(Wm):
    idx = np.argsort(-Wm, 1)[:, :4]
    top = np.take_along_axis(Wm, idx, 1)
    top[top < 0.01] = 0
    top /= top.sum(1, keepdims=True)
    return idx, top


def skin(ob, arm, shape, B):
    n = len(ob.data.vertices)
    P = np.zeros(n * 3)
    ob.data.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    bones, Wm = compute_weights(shape, B, P)
    Wm = smooth_weights(ob, Wm, P[:, 2] < 0.198)
    # arm-pits and groin: a much wider blend, so lifting a limb (pose_bassinet) spreads the
    # stretch over the shoulder instead of tearing the sleeve / shorts edge along the crease
    joints = np.zeros(n, bool)
    for side in "LR":
        joints |= _len(P - np.asarray(shape.arm[side]["S"])) < 0.038
        joints |= _len(P - np.asarray(shape.leg[side]["H"])) < 0.040
    Wm = smooth_weights(ob, Wm, joints & (P[:, 2] < 0.198), iters=40)
    idx, top = top4(Wm)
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
    # even lid edges: 1D smoothing of each hole loop (the radial placement is redone by tuck_lids)
    loop = [v for v in bm.verts if v.is_boundary]
    for _ in range(6):
        new = {}
        for v in loop:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2:
                new[v] = v.co * 0.5 + (nb[0].co + nb[1].co) * 0.25
        for v, c in new.items():
            v.co = c
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return len(set(kill))


def tuck_lids(ob, shape, depth=0.0016):
    """Curl the kept lid lining (the carved socket wall inside the uncarved head) in toward
    the eye centre, so the lid edge tucks just under the eyeball surface: no thin shelf of
    skin floats 0.6 mm above the eyeball (which read as dark specks under the lids)."""
    R = shape.EYE_R + shape.EYE_M
    me = ob.data
    n = len(me.vertices)
    P = np.zeros(n * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    # first iron out decimation bumps on the rounded rim (a lone vertex sticking out above
    # the lash line reads as a dark speck): Laplacian smoothing of the ring around each eye
    E = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    deg = np.bincount(E.ravel(), minlength=n).astype(np.float64)[:, None]
    bm = bmesh.new()
    bm.from_mesh(me)
    bnd = np.array([v.is_boundary for v in bm.verts])
    bm.free()
    ring_m = np.zeros(n)
    for side in "LR":
        dd = _len(P - np.asarray(shape.eye[side])) - R
        ring_m = np.maximum(ring_m, sstep(0.0045, 0.0025, dd))
    ring_m[bnd] *= 0.5
    sel = ring_m > 0
    for _ in range(0):
        acc = np.zeros_like(P)
        np.add.at(acc, E[:, 0], P[E[:, 1]])
        np.add.at(acc, E[:, 1], P[E[:, 0]])
        P = P + 0.5 * ring_m[:, None] * (acc / np.maximum(deg, 1) - P)
        Q = P[sel]  # back onto the implicit surface (smoothing only slides, never shrinks)
        for _ in range(2):
            d = shape.eval_points(Q)
            gr = sdf_gradient(shape, Q)
            Q = Q - (d / np.maximum(np.einsum("ij,ij->i", gr, gr), 1e-12))[:, None] * gr
        P[sel] = Q
    db = shape.g_head_base(P)
    moved = 0
    for side in "LR":
        c = np.asarray(shape.eye[side])
        q = P - c
        d = _len(q)
        m = (d < R + 0.002) & (db < 0)
        w = sstep(0.0, 0.0012, -db[m])
        r = d[m] + (R - depth - d[m]) * w
        P[m] = c + q[m] / d[m, None] * r[:, None]
        moved += int(m.sum())
    me.vertices.foreach_set("co", P.ravel())
    me.update()
    return moved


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


def refine_mouth(ob, shape):
    """Split the faces around the mouth slit once: the opened lips get a round, not a
    polygonal, inner edge. New vertices are projected back onto the implicit surface."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    co = np.array([v.co[:] for v in bm.verts])
    u, v, w = shape.mouth_space(co)
    ok = (np.abs(u) < shape.MOUTH_HW * 1.7) & (np.abs(v) < 0.0065) & (w < 0.011)
    sel = [f for f in bm.faces if all(ok[x.index] for x in f.verts)]
    edges = list({e for f in sel for e in f.edges})
    old = len(bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.verts.ensure_lookup_table()
    new = list(bm.verts[old:])
    P = np.array([x.co[:] for x in new])
    for _ in range(2):
        d = shape.eval_points(P)
        gr = sdf_gradient(shape, P)
        P = P - (d / np.maximum(np.einsum("ij,ij->i", gr, gr), 1e-12))[:, None] * gr
    for x, p in zip(new, P):
        x.co = p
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
    shape.hole_edge = boundary.copy()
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
        rq = np.sqrt(q[:, 1] ** 2 + q[:, 2] ** 2)
        chains, rhos = {}, {}
        for nm, m in (("up", up | (np.arange(len(x)) == i0) | (np.arange(len(x)) == i1)),
                      ("lo", ~up | (np.arange(len(x)) == i0) | (np.arange(len(x)) == i1))):
            o = np.argsort(x[m])
            xs, ps, rs = x[m][o], phi[m][o], rq[m][o]
            ps = np.convolve(np.pad(ps, 1, mode="edge"), np.ones(3) / 3, mode="valid")
            rs = np.convolve(np.pad(rs, 2, mode="edge"), np.ones(5) / 5, mode="valid")
            chains[nm] = (xs, ps)
            rhos[nm] = (xs, rs)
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
                               rho_up=rhos["up"], rho_lo=rhos["lo"],
                               d_up=d_up, s_up=s_up, d_lo=d_lo, s_lo=s_lo, src_x=x, src_phi=phi)


LID_FADE_UP, LID_FADE_LO = 0.0088, 0.0078   # surface distance over which the lid motion fades out
LID_OV = math.radians(1.2)                  # closed lids overlap by this angle (no sliver of eyeball)
LASH_N = 22                                 # lash rings per eye (4 vertices each + 2 tips)
LASH_H, LASH_H_CLOSED, LASH_T = 0.0012, 0.00055, 0.00045  # half height open / closed, half thickness
LASH_UV = (0.5 + 0.86 * 0.25 + 0.25, 0.5 - 0.86 * 0.25 + 0.25)  # dark patch in a corner of the eye quadrant
LOW_N = 18                                  # lower lid line rings per eye
LOW_H, LOW_H_CLOSED, LOW_T = 0.00042, 0.00002, 0.0003   # the lower line vanishes under the closed lid
LOW_UV = (0.5 - 0.86 * 0.25 + 0.25, 0.5 - 0.86 * 0.25 + 0.25)   # soft rose-brown patch (other corner)
LOW_LINE = "c98a68"
SKIN_UV = (0.5 + 0.86 * 0.25 + 0.25, 0.5 + 0.86 * 0.25 + 0.25)  # flat skin patch (third corner)


def lid_motion(L, x, a_up, a_lo, lam):
    """Smoothed lid edges at x and where each edge lands for travel a_up / a_lo."""
    phu = np.interp(x, *L["up"])
    phl = np.interp(x, *L["lo"])
    xm, hw = (L["x0"] + L["x1"]) / 2, (L["x1"] - L["x0"]) / 2
    xn = np.clip((x - xm) / hw, -1, 1)
    phc = phl + (phu - phl) * lam(xn)
    ov = LID_OV * (0.5 + 0.5 * (1 - xn ** 4))  # less overlap at the corners, where the edges meet
    tu = phc - ov * max(a_up - 0.5, 0) * 2
    tl = phc + ov * max(a_lo - 0.5, 0) * 2
    return phu, phl, tu, tl, xm, hw


def lid_radius(R, x, rho, s, upper, dphi, comp):
    """Lid skin becomes a smooth shell over the eyeball while it closes (the rest-pose rim
    bumps fade out with the travel, so the closed lid has no streaks); the upper lid rides a
    little in front of the lower one, so its lash line stays on top, and both puff out a
    touch mid-way, like a real lid. comp: how much of the rest relief is kept (0..1 -> less)."""
    off = np.where(upper, 0.0018, 0.0012)
    # rho is the distance from the eye's x axis: the shell is the sphere R + off at this x
    shell = np.sqrt(np.maximum((R + off) ** 2 - x ** 2, (0.35 * R) ** 2))
    puff = np.where(upper, 0.0024, 0.0012) * 4 * s * (1 - s) * sstep(math.radians(4), math.radians(12), np.abs(dphi))
    w = np.clip(s * (1.0 + comp), 0, 1)
    return rho + (shell - rho) * w + puff


def lid_field(shape, P, side, a_up, a_lo, lam, comp=0.25):
    """Eyelids slide over the eyeball by rotating about the eye's horizontal axis. The motion
    is a smooth function of each vertex's own position (elevation beyond the smoothed lid
    edge, x past the eye corners), so the closed lid is as smooth as the open skin it comes
    from (no streaks). Each edge travels to the closure line (slightly past it, so closed lids
    overlap); skin and lid lining inside the opening snap onto that line, skin further out
    follows with a linear fade over 10.5 mm (upper) / 7.8 mm (lower) of surface.
    a_up / a_lo: travel (1 = closed, < 0 = opens wider); lam(xn): closure line as a fraction
    from the lower edge (0) to the upper (1). The lash tube rides on the upper edge."""
    R = shape.EYE_R + shape.EYE_M
    c = np.asarray(shape.eye[side])
    L = shape.lid[side]
    q = P - c
    x, f, z = q[:, 0], -q[:, 1], q[:, 2]
    rho = np.sqrt(f * f + z * z)
    phi = np.arctan2(z, f)
    phu, phl, tu, tl, xm, hw = lid_motion(L, x, a_up, a_lo, lam)
    upper = phi > (phu + phl) / 2
    edge = np.where(upper, phu, phl)
    tgt = np.where(upper, tu, tl)
    a = np.where(upper, a_up, a_lo)
    beyond = np.where(upper, phi - phu, phl - phi)
    sd = np.maximum(beyond, 0) * rho
    g = np.clip(sd / np.where(upper, LID_FADE_UP, LID_FADE_LO), 0, 1)
    fx = sstep(0.0045, 0.0, np.maximum(np.abs(x - xm) - hw, 0))
    reg = (f > -0.004) & (rho < R + 0.02) & (np.abs(x - xm) < hw + 0.006)
    # the brow stays put: the upper lid motion fades out below the painted brow line
    s_ = 1 if side == "L" else -1
    bxn = (P[:, 0] - (c[0] + s_ * 0.002)) / 0.0115
    zb = c[2] + 0.0295 + 0.0042 * (1 - np.clip(bxn, -1, 1) ** 2) - 0.0014
    k = (1 - g) * fx * reg * np.where(upper, sstep(zb - 0.0022, zb - 0.0075, P[:, 2]), 1.0)
    snap = np.where(beyond < 0, 1.0, np.clip(1 - sd / 0.0010, 0, 1) ** 2 * sstep(hw + 0.0005, hw - 0.002, np.abs(x - xm)))
    bnd = getattr(shape, "hole_edge", None)
    if bnd is not None and len(bnd) <= len(P):  # every hole-edge vertex lands on the closure line
        snap[:len(bnd)] = np.where(bnd, 1.0, snap[:len(bnd)])
        k[:len(bnd)] = np.where(bnd & reg[:len(bnd)], 1.0, k[:len(bnd)])
    dphi = ((tgt - edge) + (edge - phi) * snap) * a * k
    s = np.clip(a, 0, 1) * k
    rho2 = np.where(k > 0, lid_radius(R, x, rho, s, upper, dphi, comp), rho)
    phi2 = phi + dphi
    new = np.stack([x, -rho2 * np.cos(phi2), rho2 * np.sin(phi2)], 1) + c
    D = (new - P) * reg[:, None]
    lash = getattr(shape, "lash", None)
    if lash is not None and len(P) == lash["n_mesh"]:
        lo, hi = lash[side]["rows"]
        D[lo:hi] = lash_ring_points(shape, side, a_up, a_lo, lam, comp) - P[lo:hi]
        lo, hi = lash[side]["rows_lo"]
        D[lo:hi] = lash_ring_points(shape, side, a_up, a_lo, lam, comp, lower=True) - P[lo:hi]
    return D


def lash_ring_points(shape, side, a_up=0.0, a_lo=0.0, lam=lambda xn: np.full_like(xn, 0.3), comp=0.25,
                     lower=False):
    """Upper lash: a thin tapered tube (4 vertices per ring, pointed tips) on the smoothed
    upper lid edge. Rest (all zeros) = open eye; otherwise the edge position and the lash
    thickness follow the lid travel, so a closed eye reads as one crisp dark curve.
    lower=True: the soft lower lid line (thinner, lighter, shorter) on the lower edge; it
    gives the open eye an even, crisp lower rim."""
    R = shape.EYE_R + shape.EYE_M
    c = np.asarray(shape.eye[side])
    L = shape.lid[side]
    s_ = 1 if side == "L" else -1
    x0, x1 = L["x0"], L["x1"]
    nr = LOW_N if lower else LASH_N
    tin = np.linspace(0, 1, nr)                        # 0 at the inner (nose) corner
    if lower:
        span = 0.10 + tin * 0.80
        taper = 0.15 + 0.85 * np.sin(np.pi * tin) ** 0.7
    else:
        span = 0.06 + tin * 0.91                       # stops just short of the inner corner
        taper = 0.22 + 0.78 * np.sin(np.pi * np.clip(tin ** 0.8, 0, 1)) ** 0.55
    x = x0 + (span if s_ > 0 else 1 - span) * (x1 - x0)
    phu, phl, tu, tl, _, _ = lid_motion(L, x, a_up, a_lo, lam)
    rho = np.sqrt((R + 0.0003) ** 2 - x ** 2)  # on the eyeball, just in front of it
    if lower:
        dphi = (tl - phl) * a_lo
        s = float(np.clip(a_lo, 0, 1))
        rho2 = lid_radius(R, x, rho, np.full_like(x, s), np.zeros_like(x, bool), dphi, comp)
        lift = 0.00030 * (1 - s)
        phi2 = phl + dphi + lift / np.maximum(rho2, 1e-6)
    else:
        dphi = (tu - phu) * a_up
        s = float(np.clip(a_up, 0, 1))
        rho2 = lid_radius(R, x, rho, np.full_like(x, s), np.ones_like(x, bool), dphi, comp)
        # open: centred just inside the edge (covers the rounded rim and its jags, like a liner)
        lift = -0.0005 * (1 - s)
        phi2 = phu + dphi + lift / np.maximum(rho2, 1e-6)
    C_ = np.stack([x, -rho2 * np.cos(phi2), rho2 * np.sin(phi2)], 1)
    if s > 0:  # closing: ride on the closed-lid surface (the lid sheet is projected there too)
        C_ = onto_lid_surface(shape, C_ + c, np.full(len(C_), s), offset=-0.0004 * s if lower else 0.0002) - c
    for _ in range(3 if lower else 2):  # gentle smoothing of the curve (ends kept)
        C_[1:-1] = 0.5 * C_[1:-1] + 0.25 * (C_[:-2] + C_[2:])
    if lower:
        h = (LOW_H + (LOW_H_CLOSED - LOW_H) * s) * taper
        th = LOW_T * (0.5 + 0.5 * taper) * (1 - 0.9 * s)
    else:
        h = (LASH_H + (LASH_H_CLOSED - LASH_H) * s) * taper
        th = LASH_T * (0.5 + 0.5 * taper)
    T = np.gradient(C_, axis=0)
    T /= _len(T)[:, None]
    # height across the curve as seen from the front (the camera), thickness toward it
    Tp = T * np.array([1.0, 0.0, 1.0])
    Tp /= np.maximum(_len(Tp), 1e-9)[:, None]
    Bv = np.cross(np.array([0.0, 1.0, 0.0]), Tp)
    Bv *= np.sign(Bv[:, 2:3] + 1e-12)
    Bv /= _len(Bv)[:, None]
    Nout = np.cross(T, Bv)
    Nout *= -np.sign(Nout[:, 1:2] - 1e-12)
    C_ = C_ + Nout * (th * 0.5)[:, None]
    rings = [C_ + Nout * th[:, None], C_ + Bv * h[:, None], C_ - Nout * (th * 0.6)[:, None], C_ - Bv * h[:, None]]
    pts = np.stack(rings, 1).reshape(-1, 3)
    tips = np.stack([C_[0] - T[0] * h[0] * 0.8, C_[-1] + T[-1] * h[-1] * 0.8])
    return np.concatenate([pts, tips]) + c


def add_lashes(ob, shape):
    """Append the two lash tubes to the body mesh (same material, UVs on a dark patch of the
    atlas). Called before skinning and shape keys; returns the new vertex count."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    shape.lash = {}
    for side, lower in (("L", False), ("R", False), ("L", True), ("R", True)):
        pts = lash_ring_points(shape, side, lower=lower)
        lo = len(bm.verts)
        vs = [bm.verts.new(p) for p in pts]
        n = LOW_N if lower else LASH_N
        ring = lambda i, k: vs[i * 4 + (k % 4)]
        faces = []
        for i in range(n - 1):
            for k in range(4):
                faces.append((ring(i, k), ring(i, k + 1), ring(i + 1, k + 1), ring(i + 1, k)))
        t0, t1 = vs[n * 4], vs[n * 4 + 1]
        for k in range(4):
            faces.append((ring(0, k + 1), ring(0, k), t0))
            faces.append((ring(n - 1, k), ring(n - 1, k + 1), t1))
        for fv in faces:
            f = bm.faces.new(fv)
            f.smooth = True
            f.material_index = 0
            for l in f.loops:
                l[uv].uv = LOW_UV if lower else LASH_UV
        shape.lash.setdefault(side, {})["rows_lo" if lower else "rows"] = (lo, len(bm.verts))
    # outward normals (the ring winding depends on the side's tangent direction)
    bm.verts.ensure_lookup_table()
    for side in "LR":
        for key in ("rows", "rows_lo"):
            lo, hi = shape.lash[side][key]
            bmesh.ops.recalc_face_normals(bm, faces=list({f for v in bm.verts[lo:hi] for f in v.link_faces}))
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    shape.lash["n_mesh"] = len(ob.data.vertices)
    return 2 * (4 * LASH_N + 2) + 2 * (4 * LOW_N + 2)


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


LID_MORPHS = ["blink", "blink_L", "blink_R", "eyes_happy", "eyes_closed", "cry"]  # fully closing


LID_K = 0.016  # blend radius between the closed-lid shell and the head (soft dome, no walls)


def lid_surface(shape, Y):
    """Closed-eye skin: the uncarved head smoothly united with a shell over each eyeball."""
    R = shape.EYE_R + shape.EYE_M
    d = shape.g_head_base(Y)
    for side in "LR":
        d = smin(d, sd_sphere(Y, shape.eye[side], R + 0.0015), LID_K)
    return d


def onto_lid_surface(shape, Q, w, offset=0.0, iters=3):
    """Move points Q (weight w) onto lid_surface (+ offset along its normal)."""
    h = 0.0002
    for _ in range(iters):
        d = lid_surface(shape, Q) - offset
        gr = np.stack([(lid_surface(shape, Q + np.eye(3)[i] * h) - lid_surface(shape, Q - np.eye(3)[i] * h)) / (2 * h)
                       for i in range(3)], 1)
        Q = Q - (w * d / np.maximum(np.einsum("ij,ij->i", gr, gr), 1e-12))[:, None] * gr
    return Q


def relax_lids(shape, P, D, sides="LR", iters=16, lam=0.5):
    """Laplacian relaxation of the moved lid skin (weighted by how far it travels): the
    decimated rest mesh is stretched ~3x over the eyeball, which would turn its tiny facets
    into vertical streaks. The hole edge and the lashes stay as computed; nothing is allowed
    to sink under the lid shell."""
    E = getattr(shape, "mesh_edges", None)
    if E is None or len(P) != shape.lash["n_mesh"]:
        return D
    n = len(P)
    lo = min(shape.lash[s]["rows"][0] for s in "LR")
    m = np.zeros(n)
    near = np.zeros(n, bool)
    for side in "LR":
        c = np.asarray(shape.eye[side])
        near |= _len(P - c) < shape.EYE_R + 0.016
    m[near] = np.clip(_len(D[near]) / 0.0025, 0, 1)
    R = shape.EYE_R + shape.EYE_M
    # closed eyes: the rounded socket rim around the eye is relaxed too and then filled up
    # onto the lid surface (else the lid sheet folds against the rim at the eye corners)
    fill = np.zeros(n)
    for side in sides:
        c = np.asarray(shape.eye[side])
        dd = _len(P - c)
        fill = np.maximum(fill, sstep(R + 0.0075, R + 0.0040, dd) * (P[:, 1] < c[1] - 0.004))
    m = np.maximum(m, fill)
    m[lo:] = 0.0
    m[shape.boundary] = 0.0
    X = P + D
    deg = np.bincount(E.ravel(), minlength=n).astype(np.float64)[:, None]
    for _ in range(iters):
        acc = np.zeros_like(X)
        np.add.at(acc, E[:, 0], X[E[:, 1]])
        np.add.at(acc, E[:, 1], X[E[:, 0]])
        X = X + lam * m[:, None] * (acc / np.maximum(deg, 1) - X)
    # the moving skin ends on a smooth closed-lid surface: the uncarved head smoothly
    # united with a shell over the eyeball (no socket ridge, no facet streaks)
    R = shape.EYE_R + shape.EYE_M
    w_all = np.maximum(np.clip(_len(D) / 0.0010, 0, 1), fill) * near  # (not the mouth of 'cry')
    w_all[lo:] = 0.0
    on = w_all > 0
    Q = X[on]
    w = w_all[on]
    X[on] = onto_lid_surface(shape, Q, w)
    for side in "LR":
        c = np.asarray(shape.eye[side])
        q = X - c
        dd = _len(q)
        sink = (m > 0) & (dd < R + 0.0011)
        X[sink] = c + q[sink] / dd[sink, None] * (R + 0.0011)
    return X - P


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
    F["eyes_happy"] = both(1, 1, lambda xn: 0.66 - 0.56 * xn ** 2, 0.35) + mouth_field(shape, P, hw, cheek_up=0.0028)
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
        + both(1, 1, lambda xn: 0.58 - 0.46 * xn ** 2, 0.6)
    F["mouth_open"] = mouth_field(shape, P, hw, open_=0.0165, up=0.0030, corner_x=0.0012, wide=1.45, square=0.45)
    F["mouth_o"] = mouth_field(shape, P, hw, open_=0.0115, up=0.0034, pucker=0.0024, lip_fwd=0.0022, wide=1.35,
                               square=0.3)
    F["mouth_suck"] = mouth_field(shape, P, hw, open_=0.0025, pucker=0.0060, lip_fwd=0.0060, cheek_out=-0.0030)
    F["chew"] = mouth_field(shape, P, hw, open_=0.0070, pucker=0.0010, cheek_out=0.0030, cheek_up=0.0012)
    F["brows_sad"] = brow_field(shape, P, hw, inner=0.0060, outer=-0.0022)
    F["brows_up"] = brow_field(shape, P, hw, lift=0.0060) + both(-0.10, 0, flat(0.4))
    F["cheek_squish_L"] = squish_field(shape, P, hw, "L")
    F["cheek_squish_R"] = squish_field(shape, P, hw, "R")
    for name in LID_MORPHS:
        if name != "eyes_sleepy":
            F[name] = relax_lids(shape, P, F[name], sides={"blink_L": "L", "blink_R": "R"}.get(name, "LR"))
    assert list(F) == MORPHS
    return F


MOUTH_CLOSE = 0.0021  # how far each lip edge travels to meet the other in the basis


def close_mouth_basis(ob, shape, amount=1.0):
    """The carved slit is kept >= 2 voxels tall so the mouth stays a real opening; in the
    basis the lips are drawn together so the neutral face reads as a soft line."""
    me = ob.data
    n = len(me.vertices)
    P = np.zeros(n * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    u, v, w = shape.mouth_space(P)
    c = MOUTH_CLOSE
    av = np.abs(v)
    shift = c * sstep(c + 0.0065, c, av)                       # lip edges travel c, skin further out less
    vn = np.sign(v) * np.maximum(av - shift, 0.04 * av)          # slit walls fold in onto the seam
    k = amount * sstep(shape.MOUTH_HW * 1.45, shape.MOUTH_HW * 0.85, np.abs(u)) * sstep(0.012, 0.005, w)
    P[:, 2] += (vn - v) * k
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
    E = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", E)
    shape.mesh_edges = E.reshape(-1, 2)
    bm = bmesh.new()
    bm.from_mesh(me)
    shape.boundary = np.array([v.is_boundary for v in bm.verts])
    bm.free()
    fields = morph_fields(shape, P0)
    shape.lid_move = np.clip(_len(fields["blink"]) / 0.004, 0, 1)
    for name in MORPHS:
        kb = ob.shape_key_add(name=name, from_mix=False)
        D = fields[name] + ((P0 - P) if name in OPEN_MOUTH else 0.0)
        # soft cut of the far tails (< 0.25-0.6 mm): exact zeros -> small sparse morph accessors
        D *= sstep(2.5e-4, 6.0e-4, _len(D))[:, None]
        D[_len(D) < 2.5e-4] = 0.0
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
        lid = getattr(shape, "lid_move", None)
        if not self_eye and lid is not None and len(lid) == n:
            # lid skin and lining slide over the eye when it closes: no socket shadow on them
            ao = ao + (np.maximum(ao, 0.94) - ao) * lid
            lo = min(shape.lash[s]["rows"][0] for s in "LR")
            ao[lo:] = 1.0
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
        h = C.lowpoly_sphere(name, loc, radii, rings=4)  # 48 tris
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

    def key(self, frame, moved=None):
        """moved: {"location": bones, "scale": bones} that any clip translates / scales; the
        other bones keep their rest translation and unit scale in every clip, so those channels
        are not exported (smaller GLB, same result in any mix of clips)."""
        for pb in self.arm.pose.bones:
            for path in ("rotation_quaternion", "location", "scale"):
                if path == "rotation_quaternion" or moved is None or pb.name in moved[path]:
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
    sided = {"shoulder", "upperarm", "forearm", "hand", "finger", "thumb", "thigh", "shin", "foot", "eye", "thumb_tip"} | set(FINGERS)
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


SHAPE = None  # set in main(): the hand poses are derived from the hand geometry


TH_N, TH_A, TH_W, TH_K, TH_TIP, TH_TIPW = 0.0160, 0.0120, -0.0040, 1.0, 45.0, 0.0
GR_KNUCKLE, GR_DISTAL, GR_ADDUCT = 72, (80, 80, 84, 88), 3.2


def grasp(amt=1.0):
    """Finger curl (both hands): the knuckle bone curls all four proximal segments, each
    finger bone the rest of its finger, the thumb folds across. amt 0..1 scales the Euler
    angles, so compose() of two curls adds up linearly."""
    a = SHAPE.arm["L"]

    def e(axis, deg):
        q = Matrix.Rotation(math.radians(deg), 3, axis.normalized()).to_euler("XYZ")
        return {"r": tuple(math.degrees(x) * amt for x in q)}
    pose = {"finger": e(a["dF"].cross(a["n"]), GR_KNUCKLE)}
    for nm, f, deg, (_, _, _, _, spl) in zip(FINGERS, a["fingers"], GR_DISTAL, FINGER_SPEC):
        # curl, and pull the fanned fingers together so the fist closes (no finger sticks out)
        q = Matrix.Rotation(math.radians(deg), 3, f["d2"].cross(a["n"]).normalized())
        q = q @ Matrix.Rotation(math.radians(-spl * GR_ADDUCT), 3, a["n"])  # adduct, then curl
        pose[nm] = {"r": tuple(math.degrees(x) * amt for x in q.to_euler("XYZ"))}
    # the thumb folds over the curled index / middle fingers (in front of the fist): the base
    # swings across, the distal part bends down onto the fingers (two bones: no hooked kink)
    dt = (a["tm"] - a["ta"]).normalized()
    tgt = (a["Kc"] + (a["n"] * TH_N + a["dF"] * TH_A - a["w"] * TH_W) * HAND_SCALE - a["ta"]).normalized()
    pose["thumb"] = e(dt.cross(tgt), math.degrees(dt.angle(tgt)) * TH_K)
    pose["thumb_tip"] = e(a["dt2"].cross(a["n"] - a["w"] * TH_TIPW), TH_TIP)
    return P(**pose)


def side_pose(side, **bones):
    out = {}
    for k, v in bones.items():
        out[k + "_" + side] = v if side == "L" else mirror(v)
    return out


def clip_specs():
    """name: (base, [(frame, delta pose)], loop)."""
    breathe = lambda a: P(spine=S_(1 + 0.012 * a, 1, 1 + 0.018 * a), chest=S_(1 + 0.024 * a, 1 + 0.006 * a, 1 + 0.034 * a))
    c = {}
    BNC = compose(BOUNCER, grasp(0.18))     # relaxed newborn hands
    c["pose_bouncer"] = (BNC, [(0, {})], False)
    c["idle"] = (BNC, [
        (0, {}),
        (26, compose(breathe(0.5), P(head=R_(1.2, 0, 1.4), upperarm=R_(-1.5)))),
        (52, compose(breathe(1.0), P(head=R_(2.6, 0, 0), upperarm=R_(-3, 0, 0), forearm=R_(-3), thigh=R_(-1.5)))),
        (79, compose(breathe(0.45), P(head=R_(1.0, 0, -1.4), upperarm=R_(-1.5)))),
        (105, {})], True)
    arms_up = P(upperarm=R_(-58, -12, 0), forearm=R_(-30), hand=R_(-14))
    c["laugh"] = (BNC, [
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
    c["giggle"] = (BNC, [
        (0, {}), (6, curl), (10, wig(1)), (14, wig(-1)), (18, wig(1)), (22, wig(-1)), (26, wig(1)),
        (30, wig(-0.6)),
        (36, P(spine=R_(4), chest=R_(3), head=R_(2, 0, 2), upperarm=R_(-12), forearm=R_(-20), thigh=R_(-8))),
        (41, P(chest=R_(-3), head=R_(-3), spine=S_(0.99, 1.012, 0.99))),
        (45, {})], False)
    cry_base = compose(P(head=R_(-7), chest=R_(-2), shoulder=R_(0, -9, 0), upperarm=R_(-26), forearm=R_(-38),
                         thigh=R_(-18), shin=R_(-14)), grasp(0.6))
    sob = lambda a: compose(cry_base, P(shoulder=R_(0, 10, 0), head=R_(4, 0, 3 * a), chest=S_(1.03, 1.01, 1.045)),
                            side_pose("L", upperarm=R_(-14 * a), thigh=R_(-8 * a)),
                            side_pose("R", upperarm=R_(14 * a), thigh=R_(8 * a)))
    c["cry"] = (BNC, [(0, cry_base), (7, sob(1)), (15, cry_base), (22, sob(-1)), (30, cry_base),
                          (37, sob(1)), (45, cry_base), (52, sob(-1)), (60, cry_base)], True)
    tilt = lambda a: compose(P(head=R_(5 + 2 * a, 14 + 4 * a, 4 + 2 * a), neck=R_(0.5 * a, 5 + 2 * a, 0),
                               chest=RS((a, 3 + a, 0), (1 + 0.015 * a, 1, 1 + 0.02 * a))),
                             side_pose("L", shoulder=R_(0, -6 - 2 * a, 0)))
    c["pet"] = (BNC, [(0, tilt(0)), (22, tilt(1)), (45, tilt(0))], True)
    pull = dict(thigh=R_(-32, 0, -4), shin=R_(14))
    kick = dict(thigh=R_(-16), shin=R_(-40), foot=R_(-12))
    kp = lambda a, b: compose(side_pose("L", **a), side_pose("R", **b),
                              P(upperarm=R_(-22), forearm=R_(-12), head=R_(-3), hips=S_(1.02, 0.98, 1.02)))
    c["kick"] = (BNC, [(0, {}), (4, kp(pull, kick)), (9, kp(kick, pull)), (14, kp(pull, kick)),
                           (19, kp(kick, pull)), (24, kp(pull, kick)),
                           (30, P(thigh=R_(-8), shin=R_(-6), head=R_(-1))), (36, {})], False)
    up = dict(upperarm=R_(-78, -26, 0), forearm=R_(-28), hand=R_(-15))
    down = dict(upperarm=R_(-14, 4, 0), forearm=R_(-12))
    wv = lambda a, b, h: compose(side_pose("L", **a), side_pose("R", **b),
                                 P(head=R_(-3, 0, 4 * h), spine=S_(1 - 0.015 * abs(h), 1 + 0.02 * abs(h), 1)))
    c["wave_arms"] = (BNC, [(0, {}), (8, wv(up, down, 1)), (15, wv(down, up, -1)), (23, wv(up, down, 1)),
                                (30, wv(down, up, -1)), (38, wv(up, down, 1)), (45, wv(down, up, -1)),
                                (52, P(upperarm=R_(-24), forearm=R_(-12))), (60, {})], False)
    eyes = lambda z, x=0: {"eye_L": R_(x, 0, z), "eye_R": R_(x, 0, z)}
    c["look_around"] = (BNC, [
        (0, {}), (8, eyes(18)), (16, compose(eyes(10), P(head=R_(-2, 0, 32), neck=R_(0, 0, 6)))),
        (34, compose(eyes(12, 4), P(head=R_(-4, 0, 30), neck=R_(0, 0, 6)))),
        (40, compose(eyes(-20), P(head=R_(-2, 0, 24), neck=R_(0, 0, 5)))),
        (50, compose(eyes(-10), P(head=R_(0, 0, -30), neck=R_(0, 0, -6)))),
        (66, compose(eyes(-12, -3), P(head=R_(2, 0, -28), neck=R_(0, 0, -6)))),
        (74, compose(eyes(0), P(head=R_(0, 0, -10)))), (84, P(head=R_(0, 0, 3))), (90, {})], False)
    stretch = P(head=R_(-18), neck=R_(-4), chest=RS((-8, 0, 0), (1.04, 1.03, 1.06)), spine=R_(-4),
                upperarm=R_(-66, -22, 0), forearm=R_(-18), hand=R_(-10), thigh=R_(-10), shin=R_(-22), foot=R_(10))
    c["yawn"] = (BNC, [(0, {}), (10, P(head=R_(4), chest=R_(4))), (24, stretch),
                           (36, compose(stretch, P(head=R_(-2)))), (48, P(head=R_(5), chest=R_(3))),
                           (54, P(head=R_(-1))), (60, {})], False)
    shake = lambda a: P(head=R_(-4, 0, 24 * a), chest=R_(-5, 0, 6 * a), upperarm=R_(-28), forearm=R_(-18))
    c["refuse"] = (BNC, [(0, {}), (5, shake(1)), (11, shake(-1)), (17, shake(0.9)), (23, shake(-0.75)),
                             (29, P(head=R_(-2, 0, 5))), (36, {})], False)
    reach = P(upperarm=R_(-16, 4, 0), forearm=R_(-14), hand=R_(-6))
    c["grasp"] = (BNC, [
        (0, {}), (4, compose(reach, grasp(0.35))), (9, compose(reach, grasp(0.82))),
        (13, compose(reach, grasp(0.80), P(hand=R_(-4)))), (22, compose(reach, grasp(0.82), P(hand=R_(-6)))),
        (27, compose(P(upperarm=R_(-6), forearm=R_(-5)), grasp(0.3))), (30, {})], False)
    BASSINET_H = compose(BASSINET, grasp(0.4))  # asleep: loosely curled hands
    c["pose_bassinet"] = (BASSINET_H, [(0, {})], False)
    c["sleep"] = (BASSINET_H, [(0, {}), (60, compose(breathe(0.8), P(head=R_(1.5)))), (90, P(hand=R_(-6))),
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
    specs = clip_specs()
    moved = {"location": set(), "scale": set()}
    for base, keys, _ in specs.values():
        for _, delta in keys:
            for b, sp in compose(base, delta).items():
                if any(abs(x) > 1e-9 for x in sp.get("t", (0, 0, 0))):
                    moved["location"].add(b)
                if any(abs(x - 1) > 1e-9 for x in sp.get("s", (1, 1, 1))):
                    moved["scale"].add(b)
    for name, (base, keys, loop) in specs.items():
        if loop:
            assert keys[0][1] == keys[-1][1], name + ": loop clips need first == last"
        act = bpy.data.actions.new(name)
        ad.action = act
        poser.prev = {}
        for fr, delta in keys:
            poser.apply(compose(base, delta))
            poser.key(fr, moved)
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


# ---------------------------------------------------------------- glb post-pass
def lid_normal_fix(shape):
    """Morph-normal override for the closing-lid morphs: the lid skin lies on lid_surface, so
    its normal is taken from that surface's gradient (smooth shading over the stretched lid,
    no streaks from long thin triangles). Positions in Blender space."""
    R = shape.EYE_R + shape.EYE_M

    def fix(name, P, P1, N0):
        if name not in LID_MORPHS:
            return None
        mv = _len(P1 - P)
        near = np.zeros(len(P), bool)
        for side in "LR":
            near |= _len(P1 - np.asarray(shape.eye[side])) < R + 0.012
        d = lid_surface(shape, P1)
        w = sstep(0.0005, 0.0001, np.abs(d)) * sstep(0.0001, 0.0006, mv) * near
        h = 0.0002
        gr = np.stack([(lid_surface(shape, P1 + np.eye(3)[i] * h) - lid_surface(shape, P1 - np.eye(3)[i] * h)) / (2 * h)
                       for i in range(3)], 1)
        gr /= np.maximum(_len(gr), 1e-12)[:, None]
        return w, gr
    return fix


def prune_static_channels(path):
    """Drop translation / scale animation channels that hold the node's rest value for the
    whole clip (export_force_sampling bakes every channel). The bone stays at that rest value
    in any mix of clips, so nothing changes at runtime; rotations are all kept (each clip resets
    every bone's rotation). The orphaned accessors are pruned by npm run assets:3d."""
    import json
    import struct
    with open(path, "rb") as fh:
        data = fh.read()
    clen, _ = struct.unpack_from("<II", data, 12)
    g = json.loads(data[20:20 + clen])
    off = 20 + clen
    blen, _ = struct.unpack_from("<II", data, off)
    binc = data[off + 8:off + 8 + blen]
    views = g["bufferViews"]
    dropped = kept = 0
    for an in g.get("animations", []):
        keep = []
        for ch in an["channels"]:
            path_ = ch["target"]["path"]
            node = g["nodes"][ch["target"]["node"]]
            if path_ in ("translation", "scale"):
                acc = g["accessors"][an["samplers"][ch["sampler"]]["output"]]
                v = views[acc["bufferView"]]
                vals = np.frombuffer(binc, np.float32, acc["count"] * 3, v.get("byteOffset", 0) + acc.get("byteOffset", 0)).reshape(-1, 3)
                rest = np.array(node.get(path_, [0, 0, 0] if path_ == "translation" else [1, 1, 1]))
                if np.abs(vals - rest).max() < 1e-6:
                    dropped += 1
                    continue
            keep.append(ch)
            kept += 1
        used = sorted({ch["sampler"] for ch in keep})
        remap = {o: i for i, o in enumerate(used)}
        an["samplers"] = [an["samplers"][o] for o in used]
        for ch in keep:
            ch["sampler"] = remap[ch["sampler"]]
        an["channels"] = keep
    js = json.dumps(g, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binc)))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        fh.write(struct.pack("<II", len(binc), 0x004E4942) + binc)
    return dropped, kept


def prune_morph_normals(path, eps=1e-3, fix=None, eps_other=None):
    """Blender writes a morph-normal delta for every vertex whose recomputed normal differs
    by float noise (~1e-7) -- about 1100 vertices per target, all over the body. Drop sparse
    NORMAL entries shorter than eps (0.06 deg) and rewrite the GLB (keeps the file small;
    the optimiser stores sparse accessors as they are)."""
    import json
    import struct
    with open(path, "rb") as fh:
        data = fh.read()
    clen, _ = struct.unpack_from("<II", data, 12)
    g = json.loads(data[20:20 + clen])
    off = 20 + clen
    blen, _ = struct.unpack_from("<II", data, off)
    binc = data[off + 8:off + 8 + blen]
    views = g["bufferViews"]
    blobs = [binc[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]] for v in views]
    dt = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}
    before = after = fixed = 0
    to_bl = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)   # glTF Y-up -> Blender Z-up
    to_gl = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)

    def dense(ai):
        a = g["accessors"][ai]
        out = np.zeros((a["count"], 3))
        if "bufferView" in a:
            out[:] = np.frombuffer(blobs[a["bufferView"]], np.float32, a["count"] * 3, a.get("byteOffset", 0)).reshape(-1, 3)
        sp = a.get("sparse")
        if sp:
            ii, vv = sp["indices"], sp["values"]
            idx = np.frombuffer(blobs[ii["bufferView"]], dt[ii["componentType"]], sp["count"], ii.get("byteOffset", 0))
            out[idx] = np.frombuffer(blobs[vv["bufferView"]], np.float32, sp["count"] * 3, vv.get("byteOffset", 0)).reshape(-1, 3)
        return out
    for m in g["meshes"]:
        names = m.get("extras", {}).get("targetNames", [])
        for p in m["primitives"]:
            base_p = base_n = None
            for ti, t in enumerate(p.get("targets", [])):
                if "NORMAL" not in t:
                    continue
                sp = g["accessors"][t["NORMAL"]].get("sparse")
                if not sp:
                    continue
                ii, vv = sp["indices"], sp["values"]
                idx = np.frombuffer(blobs[ii["bufferView"]], dt[ii["componentType"]], sp["count"], ii.get("byteOffset", 0))
                val = np.frombuffer(blobs[vv["bufferView"]], np.float32, sp["count"] * 3, vv.get("byteOffset", 0)).reshape(-1, 3)
                res = None
                if fix is not None and ti < len(names):
                    if base_p is None:
                        base_p, base_n = dense(p["attributes"]["POSITION"]), dense(p["attributes"]["NORMAL"])
                    P0b = to_bl(base_p)
                    res = fix(names[ti], P0b, to_bl(base_p + dense(t["POSITION"])), to_bl(base_n))
                if res is not None:
                    w, nb = res
                    full = np.zeros((len(base_p), 3))
                    full[idx] = val
                    n1 = base_n + full
                    n1 = n1 + (to_gl(nb) - n1) * w[:, None]
                    n1 /= np.maximum(np.sqrt((n1 ** 2).sum(1)), 1e-12)[:, None]
                    old = np.zeros((len(base_p), 3))
                    old[idx] = val
                    full = np.where((w > 0)[:, None], n1 - base_n, old)
                    fixed += int((w > 0).sum())
                    nz = np.nonzero(np.abs(full).max(1) > 0)[0]
                    idx = nz.astype(idx.dtype if len(base_p) < 65536 else np.uint32)
                    val = full[nz].astype(np.float32)
                mag = np.sqrt((val.astype(np.float64) ** 2).sum(1))
                e = eps if (eps_other is None or (ti < len(names) and names[ti] in LID_MORPHS)) else eps_other
                keep = mag >= e
                if not keep.any():
                    keep[np.argmax(mag)] = True  # sparse.count must be >= 1
                before += len(idx)
                after += int(keep.sum())
                blobs[ii["bufferView"]] = idx[keep].tobytes()
                blobs[vv["bufferView"]] = np.ascontiguousarray(val[keep]).tobytes()
                ii["byteOffset"] = vv["byteOffset"] = 0
                ii.pop("byteOffset")
                vv.pop("byteOffset")
                sp["count"] = int(keep.sum())
    out = bytearray()
    for v, b in zip(views, blobs):
        out += b"\0" * (-len(out) % 4)
        v["byteOffset"] = len(out)
        v["byteLength"] = len(b)
        out += b
    out += b"\0" * (-len(out) % 4)
    g["buffers"][0]["byteLength"] = len(out)
    js = json.dumps(g, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(out)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, total))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        fh.write(struct.pack("<II", len(out), 0x004E4942) + bytes(out))
    return before, after, fixed


# ---------------------------------------------------------------- main
VOXEL = 0.0009
BODY_TRIS = 11800  # (+ ~440 for the separate hair curl)
TRI_BUDGET = 14000  # A3.0c: 12k + up to 2k for real hands, feet and ears (LEAD approved range)
TEX = 1024


def main():
    paths, previews = C.parse_args()
    t0 = time.time()
    sc = C.reset_scene()
    global SHAPE
    shape = BabyShape()
    SHAPE = shape
    body = polygonize(shape, VOXEL, NAME + "_body")
    dense = len(body.data.polygons) * 2
    print("SDF half mesh: %d faces (%.0f s)" % (dense // 2, time.time() - t0))
    decimate_to(body, shape, BODY_TRIS // 2, factor=DEC_FACTOR)
    print("REGION TRIS (half)", region_tris(body, shape))
    seam_off, seam_open = mirror_x(body)
    assert seam_off < VOXEL * 0.5 and seam_open == 0, (seam_off, seam_open)
    print("decimated + mirrored: %d tris (seam offset %.2e) (%.0f s)" % (C.tri_count(body)[0], seam_off, time.time() - t0))
    project_relax(body, shape, iters=3)
    print("REGION TRIS", region_tris(body, shape))
    if "--shape-only" in sys.argv:
        build_curl(shape, body)
        if previews:
            shape_preview(shape, body, paths["previews"])
        return
    n_wall = open_eye_holes(body, shape)
    n_lid = refine_lids(body, shape)
    n_mouth = refine_mouth(body, shape)
    tuck_lids(body, shape)
    lid_edges(body, shape)
    n_curl = build_curl(shape, body)  # after the eye-hole steps (they drop loose pieces)
    body.data.polygons.foreach_set("use_smooth", [True] * len(body.data.polygons))
    n_planar, n_islands, n_lone = layout_uvs(body, shape)
    img = bake_texture(body, shape, TEX, os.path.join(paths["src"], NAME + "_base.png"))
    P0 = np.array([v.co[:] for v in body.data.vertices])
    close_mouth_basis(body, shape)  # after painting: colours follow the original surface
    n_lash = add_lashes(body, shape)  # lash tubes: after painting / UVs, before skinning
    P0 = np.concatenate([P0, np.array([v.co[:] for v in body.data.vertices[len(P0):]])])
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
    assert total_tris <= TRI_BUDGET, total_tris
    assert verts_body <= 65535, verts_body
    assert len(mats) <= 3, mats
    assert len(arm.data.bones) <= 40, len(arm.data.bones)
    assert max_infl <= 4, max_infl
    assert len(morphs) <= 24, len(morphs)
    assert all(t <= 64 for t in hit_tris.values()), hit_tris
    req_bones = ["root", "hips", "spine", "chest", "neck", "head", "jaw", "eye_L", "eye_R", "hair_tuft"] + [
        b + "_" + s for s in "LR" for b in ("shoulder", "upperarm", "forearm", "hand", "finger", "thumb", "thumb_tip",
                                               "thigh", "shin", "foot") + tuple(FINGERS)]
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
                 "yawn", "refuse", "grasp", "pose_bassinet", "sleep"]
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
    targets += [(e.name, C.world_bbox_centre(e), 0.001) for s, e in eyes.items()]  # (front cap: bbox centre)
    assert all((e.matrix_world.translation - shape.eye[s]).length < 1e-5 for s, e in eyes.items())
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()

    blend = os.path.join(paths["src"], NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    glb = C.export_glb(os.path.join(paths["build"], NAME + ".glb"), vertex_color="AO")
    nrm_before, nrm_after, nrm_fixed = prune_morph_normals(glb, eps=0.03, fix=lid_normal_fix(shape), eps_other=0.15)
    ch_dropped, ch_kept = prune_static_channels(glb)
    g = C.glb_stats(glb)
    assert g["morphs"] == sorted(morphs), g["morphs"]
    assert sorted(g["clips"]) == sorted(clips), g["clips"]
    for n in req_bones + req_empties + req_hits + [NAME + "_body", NAME + "_eye_L", NAME + "_eye_R"]:
        assert n in g["nodes"], "missing node in glb: " + n
    assert g["tris"] <= TRI_BUDGET, g["tris"]
    assert "AO" in g["color_layers"] or g["color_layers"], g
    C.report(NAME, [
        ("seated height (m)", "%.3f (head top above the seat contact)" % height),
        ("standing length (m)", "%.3f" % (height - low)),
        ("dense SDF mesh", "%d faces (voxel %.2f mm)" % (dense, VOXEL * 1000)),
        ("body", "%d verts, %d tris (%d hidden socket faces removed, %d lid faces split)" % (verts_body, tris_body, n_wall, n_lid)),
        ("lashes", "%d verts in the body mesh (2 tubes on the upper lid edges)" % n_lash),
        ("morph normals", "%d sparse entries -> %d after dropping float noise; %d lid normals set from the lid surface" % (nrm_before, nrm_after, nrm_fixed)),
        ("anim channels", "%d kept, %d static translation / scale channels dropped" % (ch_kept, ch_dropped)),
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


# ---------------------------------------------------------------- detail close-ups
def detail_cameras(shape):
    """name: (camera location, target, ortho scale) for the close-up sheets (baby's left side)."""
    a, l, e = shape.arm["L"], shape.leg["L"], shape.ear[1]
    hc = a["H"] + a["dF"] * 0.012
    fc = l["F"] + l["f"] * 0.006
    cams = {}
    for nm, d in (("palm", V(-0.35, -1.0, 0.15)), ("back", -a["n"] * 0.8 + V(0, -0.5, 0.25)),
                  ("side", a["w"] * 1.0 - a["n"] * 0.3 + a["dF"] * 0.4)):
        cams["hand_" + nm] = (hc + d.normalized() * 1.5, hc, 0.072)
    for nm, d in (("top", V(0.25, -1.0, 0.75)), ("front", l["f"] + l["u"] * 0.45 + l["l"] * 0.15),
                  ("sole", -l["u"] * 0.85 + l["f"] * 0.5 + l["l"] * 0.1)):
        cams["foot_" + nm] = (fc + d.normalized() * 1.5, fc, 0.082)
    for nm, d in (("side", e["c"]), ("back34", V(0.75, 0.75, 0.15))):
        cams["ear_" + nm] = (e["E"] + d.normalized() * 1.5, e["E"], 0.052)
    ht = shape.HEAD_C + V(0, -0.01, 0.075)
    cams["ear_hair"] = (ht + V(0.45, -0.9, 0.9).normalized() * 1.5, ht, 0.13)
    nk = V(0, -0.02, 0.212)
    cams["neck_front"] = (nk + V(0, -1, -0.05).normalized() * 1.5, nk, 0.12)
    cams["neck_34"] = (nk + V(0.7, -0.8, -0.1).normalized() * 1.5, nk, 0.12)
    cams["hair_front"] = (ht + V(0, -1.0, 0.12).normalized() * 1.5, ht, 0.10)
    cams["hair_top"] = (ht + V(0, -0.35, 1.0).normalized() * 1.5, ht, 0.10)
    return cams


def render_details(sc, shape, out, poses=None, size=512):
    """Close-up sheets: hands (open / grasp, palm and back), feet (top, sole, side), ear.
    poses: {"open": fn, "grasp": fn} called before the hand tiles (None: rest only)."""
    f = lambda n: os.path.join(out, "%s_%s.png" % (NAME, n))
    cams = {k: C.add_camera("cu_" + k, loc, tgt, ortho_scale=o) for k, (loc, tgt, o) in detail_cameras(shape).items()}
    tiles = []
    for pose in (["open", "grasp"] if poses else ["open"]):
        if poses:
            poses[pose]()
        for v in ("palm", "back", "side"):
            tiles.append(C.render_tile(sc, cams["hand_" + v], "%s %s" % (pose, v), size,
                                       os.path.join(out, "_tile_hand_%s_%s.png" % (pose, v)), samples=32))
    if poses:
        poses["open"]()
    C.contact_sheet(tiles, 3, f("hands"))
    tiles = [C.render_tile(sc, cams["foot_" + v], v, size, os.path.join(out, "_tile_foot_%s.png" % v), samples=32)
             for v in ("top", "front", "sole")]
    C.contact_sheet(tiles, 3, f("feet"))
    tiles = [C.render_tile(sc, cams["ear_" + v], v, size, os.path.join(out, "_tile_ear_%s.png" % v), samples=32)
             for v in ("side", "back34", "hair")]
    C.contact_sheet(tiles, 3, f("ear"))
    tiles = [C.render_tile(sc, cams[v], v, size, os.path.join(out, "_tile_%s.png" % v), samples=32)
             for v in ("hair_front", "hair_top")]
    C.contact_sheet(tiles, 2, f("hair"))
    tiles = [C.render_tile(sc, cams[v], v, size, os.path.join(out, "_tile_%s.png" % v), samples=32)
             for v in ("neck_front", "neck_34")]
    C.contact_sheet(tiles, 2, f("neck"))
    fcam = C.add_camera("cu_face", (0, -2, 0.276), (0, 0, 0.276), ortho_scale=0.2)
    C.render_still(sc, fcam, f("face"), 1024, 1024, samples=48)


def preview_lid_normals(body, shape):
    """Preview only (added after the export): the GLB carries lid normals taken from the
    closed-lid surface (lid_normal_fix), Blender recomputes them from the stretched lid
    triangles (vertical streaks). A radial NormalEdit per eye, weighted by how far the lid skin
    travels and mixed in with the closing morphs, shows what the game renders."""
    mods = {}
    n = len(body.data.vertices)
    P = np.zeros(n * 3)
    body.data.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    for side in "LR":
        c = np.asarray(shape.eye[side])
        wgt = shape.lid_move * sstep(shape.EYE_R + 0.016, shape.EYE_R + 0.010, _len(P - c))
        vg = body.vertex_groups.new(name="preview_lid_" + side)
        for i in np.nonzero(wgt > 0.01)[0]:
            vg.add([int(i)], float(wgt[i]), "REPLACE")
        md = body.modifiers.new("preview_lid_" + side, "NORMAL_EDIT")
        md.mode = "RADIAL"
        md.offset = shape.eye[side]
        md.vertex_group = vg.name
        md.mix_mode = "COPY"
        md.mix_factor = 0.0
        mods[side] = md
    return mods


def preview_fixes(sc):
    """EEVEE preview settings without its screen-space artefacts: no ray tracing (black blocks
    in the glossy eyes) and no cast shadows (blocky shadow noise; the game has none either)."""
    try:
        sc.eevee.use_raytracing = False
    except AttributeError:
        pass
    for ob in sc.objects:
        if ob.type == "LIGHT":
            ob.data.use_shadow = False


def region_tris(ob, shape):
    """Triangle count per region (density check: hands / feet / ears vs the big smooth parts)."""
    me = ob.data
    cen = np.array([p.center[:] for p in me.polygons])
    nt = np.array([len(p.vertices) - 2 for p in me.polygons])
    reg = np.full(len(cen), "body", dtype=object)
    reg[cen[:, 2] > 0.205] = "head"
    for s in (1, -1):
        reg[_len(cen - np.asarray(shape.ear[s]["E"])) < 0.024] = "ears"
    for side in "LR":
        a, l = shape.arm[side], shape.leg[side]
        reg[_len(cen - np.asarray(a["H"] + a["dF"] * 0.006)) < 0.034] = "hands"
        reg[_len(cen - np.asarray(l["F"] + l["f"] * 0.004)) < 0.036] = "feet"
    face = (reg == "head") & (cen[:, 1] < -0.03) & (np.abs(cen[:, 0]) < 0.07) & (cen[:, 2] < 0.33)
    reg[face] = "face"
    return {k: int(nt[reg == k].sum()) for k in ("face", "head", "ears", "hands", "feet", "body")}


def shape_preview(shape, body, out):
    """--shape-only: grey clay renders of the decimated, mirrored body (fast shape iteration)."""
    sc = bpy.context.scene
    C.soft_world(sc)
    C.soft_character_lights()
    preview_fixes(sc)
    m = bpy.data.materials.new("clay")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.85, 0.62, 0.5, 1)
    b.inputs["Roughness"].default_value = 0.6
    body.data.materials.append(m)
    body.data.polygons.foreach_set("use_smooth", [True] * len(body.data.polygons))
    render_details(sc, shape, out)
    for n, loc, tgt in (("front", (0, -2, 0.16), (0, 0, 0.16)), ("34", (1.15, -1.6, 0.62), (0, 0, 0.15))):
        cam = C.add_camera("prev_" + n, loc, tgt, ortho_scale=0.62)
        C.render_still(sc, cam, os.path.join(out, "%s_%s.png" % (NAME, n)), 720, 720, samples=24)


# ---------------------------------------------------------------- previews (EEVEE, soft shading)
def render_previews(sc, arm, body, eyes, shape, out, quick=False):
    f = lambda n, ext="png": os.path.join(out, "%s_%s.%s" % (NAME, n, ext))
    C.soft_world(sc)
    C.soft_character_lights()
    preview_fixes(sc)
    C.apply_soft_preview([body] + list(eyes.values()))
    keys = body.data.shape_keys.key_blocks
    lidn = preview_lid_normals(body, shape)

    def face(**w):
        for k in keys[1:]:
            k.value = w.get(k.name, 0.0)
        for side, md in lidn.items():
            md.mix_factor = max([w.get(m, 0.0) for m in ("blink", "eyes_closed", "eyes_happy", "cry", "blink_" + side)]
                                + [0.5 * w.get("eyes_sleepy", 0.0)]) if arm.data.pose_position == "REST" else 0.0
    # model sheet in bind pose, gentle smile
    face(smile=0.5)
    arm.data.pose_position = "REST"
    sc.frame_set(0)
    for n, loc, tgt, ortho in (("front", (0, -2, 0.16), (0, 0, 0.16), 0.62),
                               ("side", (2, 0, 0.16), (0, 0, 0.16), 0.62),
                               ("34", (1.15, -1.6, 0.62), (0, 0, 0.15), 0.62)):
        cam = C.add_camera("prev_" + n, loc, tgt, ortho_scale=ortho)
        C.render_still(sc, cam, f(n), 720, 720, samples=32)
    arm.data.pose_position = "POSE"
    poser = Poser(arm)

    ad = arm.animation_data
    ad.action, ad.use_nla = None, False  # manual poses (the NLA stack would override them)

    def pose_open():
        poser.prev = {}
        poser.apply({})
        bpy.context.view_layer.update()

    def pose_grasp():
        poser.prev = {}
        poser.apply(grasp(1.0))
        bpy.context.view_layer.update()
    face(smile=0.0)
    render_details(sc, shape, out, poses={"open": pose_open, "grasp": pose_grasp})
    pose_open()
    ad.use_nla = True
    if quick:
        return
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
    # closed-lid close-ups (512 px tiles): lid surface, lash curve, corners
    lcam = C.add_camera("prev_lids", (0, -2, 0.284), (0, 0, 0.284), ortho_scale=0.12)
    tiles = []
    for name in ("blink", "eyes_closed", "eyes_happy", "cry"):
        face(**{name: 1.0})
        tiles.append(C.render_tile(sc, lcam, name, 512, os.path.join(out, "_tile_lids_%s.png" % name)))
    C.contact_sheet(tiles, 2, f("lids"))
    face()
    arm.data.pose_position = "POSE"
    # one mid-clip pose per clip
    ccam = C.add_camera("prev_clip", (0.75, -1.25, 0.55), (0, 0.02, 0.12), ortho_scale=0.72)
    tiles = []
    for tr in arm.animation_data.nla_tracks:
        act = tr.strips[0].action
        lo, hi = act.frame_range
        mid = {"laugh": 8, "giggle": 10, "cry": 7, "pet": 22, "kick": 9, "wave_arms": 8, "look_around": 16,
               "yawn": 24, "refuse": 5, "sleep": 60, "idle": 52, "grasp": 9}.get(tr.name, int(lo))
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
