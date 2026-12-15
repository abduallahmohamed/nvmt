r"""Figure: MEMS capacitive accelerometer (fig:accel-proofmass) -- structure,
lumped second-order model, and frequency response.

TikZ diagram, not a data plot -- there is nothing to cache (no simulation
origin), but the figure still gets a `.prov.json` sidecar per the mandatory
figure-provenance ruling: for a diagram the "source" is its own TikZ code in
this script + the shared `book/figures/tikzstyle.tex` theme and
`book/figures/illustration_kit.tex` component kit (see
`agent-system/memory/_shared.md` 2026-07-05).

Three panels (panels b and c added 2026-09-19 to Ivy's spec; they sign off).

(a) STRUCTURE, unchanged: a spring-tethered central proof mass, two folded-beam
    flexures anchoring it to the fixed die, interdigitated comb-finger
    differential capacitors, an applied acceleration `a` with the proof mass
    lagging the OTHER way, and a free-body inset balancing spring force against
    the inertial reaction (`k x = m a`).

(b) LUMPED MODEL: the same device as one mass, one spring, one damper against a
    hatched case. This is the ONE-MODE case of the vocabulary that
    `01_gyro_coriolis.py` panel (b) uses twice for its two modes -- both panels
    draw their parts from `illustration_kit.tex`'s `\kitwall` / `\kitspring` /
    `\kitdashpot` / `kitmassblock` so the accelerometer and the gyroscope are
    visibly the same picture at different mode counts.

(c) FREQUENCY RESPONSE: |x/a| against frequency -- flat at 1/w0^2 well below
    f0, peaked by Q at the mechanical resonance, rolling off above it. The part
    is a linear accelerometer only in the flat region.

NO NUMBERS ANYWHERE IN (b) OR (c), per the spec: every quantity is a symbol.
The panel (c) curve is the canonical second-order magnitude
|x/a| = 1 / sqrt((w0^2 - w^2)^2 + (w w0 / Q)^2), drawn SCHEMATICALLY on
unlabelled log axes at a drawing-only Q chosen so the peak is legible. It
asserts the SHAPE of a textbook relation, not a measurement of any part, and
carries no numeric claim -- there are no tick values to read off. This is
disclosed in the sidecar; see `data_source.note`.

Run:  python3 figures/01_accel_proofmass.py
"""
import math

import mech_check
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_accel_proofmass"

# --- panel (c): the canonical second-order magnitude, as a TikZ path ---------
# Drawing-only constants. Q sets how tall the resonant peak is drawn; the axes
# carry NO numbers, so these choose a legible shape and claim nothing.
Q_DRAW = 2.5           # peak is Q x the flat level -- legible without dominating
R_LO, R_HI = 0.10, 4.0  # frequency range drawn, in units of f0
X0, XW = 0.60, 5.40    # panel-x of r=R_LO, and the width of the frequency axis
Y_FLAT, K_DEC = 2.60, 2.00  # panel-y of the flat level; cm per decade of |x/a|


def mag(r, q=Q_DRAW):
    """|x/a| normalised so the low-frequency asymptote is 1 (i.e. |x/a| w0^2)."""
    return 1.0 / math.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2)


def px(r):
    lo, hi = math.log10(R_LO), math.log10(R_HI)
    return X0 + (math.log10(r) - lo) / (hi - lo) * XW


def py(r, q=Q_DRAW):
    return Y_FLAT + math.log10(mag(r, q)) * K_DEC


def response_path(q=Q_DRAW, n=240):
    lo, hi = math.log10(R_LO), math.log10(R_HI)
    pts = []
    for i in range(n + 1):
        r = 10 ** (lo + (hi - lo) * i / n)
        pts.append(f"({px(r):.3f},{py(r, q):.3f})")
    return " -- ".join(pts)


