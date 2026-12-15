"""Illustration: the three global frames a GNSS fix lives in
(fig:gnss-ecef-geodetic), sec:gnss-frames.

TikZ line-art. All 3-D geometry is COMPUTED in Python (an orthographic camera)
and emitted as plain 2-D screen-space TikZ coordinates, so occlusion is under
full control: the globe body is drawn as a light see-through shell, its FAR-side
graticule is omitted (occluding body), and the near-side surface, the ECEF triad
from the centre, the geodetic construction at P, and the subordinate ECI frame
are drawn on top in reading order.

The physics (for navigation-gps / Nova sign-off; _shared.md "GNSS / global
frames"):
  - ECEF triad at Earth's centre: z_e up the spin axis to the North pole, x_e
    through the equator at the reference meridian (~Greenwich), y_e completing a
    right-handed set at 90 deg E on the equator.
  - A surface point P read off as GEODETIC: latitude phi is the angle from the
    equatorial plane UP TO THE ELLIPSOID NORMAL at P (NOT the geocentric line to
    the centre -- the normal is drawn explicitly and, because the ellipsoid is
    oblate, visibly misses the centre); longitude lambda is the angle in the
    equatorial plane from x_e to P's meridian; height h a short segment along the
    ellipsoid normal above the surface.
  - ECI overlaid SUBORDINATE (gray, dashed): same origin, a second axis x_i
    toward the vernal equinox, and the Earth-rotation angle omega_ie * t drawn as
    the equatorial-plane arc between x_i and x_e.

HONEST EXAGGERATION (disclosed in-figure + caption + prov): the polar flattening
is drawn at 0.20 (polar/equatorial = 0.80), far larger than WGS84's true 1/298,
so that the ellipsoid normal at P VISIBLY departs from the geocentric line -- the
whole physics-critical point of the figure. At true flattening the two would be
indistinguishable on the page. This resolves the spec's "subtle flattening" note
in favour of its HARD "phi to the normal, not geocentric" rule; flagged to Nova.

Run:  python3 figures/05_ecef_geodetic.py
"""
import numpy as np
from scipy.spatial import ConvexHull
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "05_ecef_geodetic"

# ---- ellipsoid (exaggerated oblateness so the normal visibly misses centre) ---
A = 2.6                      # equatorial radius (display cm)
FLAT = 0.20                  # drawn flattening (WGS84 true ~1/298; exaggerated)
C = A * (1.0 - FLAT)         # polar radius
E2 = 1.0 - (C / A) ** 2      # first eccentricity squared (drawn)

# ---- orthographic camera --------------------------------------------------
AZ = np.radians(20.0)        # camera azimuth about z (world -> screen)
EL = np.radians(20.0)        # camera elevation above the equatorial plane
_a, _e = AZ, EL
U_R = np.array([-np.sin(_a), np.cos(_a), 0.0])                       # screen right
U_U = np.array([-np.sin(_e) * np.cos(_a), -np.sin(_e) * np.sin(_a), np.cos(_e)])  # up
VIEW = np.array([np.cos(_e) * np.cos(_a), np.cos(_e) * np.sin(_a), np.sin(_e)])   # toward cam


def proj(P):
    P = np.asarray(P, float)
    return np.array([P @ U_R, P @ U_U])


def surf(phi, lam, h=0.0):
    """Geodetic (phi,lam,h) -> ECEF on the drawn ellipsoid."""
    N = A / np.sqrt(1.0 - E2 * np.sin(phi) ** 2)
    return np.array([(N + h) * np.cos(phi) * np.cos(lam),
                     (N + h) * np.cos(phi) * np.sin(lam),
                     (N * (1.0 - E2) + h) * np.sin(phi)])


def normal(phi, lam):
    """Outward unit ellipsoid normal at geodetic (phi,lam)."""
    return np.array([np.cos(phi) * np.cos(lam),
                     np.cos(phi) * np.sin(lam), np.sin(phi)])


def near(P, n):
    """Is a surface point with outward normal n on the camera-facing side?"""
    return float(n @ VIEW) > 0.02


def xy(p):
    return f"({p[0]:.3f},{p[1]:.3f})"


