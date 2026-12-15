r"""Illustration: Earth's field vector in the body frame (fig:mag-field-vector).

TikZ line-art via the shared illustration KIT (book/figures/illustration_kit.tex)
and its isometric convention (world +x up-right = Forward/North, +y down-right =
Right/East, +z straight DOWN = Down; right-handed). No numeric data; the "source"
is this TikZ code + kit + tikzstyle.tex, recorded in the .prov.json.

What it shows (FRD body frame, fixed; the field re-expressed in it):
 - a clean magnetometer reads Earth's field VECTOR m: it points toward magnetic
   NORTH and DIPS DOWN by the local inclination I (mid-northern latitudes ~68 deg,
   Seattle) -- so most of the field is vertical, the horizontal (compass) part is
   only ~a third (cos I).
 - |m| = F is CONSTANT. As the device YAWS, the same physical vector sweeps the
   body axes, its tip riding a constant-dip circle at fixed radius F.
 - over ALL device attitudes the tip covers the whole SPHERE of radius F -- the
   sphere the ellipsoid (hard/soft-iron) calibration maps the raw cloud back onto.

CORRECTNESS FIGURE -> needs imu-mems DOMAIN SIGN-OFF that the drawn geometry
matches the book's magnetometer at-rest field-vector convention
(agent-system/memory/_shared.md Frame conventions, sec:mag-signals).

Run:  python3 figures/01_mag_field_vector.py
"""
import math
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_mag_field_vector"

F = 2.0            # sphere radius = field magnitude |m| = F
INC = 68.0         # inclination / dip (deg), mid-northern latitude (Seattle ~68)
cI = math.cos(math.radians(INC))
sI = math.sin(math.radians(INC))
RLAT = F * cI      # yaw-circle (latitude) radius
ZLAT = F * sI      # yaw-circle height (down, +z)


def tip(psi_deg):
    """Field-vector tip for a yaw angle psi (deg), FRD body coords."""
    p = math.radians(psi_deg)
    return (RLAT * math.cos(p), RLAT * math.sin(p), ZLAT)


t0 = tip(0)      # reference orientation (field along +x-north, dipped down)
tg1 = tip(85)    # ghost: yawed right
tg2 = tip(200)   # ghost: yawed further


def latcoords(step=12):
    pts = []
    a = -180
    while a <= 180.001:
        pts.append((RLAT * math.cos(math.radians(a)),
                    RLAT * math.sin(math.radians(a)), ZLAT))
        a += step
    return pts


def ellipse_pts(kind, step=12, r=F):
    """Sphere guide ellipses: 'eq' = equator (z=0), 'mer' = x-z meridian (y=0)."""
    pts = []
    a = -180
    while a <= 180.001:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        if kind == "eq":
            pts.append((r * c, r * s, 0.0))
        else:  # meridian in x-z plane
            pts.append((r * c, 0.0, r * s))
        a += step
    return pts


def path(pts):
    return " -- ".join(f"({x:.3f},{y:.3f},{z:.3f})" for x, y, z in pts)


def sc(pt):
    """Project a body-frame point to SCREEN (x,y) under the bookiso convention."""
    x, y, z = pt
    return (0.80 * x + 0.92 * y, 0.45 * x - 0.38 * y - 1.00 * z)


def xyz(pt):
    return f"({pt[0]:.3f},{pt[1]:.3f},{pt[2]:.3f})"


dip_arc = " -- ".join(
    f"({0.8*math.cos(math.radians(a)):.3f},0,{0.8*math.sin(math.radians(a)):.3f})"
    for a in range(0, int(INC) + 1, 6))
dip_lbl = (0.95 * math.cos(math.radians(INC / 2 + 4)),
           0.95 * math.sin(math.radians(INC / 2 + 4)))
m_lbl = sc(t0)          # screen anchor near the m tip
g_lbl = sc(tg1)         # screen anchor near a ghost tip

