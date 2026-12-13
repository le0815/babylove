"""A4.F1: facial expression textures for the Tripo boy (boy-v1), by texture swap.

Owner's decision (docs/ART_3D.md section 13): expressions on the Tripo baby are full copies of
the baby's own 2048 texture (same UVs) with the eyes, brows and mouth repainted; no morphs.

Builds on tripo_eyes_closed.py (A4.P2), imported as a module: every texel of the face front is
given its 3D rest position (UV triangles rasterised), so all paint is defined on the surface in
face coordinates (x, z in metres, front view), not on the UV islands. Then per expression:
  1. cover   the features that change (whole eye, upper eye half, brow, baked smile) with an
             inverse-distance blend of the skin texels in a ring around them, feathered
  2. draw    anti-aliased shapes as signed-distance fields in face coordinates: tapered
             strokes (lash lines, arcs, brows, mouth outlines) and filled polygons (open mouths,
             tongue, lips, eye highlights). Eye shapes are written in eye units (u outward,
             v up, x the eye's half width / height) and mirrored, so both sides are identical.
  3. gutter  texels outside the triangles next to changed ones take the new colour (dilation),
             so mipmaps and bilinear filtering never show the old features along island seams.
Colours: lines are the measured brow colour darkened (as the eyes_closed lash line), mouth
interior a dark warm red, tongue and lips derived from the skin.

Output: public/assets/3d/boy_v1_face_<name>.jpg (JPEG quality 82, 2048x2048) for
happy, cry, pout, sleepy, yawn, suck, surprise.

Run (Blender 5.3 flatpak, absolute paths, one Blender at a time):
  flatpak run org.blender.Blender -b --factory-startup \
      -P <repo>/assets/3d/scripts/tripo_expressions.py -- --in <repo>/assets/3d/build/tripo/boy-v1-tex.glb \
      --out <repo>/public/assets/3d [--only happy,cry] [--review <repo>/assets/previews/3d/expressions] \
      [--closed <repo>/public/assets/3d/boy_v1_tex_eyes_closed.jpg] [--prefix boy_v1] [--face-dz 0] [--face-dy 0]
--prefix names the output files (<prefix>_face_<name>.jpg); --face-dz shifts the face heights (see
tripo_eyes_closed.FACE_DZ) for a baby whose face sits higher / lower than boy-v1.
--review renders, per expression, a face close-up front and both 3/4 views (1024 px JPEG, about
3x phone density) and contact sheets of all faces (neutral, eyes_closed, the seven new ones):
close-up and in-game framing (whole baby, 390 px tiles).
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import tripo_eyes_closed as EC  # noqa: E402

NAMES = ["happy", "cry", "pout", "sleepy", "yawn", "suck", "surprise"]
JPEG_QUALITY = 82
AA = 0.0008                    # anti-aliasing ramp, m (about 2 texels)
GUTTER = 64
LINE_DARK = 0.58               # lines = brow colour x this (same as the eyes_closed lash line)
MOUTH_DARK = (0.34, 0.11, 0.12)
MOUTH_DEEP = (0.24, 0.07, 0.09)
TONGUE = (0.93, 0.47, 0.47)
LIP = (0.97, 0.66, 0.62)
POUT_LIP = (0.95, 0.58, 0.55)
SUCK_LIP_IN = (0.90, 0.48, 0.47)
SUCK_LIP_OUT = (0.97, 0.66, 0.62)
WHITE = (1.0, 1.0, 1.0)
# cover regions (ellipses in face coordinates)
EYE_PAD = (1.16, 1.28)         # whole-eye cover / measured open eye (as eyes_closed)
BROW_PAD = (1.42, 1.85)
MOUTH_COVER = dict(rx=0.031, rz=0.0085)
FEATHER = 0.30
RING = (1.38, 1.95)
IDW_POW = 2.0


def smooth(e0, e1, x):
    return EC.smooth(e0, e1, x)


class Face:
    """Face texels of the base texture with their rest positions, and drawing on a canvas."""

    def __init__(self, px, P):
        self.px = px
        self.H, self.W = px.shape[:2]
        flatP = P.reshape(-1, 3)
        front = ~np.isnan(flatP[:, 0]) & (flatP[:, 1] < -0.03 + EC.FACE_DY)
        self.F = np.flatnonzero(front)
        self.x = flatP[self.F, 0].astype(np.float64)
        self.z = flatP[self.F, 2].astype(np.float64)
        self.base = px.reshape(-1, 4)[self.F, :3].astype(np.float64)
        self.P = P
        self.Pcov = P  # texels inside any triangle (set to the all-triangle raster in main)

    # ------------------------------------------------------------ geometry helpers
    def box(self, x0, x1, z0, z1):
        return np.nonzero((self.x >= x0) & (self.x <= x1) & (self.z >= z0) & (self.z <= z1))[0]

    @staticmethod
    def seg_dist(X, Z, pts, closed=False):
        n = len(pts)
        d = np.full(X.shape, np.inf)
        wi = np.zeros(X.shape)
        rng = range(n if closed else n - 1)
        for i in rng:
            a, b = pts[i], pts[(i + 1) % n]
            ab = b - a
            L2 = ab @ ab
            if L2 < 1e-14:
                continue
            t = np.clip(((X - a[0]) * ab[0] + (Z - a[1]) * ab[1]) / L2, 0, 1)
            dd = np.hypot(X - a[0] - t * ab[0], Z - a[1] - t * ab[1])
            m = dd < d
            d[m] = dd[m]
            wi[m] = i + t[m]
        return d, wi

    @staticmethod
    def inside(X, Z, pts):
        c = np.zeros(X.shape, bool)
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[i - 1]
            if a[1] == b[1]:
                continue
            cond = ((a[1] > Z) != (b[1] > Z)) & (X < (b[0] - a[0]) * (Z - a[1]) / (b[1] - a[1]) + a[0])
            c ^= cond
        return c

    def _sub(self, pts, margin):
        x0, z0 = pts.min(0) - margin
        x1, z1 = pts.max(0) + margin
        return self.box(x0, x1, z0, z1)

    def stroke_alpha(self, pts, widths, aa=AA):
        pts = np.asarray(pts, float)
        widths = np.broadcast_to(np.asarray(widths, float), (len(pts),))
        k = self._sub(pts, widths.max() + aa)
        X, Z = self.x[k], self.z[k]
        d, wi = self.seg_dist(X, Z, pts)
        w = np.interp(wi, np.arange(len(pts)), widths)
        a = 1 - smooth(w / 2 - aa / 2, w / 2 + aa / 2, d)
        return k, a

    def fill_alpha(self, pts, aa=AA, grow=0.0):
        pts = np.asarray(pts, float)
        k = self._sub(pts, aa + abs(grow))
        X, Z = self.x[k], self.z[k]
        d, _ = self.seg_dist(X, Z, pts, closed=True)
        sd = np.where(self.inside(X, Z, pts), d, -d) + grow
        return k, smooth(-aa / 2, aa / 2, sd)

    # ------------------------------------------------------------ skin cover
    def skin_like(self, k):
        c = self.base[k]
        L = c.mean(1)
        S = c.max(1) - c.min(1)
        return (L > 0.55) & ~((L > 0.84) & (S < 0.14)) & ~((S > 0.32) & (L < 0.66))

    def idw(self, k_target, k_samples):
        sp = np.c_[self.x[k_samples], self.z[k_samples]]
        sc = self.base[k_samples]
        if len(sp) > 3000:
            j = np.linspace(0, len(sp) - 1, 3000).astype(int)
            sp, sc = sp[j], sc[j]
        tp = np.c_[self.x[k_target], self.z[k_target]]
        col = np.empty((len(tp), 3))
        for i in range(0, len(tp), 4000):
            d = np.linalg.norm(tp[i:i + 4000, None, :] - sp[None], axis=2)
            w = 1.0 / np.maximum(d, 1e-5) ** IDW_POW
            col[i:i + 4000] = (w @ sc) / w.sum(1, keepdims=True)
        return col

    def ellipse_cover(self, cx, cz, rx, rz, feather=FEATHER, ring=RING):
        """Skin colour field for an ellipse: (k, alpha, colour) with alpha 1 inside, feathered."""
        q = np.sqrt(((self.x - cx) / rx) ** 2 + ((self.z - cz) / rz) ** 2)
        k = np.nonzero(q < 1 + feather)[0]
        ks = np.nonzero((q > ring[0]) & (q < ring[1]))[0]
        ks = ks[self.skin_like(ks)]
        a = 1 - smooth(1.0, 1.0 + feather, q[k])
        return dict(k=k, a=a, col=self.idw(k, ks), q=q)


class Canvas:
    def __init__(self, face):
        self.f = face
        self.c = face.base.copy()

    def comp(self, k, a, col):
        col = np.asarray(col, float)
        if col.ndim == 1:
            col = col[None]
        a = np.clip(a, 0, 1)[:, None]
        self.c[k] = self.c[k] * (1 - a) + col * a

    def cover(self, cov, extra=None, tint=None):
        a = cov["a"] if extra is None else cov["a"] * extra
        col = cov["col"] if tint is None else cov["col"] * np.asarray(tint)
        self.comp(cov["k"], a, col)

    def mul(self, k, a, factor):
        factor = np.asarray(factor, float)
        self.c[k] = self.c[k] * (1 - (1 - factor) * np.clip(a, 0, 1)[:, None])

    def stroke(self, pts, widths, col, aa=AA):
        k, a = self.f.stroke_alpha(pts, widths, aa)
        self.comp(k, a, col)

    def fill(self, pts, col, aa=AA, grow=0.0, clip=None):
        k, a = self.f.fill_alpha(pts, aa, grow)
        if clip is not None:
            a = a * clip(k)
        self.comp(k, a, col)
        return k, a


# ---------------------------------------------------------------- shapes
def taper(n, w_mid, w_end, power=1.6):
    t = np.linspace(-1, 1, n)
    return w_end + (w_mid - w_end) * (1 - np.abs(t) ** power)


def curve(fn, t0, t1, n=80):
    t = np.linspace(t0, t1, n)
    return np.array([fn(v) for v in t])


class Rig:
    """Measured feature frames: eye (E: cx, cz, rx, rz, symmetric), brows, mouth."""

    def __init__(self, face, E, brow_col, brows, mouth):
        self.f, self.E, self.brow_col, self.brows, self.mouth = face, E, np.asarray(brow_col), brows, mouth
        self.line = self.brow_col * LINE_DARK

    def eye_pts(self, uv, sg):
        """Eye units (u outward, v up) to face coordinates on side sg (+1 / -1)."""
        uv = np.asarray(uv, float)
        E = self.E
        return np.c_[sg * (E["cx"] + uv[:, 0] * E["rx"]), E["cz"] + uv[:, 1] * E["rz"]]

    def brow_pts(self, pts, sg):
        pts = np.asarray(pts, float)
        return np.c_[sg * pts[:, 0], pts[:, 1]]

    def m_pts(self, pts):
        pts = np.asarray(pts, float)
        return np.c_[pts[:, 0], self.mouth["cz"] + pts[:, 1]]


def measure_brows(face):
    c = face.base
    L, S = c.mean(1), c.max(1) - c.min(1)
    dz = EC.FACE_DZ
    m = (face.z > 0.384 + dz) & (face.z < 0.42 + dz) & (np.abs(face.x) < 0.09) & (np.abs(face.x) > 0.02) & (S > 0.3) & (L < 0.68)
    out = {}
    for s, sg in (("L", 1), ("R", -1)):
        mm = m & (face.x * sg > 0)
        ax, z = np.abs(face.x[mm]), face.z[mm]
        x0, x1 = np.percentile(ax, [0.5, 99.5])
        z0, z1 = np.percentile(z, [0.5, 99.5])
        out[s] = dict(x0=x0, x1=x1, z0=z0, z1=z1, n=int(mm.sum()))
    sym = {k: (min if k in ("x0", "z0") else max)(out["L"][k], out["R"][k]) for k in ("x0", "x1", "z0", "z1")}
    return out, sym


def measure_mouth(face):
    """The baked smile line: texels clearly darker than the skin around them, below the nose."""
    dz = EC.FACE_DZ
    k = face.box(-0.035, 0.035, 0.292 + dz, 0.314 + dz)
    c = face.base[k]
    L = c.mean(1)
    # local reference: median luminance of the box
    dark = L < np.median(L) - 0.035
    if dark.sum() < 20:
        return dict(cx=0.0, cz=0.3045 + dz, rx=0.0195, n=int(dark.sum()), measured=False)
    X, Z = face.x[k][dark], face.z[k][dark]
    x0, x1 = np.percentile(X, [1, 99])
    centre = np.abs(X) < 0.006
    cz = float(np.median(Z[centre])) if centre.sum() > 5 else float(np.median(Z))
    return dict(cx=0.0, cz=cz, rx=float((x1 - x0) / 2), n=int(dark.sum()), measured=True)


# ---------------------------------------------------------------- feature painters
def eyes_cover_full(cv, R, cache):
    for sg in (1, -1):
        cv.cover(cache["eye%+d" % sg])


def eyes_happy(cv, R, cache):
    eyes_cover_full(cv, R, cache)
    for sg in (1, -1):
        pts = R.eye_pts(curve(lambda u: (u, -0.50 + 0.88 * (1 - u * u) ** 0.75), -0.92, 0.92), sg)
        cv.stroke(pts, taper(len(pts), 0.0043, 0.0013, 2.4), R.line)


def eyes_cry(cv, R, cache):
    eyes_cover_full(cv, R, cache)
    for sg in (1, -1):
        # ">  <": the apex points to the nose (u < 0), arms bow outward
        top = curve(lambda t: (-0.62 + 1.48 * t, 0.05 + 0.62 * t - 0.16 * math.sin(math.pi * t)), 0, 1, 50)
        bot = curve(lambda t: (-0.62 + 1.42 * t, 0.0 - 0.52 * t + 0.12 * math.sin(math.pi * t)), 0, 1, 50)
        arm = np.r_[top[::-1], bot[1:]]
        w = np.r_[np.linspace(0.0012, 0.0042, 50), np.linspace(0.0042, 0.0012, 50)[1:]]
        cv.stroke(R.eye_pts(arm, sg), w, R.line)


def eyes_closed_relaxed(cv, R, cache):
    """The eyes_closed lash line (lower edge of the bulge, curving down), drawn the same way."""
    eyes_cover_full(cv, R, cache)
    for sg in (1, -1):
        u = np.linspace(-EC.LINE_U, EC.LINE_U, 80)
        v = -EC.LINE_DROP + EC.LINE_CURVE * u ** 2
        w = EC.LINE_W * np.clip(1 - (np.abs(u) / EC.LINE_U) ** 4, 0, 1) ** 0.5 + 0.0003
        cv.stroke(R.eye_pts(np.c_[u, v], sg), w * 1.35, R.line)
        # lid tint above the line, inside the bulge
        f = R.f
        E = R.E
        uu = (np.abs(f.x) - E["cx"]) / E["rx"]
        vv = (f.z - E["cz"]) / E["rz"]
        side = f.x * sg > 0
        qe = np.sqrt(uu ** 2 + vv ** 2)
        above = smooth(-0.04, 0.12, vv - (-EC.LINE_DROP + EC.LINE_CURVE * uu ** 2))
        lid = (1 - smooth(0.92, 1.12, qe)) * above * side
        k = np.nonzero(lid > 0)[0]
        cv.mul(k, lid[k], EC.LID_TINT)


def eyes_half(cv, R, cache, edge_v=-0.08, droop=0.10):
    """Upper lid down to about the iris middle: lid = skin above a soft arc, lash line on it."""
    f, E = R.f, R.E
    edge = lambda u: edge_v + 0.26 * u * u - droop * u
    for sg in (1, -1):
        cov = cache["eye%+d" % sg]
        k = cov["k"]
        uu = (np.abs(f.x[k]) - E["cx"]) / E["rx"]
        vv = (f.z[k] - E["cz"]) / E["rz"]
        dz = (vv - edge(uu)) * E["rz"]
        above = smooth(-AA / 2, AA / 2, dz)
        cv.comp(k, cov["a"] * above, cov["col"] * np.asarray((0.975, 0.95, 0.95)))
        # soft shadow cast by the lid onto the eye just under the lashes
        sh = (1 - smooth(0.0, 0.0022, -dz)) * (dz < 0) * cov["a"]
        cv.mul(k, sh, 0.82)
        u = np.linspace(-1.02, 1.04, 90)
        pts = R.eye_pts(np.c_[u, edge(u)], sg)
        cv.stroke(pts, taper(len(pts), 0.0030, 0.0010, 3.0), R.line)
        # a faint lid crease above
        u2 = np.linspace(-0.7, 0.8, 50)
        cr = R.eye_pts(np.c_[u2, edge(u2) + 0.62 + 0.05 * (1 - u2 ** 2)], sg)
        cv.stroke(cr, taper(len(cr), 0.0008, 0.0003, 2), R.line * 1.6)


def highlights(cv, R, big=0.0042, small=0.0019, alpha=0.95):
    """Catch lights, same direction on both eyes (light from the upper left of the screen)."""
    E = R.E
    f = R.f
    for sg in (1, -1):
        for (du, dv, r) in ((-0.30, 0.38, big), (0.34, -0.36, small)):
            cx = sg * E["cx"] + du * E["rx"]
            cz = E["cz"] + dv * E["rz"]
            q = np.hypot(f.x - cx, f.z - cz)
            k = np.nonzero(q < r + AA)[0]
            a = (1 - smooth(r - AA * 0.7, r + AA * 0.3, q[k])) * alpha
            cv.comp(k, a, WHITE)


def brows(cv, R, cache, kind):
    for sg in (1, -1):
        cv.cover(cache["brow%+d" % sg])
    b = R.brows
    x0, x1 = b["x0"], b["x1"]
    zt = b["z1"]
    if kind == "sad":
        # inner end up about one brow width, outer end down on the original ridge
        fn = lambda t: (x0 - 0.0015 + (x1 - x0) * t, zt + 0.0005 - 0.0150 * t + 0.0025 * math.sin(math.pi * t))
        w0, w1 = 0.0072, 0.0032
    else:  # raised and more arched, overlapping the top of the ridge
        fn = lambda t: (x0 + (x1 - x0) * t, zt - 0.0060 + 0.0085 * math.sin(math.pi * (0.12 + 0.8 * t)) - 0.0030 * t)
        w0, w1 = 0.0064, 0.0032
    pts = curve(fn, 0, 1, 60)
    t = np.linspace(0, 1, 60)
    w = w0 + (w1 - w0) * t ** 1.3
    w[:4] *= np.sqrt(np.linspace(0.55, 1, 4))  # rounded inner end
    for sg in (1, -1):
        p = R.brow_pts(pts, sg)
        cv.stroke(p, w, R.brow_col)
        # the original brows have a soft darker lower edge: echo it
        cv.stroke(p - [0, w0 * 0.22], w * 0.45, R.brow_col * 0.9)


def mouth_cover(cv, R, cache):
    cv.cover(cache["mouth"])


def open_mouth(cv, R, outline, tongue=None):
    """A filled dark mouth (polygon in mouth units), soft depth gradient, tongue, outline."""
    pts = R.m_pts(outline)
    k, a = cv.f.fill_alpha(pts)
    # depth: darker toward the top (under the upper lip)
    zt, zb = pts[:, 1].max(), pts[:, 1].min()
    t = np.clip((cv.f.z[k] - zb) / max(zt - zb, 1e-6), 0, 1)[:, None]
    col = np.asarray(MOUTH_DARK)[None] * (1 - t) + np.asarray(MOUTH_DEEP)[None] * t
    cv.comp(k, a, col)
    if tongue is not None:
        tc, trx, trz = tongue
        q = np.hypot((cv.f.x[k] - tc[0]) / trx, (cv.f.z[k] - (R.mouth["cz"] + tc[1])) / trz)
        ta = (1 - smooth(1 - AA / trz * 0.5, 1 + AA / trz * 0.5, q)) * a
        # shade the tongue a touch darker at the back
        tcol = np.asarray(TONGUE)[None] * (1 - 0.18 * np.clip((cv.f.z[k] - (R.mouth["cz"] + tc[1])) / trz, 0, 1))[:, None]
        cv.comp(k, ta, tcol)
    closed = np.r_[pts, pts[:1]]
    cv.stroke(closed, 0.0013, R.line * 0.85)


def ellipse_pts(cx, cz, rx, rz, n=90):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[cx + rx * np.cos(t), cz + rz * np.sin(t)]


def mouth_happy(cv, R, cache):
    mouth_cover(cv, R, cache)
    W, top_c, top_e, depth = 0.0215, 0.0012, 0.0042, 0.0195
    top = curve(lambda x: (x, top_e - (top_e - top_c) * (1 - (x / W) ** 2)), -W, W, 40)
    bot = curve(lambda t: (W * math.cos(t), top_e - 0.0015 * (1 - abs(math.cos(t))) - depth * math.sin(t) ** 1.15), 0, math.pi, 60)
    outline = np.r_[top, bot[1:-1]]
    open_mouth(cv, R, outline, tongue=((0.0, -0.0145), 0.0118, 0.0072))
    # little cheek dimples at the corners
    for sg in (1, -1):
        d = curve(lambda t: (sg * (W + 0.0012 + 0.0022 * math.sin(t)), top_e + 0.0028 - 0.0045 * t), 0, 1, 12)
        cv.stroke(R.m_pts(d), taper(12, 0.0012, 0.0005), R.line)


def mouth_cry(cv, R, cache):
    mouth_cover(cv, R, cache)
    # wailing: a wide arch on top, corners pulled down, flat-ish bottom
    W, ce = 0.0235, -0.0085
    top = curve(lambda x: (x, ce + 0.0165 * (1 - (x / W) ** 2) ** 0.85), -W, W, 60)
    bot = curve(lambda x: (x, ce - 0.0075 * (1 - (x / W) ** 4) ** 0.6), W, -W, 60)
    outline = np.r_[top, bot[1:-1]]
    open_mouth(cv, R, outline, tongue=((0.0, ce - 0.0050), 0.0125, 0.0055))


def mouth_pout(cv, R, cache):
    mouth_cover(cv, R, cache)
    W = 0.0125
    # wobbly frown (mếu): corners down, a small dip in the middle of the upper lip
    up = curve(lambda x: (x, 0.0004 - 0.0058 * (x / W) ** 2 + 0.0016 * (1 - (x / W) ** 2) - 0.0012 * math.exp(-(x / 0.0032) ** 2)), -W, W, 60)
    # lower lip pushed out: a pink pad hanging under the line, shaded underneath
    LW, LH = 0.0092, 0.0062
    lip_z = lambda x: 0.0004 - 0.0058 * (x / W) ** 2 + 0.0016 * (1 - (x / W) ** 2) - 0.0012 * math.exp(-(x / 0.0032) ** 2)
    lip_top = curve(lambda x: (x, lip_z(x) - 0.0004), -LW, LW, 30)
    lip_bot = curve(lambda t: (LW * math.cos(t), lip_z(LW * math.cos(t)) - 0.0004 - LH * math.sin(t) ** 0.9), 0, math.pi, 40)
    cv.fill(R.m_pts(np.r_[lip_top, lip_bot[1:-1]]), POUT_LIP)
    bot = curve(lambda t: (0.86 * LW * math.cos(t), lip_z(0.86 * LW * math.cos(t)) - 0.0004 - LH * math.sin(t) ** 0.9), 0.35, math.pi - 0.35, 30)
    cv.stroke(R.m_pts(bot), taper(30, 0.0013, 0.0004), R.line * 1.2)
    g = R.m_pts(ellipse_pts(0.0015, lip_z(0) - 0.0004 - LH * 0.45, 0.0030, 0.0010))
    cv.fill(g, (1, 0.88, 0.86), aa=AA * 1.5)
    cv.stroke(R.m_pts(up), taper(60, 0.0025, 0.0010, 2.5), R.line)


def mouth_small(cv, R, cache):
    mouth_cover(cv, R, cache)
    W = 0.0085
    pts = curve(lambda x: (x, 0.0016 * (x / W) ** 2 - 0.0002), -W, W, 30)
    cv.stroke(R.m_pts(pts), taper(30, 0.0016, 0.0007, 2.5), R.line * 1.1)


def mouth_yawn(cv, R, cache):
    mouth_cover(cv, R, cache)
    rx, rz, cz = 0.0115, 0.0160, -0.0058
    outline = ellipse_pts(0.0, cz, rx, rz)
    outline[:, 0] *= 1 - 0.12 * np.clip((outline[:, 1] - cz) / rz, 0, 1)  # slightly narrower top
    open_mouth(cv, R, outline, tongue=((0.0, cz - 0.0105), 0.0085, 0.0062))


def mouth_suck(cv, R, cache):
    """Pursed for the bottle: a soft pink lip ring, darker on its inner edge, a small dark
    opening and a gloss on the lower lip; no hard outline (it read as a button)."""
    mouth_cover(cv, R, cache)
    cz = -0.0030
    f = cv.f
    k = f.box(-0.016, 0.016, R.mouth["cz"] + cz - 0.014, R.mouth["cz"] + cz + 0.014)
    X, Z = f.x[k], f.z[k] - (R.mouth["cz"] + cz)
    q = np.hypot(X / 0.0108, Z / 0.0096)
    a = 1 - smooth(1 - AA / 0.0096, 1 + AA / 0.0096 * 0.6, q)
    # lip colour: deeper toward the opening, a slight shadow under the lower lip edge
    t = np.clip((q - 0.42) / 0.58, 0, 1)[:, None]
    col = np.asarray(SUCK_LIP_IN)[None] * (1 - t) + np.asarray(SUCK_LIP_OUT)[None] * t
    cv.comp(k, a, col)
    rim = np.clip(1 - np.abs(q - 1.0) / 0.12, 0, 1) * (Z < 0) * 0.35
    cv.mul(k, rim, 0.8)
    ring = R.m_pts(ellipse_pts(0.0, cz, 0.0106, 0.0094))
    k2, a2 = f.stroke_alpha(np.r_[ring, ring[:1]], 0.0009)
    cv.comp(k2, a2 * 0.55, R.line * 1.15)
    inner = R.m_pts(ellipse_pts(0.0, cz + 0.0005, 0.0050, 0.0045))
    cv.fill(inner, MOUTH_DEEP, aa=AA * 1.2)
    g = R.m_pts(ellipse_pts(0.0022, cz - 0.0068, 0.0028, 0.0011))
    cv.fill(g, (1, 0.9, 0.88), aa=AA * 1.8)


def mouth_o(cv, R, cache):
    mouth_cover(cv, R, cache)
    outline = ellipse_pts(0.0, -0.0035, 0.0078, 0.0095)
    open_mouth(cv, R, outline, tongue=((0.0, -0.0035 - 0.0072), 0.0058, 0.0034))


EXPR = {
    "happy": (eyes_happy, None, mouth_happy, None),
    "cry": (eyes_cry, "sad", mouth_cry, None),
    "pout": (None, "sad", mouth_pout, "teary"),
    "sleepy": (eyes_half, None, mouth_small, None),
    "yawn": (eyes_closed_relaxed, None, mouth_yawn, None),
    "suck": (None, None, mouth_suck, None),
    "surprise": (None, "up", mouth_o, "wide"),
}


def build_cache(face, R):
    E, b, m = R.E, R.brows, R.mouth
    cache = {}
    for sg in (1, -1):
        cache["eye%+d" % sg] = face.ellipse_cover(sg * E["cx"], E["cz"], E["rx"] * EYE_PAD[0], E["rz"] * EYE_PAD[1])
        bcx = sg * (b["x0"] + b["x1"]) / 2
        bcz = (b["z0"] + b["z1"]) / 2
        cache["brow%+d" % sg] = face.ellipse_cover(bcx, bcz, (b["x1"] - b["x0"]) / 2 * BROW_PAD[0],
                                                   (b["z1"] - b["z0"]) / 2 * BROW_PAD[1], ring=(1.25, 1.7))
    cache["mouth"] = face.ellipse_cover(0.0, m["cz"], MOUTH_COVER["rx"], MOUTH_COVER["rz"], ring=(1.35, 1.8))
    return cache


def paint(face, R, cache, name):
    eyes, brow, mouth, extra = EXPR[name]
    cv = Canvas(face)
    if brow:
        brows(cv, R, cache, brow)
    if eyes:
        eyes(cv, R, cache)
    if extra == "wide":
        highlights(cv, R, 0.0050, 0.0024)
    elif extra == "teary":
        highlights(cv, R, 0.0036, 0.0021, 0.9)
    mouth(cv, R, cache)
    return cv.c


def to_image(face, c):
    out = face.px.copy()
    flat = out.reshape(-1, 4)
    flat[face.F, :3] = np.clip(c, 0, 1)
    changed = np.zeros(face.H * face.W, bool)
    changed[face.F] = np.abs(c - face.base).max(1) > 1e-6
    changed = changed.reshape(face.H, face.W)
    # coverage = every triangle of the body, so the dilation only fills real gutter texels and
    # never paints over a neighbouring island (onesie, neck) in UV space
    out, ng = EC.gutter(face.px, out, face.Pcov, changed, GUTTER)
    return out, int(changed.sum()), ng


def save_jpeg(arr, path):
    H, W = arr.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), W, H, alpha=False)
    a = arr.astype(np.float32).copy()
    a[..., 3] = 1
    im.pixels[:] = a.ravel()
    sc = bpy.context.scene
    s = sc.render.image_settings
    s.file_format = "JPEG"
    s.quality = JPEG_QUALITY
    s.color_mode = "RGB"
    im.filepath_raw = path
    im.file_format = "JPEG"
    try:
        im.save(filepath=path, quality=JPEG_QUALITY)
    except TypeError:
        im.save()
    bpy.data.images.remove(im)
    return os.path.getsize(path)


# ---------------------------------------------------------------- review
def review(src, textures, out_dir, R, closed=None):
    import tripo_pose_test as PT
    from mathutils import Vector
    os.makedirs(out_dir, exist_ok=True)
    sc, cam = PT.reset()
    sc.render.resolution_x = sc.render.resolution_y = 1024
    sc.eevee.taa_render_samples = 32
    arm, body = PT.load(src)
    base = next(i for i in bpy.data.images if i.size[0] == 2048)
    mat = body.data.materials[0]
    tex_nodes = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
    faces = [("neutral", base)]
    if closed and os.path.exists(closed):
        faces.append(("eyes_closed", bpy.data.images.load(closed)))
    for n, p in textures:
        faces.append((n, bpy.data.images.load(p)))
    c = Vector((0, -0.05 + EC.FACE_DY, 0.336 + EC.FACE_DZ))
    tmp = []
    close_tiles, game_tiles = [], []
    for name, im in faces:
        for n in tex_nodes:
            n.image = im
        sc.render.resolution_x = sc.render.resolution_y = 1024
        keep = name not in ("neutral", "eyes_closed")
        sc.render.image_settings.file_format = "JPEG" if keep else "PNG"
        sc.render.image_settings.quality = 90
        for view, d in (("front", (0, -1, 0.0)), ("q34_L", (0.6, -0.8, 0.05)), ("q34_R", (-0.6, -0.8, 0.05))):
            PT.look(cam, c, d, 0.2)
            p = os.path.join(out_dir, "face_%s_%s.%s" % (name, view, "jpg" if keep else "png"))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            if view == "front":
                close_tiles.append(p)
            if not keep:
                tmp.append(p)
        # in-game-like framing: the whole baby, slightly from above, 390 px tile
        sc.render.resolution_x, sc.render.resolution_y = 390, 520
        sc.render.image_settings.file_format = "PNG"
        PT.look(cam, Vector((0, -0.05 + EC.FACE_DY, 0.27 + EC.FACE_DZ)), (0, -1, 0.25), 0.62)
        p = os.path.join(out_dir, "_game_%s.png" % name)
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        game_tiles.append(p)
        tmp.append(p)
    sheet(close_tiles, os.path.join(out_dir, "sheet_closeup.png"), cols=len(close_tiles), T=(400, 400))
    sheet(game_tiles, os.path.join(out_dir, "sheet_ingame.png"), cols=len(game_tiles), T=(390, 520))
    for p in tmp:
        os.remove(p)
    return [os.path.join(out_dir, "sheet_closeup.png"), os.path.join(out_dir, "sheet_ingame.png")]


def sheet(tiles, path, cols, T):
    Tw, Th = T
    rows = (len(tiles) + cols - 1) // cols
    big = np.ones((rows * Th, cols * Tw, 4), dtype=np.float32)
    for k, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        img.scale(Tw, Th)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(Th, Tw, 4)
        r, cc = divmod(k, cols)
        big[(rows - 1 - r) * Th:(rows - r) * Th, cc * Tw:(cc + 1) * Tw] = px
        bpy.data.images.remove(img)
    im = bpy.data.images.new("sheet", cols * Tw, rows * Th, alpha=True)
    im.pixels[:] = big.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    src, out_dir, rev = opt("--in"), opt("--out"), opt("--review")
    only = opt("--only")
    names = only.split(",") if only else NAMES
    closed = opt("--closed")
    prefix = opt("--prefix", "boy_v1")  # A7.G: girl_v1 -> girl_v1_face_<name>.jpg
    EC.FACE_DZ = float(opt("--face-dz", "0"))
    EC.FACE_DY = float(opt("--face-dy", "0"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.modifiers)
    img = next(i for i in bpy.data.images if i.size[0] == 2048)
    Wd, Ht = img.size
    px = np.array(img.pixels[:], dtype=np.float64).reshape(Ht, Wd, 4)
    me = body.data
    me.calc_loop_triangles()
    P = EC.raster(me, Wd, Ht, lambda c: (c[:, 1] < -0.02 + EC.FACE_DY) & (c[:, 2] > 0.25 + EC.FACE_DZ) & (np.abs(c[:, 0]) < 0.15))
    per, E, brow_col, nb = EC.measure_eyes(px, P)
    face = Face(px, P)
    face.Pcov = EC.raster(me, Wd, Ht, lambda c: np.ones(len(c), bool))
    bper, bsym = measure_brows(face)
    mouth = measure_mouth(face)
    R = Rig(face, E, brow_col, bsym, mouth)
    cache = build_cache(face, R)
    os.makedirs(out_dir, exist_ok=True)
    rep = {"eye": {k: round(float(v), 4) for k, v in E.items()},
           "brows": {k: round(float(v), 4) for k, v in bsym.items()},
           "mouth": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in mouth.items()},
           "brow_col": [round(float(v), 3) for v in brow_col], "files": {}}
    made = []
    for name in names:
        c = paint(face, R, cache, name)
        out, nch, ng = to_image(face, c)
        path = os.path.join(out_dir, "%s_face_%s.jpg" % (prefix, name))
        size = save_jpeg(out, path)
        rep["files"][name] = dict(bytes=size, texels_changed=nch, gutter=ng)
        made.append((name, path))
        print("EXPR", name, size, flush=True)
    if rev:
        rep["review"] = review(src, made, rev, R, closed)
    print("EXPR_JSON", json.dumps(rep))


if __name__ == "__main__":
    main()
