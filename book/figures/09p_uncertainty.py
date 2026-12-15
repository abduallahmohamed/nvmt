"""Figure: the past is a line, the future is a cone (fig:mp-uncertainty),
sec:mp-contract of the motion-prediction chapter.

Concept figure, TWO PANELS, no cache and no measured data.

  (a) plan view, no axes. One observed track (teal) arrives from the left and
      stops at "now"; ahead of it the set of reachable futures opens as a cone
      whose half-width grows as t^{3/2} (the sqrt of the q_a t^3 / 3 term of
      eq:mp-horizon-cov), so its edge curves OUTWARD rather than running
      straight. A faint straight wedge with the same mid-horizon width is drawn
      (the straight reference wedge of the first render was removed: unlabelled
      scaffold that leaders had to cross; the t^{3/2} edge reads on its own at
      this aspect). Five inputs
      each cut into the cone: a known route (keeps one lobe), a map (clips the
      cone to the corridor), place history (a shaded habitual path), a
      neighbour seen by camera or LiDAR (a notch), a message from another agent
      (a second notch with an antenna glyph).
  (b) axes. Per-axis position standard deviation against horizon, the square
      root of eq:mp-horizon-cov, for two acceleration-noise densities. Every
      plotted point is evaluated from the closed form below; nothing is drawn by
      hand. One curve starts from a perfect estimate (sigma_pp = sigma_pv =
      sigma_vv = 0); the other from a chosen non-zero posterior, and only that
      curve carries the three regimes, delimited by t_1 = sigma_pp / sigma_vv
      and t* = 3 sigma_vv^2 / q_a (eq:mp-crossover). The script ASSERTS
      t_1 < t* and the check values the chapter's request lists.

Fig VISUALIZES, it does not compute physics: the only arithmetic here is the
chapter's own printed closed form evaluated at drawing parameters, recorded in
the sidecar. Signs: Tracer (panel a), Kalman (panel b).

LAYOUT PLAN (mm; drawn at print size for width=\\linewidth = 101.6 mm)
  panel (a): x 0..100, y 0..44.
    z0 cone fill coral!8.
    z1 map: gray tint on the cone outside the corridor, corridor walls drawn
       only where they bite (x >= X_WALL), label "map" at the left end of the
       lower wall, in the empty space below the cone.
    z1 habit: sage band + dashed centreline toward the lower right.
    z1 route: slate kept lobe + solid centreline toward the upper right.
    z2 notches: white discs (cone removed) with the agent glyphs inside.
    z3 cone edge coral 1.0pt; observed track teal hero; "now" dot.
    labels: three above the cone (route, message) and two below (habit,
       neighbour) plus "map"; every one tied by a short straight gray leader
       that crosses only the cone edge. Clearances are ASSERTED below.
  panel (b): plot box x 12..97, y -46..-14. Regime bands behind, curves on
       top, direct labels at the right ends, posterior values in the empty
       upper-left of the "velocity limits" band.

Run:  python3 book/figures/09p_uncertainty.py
"""
import math

from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09p_uncertainty"


# ----------------------------------------------------------------------------
# eq:mp-horizon-cov, per axis, constant-velocity model, white-noise accel.
def var_p(t, s_pp, s_pv, s_vv, q_a):
    return s_pp**2 + 2.0 * t * s_pv + t**2 * s_vv**2 + q_a * t**3 / 3.0


def sigma_p(t, s_pp, s_pv, s_vv, q_a):
    return math.sqrt(var_p(t, s_pp, s_pv, s_vv, q_a))


# the two illustrative noise densities of the retired arithmetic box (m^2/s^3)
Q_LO, Q_HI = 0.3, 2.0
# check values from the request (sigma_pp = sigma_pv = sigma_vv = 0)
for q, expect in ((Q_LO, (0.11, 0.32, 0.89)), (Q_HI, (0.29, 0.82, 2.31))):
    got = tuple(round(sigma_p(t, 0, 0, 0, q), 2) for t in (0.5, 1.0, 2.0))
    assert got == expect, (q, got, expect)

