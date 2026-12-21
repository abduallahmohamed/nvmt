"""Shared figure style + data cache — import in EVERY figure script.

Two guarantees:
 1. ONE theme for the whole book. Change `THEMES`/`BOOK_THEME` here, rerun
    `scripts/rebuild-figures.sh`, and every figure updates in a single pass.
 2. Figure "origin" is kept. Raw data is cached in `figures/data/<name>.npz`
    via `cache()`, so a theme change replots from cached data (fast, identical
    numbers) instead of recomputing simulations.

Usage:
    from plotstyle import fig, save, cache
    import numpy as np
    data = cache("01_kf", lambda: {"t": np.arange(10), "y": np.random.randn(10)})
    f, ax = fig(); ax.plot(data["t"], data["y"]); save(f, "01_kf")
"""
import os
from pathlib import Path
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox
from matplotlib.text import Text
import scienceplots  # noqa: F401  (registers the 'science' style)

HERE = Path(__file__).parent
OUT = HERE / "out";  OUT.mkdir(exist_ok=True)
DATA = HERE / "data"; DATA.mkdir(exist_ok=True)

# ── THEME: the single place that controls the whole book's figure look ───────
# To restyle the entire book: edit a theme (or set BOOK_THEME) + rebuild-figures.
#
# WARM & FRIENDLY palette (2026-07-05 restyle) — the SAME hex values as the
# book's callout-box colors (Definition/Field-note/Example/Warning/Code-pointer)
# and as book/figures/tikzstyle.tex's TikZ named colors, so a data plot, a TikZ
# diagram, and a callout box all read as one visual system. Chosen to be
# CVD-safe (deuteranopia/protanopia/tritanopia) AND CMYK-print-safe:
#   ink        #2B2B2B  body text / axis text (NOT pure black — matches page ink)
#   slate-blue #4A6FA5  series 1 (accent)
#   amber      #E9A23B  series 4 (accent)
#   teal       #2A9D8F  series 3 (accent)
#   coral      #E76F51  series 2 (accent)
#   sage       #6A9A5B  series 5 (accent)
#   neutral gray #474747  grid / spines / de-emphasized ink
# Cycle order (slate-blue, coral, teal, amber, sage) puts the two most
# CVD-distinguishable hues (blue vs red-orange, the classic Okabe-Ito-style
# safest pair) first for two-series plots, then spreads the rest around the
# hue wheel (hues ~215/9/172/35/100 deg) so no two ADJACENT series are close
# in hue even at 4-5 series.
WARM_PALETTE = ["#4A6FA5", "#E76F51", "#2A9D8F", "#E9A23B", "#6A9A5B"]
INK = "#2B2B2B"
NEUTRAL_GRAY = "#474747"
# Perceptually-uniform, CVD-safe sequential/continuous map for any future
# heatmap/surface figure (do NOT use jet/rainbow) — no current figure needs
# one, but keep this the one shared choice if/when one is added.
SEQUENTIAL_CMAP = "viridis"

THEMES = {
    # print-grade, matches Latin Modern body font — warm & friendly accent set,
    # ink text, neutral-gray grid/spines (matches the book's callout colors).
    "print": {
        "styles": ["science", "grid"],
        "usetex": True,
        "palette": WARM_PALETTE + [NEUTRAL_GRAY],
        "text_color": INK,
        "grid_color": NEUTRAL_GRAY,
    },
    # black & white interior (see PRINT.md): grayscale + linestyle variety.
    # Kept intact as a fallback — deliberately NOT the warm-palette hexes.
    "bw": {
        "styles": ["science", "grid"],
        "usetex": True,
        "palette": ["#000000", "#555555", "#888888", "#aaaaaa"],
        "text_color": "#000000",
        "grid_color": "#555555",
    },
    # fast iteration: no LaTeX render (skip if builds feel slow)
    "draft": {
        "styles": ["science"],
        "usetex": False,
        "palette": WARM_PALETTE + [NEUTRAL_GRAY],
        "text_color": INK,
        "grid_color": NEUTRAL_GRAY,
    },
}
BOOK_THEME = os.environ.get("BOOK_THEME", "print")
_T = THEMES[BOOK_THEME]

plt.style.use(_T["styles"])
# ⚠ THE FIGURE PREAMBLE MUST MATCH book/preamble.tex, and until now it did not.
# preamble.tex loads [T1]{fontenc} + {lmodern} and its own comment claims
# "matches figure fonts via usetex" -- but nothing here ever loaded lmodern, so
# every figure was set in COMPUTER MODERN beside a Latin Modern body.
# It is not only a style mismatch. Computer Modern ships DISCRETE design sizes,
# so usetex silently rounded every request DOWN to the nearest one: a 6.2 pt
# label was setting at 5.98. lmodern's scalable Type1 faces honour the requested
# size, which is why this one line moves the type-floor audit book-wide.
# ⚠ SETTING THIS RC *REPLACES* scienceplots' own preamble, it does not extend
# it. science.mplstyle supplies `\usepackage{amsmath} \usepackage{amssymb}`, and
# dropping them broke 8 figures on macros as ordinary as \tfrac. Both are kept
# here deliberately: this list is the WHOLE preamble, not an addition to one.
_PREAMBLE = " ".join([
    r"\usepackage[T1]{fontenc}",
    r"\usepackage{lmodern}",      # match book/preamble.tex (was: never loaded)
    r"\usepackage{amsmath}",      # from scienceplots; \tfrac, \text, \dfrac
    r"\usepackage{amssymb}",      # from scienceplots
])

