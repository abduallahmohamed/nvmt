"""Illustration: differential GNSS -- cancel the shared error
(fig:gnss-differential), sec:gnss-dgps.

TikZ line-art, side-elevation cross-section. A base station on a SURVEYED (known)
point and a rover both receive the same satellite through NEARLY the same slab of
atmosphere. The base compares its measured pseudoranges against the ranges it
knows are true, and broadcasts the difference (the common-mode error in its
neighbourhood) over a data link; the rover subtracts it, cancelling the shared
part and keeping only its local part.

Per Maestro ruling CH5-R3 the DGPS limit is drawn as SPATIAL DECORRELATION with
BASELINE (the two receivers' atmospheric paths slowly stop matching as the
baseline grows) plus the correction-link range -- NOT as optical line-of-sight.
The correction is a radio DATA link (range-limited); the accuracy limit is the
baseline: a teal->coral gradient along the baseline encodes the shared-error
correlation falling with distance. Single takeaway: corrections cancel the SHARED
error, and the sharing weakens with baseline.

LAYOUT PLAN (elements / z-order / anchors):
  - satellite top-centre; a shaded atmosphere band (iono+tropo) across the scene.
  - two rays satellite->base and satellite->rover pierce the atmosphere at two
    near points (bracket: "nearly the same atmosphere").
  - shared-error note high in the ray triangle; correction-broadcast label above
    the dashed radio link; local-error note by the rover -- three separated zones.
  - base (surveyed, left) and rover (moving, right) on a ground line.
  - baseline dimension b BELOW the glyph labels, with the decorrelation gradient
    and one centred caption. z-order: atmosphere -> ground -> rays -> glyphs ->
    link -> labels.

Run:  python3 figures/05_differential.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "05_differential"

SAT = (5.0, 7.4)
BASE = (1.3, 0.0)
ROVER = (8.9, 0.0)
ATMO = (4.30, 5.40)
ANT = 0.62
ymid = 4.85
def pierce(target):
    t = (SAT[1] - ymid) / (SAT[1] - (target[1] + ANT))
    return (SAT[0] + t * (target[0] - SAT[0]), ymid)
Pb, Pr = pierce(BASE), pierce(ROVER)

BODY = rf"""
\begin{{tikzpicture}}[>={{Latex[length=2.3mm]}}, line cap=round]

  %% ---- atmosphere band (iono + tropo), behind everything ----
  \fill[figslate!8] (-0.6,{ATMO[0]}) rectangle (10.9,{ATMO[1]});
  \draw[figslate!30,line width=0.4pt] (-0.6,{ATMO[0]}) -- (10.9,{ATMO[0]});
  \draw[figslate!30,line width=0.4pt] (-0.6,{ATMO[1]}) -- (10.9,{ATMO[1]});
  \node[font=\scriptsize,figslate,anchor=west] at (-0.5,{(ATMO[0]+ATMO[1])/2})
    {{ionosphere $+$ troposphere}};

  %% ---- ground ----
  \draw[figgray!60,line width=0.9pt] (-0.6,0) -- (10.9,0);
  \fill[figgray!7] (-0.6,-0.32) rectangle (10.9,0);

  %% ---- satellite rays to base and rover (through the atmosphere) ----
  \draw[figink,line width=0.8pt] {SAT} -- ({BASE[0]},{ANT});
  \draw[figink,line width=0.8pt] {SAT} -- ({ROVER[0]},{ANT});
  % atmospheric footprints + "same atmosphere" bracket
  \draw[figteal,line width=2.0pt] ({Pb[0]-0.28:.2f},{ymid}) -- ({Pb[0]+0.28:.2f},{ymid});
  \draw[figteal,line width=2.0pt] ({Pr[0]-0.28:.2f},{ymid}) -- ({Pr[0]+0.28:.2f},{ymid});
  \draw[figteal,line width=0.6pt,{{Latex[length=1.4mm]}}-{{Latex[length=1.4mm]}}]
    ({Pb[0]+0.30:.2f},{ymid-0.03}) -- ({Pr[0]-0.30:.2f},{ymid-0.03});
  \node[font=\scriptsize,figteal,align=center] at (8.40,{ymid})
    {{nearly the same\\atmosphere}};

  %% ---- satellite glyph ----
  \fill[figamber!22] ({SAT[0]-0.62},{SAT[1]+0.05}) rectangle ({SAT[0]-0.20},{SAT[1]-0.05});
  \fill[figamber!22] ({SAT[0]+0.20},{SAT[1]+0.05}) rectangle ({SAT[0]+0.62},{SAT[1]-0.05});
  \draw[figink,line width=0.4pt] ({SAT[0]-0.62},{SAT[1]+0.05}) rectangle ({SAT[0]-0.20},{SAT[1]-0.05});
  \draw[figink,line width=0.4pt] ({SAT[0]+0.20},{SAT[1]+0.05}) rectangle ({SAT[0]+0.62},{SAT[1]-0.05});
  \fill[figamber!85] ({SAT[0]-0.17},{SAT[1]-0.17}) rectangle ({SAT[0]+0.17},{SAT[1]+0.17});
  \draw[figink,line width=0.5pt] ({SAT[0]-0.17},{SAT[1]-0.17}) rectangle ({SAT[0]+0.17},{SAT[1]+0.17});
  \node[font=\scriptsize\bfseries,figink,anchor=south] at ({SAT[0]},{SAT[1]+0.30}) {{GNSS satellite}};

  %% ---- shared-error note, high in the clear ray triangle ----
  \node[font=\scriptsize,figteal,align=center] at (5.0,3.45)
    {{\textbf{{shared}} errors (satellite clock,\\ephemeris, atmosphere) are the\\
      same for both, so they \textbf{{cancel}}}};

  %% ---- correction broadcast (radio data link, NOT line-of-sight) ----
  \draw[figsage,line width=1.0pt,dashed,-{{Latex[length=2.2mm]}}]
    ({BASE[0]+0.25},1.10) .. controls (3.6,2.05) and (6.4,2.05) .. ({ROVER[0]-0.25},1.10);
  \foreach \rad in {{0.16,0.30,0.44}}{{
    \draw[figsage,line width=0.6pt] ({BASE[0]+0.30},1.00)
      +({{-42}}:\rad) arc[start angle=-42,end angle=42,radius=\rad];}}
  %% two lines + centered higher: as one wide line, the satellite rays (which
  %% converge inward overhead) clipped BOTH top corners of the label (Vista
  %% 2026-08-26 label-struck). At half width the rays pass clear on both sides,
  %% and 2.50 keeps the bottom clear of the broadcast arc's crest (~2.05).
  \node[font=\scriptsize\bfseries,figsage,anchor=center,align=center]
    at (5.0,2.50) {{correction broadcast\\(radio data link)}};

  %% ---- local-error note by the rover ----
  \node[font=\scriptsize,figcoral,align=center,anchor=west] at (9.20,1.55)
    {{\textbf{{local}} errors\\(multipath, receiver\\noise) \textbf{{remain}}}};

  %% ---- base station (surveyed tripod) ----
  \draw[figink,line width=0.9pt] ({BASE[0]},0) -- ({BASE[0]},{ANT-0.06});
  \draw[figink,line width=0.7pt] ({BASE[0]-0.30},0) -- ({BASE[0]},{ANT-0.20}) -- ({BASE[0]+0.30},0);
  \fill[figslate!85] ({BASE[0]-0.10},{ANT-0.06}) rectangle ({BASE[0]+0.10},{ANT+0.12});
  \draw[figink,line width=0.5pt] ({BASE[0]-0.10},{ANT-0.06}) rectangle ({BASE[0]+0.10},{ANT+0.12});
  \node[font=\scriptsize\bfseries,figink,align=center,anchor=north] at ({BASE[0]},-0.42)
    {{base station\\{{\scriptsize\mdseries surveyed point}}}};

  %% ---- rover (handheld receiver) ----
  \draw[figink,line width=0.9pt] ({ROVER[0]},0.16) -- ({ROVER[0]},{ANT+0.02});
  \fill[figteal!75] ({ROVER[0]},{ANT+0.08}) circle (0.07);
  \fill[figteal!20] ({ROVER[0]-0.16},0) rectangle ({ROVER[0]+0.16},0.24);
  \draw[figink,line width=0.5pt] ({ROVER[0]-0.16},0) rectangle ({ROVER[0]+0.16},0.24);
  \node[font=\scriptsize\bfseries,figink,align=center,anchor=north] at ({ROVER[0]},-0.42)
    {{rover\\{{\scriptsize\mdseries moving}}}};

  %% ---- baseline dimension + spatial-decorrelation gradient (below labels) ----
  \shade[left color=figteal!55, right color=figcoral!60]
    ({BASE[0]},-1.30) rectangle ({ROVER[0]},-1.16);
  \draw[figgray,line width=0.6pt] ({BASE[0]},-1.40) -- ({BASE[0]},-1.08);
  \draw[figgray,line width=0.6pt] ({ROVER[0]},-1.40) -- ({ROVER[0]},-1.08);
  \node[font=\scriptsize,figgray,fill=white,inner sep=1pt] at ({(BASE[0]+ROVER[0])/2},-1.23)
    {{baseline $b$}};
  \node[font=\scriptsize,align=center,figgray] at ({(BASE[0]+ROVER[0])/2},-1.72)
    {{the correction cancels the \textbf{{\textcolor{{figteal}}{{shared}}}} error;
      it \textbf{{\textcolor{{figcoral}}{{decorrelates}}}} as the baseline $b$ grows}};
\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ), no measured data; side-elevation "
                "schematic of differential GNSS. A surveyed base station and a rover "
                "receive the same satellite through nearly the same atmosphere; the "
                "base broadcasts its measured common-mode error over a radio data "
                "link and the rover subtracts it, cancelling the SHARED error "
                "(satellite clock, ephemeris, atmospheric delay) and keeping only "
                "the LOCAL error (multipath, receiver noise). Per CH5-R3 the DGPS "
                "limit is drawn as SPATIAL DECORRELATION with baseline (teal->coral "
                "gradient along the baseline; atmospheric footprints separating) plus "
                "the correction-link range, NOT optical line-of-sight. Concept figure "
                "-> navigation-gps (Nova) sign-off.",
    },
    seed=None,
    params={"scene": "side elevation, cm units",
            "style_source": "book/figures/tikzstyle.tex",
            "ruling": "CH5-R3 spatial-decorrelation-with-baseline, not LOS"},
)