# chosen illustrative posterior for the LOW-noise curve (sigma_pv = 0)
S_PP, S_PV, S_VV = 0.2, 0.0, 0.4          # m, m^2/s, m/s
T1 = S_PP / S_VV                          # eq. in text: t_1 = sigma_pp / sigma_vv
TSTAR = 3.0 * S_VV**2 / Q_LO              # eq:mp-crossover
assert T1 < TSTAR, (T1, TSTAR)
T_MAX = 3.0
assert TSTAR < T_MAX
# the regime boundaries really are where the leading term changes:
assert abs(S_PP**2 - (T1 * S_VV) ** 2) < 1e-12
assert abs((TSTAR * S_VV) ** 2 - Q_LO * TSTAR**3 / 3.0) < 1e-12

# ----------------------------------------------------------------------------
# panel (a) geometry (mm). Cone half-width ~ t^{3/2}, the q_a t^3/3 term.
NOW_X, CY = 24.0, 23.0
END_X, W_END = 97.0, 19.0
L = END_X - NOW_X


def s_of(x):
    return max(0.0, (x - NOW_X) / L) ** 1.5


def half_w(x):
    return W_END * s_of(x)


# straight reference wedge matched to the cone at mid-horizon
X_MID = NOW_X + 0.5 * L
WEDGE_SLOPE = half_w(X_MID) / (X_MID - NOW_X)

WALL_DY = 12.5                       # corridor half-width
# where the cone first exceeds the corridor
X_CLIP = NOW_X + L * (WALL_DY / W_END) ** (2.0 / 3.0)
X_WALL = X_CLIP - 6.0                # draw the walls only where they bite


def route_y(x):
    return CY + 5.5 * s_of(x)


S_BAND0 = 0.18                       # bands grow from nothing at this s


def _ramp(x):
    return max(0.0, (s_of(x) - S_BAND0) / (1.0 - S_BAND0))


def route_hw(x):
    return 2.4 * _ramp(x)


def habit_y(x):
    return CY - 6.2 * s_of(x)


def habit_hw(x):
    return 3.0 * _ramp(x)


NOTCH_R = 1.8


def notch_between(x, lower):
    """centre of the clear gap between the cone edge and the nearest band."""
    if lower:
        lo, hi = CY - half_w(x), habit_y(x) - habit_hw(x)
    else:
        lo, hi = route_y(x) + route_hw(x), CY + half_w(x)
    assert hi - lo > 2 * NOTCH_R + 1.2, (x, lo, hi)
    return (x, 0.5 * (lo + hi), NOTCH_R)


NEIGH = notch_between(82.0, lower=True)   # x, y, radius of the notch
MSG = notch_between(74.0, lower=False)


def check_notch(nx, ny, r, name):
    hw = half_w(nx)
    assert CY - hw + 0.4 < ny - r and ny + r < CY + hw - 0.4, f"{name} outside cone"
    assert abs(ny - route_y(nx)) > r + route_hw(nx) + 0.3, f"{name} hits route"
    assert abs(ny - habit_y(nx)) > r + habit_hw(nx) + 0.3, f"{name} hits habit"


check_notch(*NEIGH, "neighbour")
check_notch(*MSG, "message")


def curve(fn, x0, x1, n=60):
    pts = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        pts.append(f"({x:.2f},{fn(x):.2f})")
    return " -- ".join(pts)


def band(center, hw, x0, x1, n=50):
    up = [(x0 + (x1 - x0) * i / n) for i in range(n + 1)]
    top = [f"({x:.2f},{center(x) + hw(x):.2f})" for x in up]
    bot = [f"({x:.2f},{center(x) - hw(x):.2f})" for x in reversed(up)]
    return " -- ".join(top + bot) + " -- cycle"


cone_top = curve(lambda x: CY + half_w(x), NOW_X, END_X)
cone_bot_rev = " -- ".join(
    f"({x:.2f},{CY - half_w(x):.2f})"
    for x in [NOW_X + L * i / 60 for i in range(60, -1, -1)])
CONE = cone_top + " -- " + cone_bot_rev + " -- cycle"

# ----------------------------------------------------------------------------
# panel (b) mapping (mm)
BX0, BX1 = 12.0, 80.0
BY0, BY1 = -47.0, -15.0
S_MAX = 4.5
SX = (BX1 - BX0) / T_MAX
SY = (BY1 - BY0) / S_MAX


