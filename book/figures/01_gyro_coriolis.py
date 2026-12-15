r"""Figure: vibrating-mass Coriolis rate-gyroscope schematic (fig:gyro-coriolis).

ISOMETRIC redesign (2026-07-07): the earlier FLAT top-view had to fake the
out-of-plane rate axis as a weak "omega, dot-out-of-page" curl, so the three
orthogonal axes (drive / sense / rate) did not read as unmistakably
perpendicular and the causal chain did not land. Redrawn in the book's shared
isometric convention (illustration_kit.tex `bookiso`) so all THREE axes are
real spatial directions:

  drive  = +x  (up-right)   -- proof mass is DRIVEN to vibrate along here, velocity v
  sense  = +y  (down-right) -- Coriolis deflection appears here, read by sense combs
  rate   = +z  (straight down, normal to the die) -- applied rotation rate omega

Right-handed by construction (kit frame: x cross y = z), so the asserted
physics holds exactly: with v along the drive axis (+/-x) and omega about the
rate axis (+z), the Coriolis acceleration is

    a_cor = -2 omega x v          (omega x v = z x x = +y  ==>  a_cor along -/+ sense y)

i.e. drive along x, rotation about z, response along the orthogonal sense axis y.

The die "frame" is drawn as an OPEN outline parallelogram (not a filled plane)
so the vertical rate axis descends through open space -- no arrow slicing a
surface (the fig:ned-frame occlusion lesson). Draw order is back-to-front:
frame outline -> rate axis -> springs/anchors/combs -> proof mass (occludes the
rate axis where it passes behind) -> drive + Coriolis arrows on the mass top.

PANELS (b) and (c) added 2026-09-19 to Ivy's spec; they sign off.

(b) TWO-MODE LUMPED MODEL: one proof mass carrying TWO orthogonal
    spring+damper pairs -- a drive suspension (k_d, b_d) along x and a sense
    suspension (k_s, b_s) along y, each anchored to the hatched die frame. This
    is the SAME vocabulary as `01_accel_proofmass.py` panel (b), used twice:
    an accelerometer is the one-mode case, a rate gyro the two-mode case. Both
    panels draw their parts from `illustration_kit.tex` (\kitwall, \kitspring,
    \kitdashpot, kitmassblock), so the correspondence is structural and not a
    resemblance two scripts happen to share.

(c) THE TWO MODES IN FREQUENCY: the drive response peaked at f_d and the sense
    response peaked at f_s on one axis, with the mode split between them. The
    drive is deliberately run ON its own peak; the sense mode answers off its
    own. Shrinking the split raises sense sensitivity and cuts bandwidth, and
    it is the same path by which vibration at f_d reaches the sense channel.

NO NUMBERS IN (b) OR (c): every quantity is a symbol. The (c) curves are the
canonical second-order magnitude 1/sqrt((1-(f/f_c)^2)^2 + (f/(f_c Q))^2) drawn
SCHEMATICALLY on an unlabelled axis at drawing-only Q values chosen so both
peaks and the split are legible. They assert the SHAPE of a textbook relation
and the ORDERING of the two modes, not a measurement of any part; there are no
tick values to read off. Disclosed in the sidecar.

TikZ diagram (no numeric data to cache); `.prov.json` sidecar still emitted per
the mandatory figure-provenance ruling.

CORRECTNESS FIGURE -> needs imu-mems DOMAIN SIGN-OFF that the drawn geometry
matches the vibratory-gyro convention (drive || x, rate || z, a_cor || -/+ y,
with z cross x = y).

Run:  python3 figures/01_gyro_coriolis.py
"""
import math
import re

import mech_check
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_gyro_coriolis"