matplotlib.rcParams.update({
    "text.usetex": _T["usetex"],
    "text.latex.preamble": _PREAMBLE,
    "font.family": "serif",
    "font.serif": ["Latin Modern Roman", "Computer Modern Roman"],
    "figure.figsize": (5.0, 3.1),   # fits \linewidth of a 7x10 book page
    "figure.dpi": 150,
    "savefig.dpi": 600,           # raster parts (rasterized=True, imshow) print sharp
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
    "axes.prop_cycle": matplotlib.cycler(color=_T["palette"]),
    # text/axis ink + grid/spine neutral gray (theme-controlled, not per-figure)
    "text.color": _T["text_color"],
    "axes.labelcolor": _T["text_color"],
    "axes.titlecolor": _T["text_color"],
    "xtick.color": _T["text_color"],
    "ytick.color": _T["text_color"],
    "axes.edgecolor": _T["grid_color"],
    "grid.color": _T["grid_color"],
    # ── DESIGN.md doctrine, encoded globally (2026-07-17 craft upgrade) ──
    # Frameless everything: top + right spines OFF book-wide (the free lift for
    # the middle of the corpus). A twin (second-y) axis is the ONLY legitimate
    # right spine — those 6 figures re-enable + color their own right spine.
    "axes.spines.top": False,
    "axes.spines.right": False,
    # ⚠ TICKS POINT OUT, BOOK-WIDE. scienceplots' default is `in`, and a 3 pt
    # inward tick rises into any label sitting near the axes edge -- 14 of the
    # corpus audit's furniture-through-text violations were exactly that, and
    # the check's own message names "point ticks outward" as the fix. It was
    # already the de-facto house style: TWELVE figures set direction="out" by
    # hand, which is the same signal `grid_around` gave -- when a dozen figures
    # patch the same default locally, the default is what is wrong. Outward
    # ticks also read better against the frameless top/right spines above.
    "xtick.direction": "out",
    "ytick.direction": "out",
    # ...and drop the floating tick DASHES on those now-hidden edges (the
    # 'science' style puts ticks on all four sides). A twinx axis re-enables its
    # own right ticks via tick_right(), so this doesn't strip the second axis.
    "xtick.top": False,
    "ytick.right": False,
    # Legends frameless by default (a boxed legend is the #1 default-tool tell).
    # A figure that truly needs a frame passes frameon=True explicitly.
    "legend.frameon": False,
    "legend.fontsize": 7.0,
    "legend.handlelength": 1.6,
    "legend.borderpad": 0.3,
    "legend.labelspacing": 0.35,
    # Grid: recessive scaffold, under the data. Thin, light, solid hairline
    # (not a heavy dashed both-axes grid). Prefer ax.grid(axis="y") per-figure.
    "grid.alpha": 0.30,
    "grid.linewidth": 0.4,
    "grid.linestyle": "-",
    "axes.axisbelow": True,
    # Modest text hierarchy defaults (most figures still set sizes explicitly;
    # these only bind where a figure doesn't, keeping labels calm + consistent).
    "axes.labelsize": 9.0,
    "axes.titlesize": 9.0,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.0,
})


def fig(*args, **kwargs):
    """Create a themed (figure, axes). Passes through to plt.subplots."""
    return plt.subplots(*args, **kwargs)


#: mark a rule `gid=NOBREAK_GID` when it MUST run whole -- a rule that ties
#: several registers together (11_shift's launch rule) says something by being
#: continuous, and cutting it to spare a label is the wrong trade. Move the
#: label instead. Everything unmarked is treated as furniture and gets clipped.
NOBREAK_GID = "rule-nobreak"


def _grid_clear_of_text(ax, name=""):
    """Redraw this axes' OWN gridlines so they stop clear of every label.

    ⚠ WHY THIS IS WIRED INTO `save` AND NOT LEFT TO EACH FIGURE. 80 of the 104
    furniture-through-text violations in the 2026-08 corpus audit were grid
    lines, and almost none came from a `grid()` call a figure could be edited to
    remove -- the grid arrives from the `science`+`grid` STYLE, so the figure
    never mentions it and there is nothing local to fix. `grid_around` already
    solves the geometry; its own docstring records that the fix "has been
    re-invented per-figure each time, which is why it keeps coming back".
    Converting the style grid HERE ends the class for every figure at once,
    including figures nobody has written yet.

    Furniture only: no datum, tick position or label moves. A grid line simply
    stops at the edge of a label instead of running through it.

    A figure that has already called `grid_around` itself has its native grid
    off, so `get_gridlines()` reports nothing visible and this is a no-op --
    the two mechanisms cannot double-draw.
    """
    if not ax.get_visible():
        return
    # ⚠ NEVER on an axis("off") panel. The prose/band panels (13_case,
    # 13_funnel, 13_productivity) carry TEXT on an axis-off axes; their tick
    # gridline artists still report visible=True, and without this guard this
    # helper RE-DREW chopped grid stubs through the prose -- inventing ink on a
    # panel that has no grid at all (Vista 2026-08-26, "grid chopped through
    # prose panels"). Same guard as `axes_furniture_ink`.
    if not getattr(ax, "axison", True):
        return
    if not [t for t in ax.texts if t.get_visible() and t.get_text().strip()]:
        return                      # nothing to protect; leave the grid alone
    # ⚠ DRAW FIRST. Tick objects and their gridlines are created lazily, so
    # before a draw this reads a PARTIAL tick list -- 8 positions where the
    # figure really has 12, and gridlines whose `.gridline.get_visible()` is
    # still False. The effect is silent and it is the worst kind: the helper
    # runs, reports nothing, clips the few gridlines it can see, and leaves the
    # rest running straight through the labels. It is why the corpus still had
    # 14 grid violations after the grid class was supposedly closed.
    try:
        ax.figure.canvas.draw()
    except Exception:
        pass
    # ⚠ MAJOR *AND* MINOR. Reading only `get_ticklocs()` (major) left every LOG
    # panel's minor grid running through its labels -- 14 survivors after the
    # first pass, worst 15.5 pt through a two-line read-off on a log-log Allan
    # plot. Minor gridlines carry their own width/alpha, so each set is
    # re-drawn with the style it actually had.
    for axis_name, axis in (("x", ax.xaxis), ("y", ax.yaxis)):
        lo, hi = (ax.get_xlim() if axis_name == "x" else ax.get_ylim())
        lo, hi = min(lo, hi), max(lo, hi)
        for which in ("major", "minor"):
            ticks = (axis.get_major_ticks() if which == "major"
                     else axis.get_minor_ticks())
            gls = [t.gridline for t in ticks
                   if getattr(t, "gridline", None) is not None
                   and t.gridline.get_visible()]
            if not gls:
                continue
            proto = gls[0]
            locs = [float(t) for t in (axis.get_ticklocs(minor=(which == "minor")))
                    if lo <= float(t) <= hi]
            if not locs:
                continue
            kw = dict(lw=proto.get_linewidth(), color=proto.get_color(),
                      ls=proto.get_linestyle(), zorder=proto.get_zorder())
            a = proto.get_alpha()
            if a is not None:
                kw["alpha"] = a
            ax.grid(False, axis=axis_name, which=which)
            try:
                grid_around(ax, locs, axis=axis_name, **kw)
            except Exception:
                # never let furniture polish break a render: restore, move on.
                ax.grid(True, axis=axis_name, which=which)
    _rules_clear_of_text(ax)