def bx(t):
    return BX0 + t * SX


def by(s):
    return BY0 + s * SY


def sig_curve(spp, spv, svv, q, n=90):
    pts = []
    for i in range(n + 1):
        t = T_MAX * i / n
        pts.append(f"({bx(t):.2f},{by(sigma_p(t, spp, spv, svv, q)):.2f})")
    return " -- ".join(pts)


HI_END = sigma_p(T_MAX, 0, 0, 0, Q_HI)
LO_END = sigma_p(T_MAX, S_PP, S_PV, S_VV, Q_LO)
assert HI_END < S_MAX and LO_END < S_MAX

R = dict(
    NOWX=NOW_X, CY=CY, CONE=CONE,
    WEDGE_T=f"({NOW_X:.2f},{CY:.2f}) -- ({END_X:.2f},{CY + WEDGE_SLOPE * L:.2f})",
    WEDGE_B=f"({NOW_X:.2f},{CY:.2f}) -- ({END_X:.2f},{CY - WEDGE_SLOPE * L:.2f})",
    WALLT=CY + WALL_DY, WALLB=CY - WALL_DY, XW=X_WALL, ENDX=END_X + 1.5,
    ROUTE=band(route_y, route_hw, NOW_X, END_X),
    ROUTEC=curve(route_y, NOW_X + 1.2, END_X - 0.6),
    HABIT=band(habit_y, habit_hw, NOW_X, END_X),
    HABITC=curve(habit_y, NOW_X + 1.2, END_X - 0.6),
    NX=NEIGH[0], NY=NEIGH[1], NR=NEIGH[2],
    MX=MSG[0], MY=MSG[1], MR=MSG[2],
    # leader targets
    RLX=88.0, RLY=route_y(88.0) + route_hw(88.0),
    HLX=66.0, HLY=habit_y(66.0) - habit_hw(66.0),
    # panel b
    BX0=BX0, BX1=BX1, BY0=BY0, BY1=BY1,
    XT1=bx(T1), XTS=bx(TSTAR), XTM=bx(T_MAX),
    CHI=sig_curve(0, 0, 0, Q_HI), CLO=sig_curve(S_PP, S_PV, S_VV, Q_LO),
    YHI=by(HI_END), YLO=by(LO_END),
    YT=BY1 + 1.2,
)