def spring(x0, x1, y, z, n=4, amp=0.26):
    """Serpentine drive spring along x at height y,z (world iso coords)."""
    pts = [(x0, y, z)]
    span = x1 - x0
    for i in range(n):
        xa = x0 + span * (i + 0.5) / n
        yy = y + (amp if i % 2 == 0 else -amp)
        pts.append((xa, yy, z))
    pts.append((x1, y, z))
    return " -- ".join(f"({a:.3f},{b:.3f},{c:.3f})" for a, b, c in pts)


# drive springs: mass (+/-0.62 x face) to anchors near +/-2.05
SPRING_R = spring(0.62, 2.02, 0.0, -0.02)
SPRING_L = spring(-0.62, -2.02, 0.0, -0.02)

# sense combs: interdigitated fingers on the +y and -y faces of the mass. Moving
# fingers (attached to mass, teal) interleave with fixed fingers (frame, gray).
# Each finger is a short segment along +/-y just outside the mass face.
def combs(sign):
    """Comb fingers on the mass's y=sign*0.62 face. sign=+1 (+y) or -1 (-y)."""
    face = sign * 0.62
    out = []
    for xf in (-0.42, -0.14, 0.14, 0.42):
        # moving finger (on the mass), teal
        out.append(("mov", (xf, face, -0.14),
                    (xf, face + sign * 0.30, -0.14)))
    for xf in (-0.28, 0.0, 0.28):
        # fixed finger (from the frame comb bar), gray, interleaved
        out.append(("fix", (xf, face + sign * 0.46, -0.14),
                    (xf, face + sign * 0.20, -0.14)))
    return out


def seg(p):
    return f"({p[0]:.3f},{p[1]:.3f},{p[2]:.3f})"


def rate_curl(z, r=0.62, a0=-55, a1=205, step=10):
    """Horizontal curl ring about +z at height z (world iso), sweeping +x->+y
    (positive right-hand sense about the Down/rate axis). Arrowhead at the a1
    end. Returns a TikZ coordinate path string."""
    import math as _m
    pts = []
    a = a0
    while a <= a1 + 1e-6:
        pts.append((r * _m.cos(_m.radians(a)), r * _m.sin(_m.radians(a)), z))
        a += step
    return " -- ".join(f"({x:.3f},{y:.3f},{zz:.3f})" for x, y, zz in pts)


CURL = rate_curl(-2.25)


comb_lines = []
for sign in (1, -1):
    # fixed comb backbone bar
    yb = sign * (0.62 + 0.46)
    comb_lines.append(("fixbar", (-0.5, yb, -0.14), (0.5, yb, -0.14)))
    for kind, a, b in combs(sign):
        comb_lines.append((kind, a, b))

COMBS = ""
for kind, a, b in comb_lines:
    if kind == "mov":
        col = "figteal, line width=0.9pt"
    elif kind == "fixbar":
        col = "figgray, line width=1.0pt"
    else:
        col = "figgray, line width=0.7pt"
    COMBS += f"  \\draw[{col}] {seg(a)} -- {seg(b)};\n"



# ===================== PANEL (c): the two modes in frequency =================
# Drawing-only constants: no number is printed, these choose a legible shape.
QD_DRAW, QS_DRAW = 9.0, 7.0     # drive is run on a sharp peak; sense similar
FD, FS = 1.00, 1.17             # sense mode sits above the drive mode
F_LO, F_HI = 0.80, 1.42         # frequency window drawn, in units of f_d
CX0, CXW = 0.55, 8.20           # panel-x of F_LO, and the axis width
CYH = 3.35                      # drawn height of a peak


def cmag(f, fc, q):
    r = f / fc
    return 1.0 / math.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2)


def cpx(f):
    return CX0 + (f - F_LO) / (F_HI - F_LO) * CXW


def mode_path(fc, q, n=320):
    peak = cmag(fc, fc, q)
    pts = []
    for i in range(n + 1):
        f = F_LO + (F_HI - F_LO) * i / n
        pts.append(f"({cpx(f):.3f},{CYH * cmag(f, fc, q) / peak:.3f})")
    return " -- ".join(pts)