X_F0 = px(1.0)                 # the resonance, in panel-x
Y_PEAK = py(1.0)               # top of the peak
X_BW = px(0.30)                # right edge of the "usable" flat region as drawn
# The Q dimension stands where the response has fallen clear of the flat level
# (the curve returns through 1/w0^2 at r=1.36, i.e. panel-x 4.42), so the arrow
# measures flat-level-to-peak without crossing the curve it is measuring.
X_Q = px(1.82)
CURVE = response_path()


# ============================== PANEL (a) ===================================
# UNCHANGED from the original single-panel figure, wrapped in a shift scope.
PANEL_A = r"""
  % Single sensitive axis (horizontal). KEY physics this figure must show:
  % the frame accelerates one way, the proof mass LAGS the OTHER way (inertia),
  % so one differential capacitor gap closes while the other opens.

  % ---- fixed die / anchors: solid tinted blocks with a soft depth gradient
  %      (replaces the old mechanical hatching; "fixed die" label carries the
  %      anchored meaning) ----
  \shade[left color=figgray!24, right color=figgray!9, rounded corners=2pt]
    (-5.2,-1.5) rectangle (-3.9,1.5);
  \draw[figgray!55, line width=0.7pt, rounded corners=2pt] (-5.2,-1.5) rectangle (-3.9,1.5);
  \shade[left color=figgray!9, right color=figgray!24, rounded corners=2pt]
    (3.9,-1.5) rectangle (5.2,1.5);
  \draw[figgray!55, line width=0.7pt, rounded corners=2pt] (3.9,-1.5) rectangle (5.2,1.5);
  \node[booklabel, above] at (-4.55,1.75) {fixed die};
  \node[booklabel, above] at (4.55,1.75) {fixed die};

  % ---- folded-beam flexures (springs), top and bottom ----
  \draw[bookblue, thick] (-3.9,1.1) -- (-3.4,1.1) -- (-3.4,1.4) -- (-2.9,1.4)
        -- (-2.9,0.8) -- (-2.4,0.8) -- (-2.4,1.1) -- (-1.95,1.1);
  % terminal run reaches the MASS FACE (0.65), ending 0.20 inside it, which is
  % the same overlap the left flexure uses. Before this it stopped at 1.95 and
  % the proof mass read as sprung on one side only.
  \draw[bookblue, thick] (3.9,-1.1) -- (3.4,-1.1) -- (3.4,-1.4) -- (2.9,-1.4)
        -- (2.9,-0.8) -- (2.4,-0.8) -- (2.4,-1.1) -- (0.45,-1.1);
  \node[booklabel, bookblue, anchor=south] at (-2.2,1.6) {flexure (spring $k$)};

  % ---- rest position (dashed reference outline, centred) ----
  \draw[bookgray, dashed] (-1.4,-1.25) rectangle (1.4,1.25);
  \node[bookgray, font=\footnotesize, anchor=south] at (1.05,1.3) {rest};

  % ---- proof mass, DISPLACED LEFT (it lags the rightward frame accel) ----
  \draw[bookmass] (-2.15,-1.25) rectangle (0.65,1.25);
  \node[font=\small, align=center] at (-0.75,0.55) {proof\\ mass $m$};

  % ---- interdigitated sense fingers (fixed=black from die, moving=orange from
  %      mass), alternating y so they interleave. Mass shifted LEFT => left
  %      fingers overlap tightly (C1 up), right fingers pull apart (C2 down). --
  \foreach \y in {0.6,0.0,-0.6}{ \draw[thick] (-3.9,\y) -- (-2.7,\y); }     % L fixed
  \foreach \y in {0.3,-0.3}{ \draw[bookorange, thick] (-2.15,\y) -- (-3.35,\y); } % L moving
  \foreach \y in {0.6,0.0,-0.6}{ \draw[thick] (3.9,\y) -- (2.7,\y); }       % R fixed
  \foreach \y in {0.3,-0.3}{ \draw[bookorange, thick] (0.65,\y) -- (1.85,\y); }   % R moving

  % gap indicators (double arrows below the combs) + differential labels
  \draw[{Latex}-{Latex}, bookgreen, thick] (-2.7,-1.05) -- (-2.15,-1.05);
  \node[booklabel, bookgreen, align=center, anchor=north] at (-2.9,-1.2)
        {gap closes\\ $C_1\!\uparrow$};
  \draw[{Latex}-{Latex}, bookred, thick] (0.65,-1.72) -- (2.7,-1.72);
  \node[booklabel, bookred, align=center, anchor=north] at (1.7,-1.86)
        {gap opens: $C_2\!\downarrow$};

  % ---- the two OPPOSITE arrows: frame accel (right) vs mass lag (left) ----
  \draw[bookline, bookred, ultra thick] (-0.2,2.35) -- (2.1,2.35);
  \node[bookred, right, font=\small\bfseries] at (2.15,2.35) {frame accelerates $\bm a$};
  \draw[bookline, bookorange, ultra thick] (-0.4,-2.15) -- (-2.7,-2.15);
  \node[bookorange, left, font=\small\bfseries] at (-2.75,-2.15)
        {proof mass lags $x$};
  % clarifier grouped directly UNDER its arrow (not floating off to the right)
  \node[booklabel, align=center, font=\footnotesize] at (-1.55,-2.6)
        {opposite to $\bm a$ (inertia)};

  % ---- differential readout (overall takeaway, as a centered footer) ----
  \node[booklabel, align=center, font=\footnotesize] at (0.0,-3.15)
        {differential readout $\Delta C = C_1 - C_2 \propto x \propto$ specific force $f$};

  % ---- free-body inset: spring force (toward rest, right) balances the
  %      inertial reaction (opposite a, left) ----
  \begin{scope}[shift={(7.9,0.35)}]
    \fill[figgray!7, rounded corners=3pt] (-1.85,-1.35) rectangle (1.85,1.5);
    \draw[figgray!42, line width=0.5pt, rounded corners=3pt] (-1.85,-1.35) rectangle (1.85,1.5);
    \node[booklabel, anchor=north] at (0.0,1.32) {free body (steady state)};
    \fill[bookmass] (-0.28,-0.15) rectangle (0.28,0.55);
    \draw[bookline, bookblue, thick] (0.28,0.2) -- (1.15,0.2);
    \node[bookblue, font=\footnotesize, anchor=west] at (1.2,0.2) {$kx$};
    \draw[bookline, bookorange, thick] (-0.28,0.2) -- (-1.15,0.2);
    \node[bookorange, font=\footnotesize, anchor=east] at (-1.2,0.2) {$ma$};
    \node[font=\small] at (0.0,-0.5) {$k x = m a$};
    \node[booklabel, align=center, anchor=north] at (0.0,-0.78)
        {spring vs.\ inertial reaction};
  \end{scope}
"""