def _rules_clear_of_text(ax):
    """Same treatment for `axvline`/`axhline` REFERENCE rules.

    A rule drawn before the panel's text exists cannot avoid it, and that is the
    ordinary case: the script draws its zero line at the top and annotates
    lower down. 30 of the corpus audit's remaining violations were exactly this,
    the worst running 153 pt through a three-line note.

    Detected the way the checker detects them -- a line whose transform is not
    `transData` is a rule, not data -- so the fixer and the check cannot
    disagree about what a rule is.

    ⚠ NOT EVERY RULE MAY BE CUT. One marked `gid=NOBREAK_GID` is left whole and
    its label must move instead; see the constant.

    ⚠ SPANNING test, not a TRANSFORM test (the 09_case_study regression,
    Vista 2026-08-26 blocker 1). A hand-built legend swatch is ALSO a 2-point
    Line2D in a non-data transform (`axA.plot([0.035, 0.088], [y, y],
    transform=axA.transAxes)`), and the old test DELETED it and re-emitted it
    as a full-width rule at data y = its axes-fraction -- four false reference
    lines stacked through the panel, with every mechanical gate green. A real
    `axhline`/`axvline` runs (nearly) the WHOLE axis under a blended
    transform; a swatch spans a few percent of it. So the discriminator is
    "does it span the axis", measured in display space: anything shorter than
    90 % of the axes extent is a swatch or a deliberate partial segment, and
    both are left alone. `12_results.py`'s blended rule (-0.075 -> 1.0 = 107 %
    of the axis) still passes; the corpus casualty list for the old idiom was
    `09_case_study` alone, but the misclassification was generic.
    """
    if not [t for t in ax.texts if t.get_visible() and t.get_text().strip()]:
        return
    for ln in list(ax.lines):
        if not ln.get_visible() or ln.get_gid() in (GRID_GID, NOBREAK_GID):
            continue
        if ln.get_transform() is ax.transData:
            continue                      # data, not a rule
        xd, yd = ln.get_xdata(), ln.get_ydata()
        if len(xd) != 2 or len(yd) != 2:
            continue
        if yd[0] == yd[1]:
            axis_name, pos = "y", float(yd[0])
        elif xd[0] == xd[1]:
            axis_name, pos = "x", float(xd[0])
        else:
            continue
        try:
            pts = ln.get_transform().transform(ln.get_xydata())
        except Exception:
            continue
        span = (abs(pts[1][0] - pts[0][0]) / max(ax.bbox.width, 1.0)
                if axis_name == "y"
                else abs(pts[1][1] - pts[0][1]) / max(ax.bbox.height, 1.0))
        if span < 0.9:
            continue                      # a swatch, not a rule: leave it be
        lo, hi = (ax.get_ylim() if axis_name == "y" else ax.get_xlim())
        if not (min(lo, hi) <= pos <= max(lo, hi)):
            continue
        kw = dict(lw=ln.get_linewidth(), color=ln.get_color(),
                  ls=ln.get_linestyle(), zorder=ln.get_zorder())
        a = ln.get_alpha()
        if a is not None:
            kw["alpha"] = a
        try:
            ln.remove()
            grid_around(ax, [pos], axis=axis_name, **kw)
        except Exception:
            try: ax.add_line(ln)
            except Exception: pass


def save(f, name: str):
    """Save vector PDF to figures/out/<name>.pdf (the \\includegraphics key).

    EVERY figure is checked for silently dropped ticks on the way out. A tick
    the script asked for and matplotlib declined to draw is a label missing
    from a printed page with no warning in the log, and the check is free: run
    over all 114 figures as an audit before it was wired in here, exactly one
    was affected -- the panel it cost a half-plane. See
    `assert_ticks_in_view`.
    """
    for _i, _ax in enumerate(f.get_axes()):
        assert_ticks_in_view(_ax, name="%s axes %d" % (name, _i))
        _grid_clear_of_text(_ax, name="%s axes %d" % (name, _i))
    assert_text_inside_page(f, name=name)
    path = OUT / f"{name}.pdf"
    f.savefig(path)
    plt.close(f)
    print(f"wrote {path}")
    return path