DRIVE_PATH, SENSE_PATH = mode_path(FD, QD_DRAW), mode_path(FS, QS_DRAW)
X_FD, X_FS = cpx(FD), cpx(FS)

# ===================== PANEL (b): the two-mode lumped model ==================
# Same parts as 01_accel_proofmass.py panel (b), used TWICE: an accelerometer
# is the one-mode case of this picture, a rate gyro the two-mode case.
# GEOMETRY CONTRACT: every suspension arm runs EXACTLY from its anchor to the
# mass face, so nothing floats. frame 0.20..6.60; anchors at 0.80 / 6.00;
# mass 2.10..4.70 (x) by 2.40..4.40 (y).
PANEL_B = r"""
  % ---- the die frame: what both suspensions push against ------------------
  \draw[figgray!55, line width=0.8pt, rounded corners=2.5pt, fill=figgray!5]
    (0.20,0.20) rectangle (6.60,6.60);

  % ---- four anchors, one per suspension arm -------------------------------
  \kitwall{0.80}{3.40}{2.00}{-90}
  \kitwall{6.00}{3.40}{2.00}{90}
  \kitwall{3.40}{0.80}{2.60}{0}
  \kitwall{3.40}{6.00}{2.60}{180}

  % ---- DRIVE suspension along x: spring + damper, both sides (len 1.30) ---
  \kitspring{1.45}{3.95}{1.30}{0}
  \kitdashpot{1.45}{2.85}{1.30}{0}
  \kitspring{5.35}{3.95}{1.30}{0}
  \kitdashpot{5.35}{2.85}{1.30}{0}
  \node[kitmechlabel, figslate, anchor=south] at (1.45,4.16) {$k_d$};
  \node[kitmechlabel, figteal, anchor=south] at (1.45,3.28) {$b_d$};

  % ---- SENSE suspension along y: spring + damper, both sides (len 1.60) ---
  % placed at the OUTER edges of the mass face, leaving a clear central
  % corridor for the Coriolis arrow and its label.
  \kitspring{2.25}{1.60}{1.60}{90}
  \kitdashpot{4.55}{1.60}{1.60}{90}
  \kitspring{2.25}{5.20}{1.60}{90}
  \kitdashpot{4.55}{5.20}{1.60}{90}
  \node[kitmechlabel, figslate, anchor=east] at (2.02,5.20) {$k_s$};
  \node[kitmechlabel, figteal, anchor=west] at (5.00,5.20) {$b_s$};

  % ---- ONE proof mass carrying BOTH ---------------------------------------
  \node[kitmassblock, minimum width=26mm, minimum height=20mm]
    at (3.40,3.40) {};
  \node[font=\footnotesize, align=center] at (3.40,4.02) {proof mass $m$};
  \draw[figamber, line width=1.3pt, -{Latex[length=2.2mm,width=1.8mm]}]
    (2.32,3.44) -- (3.10,3.44);
  \node[figambertext, font=\footnotesize\bfseries, anchor=west] at (3.20,3.44)
    {$\bm F_d$ at $f_d$};
  \draw[figamber, line width=1.3pt,
        {Latex[length=2.2mm,width=1.8mm]}-{Latex[length=2.2mm,width=1.8mm]}]
    (2.32,2.82) -- (3.62,2.82);
  \node[figambertext, font=\footnotesize\bfseries, anchor=west] at (3.74,2.82)
    {$\bm v$};

  % ---- the Coriolis response leaves along the SENSE axis, up the corridor --
  \draw[figcoral, line width=1.4pt, -{Latex[length=2.4mm,width=1.9mm]}]
    (3.45,4.44) -- (3.45,5.66);
  \node[figcoral, font=\footnotesize\bfseries, anchor=east] at (3.33,5.34)
    {$\bm a_{\mathrm{cor}}$};

  % ---- the rotation being measured: out of the page -----------------------
  \draw[figteal, line width=1.0pt] (1.02,1.92) circle (0.24);
  \fill[figteal] (1.02,1.92) circle (0.06);
  \node[kitmechlabel, figteal, anchor=north west, align=left] at (0.34,1.48)
    {$\bm\omega$ about $z$,\\out of page};

  % ---- role names, OUTSIDE the frame so both top corners stay clear -------
  % Each descriptive line sits BESIDE THE ARM IT NAMES. The drive arms run
  % LEFT/RIGHT and the sense arms TOP/BOTTOM, so a line on the top edge that
  % said "drive suspension" was sitting directly above the SENSE spring
  % (imu-mems, 2026-09-19). The sense line keeps the top edge, which is its
  % own arm; the drive line moves out to the left arm it actually names.
  \node[kitmechlabel, figink, anchor=east, align=right] at (-0.04,3.40)
    {drive suspension\\$k_d$, $b_d$ (mode at $f_d$)};
  \node[kitmechlabel, figink, anchor=north] at (3.40,6.54)
    {sense suspension $k_s$, $b_s$ (mode at $f_s$)};

  % ---- THE takeaway, in the shared callout strip --------------------------
  \draw[figslate!45, line width=0.7pt, rounded corners=3pt, fill=figslate!9]
    (0.00,-1.42) rectangle (6.80,-0.12);
  \node[font=\footnotesize, anchor=center, align=center] at (3.40,-0.77)
    {$\bm a_{\mathrm{cor}}=-2\,\bm\omega\times\bm v$ drives the sense mode.\\
     The drive is run AT its own resonance, so a\\
     small force buys a large $\bm v$.};
"""

