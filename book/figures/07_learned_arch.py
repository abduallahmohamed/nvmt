"""Figure: the data path of a learned motion model, and the menu behind each of
its decisions (fig:mm-learned-arch), sec:mm-learned.

Concept SCHEMATIC (no data) -- TikZ, shared warm kit (tikzstyle.tex). This is
the DATA PATH, deliberately not a neural-net cartoon: the network is a plain box
because its internals are the least interesting decision on the page.

ONE PATH DRAWN, FOUR MENUS (RW3 2026-11-13, user rec6 + Neo change request).
The pipeline row is the DEFAULT design the chapter builds. Each decision card
now carries its menu, matching the prose paragraph "Each of the four decisions
is a menu" word for word:
  window  -- cut by: fixed clock (default) | step/stride event | signal-change event
             (window length + input rate keep their one-line gist; the rate has
             no menu, per Neo)
  frame   -- raw body | gravity-aligned (default), the default carrying the frame
             convention (Down from the attitude filter, yaw from the device at
             window start, not North)
  output  -- point | Gaussian (default) | mixture | samples, as four mini-glyphs in
             the glyph language of fig:mm-output-forms (gray corner dot, teal
             stem / ellipse / two ellipses / sample cloud)
ONE "chosen" language across all three menus: the default is bold ink with a
filled dot (or a full-weight glyph in a tinted selection cell) in its STAGE'S
role colour, so it reads as the option the drawn path took; the alternatives are
gray text with hollow rings (or glyphs at reduced ink). No legend needed.

ROLE COLOURS, shared with 07_dual_role and 07_integration: amber = the inertial
stream and the editable decisions, slate = structure/rotation, sage = the
learned motion model, teal = the correction step and its output.

LAYOUT PLAN (z-order flat; no arrow crosses anything):
  row y=0: window glyph -> rotation -> network -> output glyph -> EKF update,
           stage captions under win / out / ekf.
  ABOVE, tops aligned: window card (left, over win) and output card (right, over
           out); the band over rot/net between them stays empty.
  BELOW: frame card centred under rot, top 13 mm under the row so it clears the
           window caption to its left and the output caption to its right.
  Each card is built as header + rows, then a warmnote panel is FIT behind them
  on the background layer, so card size follows content and nothing is clipped.
  Leaders are short, one per card, landing on its own stage.

Run:  python3 book/figures/07_learned_arch.py
"""
import numpy as np

from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "07_learned_arch"
SEED = 20261113            # only randomness: the 'samples' mini-glyph's dots


def _cloud(rng, cx, cy, n=9, sx=0.75, sy=0.5):
    p = rng.normal(0.0, 1.0, (n, 2)) * [sx, sy] + [cx, cy]
    return " ".join(f"({x:.2f}mm,{y:.2f}mm)" for x, y in p)


_rng = np.random.default_rng(SEED)
CLOUD = _cloud(_rng, -2.7, 1.4) + " " + _cloud(_rng, 2.7, 1.4)