# ---- globe silhouette (convex hull of the projected surface) ----------------
_s = []
for ph in np.linspace(-np.pi / 2, np.pi / 2, 40):
    for la in np.linspace(0, 2 * np.pi, 80):
        _s.append(proj(surf(ph, la)))
_s = np.array(_s)
_hull = _s[ConvexHull(_s).vertices]
sil = " -- ".join(xy(p) for p in _hull) + " -- cycle"


# ---- graticule polyline with far-side occlusion ----------------------------
def gratline(kind, val, other):
    """Return a list of visible (near-side) screen polylines for a meridian
    (kind='mer', val=lam over other=phi range) or parallel (kind='par',
    val=phi over other=lam range)."""
    segs, cur = [], []
    for o in other:
        (ph, la) = (o, val) if kind == "mer" else (val, o)
        p, n = surf(ph, la), normal(ph, la)
        if near(p, n):
            cur.append(proj(p))
        else:
            if len(cur) > 1:
                segs.append(cur)
            cur = []
    if len(cur) > 1:
        segs.append(cur)
    return segs


def emit_grat():
    out = ""
    phr = np.linspace(-np.pi / 2, np.pi / 2, 120)
    lar = np.linspace(0, 2 * np.pi, 240)
    for la in np.radians(np.arange(-150, 181, 60)):       # meridians
        for seg in gratline("mer", la, phr):
            out += "  \\draw[figslate!28,line width=0.35pt] " + \
                   " -- ".join(xy(p) for p in seg) + ";\n"
    for ph in np.radians([-45, 0, 45]):          # parallels
        for seg in gratline("par", ph, lar):
            w = "figslate!45,line width=0.6pt" if ph == 0 else "figslate!28,line width=0.35pt"
            out += f"  \\draw[{w}] " + " -- ".join(xy(p) for p in seg) + ";\n"
    return out


# ---- equatorial plane disk (semi-transparent, slices the globe) ------------
_eq = [proj(np.array([A * np.cos(t), A * np.sin(t), 0.0]))
       for t in np.linspace(0, 2 * np.pi, 120)]
eq_disk = " -- ".join(xy(p) for p in _eq) + " -- cycle"

# ---- ECEF triad from the centre O -----------------------------------------
O = np.zeros(3)
Os = proj(O)
XE = np.array([A * 1.34, 0, 0])          # x_e beyond the equator at Greenwich
YE = np.array([0, A * 1.34, 0])          # y_e at 90 deg E
ZE = np.array([0, 0, C * 1.30])          # z_e up the spin axis past the N pole

# ---- the geodetic point P --------------------------------------------------
PHI, LAM = np.radians(50.0), np.radians(58.0)
P = surf(PHI, LAM)
nP = normal(PHI, LAM)
Ph = proj(surf(PHI, LAM, h=0.62))        # top of the height segment along normal
# inward normal crossing of the equatorial plane (z=0): P - s*nP, s = Pz/nPz
s_cross = P[2] / nP[2]
Q = P - s_cross * nP                     # normal meets equatorial plane, OFF centre
# geodetic foot of P's meridian on the equator (for the longitude arc)
Feq = np.array([A * np.cos(LAM), A * np.sin(LAM), 0.0])

# ---- phi arc at Q: equatorial direction -> normal, in P's meridian plane ----
e_h = np.array([np.cos(LAM), np.sin(LAM), 0.0])
e_z = np.array([0.0, 0.0, 1.0])
RPHI = 0.92
phi_arc = [proj(Q + RPHI * (np.cos(t) * e_h + np.sin(t) * e_z))
           for t in np.linspace(0, PHI, 40)]
phi_lab = proj(Q + (RPHI + 0.30) * (np.cos(PHI / 2) * e_h + np.sin(PHI / 2) * e_z))

# ---- longitude arc in the equatorial plane: x_e -> P's meridian foot --------
RLAM = A * 0.48
lam_arc = [proj(np.array([RLAM * np.cos(t), RLAM * np.sin(t), 0.0]))
           for t in np.linspace(0, LAM, 40)]
lam_lab = proj(np.array([(RLAM + 0.30) * np.cos(LAM / 2),
                         (RLAM + 0.30) * np.sin(LAM / 2), 0.0]))