PANEL_C = r"""
  % ---- axes (two spines only) ---------------------------------------------
  \draw[figink, line width=0.8pt, -{Latex[length=2.0mm,width=1.6mm]}]
    (@CX0@,0.00) -- (9.10,0.00);
  \draw[figink, line width=0.8pt] (@CX0@,0.00) -- (@CX0@,4.55);
  \node[kitmechlabel, figink, anchor=north east] at (9.10,-0.16) {frequency};
  \node[kitmechlabel, figink, anchor=west] at (@CX0L@,4.51) {response};

  % ---- the two modes: drive is the forcing, sense is the output -----------
  \draw[figamber, line width=1.5pt, line join=round] @DRIVE@;
  \draw[figteal, line width=1.5pt, line join=round] @SENSE@;
  \node[figambertext, font=\footnotesize\bfseries, anchor=south, align=center]
    at (@XFD@,3.50) {drive mode:\\run here, on its own peak};
  \node[figteal, font=\footnotesize\bfseries, anchor=west] at (@XFSL@,3.62)
    {sense mode};

  % ---- the split between them ---------------------------------------------
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@XFD@,0.00) -- (@XFD@,3.35);
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@XFD@,-0.92) -- (@XFD@,-0.60);
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@XFS@,0.00) -- (@XFS@,3.35);
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@XFS@,-0.92) -- (@XFS@,-0.60);
  \node[kitmechlabel, figgray, anchor=north] at (@XFD@,-0.16) {$f_d$};
  \node[kitmechlabel, figgray, anchor=north] at (@XFS@,-0.16) {$f_s$};
  \draw[figink, line width=0.9pt,
        {Latex[length=2.0mm,width=1.6mm]}-{Latex[length=2.0mm,width=1.6mm]}]
    (@XFD@,-0.92) -- (@XFS@,-0.92);
  \node[kitmechlabel, figink, anchor=north] at (@XMID@,-1.04) {mode split};

  % ---- THE takeaway, in the shared callout strip --------------------------
  \draw[figslate!45, line width=0.7pt, rounded corners=3pt, fill=figslate!9]
    (9.85,0.75) rectangle (15.75,3.75);
  \node[font=\footnotesize, anchor=center, align=left] at (12.80,2.25)
    {Shrinking the split raises sense\\
     sensitivity and cuts bandwidth\\
     together, and it is the same path\\
     by which vibration at $f_d$ reaches\\
     the sense channel ($g$-sensitivity).};
"""

