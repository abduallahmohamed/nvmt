"""Figure: which families a device can feed (fig:mp-feedability), sec:mp-device
of the motion-prediction chapter.

Concept MATRIX, TikZ, no data and no number. TAKEAWAY: availability is decided
before compute; strike the families your device cannot feed before comparing
anything else.

ROWS: the families in tab:mp-families order and with its names (Classical
roll-out, Maneuver-based, Sequence models, Interaction and graph, Goal and
intent, Multimodal outputs, Map-conditioned, Language-based).
COLUMNS: inputs grouped by the prose's four kinds of availability:
  always   own motion (inertial stream + filter state)
  sessions satellite fixes | map | route or goal
  hardware camera | LiDAR
  partner  message (from a neighbour)
plus three platform columns from tab:mp-platforms (phone, vehicle, drone).

CELLS ARE COPIED FROM THE Needs COLUMN OF tab:mp-families (sec:mp-choosing), not
re-derived. NEEDS below quotes the cell each mark rests on. A filled dot =
needed; a ring = used where available, runs without; dots joined by a bar = any
ONE of them satisfies the need. Where a Needs cell is silent the matrix is
blank only where the domain owner has not ruled; the 2026-11-14 ruling filled
the former blanks (see DOMAIN RULING below).

PLATFORM MARKS are a reading of tab:mp-platforms ("Usually on board", "Where
intent comes from") against each row's needs; they are the figure's only
judgement and are routed to Tracer for sign-off.

LAYOUT PLAN (mm; include at 0.95\\linewidth = 96.5 mm, drawn at ~97 mm so the
include scale is ~1 and 6.4 pt authored type stays >= 6.0 pt on the page)
  family column x 0..18; seven input columns of 7.4 mm in four groups with
  1.2 mm gaps; 2 mm gap; three platform columns of 7.2 mm.
  group header y 0..-3.6 with a short rule under each group; column heads
  2 lines to y -10.6; rows of 5.9 mm from y -11.6.
  LiDAR column carries an amber tint band through the rows and the ONE
  annotation sits under it with a leader; the encoding key sits bottom-left,
  clear of the annotation (asserted by x extents).

Run:  python3 book/figures/09p_feedability.py
"""
import re

from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09p_feedability"

# ---------------------------------------------------------------- content
INPUTS = [  # key, header, group
    ("own", r"own\\motion", "always"),
    ("sat", r"GNSS\\fix", "sessions"),
    ("map", r"map", "sessions"),
    ("route", r"route\\or goal", "sessions"),
    ("cam", r"camera", "hardware"),
    ("lidar", r"LiDAR", "hardware"),
    ("msg", r"message", "partner"),
]
GROUPS = [("always", "always"), ("sessions", "some sessions"),
          ("hardware", "some hardware"), ("partner", "partner")]
PLATFORMS = ["phone", "vehicle", "drone"]