# Template uses unique @TOKEN@ placeholders (avoids clashing with TikZ's own
# % comments and { } braces, which break Python %-formatting / str.format).
BODY = r"""
\begin{tikzpicture}[bookiso]
  % ===== faint sphere guide: equator + one meridian (radius F) ==============
  \draw[figgray!45, line width=0.4pt] @EQ@ -- cycle;
  \draw[figgray!45, line width=0.4pt] @MER@ -- cycle;

  % ===== small device (body) at the origin + minimal FRD reference axes =====
  \isoslab{-0.34}{-0.22}{-0.07}{0.68}{0.44}{0.07}{figslate!14}{figslate!28}
  % +x (north / forward) reference axis, horizontal -- the dip is measured from it
  \isoaxis{bookblue}{0}{0}{0}{2.65}{0}{0}
  \node[font=\footnotesize\bfseries, bookblue, anchor=west] at (2.80,0,0) {$+x$ (north)};
  % +z (down) reference axis -- label to the LEFT (anchor east) to clear the
  % nearly-parallel field vector m that also descends from the origin
  \isoaxis{bookred}{0}{0}{0}{0}{0}{2.70}
  \node[font=\footnotesize\bfseries, bookred, anchor=east] at (-0.12,0,2.72) {$+z$ (down)};
  % +y (right / east), short
  \draw[kitvec, figgray!75, line width=0.5pt] (0,0,0) -- (0,2.75,0);
  \node[font=\footnotesize, figgray, anchor=west] at (0,2.90,0) {$+y$};

  % ===== yaw circle: the constant-dip latitude the tip rides under yaw =======
  \draw[bookorange!85, line width=0.9pt] @LAT@ -- cycle;
  % ghost field vectors at two other yaw angles (dashed, faint)
  \draw[-{Latex[length=1.9mm,width=1.4mm]}, bookorange!55, line width=0.7pt,
        dash pattern=on 1.6pt off 1.4pt] (0,0,0) -- @G1@;
  \draw[-{Latex[length=1.9mm,width=1.4mm]}, bookorange!55, line width=0.7pt,
        dash pattern=on 1.6pt off 1.4pt] (0,0,0) -- @G2@;

  % ===== dip angle arc: from the +x horizontal down to m (in the x-z plane) ==
  % (its "dip $I$" label lives in the screen-coord scope below, placed just
  %  outside the arc so it clears the +y arrow that projects into the wedge)
  \draw[figink, line width=0.6pt] @DIPARC@;

  % ===== the field vector m (bold) at the reference orientation =============
  \draw[-{Latex[length=2.8mm,width=2.1mm]}, bookorange, line width=1.4pt]
        (0,0,0) -- @M@;

  % Reserved right callout lane x>=3.05; no labels occupy sphere guides.
  % Body-axis arrowheads extend beyond the radius-F guide for direct labels.
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    \node[font=\footnotesize, figink, anchor=west] at (3.05,0.12) {dip $I=68^\circ$};
    \draw[figgray, thin] (2.95,0.12) -- (1.75,0.12) -- (0.59,-0.08);
    \node[font=\small\bfseries, bookorange, anchor=west] at (3.05,-1.85) {$\bm{m}$};
    \draw[figgray, thin] (2.95,-1.85) -- (1.80,-1.30) -- (0.49,-1.22);
  \end{scope}
\end{tikzpicture}
"""

_subs = {
    "@EQ@": path(ellipse_pts("eq")),
    "@MER@": path(ellipse_pts("mer")),
    "@LAT@": path(latcoords()),
    "@G1@": xyz(tg1),
    "@G2@": xyz(tg2),
    "@DIPARC@": dip_arc,
    "@DIPLX@": f"{dip_lbl[0]:.3f}", "@DIPLZ@": f"{dip_lbl[1]:.3f}",
    "@M@": xyz(t0),
    "@MLX@": f"{m_lbl[0] + 0.35:.3f}", "@MLY@": f"{m_lbl[1] - 0.10:.3f}",
    "@MLY2@": f"{m_lbl[1] - 0.42:.3f}",
    "@GLX@": f"{g_lbl[0] + 0.30:.3f}", "@GLY@": f"{g_lbl[1]:.3f}",
}
for k, v in _subs.items():
    BODY = BODY.replace(k, v)

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ) via book/figures/illustration_kit.tex "
                "+ tikzstyle.tex; no numeric data. Earth's field vector m in the FRD body "
                "frame: points north, dips DOWN by inclination I (~68 deg), |m|=F constant; "
                "device yaw sweeps m round a constant-dip circle, all attitudes trace the "
                "sphere of radius F the ellipsoid calibration fits. Asserts the magnetometer "
                "at-rest field-vector convention -> needs imu-mems domain sign-off.",
    },
    seed=None,
    params={"F": F, "inclination_deg": INC,
            "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