PANEL_C = (PANEL_C
           .replace("@CX0L@", f"{CX0 + 0.10:.3f}")
           .replace("@CX0@", f"{CX0:.3f}")
           .replace("@DRIVE@", DRIVE_PATH)
           .replace("@SENSE@", SENSE_PATH)
           .replace("@XFDL@", f"{X_FD - 0.12:.3f}")
           .replace("@XFSL@", f"{X_FS + 0.38:.3f}")
           .replace("@XFDB@", f"{X_FD - 1.02:.3f}")
           .replace("@XFDC@", f"{X_FD - 0.16:.3f}")
           .replace("@XFD@", f"{X_FD:.3f}")
           .replace("@XFS@", f"{X_FS:.3f}")
           .replace("@XMID@", f"{0.5 * (X_FD + X_FS):.3f}"))

PANEL_A = r"""
\begin{scope}[bookiso]
  % ===== die frame: OPEN outline parallelogram at z=0 (not a filled plane, so
  %       the vertical rate axis descends through open space -- no slicing) =====
  \draw[figink, line width=0.8pt, line join=round]
    (-2.25,-1.75,0.05) -- (2.25,-1.75,0.05) -- (2.25,1.75,0.05)
    -- (-2.25,1.75,0.05) -- cycle;

  % ===== RATE axis: vertical (+z, down) through the mass; drawn BEHIND the
  %       mass so the mass occludes it where it passes through (natural).
  %       Ends just past the frame's front edge so the lower label band stays
  %       clear (no arrow slicing the a_cor / takeaway text). =================
  \draw[figteal, line width=1.3pt, -{Latex[length=2.8mm,width=2.1mm]}]
    (0,0,-2.25) -- (0,0,1.28);
  % right-hand curl (+x -> +y, positive sense about +z), TEAL to match the rate
  % axis, ringing the axis top in clear air above everything
  \draw[figteal, line width=1.1pt, -{Latex[length=2.4mm,width=1.8mm]}] @CURL@;

  % ===== drive springs + anchors (in-plane, along x) ========================
  \draw[figslate, line width=0.9pt] @SPRINGL@;
  \draw[figslate, line width=0.9pt] @SPRINGR@;
  \isoslab{-2.28}{-0.26}{-0.24}{0.26}{0.52}{0.24}{figgray!22}{figgray!34}
  \isoslab{2.02}{-0.26}{-0.24}{0.26}{0.52}{0.24}{figgray!22}{figgray!34}

  % ===== sense combs on the +/-y faces ======================================
@COMBS@

  % ===== proof mass (occludes the rate axis + spring roots behind it) ========
  \isoslab{-0.62}{-0.62}{-0.34}{1.24}{1.24}{0.34}{figslate!20}{figslate!34}

  % ===== the two in-plane oscillation DOF of the mass, on its top face =======
  % DRIVE (amber, along x): the mass is driven to vibrate here, velocity v
  \draw[figamber, line width=1.5pt, {Latex[length=2.6mm,width=2.0mm]}-{Latex[length=2.6mm,width=2.0mm]}]
    (-1.15,0,-0.42) -- (1.15,0,-0.42);
  % CORIOLIS (coral, along y): the response deflection along the sense axis
  \draw[figcoral, line width=1.5pt, {Latex[length=2.6mm,width=2.0mm]}-{Latex[length=2.6mm,width=2.0mm]}]
    (0,-1.05,-0.42) -- (0,1.05,-0.42);

  % LAYOUT: die occupies screen x[-3.41,3.41], y[-1.72,1.63].
  % The callout bands are TOP (y>=1.9: rate, drive) and BOTTOM (y<=-1.9:
  % springs, Coriolis). Nothing sits in a right-hand column any more: that
  % column cost ~4 cm of canvas width, and canvas width is what sets the
  % printed type size of every label in this figure (imu-mems approved the
  % move, 2026-09-19).
  % All callouts are outside the die: leaders terminate at named geometry,
  % never erase or mask it. Their gray stroke differs from physical arrows.
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
    \node[figteal, font=\footnotesize\bfseries, anchor=south, align=center]
      at (0,3.62) {rotation rate $\bm{\omega}$\\(RATE axis $z$, normal to die)};
    \node[figamber, font=\footnotesize\bfseries, anchor=south, align=center]
      at (0.92,2.86) {drive vibration velocity $\bm{v}\parallel x$};
    % NO LEADER: it crossed the die plane's back edge unbroken, and the label
    % is already colour-keyed to the amber arrow it names (viz-review
    % 2026-09-19). A leader that only repeats what colour already says is
    % ink that can only cost something.
    \node[figslate, font=\footnotesize, anchor=north, align=center]
      at (-1.85,-2.10) {drive springs\\+ anchors};
    \draw[figgray, thin] (-1.85,-2.00) -- (-2.10,-1.55) -- (-1.863,-1.146);
    \draw[figgray, thin] (-1.762,-0.973) -- (-1.62,-0.73);
    \node[figcoral, font=\footnotesize\bfseries, anchor=north west, align=left]
      at (0.45,-2.02) {$\bm{a}_{\mathrm{cor}}=-2\,\bm{\omega}\times\bm{v}$};
    \node[figteal, font=\footnotesize, anchor=north west, align=left]
      at (0.45,-2.42) {Coriolis $\parallel$ sense axis $y$\\sense combs read deflection};
    \draw[figgray, thin] (0.92,-1.92) -- (1.38,-1.10) -- (1.337,-0.983);
    \draw[figgray, thin] (1.267,-0.795) -- (0.966,0.021);
  \end{scope}
\end{scope}
"""