# family, measured?, marks {input: "need"|"use"}, either-groups, NEEDS quote,
# platform marks (y = can feed by default, s = only some sessions/units, n = never)
ROWS = [
    ("Classical\\\\roll-out", True, {"own": "need"}, [],
     "The filter's own posterior; a turn-rate state ...; an assumed control", "yyy"),
    ("Maneuver-\\\\based", False, {"own": "need"}, [],
     "A maneuver set ...; a classifier with features the platform actually produces; "
     "the kinematic models underneath", "yyy"),
    ("Sequence\\\\models", True, {"own": "need"}, [],
     "An observed trajectory of a stated length in a stated frame, and a training "
     "corpus (offline, not a run-time input)", "yyy"),
    ("Interaction\\\\and graph", False, {"cam": "need", "lidar": "need"}, [("cam", "lidar")],
     "The other agents' recent tracks, which a phone in a pocket never has and a "
     "vehicle has only through a perception stack", "nss"),
    ("Goal and\\\\intent", False, {"map": "need", "route": "need", "cam": "need"},
     [("map", "cam")],
     "A goal source: a goal set from a map or a scene, context cues from a camera, "
     "or a declared route", "sss"),
    ("Multimodal\\\\outputs", False, {"own": "need"}, [],
     "The target's own history at least; a training corpus (offline)", "yyy"),
    ("Map-\\\\conditioned", False, {"map": "need", "cam": "use", "lidar": "use"},
     [("cam", "lidar")],
     "A vector map ... present only in some sessions; neighbours' states where "
     "interaction is modelled", "ssn"),
    ("Language-\\\\based", False, {"route": "need"}, [],
     "Words (a stated destination, a scene description) or a resident large model",
     "sss"),
]
# DOMAIN RULING (2026-11-14, relayed by Maestro) on the formerly blank cells:
# own motion = "need" on the four rows that were blank; GNSS fix = ring on all
# eight rows; message = ring on Interaction and graph and Goal and intent only.
# Platform marks stand.
_OWN_FILLED = ("Interaction", "Goal and", "Map-", "Language-")
_MSG_RING = ("Interaction", "Goal and")
for _r in ROWS:
    _m = _r[2]
    if _r[0].startswith(_OWN_FILLED):
        assert "own" not in _m, _r[0]
        _m["own"] = "need"
    assert "sat" not in _m, _r[0]
    _m["sat"] = "use"
    if _r[0].startswith(_MSG_RING):
        _m["msg"] = "use"
assert all(r[2].get("own") == "need" and r[2].get("sat") == "use" for r in ROWS)
assert sum("msg" in r[2] for r in ROWS) == 2
FLAGS = [
    "RESOLVED 2026-11-14 by domain ruling: own motion filled on Interaction and graph, "
    "Goal and intent, Map-conditioned, Language-based; GNSS fix ring on all eight rows; "
    "message ring on Interaction and graph and Goal and intent; platform marks unchanged.",
    "Language-based: 'a scene description' has no input column; only the stated destination is marked",
]

# ---------------------------------------------------------------- geometry
FAM_W, GAP, PGAP, PCOL_W = 15.8, 1.0, 2.0, 5.4
# per-column widths sized to each two-line head (measured at 6.4 pt LM ~1.3 mm/char)
CW = {"own": 8.2, "sat": 7.0, "map": 6.0, "route": 8.6, "cam": 9.2, "lidar": 9.0, "msg": 9.6}
ROW_H = 5.9
Y_GROUP, Y_HEAD_TOP, Y_ROWS = 0.0, -4.4, -11.8

xs, x, last_g = {}, FAM_W, None
for key, _, g in INPUTS:
    if last_g is not None and g != last_g:
        x += GAP
    xs[key] = x + CW[key] / 2
    x += CW[key]
    last_g = g
X_INPUT_END = x
x += PGAP
PXS = []
for _ in PLATFORMS:
    PXS.append(x + PCOL_W / 2)
    x += PCOL_W
X_END = x
assert X_END < 95.0, X_END


def row_y(i):
    return Y_ROWS - ROW_H * (i + 0.5)


Y_BOTTOM = Y_ROWS - ROW_H * len(ROWS)

out = []
# measured-row shading (behind everything)
for i, r in enumerate(ROWS):
    if r[1]:
        out.append(rf"\fill[figteal!13] (0,{row_y(i) + ROW_H / 2:.2f}) rectangle ({X_END:.2f},{row_y(i) - ROW_H / 2:.2f});")
# LiDAR column band
lx = xs["lidar"]
out.append(rf"\fill[figamber!16] ({lx - CW['lidar'] / 2:.2f},{Y_HEAD_TOP + 0.6:.2f}) rectangle ({lx + CW['lidar'] / 2:.2f},{Y_BOTTOM:.2f});")
# row rules
for i in range(len(ROWS) + 1):
    y = Y_ROWS - ROW_H * i
    w = "0.5pt" if i in (0, len(ROWS)) else "0.25pt"
    c = "figgray!70" if i in (0, len(ROWS)) else "figgray!25"
    out.append(rf"\draw[{c}, line width={w}] (0,{y:.2f}) -- ({X_END:.2f},{y:.2f});")