def cache(name: str, compute, *, enforce_span: bool = True):
    """Return the figure's raw data, computing + caching it on first run.

    Keeps the figure ORIGIN: theme changes replot from figures/data/<name>.npz
    without recomputing. `compute` is a zero-arg fn returning a dict of arrays.
    Force recompute with env BOOK_REFRESH_DATA=1.

    `enforce_span` applies R4.18's span rule to anything WRITTEN through here,
    exactly as `sim.cache.cache` already does on the emitter side (ruling:
    plotstyle.cache is the figure-side twin and should enforce too -- LEDGER
    2026-08-26). It fires only on a (re)compute, never on a load, so existing
    caches keep replotting; a figure cache that IS rewritten must carry its
    textual `span` like every other. All current callers were spanned in the
    2026-08-26 wave-4 pass. `enforce_span=False` exists only for deliberate
    pre-R4.18 migration; new callers leave it alone.
    """
    p = DATA / f"{name}.npz"
    if p.exists() and os.environ.get("BOOK_REFRESH_DATA", "0") != "1":
        z = np.load(p, allow_pickle=True)
        return {k: z[k] for k in z.files}
    d = compute()
    if enforce_span:
        from sim.cache import require_span
        require_span(name, d)
    np.savez(p, **d)
    print(f"cached data {p}")
    return d


# ── DESIGN.md craft helpers (2026-07-17) ─────────────────────────────────────
# The 3-tier ink ramp + annotation styling, encoded once so every figure builds
# the same figure-ground. Each line helper returns a **kwargs dict to splat into
# ax.plot(...): ax.plot(x, y, **hero(TEAL)). See book/figures/DESIGN.md §2/§5.

# White annotation bbox — the standard fix for a label that would otherwise sit
# on a gridline or its own curve (park it off, in this box, with a leader).
WBOX = dict(facecolor="white", alpha=0.9, edgecolor="none",
            boxstyle="round,pad=0.2")


def hero(color=None, lw=2.3, **kw):
    """The ONE series the figure is about: full-saturation, heavy, on top."""
    d = dict(lw=lw, solid_capstyle="round", zorder=6)
    if color is not None:
        d["color"] = color
    d.update(kw)
    return d


def context(color=None, lw=1.2, alpha=0.85, **kw):
    """A supporting real series: mid weight, slightly muted, below the hero."""
    d = dict(lw=lw, alpha=alpha, zorder=3)
    if color is not None:
        d["color"] = color
    d.update(kw)
    return d


def scaffold(color=None, lw=0.9, alpha=0.55, ls="--", **kw):
    """A reference line (g, F_ref, truth, ideal, threshold): light gray, thin,
    dashed, at the BOTTOM of the z-order. Never the weight/darkness of data."""
    d = dict(lw=lw, alpha=alpha, ls=ls, zorder=1,
             color=color if color is not None else NEUTRAL_GRAY)
    d.update(kw)
    return d


def leader(color=None, rad=0.2, lw=0.7, **kw):
    """Annotation arrowprops: a soft CURVED leader (arc3) from label to datum.
    Pass as annotate(..., arrowprops=leader(TEAL))."""
    d = dict(arrowstyle="->", lw=lw,
             color=color if color is not None else NEUTRAL_GRAY,
             connectionstyle=f"arc3,rad={rad}")
    d.update(kw)
    return d


def grid_around(ax, positions, texts=None, axis="x", pad_pt=1.8,
                merge_pt=0.0, boxes=(), **kw):
    """Draw grid lines that STOP CLEAR OF TEXT instead of running through it.

    The recurring defect this exists to kill: a full-height `axvline` (or a
    `grid()` call) crosses every label, note and key the panel carries. Vista
    logged it in five consecutive waves, and the fix has been re-invented
    per-figure each time, which is why it keeps coming back.

    `positions` are data coordinates on `axis`; each becomes a line spanning the
    other axis MINUS a gap around every text in `texts` (default: every text in
    the axes, so a label added later is respected without anybody remembering
    to). Call it AFTER the panel's text is placed; it forces a draw so it can
    measure real extents rather than guess at them.

    `Annotation.get_window_extent` includes the arrow patch, which would blank a
    span far wider than the words, so annotations are measured through
    `Text.get_window_extent` instead.

    `merge_pt` merges cuts that land within that many points of each other, so
    a multi-line key opens ONE window in the line instead of one per line -- a
    rule chopped five times reads as a dashed rule, which is a different line
    style saying something the figure did not mean.

    `boxes` are extra display-space bboxes to keep clear -- pass the UNION of a
    block of text (a key, a note stack) and leave its members out of `texts`,
    and the line opens one window shaped like the block. Measured per line, a
    rule that falls in the GAP BETWEEN two columns of a key is never cut at all
    and runs the full height of it.
    """
    from matplotlib.text import Text, Annotation
    style = dict(lw=0.4, color=NEUTRAL_GRAY, alpha=0.22, zorder=0)
    style.update(kw)
    if texts is None:
        texts = list(ax.texts)
    fig_ = ax.figure
    fig_.canvas.draw()
    r = fig_.canvas.get_renderer()
    bbs = list(boxes)
    for t in texts:
        if not t.get_text():
            continue
        bb = (Text.get_window_extent(t, r) if isinstance(t, Annotation)
              else t.get_window_extent(r))
        bbs.append(bb)
    pad = pad_pt * fig_.dpi / 72.0
    lo_d, hi_d = (ax.get_ylim() if axis == "x" else ax.get_xlim())
    for p in positions:
        # the line's own display coordinate, and the span it would cover
        if axis == "x":
            x_d = ax.transData.transform((p, lo_d))[0]
            a0 = ax.transData.transform((p, lo_d))[1]
            a1 = ax.transData.transform((p, hi_d))[1]
        else:
            x_d = ax.transData.transform((lo_d, p))[1]
            a0 = ax.transData.transform((lo_d, p))[0]
            a1 = ax.transData.transform((hi_d, p))[0]
        lo, hi = min(a0, a1), max(a0, a1)
        cuts = []
        for bb in bbs:
            across = (bb.x0 - pad, bb.x1 + pad) if axis == "x" else (bb.y0 - pad,
                                                                    bb.y1 + pad)
            along = (bb.y0 - pad, bb.y1 + pad) if axis == "x" else (bb.x0 - pad,
                                                                   bb.x1 + pad)
            if across[0] <= x_d <= across[1]:
                cuts.append((max(lo, along[0]), min(hi, along[1])))
        cuts.sort()
        if merge_pt:
            m = merge_pt * fig_.dpi / 72.0
            merged = []
            for c0, c1 in cuts:
                if merged and c0 - merged[-1][1] < m:
                    merged[-1][1] = max(merged[-1][1], c1)
                else:
                    merged.append([c0, c1])
            cuts = merged
        segs, cur = [], lo
        for c0, c1 in cuts:
            if c0 > cur:
                segs.append((cur, c0))
            cur = max(cur, c1)
        if cur < hi:
            segs.append((cur, hi))
        inv = ax.transData.inverted()
        for s0, s1 in segs:
            if s1 - s0 < 1.0:            # sub-pixel remnant, not a grid line
                continue
            if axis == "x":
                y0 = inv.transform((x_d, s0))[1]
                y1 = inv.transform((x_d, s1))[1]
                ln = ax.plot([p, p], [y0, y1], **style)[0]
            else:
                x0 = inv.transform((s0, x_d))[0]
                x1 = inv.transform((s1, x_d))[0]
                ln = ax.plot([x0, x1], [p, p], **style)[0]
            ln.set_gid(GRID_GID)