# ======================== GEOMETRY GUARD (mechanical) ========================
# Requested as CODE rather than a sidecar sentence (imu-mems, 2026-09-19),
# after the sibling accelerometer figure shipped a flexure that stopped short
# of its own proof mass. Here there are eight suspension arms instead of two,
# and every one of them has to run EXACTLY anchor-face to mass-face: an arm
# that floats at either end draws a mass that is not actually sprung.
#
# The contract in words:
#   panel (a): each isometric drive spring starts on a mass face and ends on
#              an anchor face, in world x;
#   panel (b): each of the eight arms spans exactly anchor-face to mass-face,
#              along x for the drive pair and along y for the sense pair.
# Coordinates are read back out of the DRAWN geometry, so the guard tests the
# picture rather than the constants it was built from.


def _iso_x_faces(slab):
    ox, _oy, _oz, dx = slab[0], slab[1], slab[2], slab[3]
    return (ox, ox + dx)


def _spring_path_ends(path):
    pts = re.findall(r"\((-?\d*\.?\d+),(-?\d*\.?\d+),(-?\d*\.?\d+)\)", path)
    return tuple(float(v) for v in pts[0]), tuple(float(v) for v in pts[-1])


def _assert_arms_reach_the_mass():
    # --- panel (a): the two isometric drive springs -------------------------
    slabs = mech_check.kit_calls(PANEL_A, "isoslab", n=6)
    assert len(slabs) == 3, (
        "panel (a): expected one proof mass and two anchors, found %d slabs"
        % len(slabs))
    mass = max(slabs, key=lambda sl: sl[3])
    anchors = [sl for sl in slabs if sl is not mass]
    mass_x = _iso_x_faces(mass)
    anchor_x = [f for a in anchors for f in _iso_x_faces(a)]
    for name, path in (("left", SPRING_L), ("right", SPRING_R)):
        a, b = _spring_path_ends(path)
        what = "panel (a) %s drive spring" % name
        assert any(abs(a[0] - f) <= mech_check.TOL_CM for f in mass_x), (
            "%s starts at world x=%.3f, which is not a mass face %s"
            % (what, a[0], mass_x))
        assert any(abs(b[0] - f) <= mech_check.TOL_CM for f in anchor_x), (
            "%s ends at world x=%.3f, which is not an anchor face %s"
            % (what, b[0], anchor_x))

    # --- panel (b): the eight lumped arms -----------------------------------
    mass_b = mech_check.massblock_faces(PANEL_B)
    assert len(mass_b) == 1, "panel (b): expected exactly one proof mass block"
    walls = [mech_check.bar_face(*w) for w in mech_check.kit_calls(PANEL_B, "kitwall")]
    assert len(walls) == 4, (
        "panel (b): expected four anchors, one per suspension arm pair, "
        "found %d" % len(walls))
    parts = ([("spring", c) for c in mech_check.kit_calls(PANEL_B, "kitspring")]
             + [("dashpot", c) for c in mech_check.kit_calls(PANEL_B, "kitdashpot")])
    assert len(parts) == 8, (
        "panel (b) is the TWO-MODE case: expected a spring and a dashpot on "
        "BOTH sides of BOTH axes, i.e. eight arms, found %d" % len(parts))
    for kind, (cx, cy, length, rot) in parts:
        a, b = mech_check.kit_span(cx, cy, length, rot)
        axis = "x" if round(rot) % 180 == 0 else "y"
        what = "panel (b) %s at (%.2f,%.2f)" % (kind, cx, cy)
        # either end may be the anchored one; both orders are legitimate
        # because the arms mirror about the mass.
        try:
            mech_check.assert_endpoint_on_face(a, walls, axis, what)
            mech_check.assert_endpoint_on_face(b, mass_b, axis, what)
        except AssertionError:
            mech_check.assert_endpoint_on_face(b, walls, axis, what)
            mech_check.assert_endpoint_on_face(a, mass_b, axis, what)


