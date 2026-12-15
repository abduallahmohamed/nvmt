"""fig:tc-spectrum -- coupling is two decisions, not one (sec:tc-thesis).

DATA-FREE TikZ diagram (illustration/TikZ, no numeric cache). The chapter's
central structural claim drawn as a PLANE.

WHAT IT ARGUES (one thing): the two questions are independent, so the named
architectures are points in a plane and no ordering of them exists.

AXES, per the FIGREQ (Kalman owns axis B's semantics, Nova axis A's):
  vertical (PRIMARY) = how far up its own pipeline one filter reaches:
      an upstream pipeline -> one unified inertial navigation state ->
      fully augmented / self-calibrating.
  horizontal = where the satellite data enters:
      a finished position solution -> raw pseudoranges and Doppler ->
      the receiver's tracking loops.

CORRECTNESS CONSTRAINTS honoured (all four from the FIGREQ):
  1. NO diagonal, NO arrow between blocks, NO path of any kind. The only arrows
     are the two axes. The point is that no ordering of the archetypes exists.
  2. "Deep" is the EDGE of the map: the third interface column is drawn as a
     faded band with a dashed inner border and holds no block, because the book
     names it and builds nothing at it.
  3. The outdoor tracker sits on the MIDDLE state rung, never the lowest -- it
     has estimated position, velocity, attitude and both biases jointly since
     its own EKF section. The lowest rung is drawn OCCUPIED BY NOTHING and says
     so, which is the only way the reader cannot mistake it for the book's.
  4. The empty corners are load-bearing, so the loose + fully-augmented cell is
     drawn as a real place (dashed outline) rather than left blank: that cell is
     what makes the space a plane instead of a ladder.

THE ONE PLACEMENT THE PROSE DOES NOT FIX, and it is flagged rather than
invented. The FIGREQ asks for three book systems: the outdoor tracker, that
tracker plus a motion model, and this chapter's filter. The prose places the
first and the third explicitly. It does NOT place the second, so this figure
does not give it its own point; it says, on the outdoor tracker's block, that
bolting a motion model on moves the system on NEITHER axis. That follows from
the chapter's own rung definitions -- a motion model is another upstream stage
handing over a displacement, and its parameters only reach the state on the top
rung -- but it is an assertion about axis-B semantics and Kalman owns it. If they
places the pair as two points instead, this is a two-line change.

LAYOUT PLAN (display cm; a 3x3 cell grid):
  * columns at x = 2.05 / 5.75 / 9.45, rows at y = 1.25 / 3.75 / 6.25.
  * two axis arrows only, along the left and bottom of the grid, each with a
    horizontal title (no rotated text anywhere).
  * row labels right-aligned outside the y axis; column labels centred below.
  * three slate blocks (occupied), one dashed outline cell (available and
    empty, annotated), one gray note on the lowest rung, and the faded deep
    column with its own note.
  Z-ORDER is trivial by construction: nothing overlaps anything, because every
  element is confined to its own cell.

DOMAIN SIGN-OFF OWED: Kalman (state-scope axis, the three rungs, and the
motion-model claim above), Nova (interface axis and the deep edge).

Run:  python3 figures/09_spectrum.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09_spectrum"

# Geometry sized from the TYPE, not guessed: at a 21 mm text width the blocks
# hyphenated ("out-door", "chap-ter's") and grew tall enough to overlap each
# other vertically. 33 mm of text width plus warmblock's 8 pt inner sep gives a
# 38.6 mm block, so columns sit 43 mm apart and rows 32 mm apart.
# Every width here is set so the canvas stays under ~145 mm: at 152 mm the
# 0.95\linewidth include scaled to 0.85 and \scriptsize landed at 5.98 pt, under
# the 6 pt floor. Line breaks inside the blocks are FORCED rather than left to
# TeX, because a 31 mm measure hyphenates ("out-door", "satel-lite").
TW = 31                          # block text width (mm)
COLS = [2.40, 6.50]              # the two OCCUPIED interface columns
ROWS = [1.20, 3.90, 6.60]
BW, BH = 3.66, 1.78              # block outer footprint (cm), for the empty cell
GRID_L, GRID_R = 0.20, 11.40
GRID_B, GRID_T = 0.10, 8.00
DEEP_L, DEEP_R = 8.60, 11.40     # the faded edge column (narrower: it is an edge)

BODY = rf"""
\begin{{tikzpicture}}[x=1cm, y=1cm]
  \hyphenpenalty=10000 \exhyphenpenalty=10000 \relax

  %% ── the deep-coupling EDGE: a faded band that holds no block ──────────────
  \fill[figgray!5, rounded corners=3pt] ({DEEP_L},{GRID_B}) rectangle ({DEEP_R},{GRID_T});
  \draw[figgray!45, line width=0.6pt, dashed, dash pattern=on 2pt off 2pt]
    ({DEEP_L},{GRID_B}) -- ({DEEP_L},{GRID_T});
  \node[align=center, font=\scriptsize, color=figgray, text width=25mm]
    at ({(DEEP_L + DEEP_R) / 2:.2f},{ROWS[1]}) {{\textbf{{deep}}\\[3pt]
      the filter reaches into the tracking loops. Named here so the map has an
      edge; this book builds nothing at it.}};
  %% (the deep column is the only one whose label is not a block)

  %% ── the two axes, the ONLY arrows in the figure ──────────────────────────
  \draw[-{{Latex[length=2.4mm]}}, figgray, line width=0.8pt]
    ({GRID_L},{GRID_B}) -- ({GRID_L},{GRID_T + 0.65});
  \draw[-{{Latex[length=2.4mm]}}, figgray, line width=0.8pt]
    ({GRID_L},{GRID_B}) -- ({GRID_R + 0.55},{GRID_B});
  \node[anchor=west, font=\small, color=figink] at ({GRID_L - 0.05},{GRID_T + 1.15})
    {{how much of the system \emph{{one filter}} estimates}};
  \node[anchor=east, font=\small, color=figink] at ({GRID_R + 0.55},-1.20)
    {{where the satellite data enters}};

  %% ── row labels (state scope), right-aligned outside the axis ─────────────
  \node[anchor=east, align=right, font=\scriptsize, color=figink, text width=23mm]
    at ({GRID_L - 0.22},{ROWS[2]}) {{fully augmented\\(self-calibrating)}};
  \node[anchor=east, align=right, font=\scriptsize, color=figink, text width=23mm]
    at ({GRID_L - 0.22},{ROWS[1]}) {{one unified\\inertial\\navigation state}};
  \node[anchor=east, align=right, font=\scriptsize, color=figink, text width=23mm]
    at ({GRID_L - 0.22},{ROWS[0]}) {{an upstream\\pipeline feeding\\one tracker}};

  %% ── column labels (interface), centred below the axis ────────────────────
  \node[anchor=north, align=center, font=\scriptsize, color=figink, text width=30mm]
    at ({COLS[0]},{GRID_B - 0.30}) {{a finished\\position solution}};
  \node[anchor=north, align=center, font=\scriptsize, color=figink, text width=30mm]
    at ({COLS[1]},{GRID_B - 0.30}) {{raw pseudoranges\\and Doppler}};
  \node[anchor=north, align=center, font=\scriptsize, color=figink, text width=30mm]
    at ({(DEEP_L + DEEP_R) / 2:.2f},{GRID_B - 0.30}) {{the receiver's\\tracking loops}};

  %% ── the three occupied cells ─────────────────────────────────────────────
  \node[warmblock, draw=figslate, fill=figslate!12, text width={TW}mm,
        align=center, font=\scriptsize] at ({COLS[0]},{ROWS[1]})
    {{\textbf{{loose}}\\[2pt] the outdoor tracker\\[3pt]
      {{\color{{figgray}} a motion model added\\upstream moves it on\\
       \emph{{neither}} axis}}}};

  \node[warmblock, draw=figslate, fill=figslate!12, text width={TW}mm,
        align=center, font=\scriptsize] at ({COLS[1]},{ROWS[1]})
    {{\textbf{{tight,\\measurement-level}}\\[2pt] this chapter's filter\\[3pt]
      {{\color{{figgray}} a residual per satellite,\\two clock states}}}};

  \node[warmblock, draw=figslate, fill=figslate!12, text width={TW}mm,
        align=center, font=\scriptsize] at ({COLS[1]},{ROWS[2]})
    {{\textbf{{unified full-state,\\self-calibrating}}\\[3pt]
      {{\color{{figgray}} the same filter, also\\carrying its calibration,\\
       its mounting and its clock}}}};

  %% ── the load-bearing EMPTY cell: a real place, drawn as one ──────────────
  \draw[figgray!50, line width=0.6pt, rounded corners=3.5pt,
        dash pattern=on 2.2pt off 2.2pt]
    ({COLS[0] - BW / 2:.2f},{ROWS[2] - BH / 2:.2f})
    rectangle ({COLS[0] + BW / 2:.2f},{ROWS[2] + BH / 2:.2f});
  \node[align=center, font=\scriptsize, color=figgray, text width={TW - 2}mm]
    at ({COLS[0]},{ROWS[2]}) {{loosely coupled \emph{{and}}\\fully augmented:
      an\\ordinary design, and\\nothing here forbids it}};

  %% ── the lowest rung, occupied by nothing, and saying so ──────────────────
  \node[align=center, font=\scriptsize, color=figgray, text width=76mm]
    at ({(COLS[0] + COLS[1]) / 2:.2f},{ROWS[0]})
    {{a cascade of separate estimators, each handing the next\\
      a number without its uncertainty. No system in this\\
      book sits on this rung}};

\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ diagram (illustration/TikZ), no numeric cache and no printed "
                "number. The chapter's central structural claim drawn as a PLANE: "
                "vertical axis = how far up its own pipeline one filter reaches (an "
                "upstream pipeline / one unified inertial navigation state / fully "
                "augmented), horizontal axis = where the satellite data enters (a "
                "finished position solution / raw pseudoranges and Doppler / the "
                "receiver's tracking loops). All four FIGREQ correctness constraints "
                "honoured: (1) NO diagonal, NO arrow between blocks, no path of any "
                "kind -- the only two arrows in the figure are the axes themselves, "
                "because the claim is that no ordering of the archetypes exists; (2) "
                "deep coupling is the EDGE of the map, drawn as a faded band with a "
                "dashed inner border holding no block; (3) the outdoor tracker sits on "
                "the MIDDLE state rung, and the lowest rung is drawn occupied by "
                "nothing and says so in words, so the reader cannot mistake it for the "
                "book's; (4) the loose + fully-augmented cell is drawn as a real place "
                "(dashed outline plus a note) rather than left blank, because that "
                "cell is what makes the space a plane instead of a ladder. FLAGGED FOR "
                "KALMAN: the FIGREQ asks for three book systems, and the prose places "
                "only two. The outdoor-tracker-plus-motion-model system is therefore "
                "NOT given its own point; the outdoor tracker's block states that "
                "bolting a motion model on upstream moves it on neither axis. That "
                "follows from the chapter's own rung definitions -- a motion model is "
                "another upstream stage handing over a displacement, and its parameters "
                "reach the state only on the top rung -- but it is an assertion about "
                "axis-B semantics, and if Kalman wants the pair drawn as two points it "
                "is a two-line change. DOMAIN SIGN-OFF OWED: Kalman (state-scope axis "
                "and the motion-model claim), Nova (interface axis and the deep edge).",
    },
    seed=None,
    params={
        "column_centres_cm": COLS, "row_centres_cm": ROWS,
        "occupied_cells": ["loose @ (position solution, unified INS)",
                           "tight measurement-level @ (raw pseudoranges, unified INS)",
                           "unified full-state self-calibrating @ (raw pseudoranges, "
                           "fully augmented)"],
        "deliberately_empty": ["(position solution, fully augmented) -- drawn as an "
                               "available place, annotated",
                               "the whole lowest rung -- annotated",
                               "the whole deep column -- the edge of the map"],
        "style_source": "book/figures/tikzstyle.tex",
    },
)