GRID_GID = "plotstyle:grid"


def text_boxes(ax, r):
    """Display bboxes of the axes' hand-placed Text, annotations measured
    WITHOUT their arrow patch (which spans far more than the words)."""
    from matplotlib.text import Text, Annotation
    out = []
    for t in ax.texts:
        if not t.get_text() or not t.get_visible():
            continue
        bb = (Text.get_window_extent(t, r) if isinstance(t, Annotation)
              else t.get_window_extent(r))
        out.append((t, bb))
    return out


def _marker_ink(ln, r):
    """Display bboxes of a Line2D's MARKER ink, one per data point.

    Tick marks are markers (TICKUP/TICKDOWN/...), so their ink is the marker
    path scaled by the tick length -- NOT the line's own extent, which is a
    point. Reproduces what Line2D.draw does, so an inward tick is measured
    where it is actually inked rather than where its anchor sits.
    """
    from matplotlib.transforms import Bbox
    m = ln.get_marker()
    if m in (None, "none", "None", "", " "):
        return []
    mstyle = ln._marker
    tr = mstyle.get_transform().scale(r.points_to_pixels(ln.get_markersize()))
    v = tr.transform(mstyle.get_path().vertices)
    dx0, dy0 = v.min(axis=0)
    dx1, dy1 = v.max(axis=0)
    pts = ln.get_transform().transform(ln.get_xydata())
    return [Bbox([[x + dx0, y + dy0], [x + dx1, y + dy1]]) for x, y in pts]


def _seg_boxes(verts):
    """Display bboxes of each segment of a transformed polyline."""
    from matplotlib.transforms import Bbox
    return [Bbox([[min(a[0], b[0]), min(a[1], b[1])],
                  [max(a[0], b[0]), max(a[1], b[1])]])
            for a, b in zip(verts[:-1], verts[1:])]


def axes_furniture_ink(ax, r):
    """Every piece of AXES FURNITURE ink in display space.

    Returns `(kind, bbox, zorder)` triples.

    Furniture is everything the axes draws that is not data: grid lines (both
    `grid_around`'s and matplotlib's own), `axvline`/`axhline` rules, tick
    marks, and spines. Data artists are deliberately NOT included -- a curve
    running near a label is a composition question, and a tick rising into one
    is a defect.
    """
    out = []

    def add(kind, boxes, z):
        out.extend((kind, b, z) for b in boxes)

    for ln in ax.lines:
        if not ln.get_visible():
            continue
        if ln.get_gid() == GRID_GID:
            kind = "a grid line"
        elif ln.get_transform() is not ax.transData:
            # axvline/axhline draw in a BLENDED transform: a rule, not data
            kind = "an axvline/axhline rule"
        else:
            continue
        add(kind, _seg_boxes(ln.get_transform().transform(ln.get_xydata())),
            ln.get_zorder())
    # AXIS-OWNED ink -- gridlines, ticks, spines -- is not drawn at all when
    # the axes is `axis("off")`, and its artists still report visible=True. A
    # check that trusts that flag invents defects on every layout panel in the
    # book (it found 9 in one, all of them ink nobody ever printed).
    if not getattr(ax, "axison", True):
        return out
    for gl in (list(ax.get_xgridlines()) if ax.xaxis.get_visible() else []) + \
              (list(ax.get_ygridlines()) if ax.yaxis.get_visible() else []):
        if gl.get_visible():
            add("a grid line",
                _seg_boxes(gl.get_transform().transform(gl.get_xydata())),
                gl.get_zorder())
    for axis in (ax.xaxis, ax.yaxis):
        if not axis.get_visible():
            continue
        # the locator hands back ticks OUTSIDE the view too (a log minor tick
        # above ylim); matplotlib culls them at draw time, so must this, or the
        # check fails on ink that was never put on the page
        v0, v1 = sorted(axis.get_view_interval())
        for t in list(axis.get_major_ticks()) + list(axis.get_minor_ticks()):
            if not (v0 <= t.get_loc() <= v1):
                continue
            for ln in (t.tick1line, t.tick2line):
                if ln.get_visible():
                    add("a tick mark", _marker_ink(ln, r), ln.get_zorder())
    for sp in ax.spines.values():
        if not sp.get_visible():
            continue
        # Spine.get_window_extent folds in the tick labels; take the path
        add("a spine",
            _seg_boxes(sp.get_path().transformed(sp.get_transform()).vertices),
            sp.get_zorder())
    return out


def _is_opaque(patch):
    import matplotlib.colors as mc
    fc = patch.get_facecolor()
    if fc is None:
        return False
    a = mc.to_rgba(fc)[3]
    pa = patch.get_alpha()
    return a >= 0.99 and (pa is None or pa >= 0.99)