_assert_arms_reach_the_mass()


PANEL_A = (PANEL_A.replace("@SPRINGL@", SPRING_L)
                  .replace("@SPRINGR@", SPRING_R)
                  .replace("@CURL@", CURL)
                  .replace("@COMBS@", COMBS))

# ============================== COMPOSITION =================================
# Row 1: (a) the isometric device, (b) the lumped two-mode model beside it.
# Row 2: (c) the two modes in frequency, run wide under both.
BODY = r"""
\begin{tikzpicture}[x=1cm, y=1cm]
  \begin{scope}[shift={(0,0)}]
@PANEL_A@
    \node[font=\small\bfseries, anchor=west] at (-3.55,3.90) {(a)};
  \end{scope}

  \begin{scope}[shift={(7.15,-3.05)}]
@PANEL_B@
    \node[font=\small\bfseries, anchor=west] at (-2.45,7.10) {(b)};
  \end{scope}

  \begin{scope}[shift={(-3.10,-9.95)}]
@PANEL_C@
    \node[font=\small\bfseries, anchor=west] at (-0.55,4.65) {(c)};
  \end{scope}
\end{tikzpicture}
"""

BODY = (BODY.replace("@PANEL_A@", PANEL_A)
            .replace("@PANEL_B@", PANEL_B)
            .replace("@PANEL_C@", PANEL_C))

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ schematic, no numeric data and no numbers drawn. "
                "(a) ISOMETRIC DEVICE, unchanged: proof mass driven along drive axis "
                "x (velocity v), rotation rate omega about rate axis z (normal to "
                "die), Coriolis response a_cor=-2 omega x v along the orthogonal "
                "sense axis y read by sense combs. Right-handed kit frame (x cross "
                "y = z), so z cross x = y and a_cor along -/+y hold by construction. "
                "(b) TWO-MODE LUMPED MODEL (added 2026-09-19): ONE proof mass "
                "carrying TWO orthogonal suspensions -- drive (k_d, b_d) along x and "
                "sense (k_s, b_s) along y, each a spring+damper pair on BOTH sides, "
                "anchored to the hatched die frame. Drawn from the SAME "
                "lumped-mechanical vocabulary in illustration_kit.tex that "
                "01_accel_proofmass.py panel (b) uses ONCE: an accelerometer is the "
                "one-mode case of this picture, a rate gyro the two-mode case, and "
                "the correspondence is structural (shared macros) rather than a "
                "resemblance. Geometry contract: every suspension arm runs exactly "
                "from its anchor to the mass face, nothing floats. LABEL RULE "
                "(imu-mems 2026-09-19): each descriptive line sits BESIDE THE ARM "
                "IT NAMES -- the drive arms run left/right and the sense arms "
                "top/bottom, so the drive line is out at the left arm and the sense "
                "line keeps the top edge; a line on the top edge reading 'drive "
                "suspension' was sitting directly above the SENSE spring. The "
                "double-headed v arrow is KEPT: it asserts the sense AXIS, not a "
                "sign (imu-mems). (c) THE TWO MODES "
                "IN FREQUENCY (added 2026-09-19): drive response peaked at f_d, "
                "sense at f_s, with the split marked below the axis. SCHEMATIC of "
                "the canonical second-order magnitude 1/sqrt((1-(f/f_c)^2)^2 + "
                "(f/(f_c Q))^2) on an UNLABELLED axis at drawing-only Q values "
                "(drive 9, sense 7) and a drawing-only split f_s/f_d = 1.17, chosen "
                "so both peaks and the gap are legible. Asserts the SHAPE of a "
                "textbook relation and the ORDERING of the two modes, not a "
                "measurement of any part: there are no tick values to read off and "
                "no number appears in the panel. Asserts device physics, the axis "
                "convention and the one-mode/two-mode correspondence with the "
                "accelerometer figure -> needs imu-mems (Ivy) sign-off.",
    },
    seed=None,
    params={"axes_shown": "drive(x)/sense(y)/rate(z)",
            "panels": "a=isometric device, b=two-mode lumped model, c=mode split",
            "Q_drawing_only": {"drive": QD_DRAW, "sense": QS_DRAW},
            "mode_split_drawing_only_fs_over_fd": FS / FD,
            "layout": "(a) and (b) share row 1, (c) runs under both with its "
                      "takeaway strip beside the axes. Panel (a)'s callouts were moved "
                      "out of a right-hand column into the top and bottom bands "
                      "(imu-mems approved 2026-09-19) because that column cost about "
                      "4 cm of canvas width, and canvas width divided into the include "
                      "width is what sets the printed type size of every label here. "
                      "VIZ-REVIEW FIXES 2026-09-19: the drive-velocity leader in (a) "
                      "is REMOVED (it crossed the die plane's back edge unbroken and "
                      "only repeated what the amber colour key already says); the "
                      "a_cor leader and the springs/anchors leader now BREAK at the "
                      "die plane's near edges, crossings solved analytically at "
                      "(1.302,-0.889) and (-1.813,-1.060) -- the physical edge stays "
                      "whole and the annotation ducks under it; and (b)'s out-of-page "
                      "note sheds its parentheses and drops, buying 0.31 cm of "
                      "clearance from the sense spring coil where dropping alone "
                      "could only buy 0.6 pt (a text line is 0.34 cm, the coil's "
                      "straight end-stub only 0.26 cm). GEOMETRY GUARD "
                      "(imu-mems, 2026-09-19): every suspension endpoint is "
                      "ASSERTED IN CODE, not described here -- panel (a)'s two "
                      "isometric drive springs must start on a mass face and end "
                      "on an anchor face, and each of panel (b)'s EIGHT arms must "
                      "span exactly anchor-face to mass-face, along x for the "
                      "drive pair and along y for the sense pair. Coordinates are "
                      "read back out of the drawn geometry, so the check tests the "
                      "picture rather than the constants it was built from.",
            "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