# Math sub/superscripts at a 7 pt base default to 5 pt, under the 6 pt page
# floor (DESIGN.md section 8). Re-declare the 7 pt math sizes so a script is 6 pt.
BODY = r"""
\makeatletter\@namedef{S@7}{\gdef\tf@size{7}\gdef\sf@size{6}\gdef\ssf@size{5}}\makeatother
\begin{tikzpicture}[x=1mm, y=1mm, font=\scriptsize]
  % =================== PANEL (a): plan view =================================
  \node[anchor=north west, font=\footnotesize, text=figink] at (-1,51) {(a)};

  % z0 cone body and the straight reference wedge
  \fill[figcoral!8] @CONE@;
  \begin{scope}
    \clip @CONE@;
    % z1 map: the part of the cone outside the walkable corridor is removed
    \fill[figgray!22] (@XW@,@WALLT@) rectangle (@ENDX@,60);
    \fill[figgray!22] (@XW@,@WALLB@) rectangle (@ENDX@,-10);
    % z1 habitual path: a shaded band
    \fill[figsage!30] @HABIT@;
    % z1 known route: one kept lobe
    \fill[figslate!22] @ROUTE@;
  \end{scope}
  \draw[figsage!80!black, line width=0.6pt, dash pattern=on 1.1mm off 0.7mm] @HABITC@;
  \draw[figslate, line width=0.8pt, line cap=round] @ROUTEC@;
  % corridor walls (the map), only where they bite
  \draw[figgray!75, line width=1.1pt, line cap=round] (@XW@,@WALLT@) -- (@ENDX@,@WALLT@);
  \draw[figgray!75, line width=1.1pt, line cap=round] (@XW@,@WALLB@) -- (@ENDX@,@WALLB@);

  % z2 notches: the neighbour and the messaging agent
  \fill[white] (@NX@,@NY@) circle (@NR@mm);
  \draw[figgray!70, line width=0.4pt] (@NX@,@NY@) circle (@NR@mm);
  \kitagenttop{@NX@}{@NY@}{160}{figgray}
  \fill[white] (@MX@,@MY@) circle (@MR@mm);
  \draw[figgray!70, line width=0.4pt] (@MX@,@MY@) circle (@MR@mm);
  \kitagenttop{@MX@}{@MY@}{200}{figgray}

  % z3 cone edge, past track, now
  \draw[figcoral, line width=0.95pt] @CONE@;
  \fill[figteal!18] plot[smooth, tension=0.7] coordinates
    {(2,20.6) (8,22.0) (14,21.4) (19,22.8) (@NOWX@,@CY@+0.45)} --
    plot[smooth, tension=0.7] coordinates
    {(@NOWX@,@CY@-0.45) (19,21.0) (14,19.6) (8,20.2) (2,18.8)} -- cycle;
  \draw[figteal, line width=1.5pt, line cap=round]
    plot[smooth, tension=0.7] coordinates {(2,19.7) (8,21.1) (14,20.5) (19,21.9) (@NOWX@,@CY@)};
  \fill[figink] (@NOWX@,@CY@) circle (0.95mm);
  \node[anchor=north, text=figink] at (@NOWX@,20.2) {now};
  \node[anchor=south, text=figteal!70!black] at (12,23.4) {one observed track};

  % labels + leaders (all gray, straight, crossing only the cone edge)
  % above
  \node[anchor=south, align=center, text=figslate!85!black] (lr) at (86.5,44)
    {known route or\\navigation session};
  \draw[figgray!70, line width=0.4pt] (lr.south) -- (@RLX@,@RLY@);
  \node[anchor=south, align=center, text=figink] (lm) at (60,44)
    {message from\\another agent};
  \draw[figgray!70, line width=0.4pt] (lm.south) -- (@MX@,@MY@+@MR@);
  \kitantenna{@MX@+2.6}{@MY@+0.4}{figambertext}
  % below
  \node[anchor=north, align=center, text=figsage!70!black] (lh) at (50,2.4)
    {how people usually\\move here};
  \draw[figgray!70, line width=0.4pt] (lh.north) -- (@HLX@,@HLY@);
  \node[anchor=north, align=center, text=figink] (ln) at (82,2.4)
    {neighbours, seen by\\camera or LiDAR};
  \draw[figgray!70, line width=0.4pt] (ln.north) -- (@NX@,@NY@-@NR@);
  \node[anchor=east, text=figgray] at (@XW@-0.8,@WALLB@) {map};

  % =================== PANEL (b): sigma against horizon =====================
  \node[anchor=north west, font=\footnotesize, text=figink] at (-1,-9.5) {(b)};
  % regime bands (behind)
  \fill[figgray!5]  (@BX0@,@BY0@) rectangle (@XT1@,@BY1@);
  \fill[figgray!11] (@XT1@,@BY0@) rectangle (@XTS@,@BY1@);
  \fill[figgray!19] (@XTS@,@BY0@) rectangle (@XTM@,@BY1@);
  \draw[figgray!70, line width=0.4pt, dashed] (@XT1@,@BY0@) -- (@XT1@,@BY1@);
  \draw[figgray!70, line width=0.4pt, dashed] (@XTS@,@BY0@) -- (@XTS@,@BY1@);
  \node[anchor=north, align=center, text=figgray] at ({(@BX0@+@XT1@)/2},@BY1@-0.8) {position\\limits};
  \node[anchor=north, align=center, text=figgray] at ({(@XT1@+@XTS@)/2},@BY1@-0.8) {velocity limits};
  \node[anchor=north, align=center, text=figgray] at ({(@XTS@+@XTM@)/2-4},@BY1@-0.8) {model limits};
  \draw[figink, line width=0.5pt] (@XT1@,@BY0@) -- ++(0,-1);
  \draw[figink, line width=0.5pt] (@XTS@,@BY0@) -- ++(0,-1);
  \node[anchor=north, text=figink] at (@XT1@,@BY0@-1.1) {$t_1$};
  \node[anchor=north, text=figink] at (@XTS@,@BY0@-1.1) {$t^{\star}$};

  % axes
  \draw[figgray, line width=0.5pt] (@BX0@,@BY0@) -- (@XTM@,@BY0@);
  \draw[figgray, line width=0.5pt] (@BX0@,@BY0@) -- (@BX0@,@BY1@);
  \foreach \t in {0,1,2,3}{
    \draw[figgray, line width=0.5pt] ({@BX0@+\t*@SX@},@BY0@) -- ++(0,-1);
    \node[anchor=north, text=figink] at ({@BX0@+\t*@SX@},@BY0@-1.1) {$\t$};}
  \foreach \s in {0,1,2,3,4}{
    \draw[figgray, line width=0.5pt] (@BX0@,{@BY0@+\s*@SY@}) -- ++(-1,0);
    \node[anchor=east, text=figink] at (@BX0@-1.2,{@BY0@+\s*@SY@}) {$\s$};}
  \node[anchor=north, text=figink] at ({(@BX0@+@XTM@)/2},@BY0@-4.4) {horizon $t$ (s)};
  \node[anchor=south west, text=figink] at (@BX0@-6.2,@BY1@+0.6) {position std.\ dev.\ (m)};

  % curves (hero: the posterior curve that carries the regimes)
  \draw[figcoral!55, line width=0.9pt, dash pattern=on 2mm off 1mm] @CHI@;
  \draw[figcoral, line width=1.6pt, line cap=round] @CLO@;
  \node[anchor=west, align=left, text=figcoral!70!black] at (@XTM@+0.8,@YHI@)
    {$q_a = 2.0$,\\perfect\\start};
  \node[anchor=west, align=left, text=figcoral!80!black] at (@XTM@+0.8,@YLO@)
    {$q_a = 0.3$,\\from the\\posterior};
  \node[anchor=north west, align=left, text=figgray] at ({@XT1@+1.5},@BY1@-5.2)
    {posterior:\\$\sigma_{pp}=0.2$\,m\\$\sigma_{vv}=0.4$\,m/s\\$\sigma_{pv}=0$};
  \node[anchor=west, align=left, text=figgray] at (@XTM@+0.8,@BY0@+4.5)
    {$q_a$ in\\m$^2$/s$^3$};
  \node[anchor=south east, text=figgray, font=\fontsize{6.3}{7}\selectfont] at (@XTM@,@BY0@+0.8) {illustrative values};
\end{tikzpicture}
"""

