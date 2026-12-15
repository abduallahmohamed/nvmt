"""Figure: a received forecast is late twice (fig:mp-connectivity),
sec:mp-connectivity of the motion-prediction chapter.

Concept DIAGRAM (no data) -- TikZ via the shared warm theme (tikzstyle.tex).
The section is design-and-limits and measures nothing, by ruling; this figure
measures nothing either. It draws the one arithmetic statement the section
makes, which is a subtraction:

    what is still ahead of the receiver  =  T  -  transport age  -  processing

Two clocks are drawn as two separate lanes. The sender issues a forecast
covering a horizon of wall-clock duration T. The message takes a transport age
to arrive, the receiver spends its own time decoding and processing it, and only
the remainder of that duration is still ahead of the receiver. The receiver's
lane carries the whole of T as one composed bar split into those three segments,
so the subtraction is visible as three pieces of one length rather than words.

SYMBOL, and it is a correctness point rather than a preference: sec:mp-device
reserves H for the NUMBER of horizon steps and T for the wall-clock duration
those steps span, and states that a sentence subtracting one from the other is
wrong however careful its reasoning was. This figure subtracts seconds from the
horizon, so the horizon here is T. The deadline paragraph's own T - ell is the
same subtraction (Neo sign-off, 2026-09-17).

WHAT THE REMAINDER IS, exactly: the part of the horizon still AHEAD of the
receiver. It is NOT "the only part worth fusing" -- the elapsed part is fused,
by replay through the multirate toolbox this section defers to
(ch:multirate-delayed-fusion, sec:md-replay). The earlier wording contradicted
the section it serves and was corrected at the same sign-off.

CHAPTER ROLE COLOURS (shared with 09p_taxonomy / 09p_multimodal / 09p_prior):
  coral = the forecast object, here the horizon duration T the sender issued
  slate = the transfer (the message in flight, and the age it costs)
  amber = the receiver's own spend (processing)
  teal  = what survives and is worth fusing -- the hero
  gray  = scaffold: the two time axes, the two shared-instant verticals

LAYOUT PLAN (elements / bbox in mm / z-order / label anchors):
  z0  two dashed gray verticals at x=26 (issue instant) and x=110 (end of the
      horizon), drawn FIRST so both time axes sit on top of them. They are what
      make the composed bar and the horizon bar the same length.
  z1  sender axis y=46, x in [8,126]; receiver axis y=22, same span (a 24 mm
      lane gap: wider left a void larger than the idea inside it). Lane names
      anchored west at (2,48.8) and (2,24.8), SHORT enough to end before x=26:
      the longer "the sender's/receiver's clock" forms ran straight through the
      x=26 shared-instant vertical, which only showed at built-page print size.
  z2  the horizon bar, coral, y=52, x 26->110, end caps; its label anchored west
      at (26,54.8), running right into empty space.
  z2  the message in flight: slate arrow (27,44.4) -> (60,22), i.e. it ENDS ON
      the "arrives" dot, whose fill is drawn AFTER it so the dot caps the head
      rather than the head floating a head-length clear of the event it lands on.
      Its label sits on the diagonal's RIGHT flank, anchored WEST at (46,38):
      across that label's band (y 34.5..41.5) the arrow is at x <= 43, so it
      cannot touch. "issued" is anchored NORTH EAST at (24.6,44.8) so the arrow,
      which leaves at x=27, cannot touch that either.
  z3  the receiver's composed bar at y=15, x 26->110, three segments:
      slate!45 transport 26->60, amber!60 processing 60->72, teal remainder
      72->110 (the hero, full saturation and the heaviest weight).
      Segment labels ABOVE the bar at y=16.6 (transport at x=43, processing at
      x=66) and the remainder's two-line label BELOW at (91,12.4), which is the
      only text under the bar and so cannot collide with the other two.
  The single takeaway phrase is the italic second line of the remainder's
  label; nothing else in the figure is an annotation.

  ⚠ KEEP THIS PLAN IN SYNC WITH THE CODE. Three statements here went stale across
  two revision rounds (the arrow endpoint, the message label's anchor, and the
  segment-label height) because an earlier docstring edit was written without an
  assert and silently matched nothing. Vista's gate caught all three. Any edit to
  a coordinate below must be mirrored here in the same change, and every
  docstring rewrite gets an assert on its target.

Run:  python3 book/figures/09p_connectivity.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "09p_connectivity"

BODY = r"""
\begin{tikzpicture}[x=1mm, y=1mm]
  % ============ z0: the two shared instants (scaffold, behind the axes) =====
  \draw[figgray!45, dashed, line width=0.45pt, dash pattern=on 1.2mm off 1.0mm]
    (26,13.4) -- (26,53.4);
  \draw[figgray!45, dashed, line width=0.45pt, dash pattern=on 1.2mm off 1.0mm]
    (110,13.4) -- (110,53.4);

  % ============ z1: two clocks, drawn separately ===========================
  \draw[-{Latex[length=1.9mm]}, figgray, line width=0.6pt] (2,46) -- (126,46);
  \node[anchor=west, font=\scriptsize\itshape, text=figgray] at (2,48.8)
    {sender's clock};
  \draw[-{Latex[length=1.9mm]}, figgray, line width=0.6pt] (2,22) -- (126,22);
  \node[anchor=west, font=\scriptsize\itshape, text=figgray] at (2,24.8)
    {receiver's clock};

  % ============ z2: what the sender issued =================================
  \draw[figcoral, line width=2.6pt, line cap=round] (26,52) -- (110,52);
  \draw[figcoral, line width=0.9pt] (26,50.2) -- (26,53.8);
  \draw[figcoral, line width=0.9pt] (110,50.2) -- (110,53.8);
  \node[anchor=west, font=\scriptsize, text=figink] at (26,56.2)
    {\textbf{\textcolor{figcoral}{the horizon it covers}}, $T$};
  \fill[figink] (26,46) circle (0.8mm);
  \node[anchor=north east, font=\scriptsize, text=figink] at (24.6,44.8) {issued};

  % ============ z2: the message in flight ==================================
  \draw[-{Latex[length=2.4mm,width=1.9mm]}, figslate, line width=1.1pt]
    (27,44.4) -- (60,22);
  \node[anchor=west, align=left, font=\scriptsize, text=figink] at (46,38)
    {\textcolor{figslate}{\textbf{the message}}\\in flight};
  \fill[figink] (60,22) circle (0.8mm);
  \node[anchor=west, font=\scriptsize, text=figink] at (62,24.4) {arrives};

  % ============ z3: the horizon, as the receiver actually gets it ==========
  % One length, three pieces: the subtraction the section describes, drawn.
  \draw[figslate!45, line width=2.6pt] (26,15) -- (60,15);
  \draw[figamber!60, line width=2.6pt] (60,15) -- (72,15);
  \draw[figteal, line width=3.2pt, line cap=round] (72.4,15) -- (110,15);
  \draw[figteal, line width=0.9pt] (110,13.2) -- (110,16.8);

  \node[anchor=south, font=\scriptsize, text=figgray] at (43,16.6)
    {transport age $\Delta_{\mathrm{t}}$};
  \node[anchor=south, font=\scriptsize, text=figgray] at (66,16.6)
    {$\Delta_{\mathrm{p}}$};
  \node[anchor=north, align=center, font=\scriptsize, text=figink] at (91,12.4)
    {\textbf{\textcolor{figteal}{what is left}}:
     $T-\Delta_{\mathrm{t}}-\Delta_{\mathrm{p}}$\\[-1pt]
     {\itshape the only part still ahead}};
\end{tikzpicture}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual TikZ diagram, NO numeric data and no cache, and the "
                "section it serves measures nothing by ruling (MP-R2 item 5). "
                "Two clocks drawn as two lanes: the sender issues a forecast "
                "covering a horizon of wall-clock duration T, per sec:mp-device's "
                "H-is-steps / T-is-seconds split (coral bar on the sender's lane); the "
                "message takes a transport age to arrive (slate diagonal); the "
                "receiver spends its own processing time; and only the remainder "
                "of T is still ahead of it. The receiver's lane carries the SAME "
                "length T as one composed bar split into transport age, "
                "processing and remainder, so the subtraction "
                "T - transport - processing is a picture rather than a sentence. "
                "The two dashed verticals mark the issue instant and the end of "
                "the horizon as instants BOTH clocks must agree on, which is the "
                "section's correctness point. No quantity in the drawing is "
                "measured or claimed; the segment lengths are drawing choices. "
                "Style from tikzstyle.tex.",
    },
    seed=None,
    params={
        "style_source": "book/figures/tikzstyle.tex",
        "chapter_role_colors": "coral=the issued horizon, slate=the transfer and "
                               "its age, amber=the receiver's own processing, "
                               "teal=the usable remainder (hero), gray=scaffold",
        "segment_lengths_mm": {"horizon_T_duration": 84, "transport": 34,
                               "processing": 12, "remainder": 38},
        "segments_are_illustrative": True,
        "takeaway": "a received forecast is late twice, and only the remainder "
                    "is still ahead of the receiver",
        "canvas_mm": "approx 122 x 64 (drawn at print size)",
    },
)