def _contains(outer, inner):
    return (outer.x0 <= inner.x0 and inner.x1 <= outer.x1
            and outer.y0 <= inner.y0 and inner.y1 <= outer.y1)


def _opaque_masks(ax, r):
    """(bbox, zorder) of every opaque patch in the axes -- the masks a figure
    uses deliberately to keep a rule out of a note's rows."""
    out = []
    for p in ax.patches:
        if p.get_visible() and _is_opaque(p):
            try:
                out.append((p.get_window_extent(r), p.get_zorder()))
            except Exception:
                pass
    for t in ax.texts:
        bp = t.get_bbox_patch()
        if bp is not None and _is_opaque(bp):
            try:
                out.append((bp.get_window_extent(r), t.get_zorder()))
            except Exception:
                pass
    return out


def assert_axes_clear_of_text(ax, pad_pt=0.0, name="", kinds=None):
    """Fail if ANY axes FURNITURE ink lands inside ANY text box in `ax`.

    THE INVARIANT: no grid line, tick mark, spine, or `axvline`/`axhline` rule
    may cross a hand-placed label. Not "no grid line" -- the first version of
    this check tested grid lines only, and the very next figure it gated shipped
    three furniture-through-text defects it could not see: a seam rule through a
    five-line key, inward ticks rising 1.4 pt into a note, and a zero rule
    through two annotations. Checking one instance of a defect class leaves the
    rest of the class unguarded, so the check is written against the class.

    ⚠ FINAL FORM (Vista, Ch12 addendum 5): FOREIGN INK OF ANY KIND, INCLUDING
    ANOTHER LABEL. The furniture-only version passed a figure whose gray pooled
    header and coral percentile line overlapped by 0.14 pt -- a canvas trimmed
    13 % had moved two texts into each other while every rule and tick stayed
    clear. Text-on-text is the oldest defect on this book's list and it was the
    one thing this check did not look at.

    Boxes that merely TOUCH are allowed (strict overlap), which is what lets a
    note be anchored to the spine at x = 0 without a spurious failure. Pass
    `kinds` to narrow the check; the default is everything.
    """
    from matplotlib.transforms import Bbox
    fig_ = ax.figure
    fig_.canvas.draw()
    r = fig_.canvas.get_renderer()
    ink = axes_furniture_ink(ax, r)
    if kinds is not None:
        ink = [(k, b, z) for k, b, z in ink if k in kinds]
    masks = _opaque_masks(ax, r)
    boxed = text_boxes(ax, r)
    pad = pad_pt * fig_.dpi / 72.0
    for t, bb in text_boxes(ax, r):
        x0, x1 = bb.x0 - pad, bb.x1 + pad
        y0, y1 = bb.y0 - pad, bb.y1 + pad
        tmask = t.get_bbox_patch()
        for kind, b, z in ink:
            if b.x0 < x1 and x0 < b.x1 and b.y0 < y1 and y0 < b.y1:
                # a note on an opaque card, or under a reservation patch, is
                # not struck through: the ink exists in the artist list and is
                # painted over. `11_hardware` masks four rules that way on
                # purpose, and a check that cannot see the mask calls a clean
                # figure dirty -- which is how a check gets deleted.
                hit = Bbox([[max(b.x0, x0), max(b.y0, y0)],
                            [min(b.x1, x1), min(b.y1, y1)]])
                if tmask is not None and _is_opaque(tmask) \
                        and t.get_zorder() > z:
                    continue
                if any(mz > z and _contains(mb, hit) for mb, mz in masks):
                    continue
                # report the penetration ALONG the ink's own long axis: a
                # gridline is a zero-width box, so the across-overlap is 0.00
                # for every hit and says nothing about how bad it is
                ox = min(b.x1, x1) - max(b.x0, x0)
                oy = min(b.y1, y1) - max(b.y0, y0)
                over = (oy if (b.y1 - b.y0) >= (b.x1 - b.x0)
                        else ox) * 72.0 / fig_.dpi
                raise AssertionError(
                    "%s%s crosses the text %r (%.2f pt of overlap). Draw grid "
                    "lines with grid_around AFTER every text is placed, point "
                    "ticks outward, or move the text clear -- do not delete "
                    "the check."
                    % (name + ": " if name else "", kind,
                       t.get_text()[:60], over))
    # ...and every label against every other label. A pair is reported once,
    # with the overlap in points, because "they touch" and "one sits 4 pt
    # inside the other" are different repairs.
    for i, (t1, b1) in enumerate(boxed):
        for t2, b2 in boxed[i + 1:]:
            if not (b2.x0 < b1.x1 and b1.x0 < b2.x1
                    and b2.y0 < b1.y1 and b1.y0 < b2.y1):
                continue
            if (t2.get_bbox_patch() is not None and _is_opaque(t2.get_bbox_patch())
                    and t2.get_zorder() > t1.get_zorder()):
                continue          # t2 is a card drawn deliberately over t1
            if (t1.get_bbox_patch() is not None and _is_opaque(t1.get_bbox_patch())
                    and t1.get_zorder() > t2.get_zorder()):
                continue
            ox = (min(b1.x1, b2.x1) - max(b1.x0, b2.x0)) * 72.0 / fig_.dpi
            oy = (min(b1.y1, b2.y1) - max(b1.y0, b2.y0)) * 72.0 / fig_.dpi
            raise AssertionError(
                "%sthe label %r overlaps the label %r by %.2f x %.2f pt. Two "
                "labels in the same place is the oldest defect on this book's "
                "list; move one, or shorten it."
                % (name + ": " if name else "", t1.get_text()[:40],
                   t2.get_text()[:40], ox, oy))


#: the original, narrower name -- kept so existing callers inherit the broader
#: check rather than keeping the old one alive beside it
assert_grid_clear_of_text = assert_axes_clear_of_text