# ============================== PANEL (b) ===================================
# The lumped one-mode model. Local origin at the bottom-left of the callout
# strip; the case sits above it. Shares its parts with the gyro's panel (b).
PANEL_B = r"""
  % ---- the case / die frame: the rigid thing that ACCELERATES ----
  \draw[figgray!55, line width=0.8pt, rounded corners=2.5pt, fill=figgray!5]
    (0.30,1.60) rectangle (7.90,5.60);
  \node[kitmechlabel, figgray, anchor=west] at (0.50,5.26) {case / die frame};

  % ---- ground: the case is the reference the suspension pushes against ----
  \kitwall{0.78}{3.60}{2.60}{-90}

  % ---- the ONE mode: stiffness over dissipation, on the sensitive axis ----
  \kitspring{2.36}{4.45}{3.17}{0}
  \kitdashpot{2.36}{2.75}{3.17}{0}
  \node[kitmechlabel, figslate, anchor=north] at (2.36,4.06)
    {flexure stiffness $k$};
  \node[kitmechlabel, figteal, anchor=north] at (2.36,2.34)
    {damping $b$ (squeeze-film)};

  % ---- the proof mass ----
  \node[kitmassblock, minimum width=23mm, minimum height=26mm]
    at (5.10,3.60) {proof mass\\$m$};

  % ---- the opposite-sense pair, kept from panel (a) ----
  % frame accelerates (coral, OUTSIDE the case, pointing one way) ...
  \draw[figcoral, line width=1.5pt, -{Latex[length=2.6mm,width=2.0mm]}]
    (1.20,6.02) -- (3.30,6.02);
  \node[figcoral, font=\footnotesize\bfseries, anchor=west] at (3.44,6.02)
    {frame accelerates $\bm a$};
  % ... the mass lags the OTHER way (amber, at the mass)
  \draw[figamber, line width=1.5pt, -{Latex[length=2.6mm,width=2.0mm]}]
    (6.05,5.12) -- (4.45,5.12);
  \node[figambertext, font=\footnotesize\bfseries, anchor=south] at (5.25,5.24)
    {mass lags $x$};

  % ---- the sensitive axis ----
  \draw[figink, line width=0.9pt,
        {Latex[length=2.2mm,width=1.7mm]}-{Latex[length=2.2mm,width=1.7mm]}]
    (2.60,1.14) -- (6.40,1.14);
  \node[kitmechlabel, figgray, anchor=north] at (4.50,1.02) {sensitive axis};

  % ---- THE takeaway of the panel, in the shared callout strip ----
  \draw[figslate!45, line width=0.7pt, rounded corners=3pt, fill=figslate!9]
    (0.00,-1.17) rectangle (8.20,-0.15);
  \node[font=\small, anchor=center] at (4.10,-0.66)
    {$k\,x = m\,a$, \; so \; $x = a/\omega_0^{2}$ \; with \; $\omega_0=\sqrt{k/m}$};
"""

