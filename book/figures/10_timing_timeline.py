"""Concept: sampling rate and measurement age describe different intervals.

LAYOUT PLAN (centimetres, fixed 13.6 cm width). Panel (a), y=4.5..6.2:
IMU tick lane at 5.65 and GNSS lane at 4.9, left labels x=0, marks x=3..12.
Panel (b), y=0..3.7: common clock x=3..12, tm=4, ta=8, tf=11.
Two separated duration arrows below; epoch labels above have disjoint boxes.
Z order: scaffold baselines, ticks/guides, colored epoch dots/arrows, labels.
No measured data: explicitly hypothetical chronology from Kalman's contract.
"""
from tikz_compile import compile_tikz
from provenance import write_prov
NAME = '10_timing_timeline'
BODY = r"""
\begin{tikzpicture}[x=1cm,y=1cm,>=Latex,font=\small]
\path[use as bounding box] (0,0) rectangle (13.6,6.45);
\node[anchor=west,figgray,font=\scriptsize] at (0,6.25) {(a)};
\node[anchor=west,figslate,align=left] at (0.35,5.65) {IMU\\200 Hz};
\node[anchor=west,figteal,align=left] at (0.35,4.85) {GNSS\\10 Hz};
\draw[figgray!25,line width=0.6pt] (3,5.65)--(12,5.65);
\draw[figgray!25,line width=0.6pt] (3,4.85)--(12,4.85);
\foreach \i in {0,...,40} {\draw[figslate,line width=0.65pt] ({3+0.225*\i},5.55)--({3+0.225*\i},5.75);}
\foreach \x in {3,7.5,12} {\fill[figteal] (\x,4.85) circle (2.2pt);}
\node[anchor=west,figgray,font=\scriptsize] at (3,4.32) {regular measurement epochs: each stream has its own period};
\node[anchor=west,figgray,font=\scriptsize] at (0,3.67) {(b)};
\node[anchor=west,figgray,align=left] at (0.35,2.38) {one common\\clock};
\draw[figgray!55,line width=0.7pt,-{Latex[length=2mm]}] (3,2.38)--(12.9,2.38);
\foreach \x in {4,8,11} {\draw[figgray!30,densely dotted] (\x,0.65)--(\x,2.38);}
\fill[figteal] (4,2.38) circle (2.4pt);
\fill[figamber] (8,2.38) circle (2.4pt);
\fill[figslate] (11,2.38) circle (2.4pt);
\node[figteal,align=center,anchor=south] at (4,2.62) {measurement\\epoch $t_m$};
\node[figambertext,align=center,anchor=south] at (8,2.62) {arrival\\time $t_a$};
\node[figslate,align=center,anchor=south] at (11,2.62) {state/output\\epoch $t_f$};
\draw[figambertext,line width=0.9pt,{Latex[length=1.8mm]}-{Latex[length=1.8mm]}] (4,1.82)--(8,1.82);
\node[figambertext,anchor=north,font=\footnotesize] at (6,1.72) {latency $t_a-t_m$};
\draw[figteal,line width=1.3pt,{Latex[length=1.8mm]}-{Latex[length=1.8mm]}] (4,0.78)--(11,0.78);
\node[figteal,anchor=north,font=\footnotesize] at (7.5,0.68) {age relative to the filter $t_f-t_m$};
\node[figgray,anchor=west,font=\scriptsize] at (0.35,0.10) {hypothetical schedule; (b) spacings are schematic, with a predictor ahead of arrival};
\end{tikzpicture}
"""
compile_tikz(NAME, BODY)
write_prov(NAME, script=f'book/figures/{NAME}.py', data_source={
    'kind':'diagram', 'source':'agent-system/briefs/2026-09-12-timing-technical-contract.md, sections 1-2',
    'note':'Hypothetical regular 200 Hz IMU and 10 Hz GNSS cadence; three clock-epoch definitions. Panel b is schematic, not measured latency; tf>ta depicts a predictor. No physics or measured quantities computed.',
    'license':'original book illustration, repository license'}, seed=None,
    params={'figure_label':'fig:md-timeline','domain_review':'sensor-fusion-expert',
    'caption_proposal':r'Sampling period and measurement age answer different questions. (a) Hypothetical 200 Hz IMU and 10 Hz GNSS streams produce observations at different intervals. (b) Transport latency ends at arrival, while the age of the observation ends at the epoch represented by the estimate. The schematic shows a predictor with $t_f>t_a$; the two intervals coincide only when $t_f=t_a$.',
    'alt_text_proposal':'Two panels. Dense IMU ticks and sparse GNSS dots show regular sampling at different rates. A separate common-clock timeline marks measurement epoch, arrival time, and state/output epoch. One span runs from measurement to arrival and is labelled latency. A longer span runs from measurement to output epoch and is labelled age relative to the filter. The chronology is hypothetical and the predictor is ahead of arrival.'})