def audit_border_ink(out_dir=None, dpi=300, thresh=250):
    """Report every emitted render whose outer pixel ring carries ink.

    NOT wired into `save`. Touching the edge is normal -- a tight bbox fits the
    tallest glyph exactly, so an accent or an ascender legitimately lands on the
    outer row. OVERFLOWING the edge is the defect, and that is
    `assert_text_inside_page`'s job. This stays an audit so the border can still
    be swept by hand when a crop is suspected.

    ⚠ THE COUNT IS NOT SCALE-INVARIANT, AND THAT IS WHY dpi DEFAULTS TO 300.
    `savefig.pad_inches` is 0.02 in, which is 1.4 px at 72 dpi, so ordinary glyph
    ANTI-ALIASING bleeds across the pad and the census inflates. Measured over
    all 131 renders, four edges, grayscale < 250:

        72 dpi -> 27 renders     200 dpi -> 3     300 dpi -> 2     600 dpi -> 2

    A first pass of this audit reported the 27 as if it were a property of the
    corpus; it was a property of the sampling. The stable set at 300 dpi and
    above is TWO, and both grow rather than shrink with resolution, which is the
    signature of real ink at the edge rather than of bleed:
    `11_dp_cost` (top, a superscript-zero tick label) and `06_gating` (left).
    Vista's independent census found ONE because it swept ROW 0 only, which is
    the top edge; `06_gating`'s ink is on the LEFT. Neither count was wrong --
    they name different surfaces, and a border census has to state its dpi, its
    threshold and WHICH EDGES it swept or it is not reproducible.

        python3 -c "import plotstyle; plotstyle.audit_border_ink()"
    """
    import subprocess, tempfile, os
    from PIL import Image
    out = Path(out_dir) if out_dir else OUT
    bad = []
    for pdf in sorted(out.glob("*.pdf")):
        with tempfile.TemporaryDirectory() as td:
            stem = os.path.join(td, "p")
            subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-f", "1",
                            "-l", "1", str(pdf), stem], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            pngs = sorted(Path(td).glob("p*.png"))
            if not pngs:
                continue
            im = Image.open(pngs[0]).convert("L")
            w, h = im.size
            px = im.load()
            hits = {
                "top":    sum(1 for x in range(w) if px[x, 0] < thresh),
                "bottom": sum(1 for x in range(w) if px[x, h - 1] < thresh),
                "left":   sum(1 for y in range(h) if px[0, y] < thresh),
                "right":  sum(1 for y in range(h) if px[w - 1, y] < thresh),
            }
        hits = {k: v for k, v in hits.items() if v}
        if hits:
            bad.append((pdf.name, hits))
            print(f"  BORDER INK: {pdf.name}  {hits}")
    print(f"{len(bad)} render(s) with border ink")
    return bad


def assert_text_inside_page(f, name="", slack_pt=0.75):
    """Fail if a TEXT artist reaches past the page matplotlib is about to save.

    THE SECOND CLASS OF SILENT CROP IN THIS BOOK (`assert_ticks_in_view` is the
    first). `savefig(bbox_inches="tight")` sizes the page from `get_tightbbox`,
    and that measurement UNDER-REPORTS a ROTATED label: a y-label grown past its
    panel gets its last characters sliced off the printed page, with nothing in
    any log and nothing visibly wrong in the figure object. It cost
    `01_gyro_signals` the closing "s)" of its rate axis, which reached the
    printed page and was caught by eye at the gate rather than by any check.

    The test compares each Text artist's own window extent with the tight bbox
    the save is about to use, in DISPLAY coordinates, and is therefore about the
    page that will exist rather than about the figure's intent.

    Scope: ROTATED text. Horizontal text is measured correctly by
    `get_tightbbox`; rotated text is not, and that asymmetry is the bug.

    Deliberately NOT the same test as "is there ink on row 0 of the raster":
    ink on the border is benign, because a tight bbox fits the tallest glyph
    exactly and that glyph's topmost pixel legitimately lands on the edge.
    MEASURED, not assumed -- Vista censused all 131 renders at 200/300/600 dpi
    (2026-09-17) and it agrees with this module's own audit at its 300 dpi
    default: exactly TWO renders carry border ink at all, `11_dp_cost` (8 px at
    the top of a `10^0` superscript, label complete) and `06_gating` (LEFT
    edge), and both are benign. An earlier draft of this comment said 27; that
    was a 72 dpi artefact of glyph anti-aliasing bleeding across
    `savefig.pad_inches`, a property of the sampling rather than of the corpus
    (the dpi ladder is in `audit_border_ink`). The reasoning never rested on
    the count: overflow past the bbox is the defect, touching it is not, which
    is why this test measures overflow.
    """
    f.canvas.draw()
    r = f.canvas.get_renderer()
    # get_tightbbox returns INCHES; get_window_extent returns DISPLAY units.
    # Comparing the two directly reports every label as overflowing by hundreds
    # of points, which is how this guard failed its own first test.
    try:
        page_in = f.get_tightbbox(r)
    except TypeError:                      # older matplotlib signature
        page_in = f.get_tightbbox(renderer=r)
    page = Bbox.from_extents(*[v * f.dpi for v in
                               (page_in.x0, page_in.y0, page_in.x1, page_in.y1)])
    over = []
    for t in f.findobj(match=Text):
        if not t.get_visible() or not str(t.get_text()).strip():
            continue
        # ROTATED text only, and that narrowing is the whole point rather than a
        # convenience. get_tightbbox measures horizontal text correctly, so the
        # only artists it under-reports are rotated ones -- which is exactly the
        # defect class this guard exists for. Checking every Text instead made
        # the guard fire on tick labels for ticks OUTSIDE the view, which are
        # live Text objects that never reach the page; that is
        # assert_ticks_in_view's job and duplicating it here produced nothing but
        # false positives on figures whose borders are provably clean.
        if abs(float(t.get_rotation() or 0.0)) < 1.0:
            continue
        try:
            b = t.get_window_extent(renderer=r)
        except Exception:
            continue
        d = max(page.x0 - b.x0, b.x1 - page.x1, page.y0 - b.y0, b.y1 - page.y1)
        if d > slack_pt:
            over.append((str(t.get_text())[:40], round(float(d), 2)))
    assert not over, (
        f"{name}: text reaches {over} points past the page this save would "
        "produce, so it will be CROPPED on the printed page. Shorten the label, "
        "wrap it, or give the artist room.")