# ============================== PANEL (c) ===================================
PANEL_C = r"""
  % ---- the flat region: where the part is a linear accelerometer -----------
  \fill[figslate!11] (@X0@,0.00) rectangle (@XBW@,4.20);
  \node[kitmechlabel, figslate, anchor=center, align=center] at (@XBWM@,1.30)
    {usable\\bandwidth};

  % ---- axes (two spines only) ---------------------------------------------
  \draw[figink, line width=0.8pt, -{Latex[length=2.0mm,width=1.6mm]}]
    (@X0@,0.00) -- (6.40,0.00);
  \draw[figink, line width=0.8pt, -{Latex[length=2.0mm,width=1.6mm]}]
    (@X0@,0.00) -- (@X0@,5.15);
  \node[kitmechlabel, figink, anchor=north east] at (6.40,-0.16) {frequency};
  \node[kitmechlabel, figink, anchor=west] at (@X0L@,5.12) {$|x/a|$};

  % ---- the flat asymptote + the resonance, as scaffold ---------------------
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@X0@,@YFLAT@) -- (@XF0@,@YFLAT@);
  % the same level again out where the Q dimension stands, drawn as a separate
  % segment so the reference never crosses the response curve
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@XQA@,@YFLAT@) -- (@XQB@,@YFLAT@);
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@XF0@,@YPEAK@) -- (@XQB@,@YPEAK@);
  \node[kitmechlabel, figgray, anchor=north west] at (@X0T@,@YFLATB@)
    {$1/\omega_0^{2}$};
  \draw[figgray!70, line width=0.6pt, dash pattern=on 1.6pt off 1.4pt]
    (@XF0@,0.00) -- (@XF0@,@YPEAKT@);

  % ---- the response itself: the hero ---------------------------------------
  \draw[figslate, line width=1.6pt, line join=round] @CURVE@;

  % ---- Q: how far the peak stands above the flat level ---------------------
  \draw[figamber, line width=1.0pt,
        {Latex[length=1.9mm,width=1.5mm]}-{Latex[length=1.9mm,width=1.5mm]}]
    (@XQ@,@YFLAT@) -- (@XQ@,@YPEAK@);
  \node[figambertext, font=\footnotesize\bfseries, anchor=west]
    at (@XQL@,@YQMID@) {$Q$};

  % ---- the resonance, named on the frequency axis --------------------------
  \node[kitmechlabel, figgray, anchor=north] at (@XF0@,-0.16) {$f_0$};
  % named where there is room, with a leader to the peak it names
  \node[kitmechlabel, figgray, anchor=east, align=right] at (6.40,4.16)
    {mechanical resonance\\$f_0=\omega_0/2\pi$};
  \draw[figgray, line width=0.6pt] (4.62,3.86) to[out=200,in=55] (@XPKL@,@YPKL@);

  % ---- THE takeaway, in the shared callout strip ---------------------------
  \draw[figslate!45, line width=0.7pt, rounded corners=3pt, fill=figslate!9]
    (0.00,-1.72) rectangle (6.90,-0.70);
  \node[font=\footnotesize, anchor=center, align=center] at (3.45,-1.21)
    {damping $b$ sets the peak height; the reading\\
     is proportional to acceleration only in the flat region};
"""