# group headers + rules
for g, label in GROUPS:
    keys = [k for k, _, gg in INPUTS if gg == g]
    x0, x1 = xs[keys[0]] - CW[keys[0]] / 2 + 0.3, xs[keys[-1]] + CW[keys[-1]] / 2 - 0.3
    out.append(rf"\node[anchor=south, text=figink, font=\fontsize{{6.6}}{{7.4}}\selectfont\itshape] at ({(x0 + x1) / 2:.2f},{Y_GROUP - 3.5:.2f}) {{{label}}};")
    out.append(rf"\draw[figgray!70, line width=0.45pt] ({x0:.2f},{Y_GROUP - 3.6:.2f}) -- ({x1:.2f},{Y_GROUP - 3.6:.2f});")
px0, px1 = PXS[0] - PCOL_W / 2 + 0.3, PXS[-1] + PCOL_W / 2 - 0.3
out.append(rf"\node[anchor=south, text=figink, font=\fontsize{{6.6}}{{7.4}}\selectfont\itshape] at ({(px0 + px1) / 2:.2f},{Y_GROUP - 3.5:.2f}) {{platform}};")
out.append(rf"\draw[figgray!70, line width=0.45pt] ({px0:.2f},{Y_GROUP - 3.6:.2f}) -- ({px1:.2f},{Y_GROUP - 3.6:.2f});")
# column heads: two short lines each; platforms as kit glyphs (named in the key)
for key, h, _ in INPUTS:
    out.append(rf"\node[anchor=south, align=center, inner sep=0.8pt, text=figink, font=\fontsize{{6.4}}{{7.0}}\selectfont] at ({xs[key]:.2f},{Y_ROWS + 0.5:.2f}) {{{h}}};")
ICONS = [r"\kitphoneicon", r"\kitcaricon", r"\kitdroneicon"]
for px, ic in zip(PXS, ICONS):
    out.append(rf"{ic}{{{px:.2f}}}{{{Y_ROWS + 3.4:.2f}}}{{figgray}}")
# rows
MARK = {"y": r"\textcolor{figteal!80!black}{\checkmark}",
        "s": r"\textcolor{figgray}{(\checkmark)}",
        "n": r"\textcolor{figcoral!85!black}{$\times$}"}
for i, (fam, measured, marks, either, _q, plat) in enumerate(ROWS):
    y = row_y(i)
    weight = r"\bfseries" if measured else ""
    out.append(rf"\node[anchor=west, align=left, text=figink, font=\fontsize{{6.8}}{{7.3}}\selectfont{weight}] at (0.6,{y:.2f}) {{{fam}}};")
    for a, b in either:
        out.append(rf"\draw[figslate!60, line width=1.6pt, line cap=round] ({xs[a]:.2f},{y:.2f}) -- ({xs[b]:.2f},{y:.2f});")
    for k, kind in marks.items():
        if kind == "need":
            out.append(rf"\fill[figslate] ({xs[k]:.2f},{y:.2f}) circle (1.15mm);")
        else:
            out.append(rf"\draw[figslate, fill=white, line width=0.7pt] ({xs[k]:.2f},{y:.2f}) circle (1.0mm);")
    for px, m in zip(PXS, plat):
        out.append(rf"\node[font=\fontsize{{7}}{{8}}\selectfont] at ({px:.2f},{y:.2f}) {{{MARK[m]}}};")

# the one annotation, under the LiDAR column, to its right; key to its left
ANN_W = 37.5
out.append(rf"\draw[figambertext, line width=0.45pt] ({lx:.2f},{Y_BOTTOM:.2f}) -- ({lx:.2f},{Y_BOTTOM - 2.8:.2f});")
out.append(rf"\node[anchor=north west, align=left, text width={ANN_W}mm, inner sep=0pt, text=figambertext, font=\fontsize{{6.6}}{{7.6}}\selectfont] (ann) at ({lx - 6.5:.2f},{Y_BOTTOM - 3.2:.2f}) "
           r"{LiDAR, a phone depth sensor\\or a vehicle scanner:\\present or absent changes\\the family, not a setting};")