def assert_ticks_in_view(ax, name="", rtol=1e-9):
    """Fail if a tick the figure ASKED FOR falls outside the final limits.

    `set_xticks([...])` is a request, not a guarantee: matplotlib draws the
    ones inside the view and drops the rest in silence. So an axis that is
    autoscaled after its ticks are chosen -- or whose data moves under a fixed
    tick list -- loses labels with no warning anywhere. It cost `12_case` panel
    (c) its entire "worse" half-plane: with no `set_xlim` the symlog axis
    autoscaled to data that is almost all negative, the requested 1 and 100
    ticks fell outside, and a panel whose one job is to make a start made worse
    as visible as one improved ended up with 7.8 pt of room to show it in. The
    only trace was a font table with one fewer mathtext run.

    Only FIXED tick lists are checked, major and minor, on both axes: a
    locator's own ticks are chosen from the view and cannot fall outside it.
    """
    from matplotlib.ticker import FixedLocator
    for which, axis, lim in (("x", ax.xaxis, ax.get_xlim()),
                             ("y", ax.yaxis, ax.get_ylim())):
        lo, hi = sorted(lim)
        span = hi - lo
        for kind in ("major", "minor"):
            loc = (axis.get_major_locator() if kind == "major"
                   else axis.get_minor_locator())
            if not isinstance(loc, FixedLocator):
                continue
            for t in loc.locs:
                if lo - rtol * span <= t <= hi + rtol * span:
                    continue
                raise AssertionError(
                    "%sthe requested %s %s tick at %g is outside the axis "
                    "limits (%g, %g), so matplotlib is dropping it without a "
                    "word. Set the limits explicitly, or stop asking for the "
                    "tick." % (name + ": " if name else "", kind, which, t,
                               lo, hi))


def assert_data_clear_of_text(ax, pad_pt=1.0, name="", texts=None):
    """OPT-IN: fail if a DATA line runs through one of `texts` (default: all).

    Separate from `assert_axes_clear_of_text` because the two are different
    judgements. Furniture through a label is always a defect; a curve through a
    note is a composition the figure's author may have accepted, and turning it
    on book-wide would relitigate every existing panel. A figure that parks a
    note in a corner "no curve can reach" should call this, so that the claim is
    measured rather than assumed the next time the data moves.
    """
    fig_ = ax.figure
    fig_.canvas.draw()
    r = fig_.canvas.get_renderer()
    boxes = []
    for ln in ax.lines:
        if ln.get_visible() and ln.get_transform() is ax.transData:
            v = ln.get_transform().transform(ln.get_xydata())
            boxes.extend((ln, b) for b in _seg_boxes(v))
    pad = pad_pt * fig_.dpi / 72.0
    want = None if texts is None else {id(t) for t in texts}
    for t, bb in text_boxes(ax, r):
        if want is not None and id(t) not in want:
            continue
        x0, x1 = bb.x0 - pad, bb.x1 + pad
        y0, y1 = bb.y0 - pad, bb.y1 + pad
        for ln, b in boxes:
            if b.x0 < x1 and x0 < b.x1 and b.y0 < y1 and y0 < b.y1:
                raise AssertionError(
                    "%sthe series %r runs within %.1f pt of the text %r. Move "
                    "the note to space the data cannot reach."
                    % (name + ": " if name else "", ln.get_label(), pad_pt,
                       t.get_text()[:60]))


def _to_rgb(color):
    import matplotlib.colors as mc
    return np.array(mc.to_rgb(color))


def tint(color, amount=0.5):
    """Mix `color` toward WHITE by `amount` (0..1) — for fills + context copies
    of a hero hue. Returns an (r,g,b) tuple. Keeps the hue, drops saturation."""
    return tuple((1.0 - amount) * _to_rgb(color) + amount * np.ones(3))


def shade(color, amount=0.35):
    """Mix `color` toward BLACK by `amount` (0..1) — for a darker same-hue
    accent (e.g. a marker edge on a tinted fill). Returns an (r,g,b) tuple."""
    return tuple((1.0 - amount) * _to_rgb(color))


# ── NUMBERS IN WORDS (alt text + on-figure prose) ────────────────────────────
# House style SPELLS NUMBERS OUT in alt text, which is exactly how a stale
# count survives a re-emitted cache: "the four tasks" and "all forty-five
# calls" read as prose, not as data, and nothing checks them. Generating them
# from the cache is the only way a re-emission can correct its own sentences.
# Lived here rather than in each script because the second copy is where the
# two implementations start to drift.
_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven",
         "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
         "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
         "eighty", "ninety"]


def words_for_number(n):
    """An integer in English words. `19` -> "nineteen", `1900` -> "nineteen
    hundred", `12058` -> "twelve thousand fifty-eight"."""
    n = int(n)
    if n < 0:
        return "minus " + words_for_number(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else "-" + _ONES[n % 10])
    if n < 1000:
        return (_ONES[n // 100] + " hundred"
                + ("" if n % 100 == 0 else " " + words_for_number(n % 100)))
    if n < 2000 and n % 100 == 0:      # "nineteen hundred", not "one thousand
        return words_for_number(n // 100) + " hundred"          # nine hundred"
    return (words_for_number(n // 1000) + " thousand"
            + ("" if n % 1000 == 0 else " " + words_for_number(n % 1000)))