PANEL_C = (PANEL_C
           .replace("@X0@", f"{X0:.3f}")
           .replace("@X0L@", f"{X0 + 0.10:.3f}")
           .replace("@X0T@", f"{X0 + 0.14:.3f}")
           .replace("@XBWM@", f"{0.5 * (X0 + X_BW):.3f}")
           .replace("@XBW@", f"{X_BW:.3f}")
           .replace("@XF0@", f"{X_F0:.3f}")
           .replace("@XPKL@", f"{X_F0 + 0.14:.3f}")
           .replace("@YPKL@", f"{Y_PEAK + 0.10:.3f}")
           .replace("@XQA@", f"{X_Q - 0.42:.3f}")
           .replace("@XQB@", f"{X_Q + 0.45:.3f}")
           .replace("@XQL@", f"{X_Q + 0.14:.3f}")
           .replace("@XQ@", f"{X_Q:.3f}")
           .replace("@YQMID@", f"{0.5 * (Y_FLAT + Y_PEAK):.3f}")
           .replace("@YFLATB@", f"{Y_FLAT - 0.06:.3f}")
           .replace("@YFLAT@", f"{Y_FLAT:.3f}")
           .replace("@YPEAKT@", f"{Y_PEAK + 0.45:.3f}")
           .replace("@YPEAK@", f"{Y_PEAK:.3f}")
           .replace("@CURVE@", CURVE))

# ======================== GEOMETRY GUARD (mechanical) ========================
# imu-mems asked for this as CODE rather than a sentence in the sidecar
# (2026-09-19), and the request is well aimed: the defect it catches shipped,
# was invisible to the script, and was found by eye at a review gate.
#
# The mass in panel (a) is drawn DISPLACED, so the two folded-beam flexures are
# not mirror images of each other even though both paths were written as if
# they were. The right one stopped 1.30 units short of the displaced face and
# the figure said the proof mass was sprung on one side only. Run against that
# state, `assert_inside` below fails on the first check: the endpoint (1.95,
# -1.10) is not on a mass whose right face is at 0.65.
#
# The contract in words, so a future editor can read it without the code:
#   panel (a): each flexure's terminal point lies ON the proof mass and
#              FLEXURE_OVERLAP_CM inside the nearest vertical face;
#   panel (b): each suspension arm spans exactly anchor-face to mass-face.
# Coordinates are read back OUT OF THE DRAWN TIKZ, so the guard tests the
# picture rather than the constants the picture was built from.
FLEXURE_OVERLAP_CM = 0.20