assert lx - 6.5 + ANN_W <= X_END + 0.5
KEY_X1 = lx - 5.0
# key, bottom-left
KEY_Y = Y_BOTTOM - 4.0
DY = 4.3
out.append(rf"""\begin{{scope}}[font=\fontsize{{6.4}}{{7.2}}\selectfont, text=figink]
  \fill[figslate] (1.2,{KEY_Y:.2f}) circle (1.0mm);
  \node[anchor=west] at (2.4,{KEY_Y:.2f}) {{needs it}};
  \draw[figslate, fill=white, line width=0.7pt] (1.2,{KEY_Y - DY:.2f}) circle (0.9mm);
  \node[anchor=west] at (2.4,{KEY_Y - DY:.2f}) {{uses it if present}};
  \draw[figslate!60, line width=1.6pt, line cap=round] (1.2,{KEY_Y - 2 * DY:.2f}) -- (5.2,{KEY_Y - 2 * DY:.2f});
  \fill[figslate] (1.2,{KEY_Y - 2 * DY:.2f}) circle (1.0mm); \fill[figslate] (5.2,{KEY_Y - 2 * DY:.2f}) circle (1.0mm);
  \node[anchor=west] at (6.5,{KEY_Y - 2 * DY:.2f}) {{any one of them}};
  \node[anchor=west] at (29.0,{KEY_Y:.2f}) {{{MARK['y']}\ can feed it}};
  \node[anchor=west] at (29.0,{KEY_Y - DY:.2f}) {{{MARK['s']}\ sometimes}};
  \node[anchor=west] at (29.0,{KEY_Y - 2 * DY:.2f}) {{{MARK['n']}\ never}};
  \kitphoneicon{{1.6}}{{{KEY_Y - 3.25 * DY:.2f}}}{{figgray}}
  \node[anchor=west] at (3.3,{KEY_Y - 3.25 * DY:.2f}) {{phone in a pocket}};
  \kitcaricon{{30.6}}{{{KEY_Y - 3.25 * DY:.2f}}}{{figgray}}
  \node[anchor=west] at (32.3,{KEY_Y - 3.25 * DY:.2f}) {{road vehicle}};
  \kitdroneicon{{1.6}}{{{KEY_Y - 4.55 * DY:.2f}}}{{figgray}}
  \node[anchor=west] at (3.6,{KEY_Y - 4.55 * DY:.2f}) {{drone or aircraft}};
\end{{scope}}""")
assert 32.3 + 20 < lx - 6.5, "key must stay left of the annotation"
BODY = ("\\begin{tikzpicture}[x=1mm, y=1mm, font=\\scriptsize]\n" + "\n".join(out)
        + "\n\\end{tikzpicture}\n")
assert not re.search(r"@[A-Z0-9_]+@", BODY)

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "schematic, no data and no number. Cells copied from the Needs "
                "column of tab:mp-families (sec:mp-choosing); platform marks read "
                "from tab:mp-platforms. Teal rows = the two arms sec:mp-measured "
                "measures. Formerly blank cells filled per the 2026-11-14 domain ruling (own motion, GNSS fix, message; see silent_needs_flags).",
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex",
        "illustrates": "sec:mp-device 'Which inputs exist at all'; tab:mp-families; "
                       "tab:mp-platforms",
        "rows_needs_quotes": {re.sub(r"\\\\", " ", r[0]): r[4] for r in ROWS},
        "platform_marks_phone_vehicle_drone": {re.sub(r"\\\\", " ", r[0]): r[5] for r in ROWS},
        "silent_needs_flags": FLAGS,
        "include": "width=0.95\\linewidth",
    },
)