# ---- ECI: x_i toward the vernal equinox + Earth-rotation arc omega_ie t -----
OMEGA = np.radians(42.0)                 # drawn Earth-rotation angle
XI = np.array([A * 1.30 * np.cos(-OMEGA), A * 1.30 * np.sin(-OMEGA), 0.0])
RROT = A * 0.90
rot_arc = [proj(np.array([RROT * np.cos(t), RROT * np.sin(t), 0.0]))
           for t in np.linspace(-OMEGA, 0.0, 40)]
rot_lab = proj(np.array([(RROT + 0.10) * np.cos(-OMEGA / 2),
                         (RROT + 0.10) * np.sin(-OMEGA / 2), 0.0]))

# screen extents (globe silhouette) for panel placement
gl, gb = _hull.min(0)
gr, gt = _hull.max(0)
ze_tip = proj(ZE)
ye_tip = proj(YE)

BODY = rf"""
\begin{{tikzpicture}}[>={{Latex[length=2.4mm]}}, line cap=round, line join=round]

  %% ---- globe body (light see-through shell; far-side graticule omitted) ----
  \fill[figslate!7] {sil};
  \draw[figslate!30,line width=0.5pt] {sil};

  %% ---- equatorial plane disk (semi-transparent, slices the globe) ----
  \fill[figslate!18,opacity=0.60] {eq_disk};
  \draw[figslate!45,line width=0.4pt] {eq_disk};
  \node[font=\scriptsize,figslate!80,anchor=east] at (-2.95,0.0) {{equatorial plane}};
  \draw[figslate!70,line width=0.5pt] (-2.85,0.0) -- (-2.42,-0.02);

  %% ---- near-side graticule ----
{emit_grat()}
  %% ---- ECI (subordinate: gray dashed) ----
  \draw[figgray!75,line width=0.7pt,dashed,-{{Latex[length=2.0mm]}}] {xy(Os)} -- {xy(proj(XI))};
  \draw[figgray!75,line width=0.7pt] {" -- ".join(xy(p) for p in rot_arc)};
  \node[font=\scriptsize,figgray,anchor=south east] at {xy(proj(XI) + np.array([-0.02, 0.10]))} {{$x_i$ (ECI)}};
  \node[font=\scriptsize,figgray,anchor=north] at {xy(rot_lab + np.array([0.0,-0.06]))} {{$\omega_{{ie}}\,t$}};

  %% ---- ECEF triad from the centre O ----
  \draw[figslate,line width=1.3pt,-{{Latex[length=2.6mm]}}] {xy(Os)} -- {xy(proj(XE))};
  \draw[figslate,line width=1.3pt,-{{Latex[length=2.6mm]}}] {xy(Os)} -- {xy(proj(YE))};
  \draw[figslate,line width=1.3pt,-{{Latex[length=2.6mm]}}] {xy(Os)} -- {xy(proj(ZE))};
  \fill[figink] {xy(Os)} circle (1.6pt);
  \node[font=\scriptsize,figink,anchor=north east] at {xy(Os + np.array([-0.22,0.25]))} {{$O$}};
  \node[font=\small\bfseries,figslate,anchor=north] at {xy(proj(XE) + np.array([0.02,-0.10]))} {{$x_e$}};
  \node[font=\small\bfseries,figslate,anchor=west] at {xy(proj(YE) + np.array([0.10,0.0]))} {{$y_e$}};
  \node[font=\small\bfseries,figslate,anchor=west] at {xy(ze_tip + np.array([0.14,0.02]))} {{$z_e$}};
  \node[font=\scriptsize,figslate!85,anchor=west,align=left] at {xy(ze_tip + np.array([0.65,0.15]))} {{spin axis\\(N.\ pole)}};
  \node[font=\scriptsize,figslate!85,anchor=east,align=right] at (-2.75,-1.75) {{reference\\meridian}};
  \draw[figslate!70,line width=0.5pt] (-2.65,-1.75) -- {xy(proj(XE))};

  %% ---- longitude arc lambda (equatorial plane) ----
  \draw[figamber,line width=0.9pt] {" -- ".join(xy(p) for p in lam_arc)};
  \node[font=\small,figamber] at {xy(lam_lab + np.array([0.0,-0.22]))} {{$\lambda$}};

  %% ---- geocentric line O->P (thin gray foil: shows phi is NOT to the centre) ----
  \draw[figgray!70,line width=0.6pt,densely dotted] {xy(Os)} -- {xy(proj(P))};
  \draw[figgray!65,line width=0.5pt] {xy(proj(0.58*P))} to[out=150,in=0] (-2.35,1.50);
  \node[font=\scriptsize,figgray,anchor=east] at (-2.40,1.50) {{geocentric}};

  %% ---- the ellipsoid normal at P: inward to Q, outward = height h ----
  \draw[figamber!70,line width=0.7pt,dashed] {xy(proj(Q))} -- {xy(proj(P))};
  \draw[figamber,line width=1.2pt,-{{Latex[length=2.2mm]}}] {xy(proj(P))} -- {xy(Ph)};
  \node[font=\small,figamber,anchor=west] at {xy(Ph + np.array([0.10,0.02]))} {{$h$}};
  %% label the normal explicitly (geodetic), paired with the "geocentric" foil,
  %% so phi reads unambiguously as the angle to the ellipsoid normal (Nova, 2026-07-25)
  \node[font=\scriptsize,figamber,anchor=west,align=left] at (2.95,0.85)
    {{normal\\(geodetic)}};
  \draw[figamber!80,line width=0.5pt] (2.85,0.85) -- (1.75,0.85) -- {xy(proj(P + 0.18*(Q-P)))};

  %% ---- phi arc at Q (equatorial plane -> normal) ----
  \draw[figamber,line width=0.9pt] {" -- ".join(xy(p) for p in phi_arc)};
  \node[font=\small,figamber] at {xy(phi_lab)} {{$\varphi$}};
  % The exterior normal (geodetic) label identifies the phi construction.

  %% ---- the point P ----
  \fill[figcoral] {xy(proj(P))} circle (2.3pt);
  \node[font=\small\bfseries,figink,anchor=east] at {xy(proj(P) + np.array([-0.12,0.02]))} {{$P$}};

  %% (No in-plot takeaway title — the caption carries it, per DESIGN §0.1 and to
  %%  match the two sibling frame figures. Vista beauty-gate FIX, 2026-07-25.)

  %% ---- flattening disclosure (small, gray) ----
  \node[font=\scriptsize,figgray,anchor=north east,align=right] at (3.30,-2.50)
    {{oblateness exaggerated for clarity\\(true WGS84 flattening $\approx 1/298$)}};
\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ), no measured data; all 3-D "
                "geometry computed in Python (orthographic camera) and emitted as "
                "screen-space 2-D coords for occlusion control. Light see-through "
                "globe body with the FAR-side graticule omitted (occluding body). "
                "ECEF triad from the centre (z_e spin axis to N pole, x_e reference "
                "meridian, y_e 90E). Geodetic point P: latitude phi drawn as the "
                "angle from the equatorial plane to the ELLIPSOID NORMAL at P (not the "
                "geocentric line to the centre; the geocentric line is drawn dotted as "
                "a foil, and because the drawn ellipsoid is oblate the normal visibly "
                "misses the centre); longitude lambda arc in the equatorial plane from "
                "x_e; height h along the outward normal. Subordinate ECI (gray dashed): "
                "x_i toward the vernal equinox + the Earth-rotation arc omega_ie*t from "
                "x_i to x_e. HONEST EXAGGERATION: polar flattening drawn at 0.20 (true "
                "WGS84 ~1/298) so the normal-vs-geocentric distinction is visible; "
                "disclosed in-figure + caption. Concept/physics figure -> navigation-gps "
                "(Nova) sign-off (frame canon, _shared.md 'GNSS / global frames').",
    },
    seed=None,
    params={"ellipsoid_equatorial_A": A, "drawn_flattening": FLAT,
            "camera_az_deg": 20.0, "camera_el_deg": 20.0,
            "P_geodetic_lat_deg": 50.0, "P_geodetic_lon_deg": 58.0,
            "drawn_earth_rotation_angle_deg": 42.0,
            "style_source": "book/figures/tikzstyle.tex"},
)
