"""Concept: insert one late event, then rebuild the present from the corrected past.

LAYOUT PLAN: 13.6 x 6.4 cm. Common physical epochs x=2,5,8.2,11.7.
Upper original-history lane y=4.6, lower rebuilt-history lane y=2.0.
Late GNSS arrives from top at x=5, a bent amber restore arrow returns left
from former horizon to checkpoint without crossing lane labels. Correction
nodes at x=5 and 8.2 are separated from propagation labels in bottom band.
Scaffold guides behind nodes; old history gray, propagation slate, correction
teal, incoming event amber. Every state node includes its full covariance.
Schematic chronology from Kalman contract; no simulated physical state curve.
"""
from tikz_compile import compile_tikz
from provenance import write_prov
NAME = '10_timing_replay'
BODY = r"""
\begin{tikzpicture}[x=1cm,y=1cm,>=Latex,font=\footnotesize]
\path[use as bounding box] (0,0) rectangle (13.6,6.4);
\node[anchor=west,figgray,font=\scriptsize] at (0.2,6.12) {hypothetical event history; horizontal position denotes physical-time order};
\node[anchor=west,figgray] at (0.2,5.53) {original history};

\foreach \x in {2,5,8.2,11.7} {\draw[figgray!22,densely dotted,line width=0.6pt] (\x,1.6)--(\x,4.7);}
\node[draw=figgray!45,fill=figgray!5,rounded corners=3pt,inner sep=5pt,align=center] (old0) at (2,4.7) {checkpoint\\state + covariance};
\node[draw=figgray!45,fill=figgray!5,rounded corners=3pt,inner sep=5pt,align=center] (old2) at (8.2,4.7) {other sensor\\already processed};
\node[draw=figgray!45,fill=figgray!5,rounded corners=3pt,inner sep=5pt,align=center] (oldf) at (11.7,4.7) {former horizon\\state + covariance};
\draw[figgray!50,dashed,line width=0.8pt,-{Latex[length=2mm]}] (old0)--(old2);
\draw[figgray!50,dashed,line width=0.8pt,-{Latex[length=2mm]}] (old2)--(oldf);
\node[figambertext,align=center,anchor=south] at (5,5.15) {late GNSS\\belongs here};
\draw[figambertext,line width=1.05pt,-{Latex[length=2mm]}] (5,5.06)--(5,2.37);
\node[draw=figslate,fill=figslate!10,rounded corners=3pt,inner sep=5pt,align=center,drop shadow={opacity=.10}] (new0) at (2,2) {restore before\\the late event};
\node[draw=figteal,line width=1.2pt,fill=figteal!12,rounded corners=3pt,inner sep=5pt,align=center,drop shadow={opacity=.10}] (new1) at (5,2) {insert GNSS\\once};
\node[draw=figteal,fill=figteal!10,rounded corners=3pt,inner sep=5pt,align=center,drop shadow={opacity=.10}] (new2) at (8.2,2) {replay other\\sensor update};
\node[draw=figteal,line width=1.2pt,fill=figteal!12,rounded corners=3pt,inner sep=5pt,align=center,drop shadow={opacity=.10}] (newf) at (11.7,2) {revised present\\state + covariance};
\draw[figslate,line width=1.1pt,-{Latex[length=2mm]}] (new0) to[out=-15,in=195] (new1);
\draw[figslate,line width=1.1pt,-{Latex[length=2mm]}] (new1) to[out=-15,in=195] (new2);
\draw[figslate,line width=1.1pt,-{Latex[length=2mm]}] (new2) to[out=-15,in=195] (newf);
\draw[figslate,line width=0.9pt,-{Latex[length=2mm]}] (old0) to[out=200,in=160] (new0);

\node[figslate,align=center,anchor=north] at (7.5,1.12) {replay every intervening input AND correction in event-time order};
\node[figgray,align=center,anchor=south,font=\scriptsize] at (11.7,2.62) {same output epoch};
\node[anchor=west,figgray,font=\scriptsize] at (0.2,0.20) {carry covariance with the state; recompute trajectory-dependent gates and linearizations};
\end{tikzpicture}
"""
compile_tikz(NAME, BODY)
write_prov(NAME, script=f'book/figures/{NAME}.py', data_source={
    'kind':'diagram','source':'agent-system/briefs/2026-09-12-timing-technical-contract.md, section 2 rewind and replay',
    'note':'Hypothetical ordered event history, no physical or measured curve; corrected and former histories share the same output epoch.',
    'license':'original book illustration, repository license'},seed=None,
    params={'figure_label':'fig:md-replay','domain_review':'sensor-fusion-expert',
    'caption_proposal':r'The present must descend from the corrected past. In this hypothetical event history, a late GNSS observation belongs before a second sensor update already used by the filter. Restore a checkpoint before the observation, insert it once, and replay every subsequent propagation and correction with its covariance and trajectory-dependent decisions. Both history rows end at the same output epoch; the lower row uses the newly available information.',
    'alt_text_proposal':'Two event-history rows share physical-time positions. The original row joins a checkpoint, an already processed other-sensor correction, and the former horizon. A late GNSS arrow enters between the checkpoint and other sensor. The rebuilt row restores the checkpoint, inserts GNSS once, replays the other sensor update, and reaches a revised present at the same horizon. Propagation arrows connect every step; a note requires both state and covariance and recomputation of gates and linearizations.'})