BODY = r"""
\begin{tikzpicture}[
  stage/.style={warmblock, minimum height=13mm, inner sep=5pt,
                font=\footnotesize},
  glyph/.style={rounded corners=3pt, draw=figamber, line width=1.0pt,
                fill=figamber!8, warmshadowlite, inner sep=0pt},
  flow/.style={warmflow},
  % menu-card parts (a card = header + rows, panel fit behind on background)
  hdr/.style={font=\scriptsize, text=figink, align=left, inner sep=0pt,
              anchor=north west},
  opt/.style={font=\scriptsize, text=figink!75, inner sep=0pt, anchor=west},
  pick/.style={opt, text=figink, font=\scriptsize\bfseries},
  sub/.style={font=\scriptsize, text=figink!75, align=left, inner sep=0pt,
              anchor=north west},
  card/.style={warmnote, inner sep=2.4mm},
  ring/.style={draw=figink!65, line width=0.5pt},
  % output mini-glyphs: chosen = full teal ink, alternatives = quieter
  gon/.style={figteal, line width=0.85pt},
  goff/.style={figteal!70, line width=0.6pt},
]

% ── stage 1: the conditioned inertial window, drawn as the signal it is ──────
\node[glyph, minimum width=23mm, minimum height=13mm] (win) {};
\begin{scope}
  \clip ([xshift=1.2mm, yshift=1.2mm]win.south west)
        rectangle ([xshift=-1.2mm, yshift=-1.2mm]win.north east);
  \draw[figslate, line width=0.55pt]
    ($(win.west)+(1.5mm,2.4mm)$) sin ++(2mm,1.6mm) cos ++(2mm,-1.9mm)
      sin ++(2.2mm,1.2mm) cos ++(2mm,-1.4mm) sin ++(2mm,1.7mm)
      cos ++(2.2mm,-1.5mm) sin ++(2mm,1.1mm) cos ++(2mm,-1.3mm)
      sin ++(2mm,1.5mm) cos ++(2mm,-1.2mm);
  \draw[figgray, line width=0.5pt, opacity=0.85]
    ($(win.west)+(1.5mm,-2.6mm)$) cos ++(2.4mm,1.4mm) sin ++(2.2mm,-1.7mm)
      cos ++(2mm,1.2mm) sin ++(2.2mm,-1.1mm) cos ++(2mm,1.6mm)
      sin ++(2.2mm,-1.4mm) cos ++(2mm,1.1mm) sin ++(2.4mm,-1.3mm)
      cos ++(2mm,1.4mm);
\end{scope}
\node[font=\scriptsize, text=figink, align=center, below=1.2mm of win]
  (winlab) {conditioned\\ inertial window};

% ── stage 2: the frame ───────────────────────────────────────────────────────
\node[stage, draw=figslate, fill=figslate!12, text width=23mm,
      right=5mm of win] (rot)
  {gravity-aligned,\\ window-anchored\\ rotation};

% ── stage 3: the network, deliberately a plain box ───────────────────────────
\node[stage, draw=figsage, fill=figsage!12, warmhero, text width=20mm,
      right=5mm of rot] (net) {\textbf{network}};

% ── stage 4: what comes out -- a vector and its uncertainty ──────────────────
\node[glyph, draw=figteal, fill=figteal!7, minimum width=21mm,
      minimum height=13mm, right=5mm of net] (out) {};
\draw[figteal!40, line width=0.5pt, dashed]
  ([xshift=3.4mm, yshift=1.3mm]out.center) circle [x radius=3.4mm, y radius=2.1mm];
\draw[-{Latex[length=1.9mm]}, figteal, line width=1.0pt]
  ([xshift=-6.4mm, yshift=-2.7mm]out.center) -- ([xshift=3.4mm, yshift=1.3mm]out.center);
\node[font=\scriptsize, text=figink, align=center, below=1.2mm of out]
  (outlab) {displacement\\ $+$ covariance};

% ── stage 5: the same correction step as the previous chapter ────────────────
\node[stage, draw=figteal, fill=figteal!12, text width=17mm,
      right=5mm of out] (ekf) {\textbf{EKF}\\ \textbf{update}};
\node[font=\scriptsize, text=figgray, align=center, below=1.2mm of ekf]
  {the same filter,\\ unchanged};

% ── the flow ─────────────────────────────────────────────────────────────────
\draw[flow, figamber] (win) -- (rot);
\draw[flow, figslate] (rot) -- (net);
\draw[flow, figsage]  (net) -- (out);
\draw[warmflowhero, figteal] (out) -- (ekf);

% ════ MENU CARDS ═════════════════════════════════════════════════════════════
\coordinate (top) at ([yshift=32mm]win.north);   % shared top of the upper cards

% ── window card (over the window stage) ─────────────────────────────────────
\node[hdr] (wc) at ([xshift=2.4mm]win.west |- top) {\textbf{window}, cut by};
\node[pick] (w1) at ([xshift=3.2mm, yshift=-3.0mm]wc.south west)
  {fixed clock \textmd{(default)}};
\node[opt]  (w2) at ([yshift=-3.3mm]w1.west) {step/stride event};
\node[opt]  (w3) at ([yshift=-3.3mm]w2.west) {signal-change event};
\fill[figamber] ([xshift=-1.7mm]w1.west) circle (0.8mm);
\draw[ring] ([xshift=-1.7mm]w2.west) circle (0.7mm);
\draw[ring] ([xshift=-1.7mm]w3.west) circle (0.7mm);
\node[sub] (wh) at ([yshift=-3.0mm]wc.south west |- w3.south)
  {length and input rate: accuracy against\\ the compute budget};
\begin{scope}[on background layer]
  \node[card, fit=(wh)(wc)(w1)(w2)(w3)] (nwin) {};
\end{scope}
\draw[warmlead] (nwin.south -| win.north) ++(0,0) to ([xshift=0mm]win.north);

% ── output card (over the output stage) ─────────────────────────────────────
\node[hdr] (oh) at ([xshift=-25.5mm]out.north |- top) {\textbf{output form}};
% four cells, 13 mm apart, centred on the output stage
\foreach \k/\dx in {1/-19.5mm, 2/-6.5mm, 3/6.5mm, 4/19.5mm}
  \coordinate (g\k) at ([xshift=\dx, yshift=-6.0mm]oh.south -| out.north);
% the chosen cell: a tinted selection tile behind the Gaussian
\fill[figteal!10, draw=figteal!70, line width=0.5pt, rounded corners=1.5pt]
  ([xshift=-6.0mm, yshift=-3.6mm]g2) rectangle ([xshift=6.0mm, yshift=4.4mm]g2);
% common scaffold: the gray corner every form starts from (as in
% fig:mm-output-forms)
\foreach \k in {1,...,4}
  \fill[figgray!55] ([yshift=-2.4mm]g\k) circle (0.45mm);
% point: a stem to a dot
\draw[goff] ([yshift=-2.4mm]g1) -- ([yshift=1.0mm]g1);
\fill[figteal!70] ([yshift=1.2mm]g1) circle (0.85mm);
% Gaussian (default): stem, mean, covariance ellipse, full ink
\draw[figteal, fill=figteal!18, line width=0.8pt]
  ([yshift=1.3mm]g2) ellipse [x radius=3.7mm, y radius=1.7mm];
\draw[gon] ([yshift=-2.4mm]g2) -- ([yshift=1.3mm]g2);
\fill[figteal] ([yshift=1.3mm]g2) circle (0.75mm);
% mixture: two weighted components
\coordinate (m1) at ([xshift=-2.6mm, yshift=1.4mm]g3);
\coordinate (m2) at ([xshift=2.6mm, yshift=1.4mm]g3);
\begin{scope}[shift={(m1)}, rotate=-20]
  \draw[goff, fill=figteal!10] (0,0) ellipse [x radius=2.0mm, y radius=1.3mm];
\end{scope}
\begin{scope}[shift={(m2)}, rotate=20]
  \draw[goff, fill=figteal!10] (0,0) ellipse [x radius=1.8mm, y radius=1.2mm];
\end{scope}
\fill[figteal!70] (m1) circle (0.55mm);
\fill[figteal!70] (m2) circle (0.47mm);
% samples: a cloud drawn from that same two-mode shape (seeded)
CLOUDCMDS
% labels
\node[opt, anchor=north] (o1) at ([yshift=-4.4mm]g1) {point};
\node[pick, anchor=north, text=figink] (o2) at ([yshift=-4.4mm]g2) {Gaussian};
\node[opt, anchor=north] (o3) at ([yshift=-4.4mm]g3) {mixture};
\node[opt, anchor=north] (o4) at ([yshift=-4.4mm]g4) {samples};
\node[opt, anchor=north, text=figink] (o2d) at ([yshift=-0.6mm]o2.south)
  {(default)};
\coordinate (gL) at ([xshift=-6mm]g1);
\coordinate (gR) at ([xshift=6mm]g4);
\node[sub] (os) at ([yshift=-2.2mm]oh.south west |- o2d.south)
  {what the filter is allowed to know};
\begin{scope}[on background layer]
  \node[card, fit=(oh)(o1)(o2)(o3)(o4)(o2d)(os)(gL)(gR)] (nout) {};
\end{scope}
\draw[warmlead] (nout.south -| out.north) to (out.north);

% ── frame card (under the rotation stage) ───────────────────────────────────
\node[hdr] (fh) at ([xshift=-20mm, yshift=-13mm]rot.south) {\textbf{frame}};
\node[opt]  (f1) at ([xshift=3.2mm, yshift=-3.0mm]fh.south west) {raw body};
\node[pick] (f2) at ([yshift=-3.3mm]f1.west) {gravity-aligned \textmd{(default)}};
\draw[ring] ([xshift=-1.7mm]f1.west) circle (0.7mm);
\fill[figslate] ([xshift=-1.7mm]f2.west) circle (0.8mm);
\node[sub, text width=35mm] (fs) at ([yshift=-1.9mm]f2.south west)
  {Down from the attitude filter; yaw from the device at window start,
   not North};
\begin{scope}[on background layer]
  \node[card, fit=(fh)(f1)(f2)(fs)] (nrot) {};
\end{scope}
\draw[warmlead] (nrot.north -| rot.south) to (rot.south);
\end{tikzpicture}
""".replace("CLOUDCMDS", "\n".join(
    rf"\fill[figteal!75] ($(g4)+{p}$) circle (0.48mm);" for p in CLOUD.split(" ")))

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ data-path diagram (no numeric data): a "
                "conditioned inertial window is rotated into a gravity-aligned, "
                "window-anchored frame, passed through a network drawn as a plain "
                "box, and emitted as a displacement with a covariance that the "
                "previous chapter's EKF update consumes as a measurement. The "
                "drawn path is the DEFAULT design; each decision card carries its "
                "menu (RW3 2026-11-13): window cut by fixed clock (default) | "
                "step/stride event | signal-change event; frame raw body | "
                "gravity-aligned (default); output point | Gaussian (default) | "
                "mixture | samples as mini-glyphs echoing fig:mm-output-forms. "
                "Card layout (Vista gate 2026-11-13): bold decision header, menu rows, muted gist line LAST; output gist 'what the filter is allowed to know' (Neo); alternatives at 75 percent ink; samples dots 1.5x; drawn 393 pt wide for width=\\linewidth (7 pt type). Input rate has no menu. Style from tikzstyle.tex. Asserts a frame "
                "convention (Down from the attitude filter, yaw from the device at "
                "window start, NOT North) -> ml-ai / sensor-fusion sign-off.",
    },
    seed=SEED,
    params={
        "style_source": "book/figures/tikzstyle.tex",
        "role_colours": {"inertial stream / decisions": "figamber",
                         "frame / structure": "figslate",
                         "learned model": "figsage",
                         "correction + output": "figteal"},
        "four_decisions": ["window length", "input rate", "frame handling",
                           "output form"],
        "menus": {
            "window": ["fixed clock (default)", "step/stride event",
                       "signal-change event"],
            "frame": ["raw body", "gravity-aligned (default)"],
            "output": ["point", "Gaussian (default)", "mixture", "samples"],
            "rate": "no menu",
        },
        "seed_use": "positions of the 16 dots in the 'samples' mini-glyph only",
        "echoes": ["fig:ot-architecture Correct block",
                   "fig:mm-output-forms glyph language"],
    },
)