def _assert_flexures_reach_the_mass():
    mass_a = mech_check.rect_faces(PANEL_A, "bookmass")
    assert len(mass_a) == 1, "panel (a): expected exactly one proof mass body"
    flexures = mech_check.path_ends(PANEL_A, "bookblue, thick")
    assert len(flexures) == 2, (
        "panel (a): expected two folded-beam flexures, found %d" % len(flexures))
    for i, (_start, end) in enumerate(flexures):
        what = "panel (a) flexure %d" % (i + 1)
        mech_check.assert_inside(end, mass_a, what)
        inward = min(abs(end[0] - face) for face in mass_a[0]["x"])
        assert abs(inward - FLEXURE_OVERLAP_CM) <= mech_check.TOL_CM, (
            "%s ends %.3f cm from the nearest mass face; this drawing's "
            "contract is %.2f cm INSIDE it, the same overlap on both sides."
            % (what, inward, FLEXURE_OVERLAP_CM))

    mass_b = mech_check.massblock_faces(PANEL_B)
    assert len(mass_b) == 1, "panel (b): expected exactly one proof mass block"
    walls = [mech_check.bar_face(*w) for w in mech_check.kit_calls(PANEL_B, "kitwall")]
    assert walls, "panel (b): expected at least one anchor"
    parts = ([("spring", c) for c in mech_check.kit_calls(PANEL_B, "kitspring")]
             + [("dashpot", c) for c in mech_check.kit_calls(PANEL_B, "kitdashpot")])
    assert len(parts) == 2, (
        "panel (b) is the ONE-MODE case: expected one spring and one dashpot, "
        "found %d parts" % len(parts))
    for kind, (cx, cy, length, rot) in parts:
        a, b = mech_check.kit_span(cx, cy, length, rot)
        axis = "x" if round(rot) % 180 == 0 else "y"
        what = "panel (b) %s" % kind
        mech_check.assert_endpoint_on_face(a, walls, axis, what + " (anchor end)")
        mech_check.assert_endpoint_on_face(b, mass_b, axis, what + " (mass end)")


_assert_flexures_reach_the_mass()


# ============================== COMPOSITION =================================
# (a) spans the full width on top; (b) and (c) share the row below it, with
# their callout strips aligned on one baseline so the row reads as a pair.
BODY = r"""
\begin{tikzpicture}[x=1cm, y=1cm]
  \begin{scope}[shift={(0,0)}]
@PANEL_A@
    \node[font=\small\bfseries, anchor=west] at (-5.40,2.70) {(a)};
  \end{scope}

  \begin{scope}[shift={(-5.70,-10.85)}]
@PANEL_B@
    \node[font=\small\bfseries, anchor=west] at (0.00,6.60) {(b)};
  \end{scope}

  \begin{scope}[shift={(3.55,-10.30)}]
@PANEL_C@
    \node[font=\small\bfseries, anchor=west] at (0.00,6.10) {(c)};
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
                "(a) capacitive structure (unchanged). (b) lumped one-mode model "
                "(mass/spring/damper against a hatched case) drawn from the shared "
                "lumped-mechanical vocabulary in illustration_kit.tex, which "
                "01_gyro_coriolis.py panel (b) uses TWICE for its two modes -- the "
                "accelerometer is the one-mode case of the same picture. (c) the "
                "frequency response |x/a| vs f: SCHEMATIC of the canonical "
                "second-order magnitude 1/sqrt((w0^2-w^2)^2 + (w w0/Q)^2) on "
                "UNLABELLED log axes at a drawing-only Q=2.5 chosen for a legible "
                "peak. It asserts the SHAPE of a textbook relation, not a "
                "measurement of any part; there are no tick values to read off and "
                "no number appears in the panel. Asserts device physics and the "
                "one-mode/two-mode correspondence with the gyro figure -> needs "
                "imu-mems (Ivy) sign-off. GEOMETRY GUARD (imu-mems, 2026-09-19): "
                "the flexure/suspension endpoints are ASSERTED IN CODE, not "
                "described here -- panel (a)'s flexures must end ON the proof mass "
                "%.2f cm inside the nearest face, and panel (b)'s arms must span "
                "exactly anchor-face to mass-face. The coordinates are read back "
                "out of the drawn TikZ, so the check tests the picture rather than "
                "the constants it was built from, and it fires on the historical "
                "defect (right flexure ending at x=1.95 against a mass face at "
                "0.65) rather than merely describing it."
                % FLEXURE_OVERLAP_CM,
    },
    seed=None,
    params={"axes_shown": 1, "panels": "a=structure, b=lumped model, c=response",
            "Q_drawing_only": Q_DRAW,
            "freq_range_in_f0": [R_LO, R_HI],
            "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