R.update(SX=SX, SY=SY)
for k, v in R.items():
    BODY = BODY.replace(f"@{k}@", v if isinstance(v, str) else f"{v:.3f}")
import re as _re
assert not _re.search(r"@[A-Z0-9_]+@", BODY), "unfilled placeholder"

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "synthetic/illustrative",
        "note": "concept figure, NO measured data and no cache. Panel (a) is a "
                "plan-view illustration whose cone half-width follows t^{3/2}, the "
                "square root of the q_a t^3/3 term of eq:mp-horizon-cov. Panel (b) "
                "evaluates sqrt(eq:mp-horizon-cov) at chosen illustrative values; "
                "regime boundaries t_1 = sigma_pp/sigma_vv and t* = 3 sigma_vv^2/q_a "
                "(eq:mp-crossover) are computed and asserted t_1 < t*.",
        "equations": ["eq:mp-horizon-cov", "eq:mp-crossover"],
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex + illustration_kit.tex",
        "illustrates": "eq:mp-horizon-cov, eq:mp-crossover (sec:mp-contract)",
        "q_a_values_m2_s3": [Q_LO, Q_HI],
        "posterior_on_q_a_0.3": {"sigma_pp_m": S_PP, "sigma_pv_m2_s": S_PV,
                                 "sigma_vv_m_s": S_VV},
        "q_a_2.0_curve": "perfect start, sigma_pp = sigma_pv = sigma_vv = 0",
        "t1_s": round(T1, 4), "tstar_s": round(TSTAR, 4), "t_max_s": T_MAX,
        "check_values_zero_posterior_m": {"0.3": [0.11, 0.32, 0.89],
                                          "2.0": [0.29, 0.82, 2.31],
                                          "at_s": [0.5, 1.0, 2.0]},
        "panel_a_cone": "half-width proportional to t^1.5; five cuts are "
                        "schematic placements",
        "include": "width=\\linewidth",
    },
)
