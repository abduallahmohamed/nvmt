"""Illustration: lowering a global GNSS fix into the local NED frame
(fig:gnss-frame-chain), sec:gnss-frames.

Companion to fig:gnss-ecef-geodetic. That figure NAMES the three global frames;
this one LOWERS the fix from global to the local NED tangent plane the IMU uses,
and shows the one subtlety that has historically been drawn wrong: the Down axis
is the INWARD ELLIPSOID NORMAL (where gravity nearly points), NOT a line to the
Earth's centre.

Three regions (computed in Python, emitted as screen-space 2-D TikZ):
  (1) a compact globe (same camera as fig:gnss-ecef-geodetic) with the ECEF triad
      from the centre and an anchor A on the near surface; at A the inward normal
      (Down) is drawn as a short arrow into the Earth, with the geocentric line
      A->O dotted alongside as a foil -- Down visibly misses the centre.
  (2) a magnified NED tangent-plane callout at A: the plane touches the ellipsoid,
      carrying the North-East-Down triad (North tangent along the meridian toward
      the pole, East tangent eastward, Down along the inward normal, into the
      Earth). A faint gravity vector g is drawn COLLINEAR with Down (Ch1 NED:
      g^n = (0,0,+g), i.e. purely along +Down). N x E = D (right-handed), matching
      Ch1. Label: "Down = ellipsoid normal ~ gravity".
  (3) the practitioner transform chain as a footer pipeline:
      geodetic (phi,lambda,h) --closed form--> ECEF (x,y,z)
        --rotate by anchor lat/lon + translate to A--> NED (n,e,d);
      the reverse ECEF->geodetic is iterative (Bowring), and running the chain
      BACK to report a lat/lon is where precision can quietly leak (forward-ref
      Ch6, sec:ot-frames -- drawn as a warm amber field-note panel).

HARD CORRECTNESS RULE (this figure class had a gravity != Down defect before):
Down is the ellipsoid-surface normal at A, which for an oblate ellipsoid does NOT
pass through the centre; gravity is drawn collinear with Down, never as a separate
direction. Physics figure -> navigation-gps (Nova) sign-off (_shared.md "GNSS /
global frames" + "local tangent = the book's navframe (NED)").

Oblateness is exaggerated (as in the companion) so the normal visibly departs
from the geocentric line; disclosed in-figure + caption + prov.

Run:  python3 figures/05_frame_chain.py
"""
import numpy as np
from scipy.spatial import ConvexHull
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "05_frame_chain"

# ---- ellipsoid + orthographic camera (same convention as the companion) -----
A = 1.75                     # equatorial radius (display cm) -- compact globe
FLAT = 0.20
C = A * (1.0 - FLAT)
E2 = 1.0 - (C / A) ** 2
AZ, EL = np.radians(20.0), np.radians(20.0)
U_R = np.array([-np.sin(AZ), np.cos(AZ), 0.0])
U_U = np.array([-np.sin(EL) * np.cos(AZ), -np.sin(EL) * np.sin(AZ), np.cos(EL)])
VIEW = np.array([np.cos(EL) * np.cos(AZ), np.cos(EL) * np.sin(AZ), np.sin(EL)])
GC = np.array([-1.9, 1.35])              # globe centre offset on the canvas


def proj(P):
    P = np.asarray(P, float)
    return np.array([P @ U_R, P @ U_U]) + GC


def surf(phi, lam, h=0.0):
    N = A / np.sqrt(1.0 - E2 * np.sin(phi) ** 2)
    return np.array([(N + h) * np.cos(phi) * np.cos(lam),
                     (N + h) * np.cos(phi) * np.sin(lam),
                     (N * (1.0 - E2) + h) * np.sin(phi)])


def nrm(phi, lam):
    return np.array([np.cos(phi) * np.cos(lam),
                     np.cos(phi) * np.sin(lam), np.sin(phi)])


def near(n):
    return float(n @ VIEW) > 0.02


def xy(p):
    return f"({p[0]:.3f},{p[1]:.3f})"


# ---- globe silhouette -------------------------------------------------------
_s = np.array([proj(surf(ph, la))
               for ph in np.linspace(-np.pi / 2, np.pi / 2, 34)
               for la in np.linspace(0, 2 * np.pi, 70)])
_hull = _s[ConvexHull(_s).vertices]
sil = " -- ".join(xy(p) for p in _hull) + " -- cycle"


def gratline(kind, val, other):
    segs, cur = [], []
    for o in other:
        (ph, la) = (o, val) if kind == "mer" else (val, o)
        if near(nrm(ph, la)):
            cur.append(proj(surf(ph, la)))
        else:
            if len(cur) > 1:
                segs.append(cur)
            cur = []
    if len(cur) > 1:
        segs.append(cur)
    return segs


def emit_grat():
    out = ""
    phr = np.linspace(-np.pi / 2, np.pi / 2, 90)
    lar = np.linspace(0, 2 * np.pi, 180)
    for la in np.radians(np.arange(-150, 181, 45)):
        for seg in gratline("mer", la, phr):
            out += "  \\draw[figslate!26,line width=0.3pt] " + \
                   " -- ".join(xy(p) for p in seg) + ";\n"
    for ph in np.radians([-45, 0, 45]):
        for seg in gratline("par", ph, lar):
            w = "figslate!40,line width=0.5pt" if ph == 0 else "figslate!26,line width=0.3pt"
            out += f"  \\draw[{w}] " + " -- ".join(xy(p) for p in seg) + ";\n"
    return out


# equatorial disk
_eq = [proj(np.array([A * np.cos(t), A * np.sin(t), 0.0]))
       for t in np.linspace(0, 2 * np.pi, 90)]
eq_disk = " -- ".join(xy(p) for p in _eq) + " -- cycle"

# ECEF triad
O = np.zeros(3)
Os = proj(O)
XE, YE, ZE = np.array([A * 1.32, 0, 0]), np.array([0, A * 1.32, 0]), np.array([0, 0, C * 1.34])

# anchor A on the near surface (mid-northern latitude, front)
PHI0, LAM0 = np.radians(44.0), np.radians(34.0)
Apt = surf(PHI0, LAM0)
nA = nrm(PHI0, LAM0)
As = proj(Apt)
Din = proj(Apt - 0.95 * nA)               # inward Down arrow tip (into the Earth)

# ---- (2) NED tangent-plane zoom: its own clean local iso projection ---------
ZC = np.array([4.15, 2.35])               # zoom centre on the canvas
# local iso basis (screen vectors): North up-right, East down-right, Down down
bN = np.array([0.60, 0.42])
bE = np.array([0.92, -0.30])
bD = np.array([0.0, -1.05])


def isoNED(n, e, d):
    return ZC + n * bN + e * bE + d * bD


L = 1.15                                   # tangent-plane half-size
# plane corners (N-E plane, d=0)
pc = [isoNED(-L, -L, 0), isoNED(L, -L, 0), isoNED(L, L, 0), isoNED(-L, L, 0)]
plane = " -- ".join(xy(p) for p in pc) + " -- cycle"
# shallow convex ellipsoid-surface arc the plane is tangent to (a hint of curvature)
arc = [isoNED(t, 0, 0.14 * (t / L) ** 2) for t in np.linspace(-L * 1.15, L * 1.15, 24)]
surf_arc = " -- ".join(xy(p) for p in arc)
# triad tips
Ntip, Etip, Dtip = isoNED(1.45, 0, 0), isoNED(0, 1.45, 0), isoNED(0, 0, 1.35)
gtip = isoNED(0.42, 0.42, 1.15)            # gravity, offset but PARALLEL to Down
gbase = isoNED(0.42, 0.42, 0.0)

# magnifier leaders: from anchor A to the plane edge facing the globe (n = -L)
zbub_a = isoNED(-L, -L, 0)
zbub_b = isoNED(-L, L, 0)

# ---- (3) chain pipeline (footer) -------------------------------------------
BY = -3.10                                  # pipeline baseline y
bx = [-1.50, 2.35, 6.20]                    # block left-x anchors
BW, BH = 2.55, 0.95

BODY = rf"""
\begin{{tikzpicture}}[>={{Latex[length=2.4mm]}}, line cap=round, line join=round]

  %% ================= (1) compact globe with ECEF triad + anchor A ==========
  \fill[figslate!7] {sil};
  \draw[figslate!28,line width=0.5pt] {sil};
  \fill[figslate!16,opacity=0.60] {eq_disk};
  \draw[figslate!42,line width=0.4pt] {eq_disk};
{emit_grat()}
  %% ECEF triad
  \draw[figslate,line width=1.1pt,-{{Latex[length=2.2mm]}}] {xy(Os)} -- {xy(proj(XE))};
  \draw[figslate,line width=1.1pt,-{{Latex[length=2.2mm]}}] {xy(Os)} -- {xy(proj(YE))};
  \draw[figslate,line width=1.1pt,-{{Latex[length=2.2mm]}}] {xy(Os)} -- {xy(proj(ZE))};
  \fill[figink] {xy(Os)} circle (1.3pt);
  \node[font=\scriptsize,figslate,anchor=north] at {xy(proj(XE) + np.array([0.0,-0.08]))} {{$x_e$}};
  \node[font=\scriptsize,figslate,anchor=west] at {xy(proj(YE) + np.array([0.07,0.0]))} {{$y_e$}};
  \node[font=\scriptsize,figslate,anchor=west] at {xy(proj(ZE) + np.array([0.09,0.0]))} {{$z_e$}};
  %% anchor A: inward Down normal (into Earth); dotted geocentric line to O is a
  %% silent foil -- Down (teal) visibly does NOT point at the centre O.
  \draw[figgray!55,line width=0.5pt,densely dotted] {xy(As)} -- {xy(Os)};
  \draw[figteal,line width=1.3pt,-{{Latex[length=2.0mm]}}] {xy(As)} -- {xy(Din)};
  \fill[figcoral] {xy(As)} circle (2.1pt);
  \node[font=\small\bfseries,figink,anchor=south west] at {xy(As + np.array([0.10,0.05]))} {{$A$}};
  \node[font=\scriptsize,figteal,anchor=north,align=center] at {xy(Din + np.array([-0.04,-0.04]))} {{Down}};
  \node[font=\footnotesize\bfseries,figink,anchor=south] at {xy(proj(ZE) + np.array([-0.20,0.34]))} {{global fix at $A$}};

  %% ================= (2) NED tangent-plane zoom (the hero) =================
  %% magnifier leaders from A to the plane edge facing the globe
  \draw[figgray!45,line width=0.4pt,dashed] {xy(As)} -- {xy(zbub_a)};
  \draw[figgray!45,line width=0.4pt,dashed] {xy(As)} -- {xy(zbub_b)};
  %% tangent plane (soft sage tint + depth)
  \shade[top color=figsage!20, bottom color=figsage!6] {plane};
  \draw[figsage!55,line width=0.5pt] {plane};
  %% gravity g, offset but COLLINEAR (parallel) with Down
  \draw[figgray!60,line width=0.7pt,dashed] {xy(gbase)} -- {xy(gbase + np.array([0,-0.60]))};
  \draw[figgray!75,line width=0.9pt,-{{Latex[length=2.0mm]}}] {xy(gbase + np.array([0,-0.60]))} -- {xy(gtip)};
  \node[font=\scriptsize,figgray,anchor=west] at {xy(0.5*(gbase+gtip) + np.array([0.10,0.0]))} {{$g$}};
  %% NED triad
  \draw[figslate,line width=1.4pt,-{{Latex[length=2.6mm]}}] {xy(ZC)} -- {xy(Ntip)};
  \draw[figamber,line width=1.4pt,-{{Latex[length=2.6mm]}}] {xy(ZC)} -- {xy(Etip)};
  \draw[figteal!65,line width=1.0pt,dashed] {xy(ZC)} -- {xy(ZC + np.array([0,-0.66]))};
  \draw[figteal,line width=1.6pt,-{{Latex[length=2.6mm]}}] {xy(ZC + np.array([0,-0.66]))} -- {xy(Dtip)};
  \fill[figink] {xy(ZC)} circle (1.6pt);
  \node[font=\small\bfseries,figslate,anchor=south west] at {xy(Ntip + np.array([0.04,0.04]))} {{North}};
  \node[font=\small\bfseries,figamber,anchor=west] at {xy(Etip + np.array([0.08,0.0]))} {{East}};
  \node[font=\small\bfseries,figteal,anchor=north east] at {xy(Dtip + np.array([-0.06,-0.04]))} {{Down}};
  \node[font=\scriptsize,figteal,align=left,anchor=north west,text width=33mm]
    at {xy(Dtip + np.array([0.42,-0.18]))}
    {{\textbf{{Down}} $=$ inward ellipsoid normal $\approx$ gravity $g$; \;$N\times E=D$.}};
  \node[font=\footnotesize\bfseries,figink,anchor=south] at {xy(ZC + np.array([0.10,1.28]))} {{local NED tangent plane}};

  %% ================= (3) transform-chain pipeline (footer) =================
  \node[warmblock,draw=figslate,fill=figslate!12,anchor=south west,text width=28mm]
    at ({bx[0]:.2f},{BY:.2f}) (geod) {{\textbf{{geodetic}}\\$(\varphi,\lambda,h)$}};
  \node[warmblock,draw=figslate,fill=figslate!12,anchor=south west,text width=28mm]
    at ({bx[1]:.2f},{BY:.2f}) (ecef) {{\textbf{{ECEF}}\\$(x,y,z)$}};
  \node[warmblock,warmhero,draw=figteal,fill=figteal!12,anchor=south west,text width=28mm]
    at ({bx[2]:.2f},{BY:.2f}) (ned) {{\textbf{{local NED}}\\$(n,e,d)$}};
  \draw[warmflow,figslate] (geod.north) -- ++(0,0.60) -| (ecef.north);
  \node[font=\scriptsize,figink,anchor=south] at (2.05,{BY+2.02:.2f}) {{closed form}};
  \draw[warmflow,figteal] (ecef.north east) -- ++(0,1.15) -| (ned.north);
  \node[font=\scriptsize,figink,align=center,anchor=south] at (5.90,{BY+2.54:.2f})
    {{rotate to $A$, $+$ translate}};
  %% reverse / iterative note (below the first hop)
  \draw[warmflow, figgray] ($(ecef.south west)+(-0.05,0.05)$) to[bend left=20]
    node[below,font=\scriptsize,figgray,yshift=-1pt] {{iterative (Bowring)}}
    ($(geod.south east)+(0.05,0.05)$);

  %% forward-ref to Ch6 precision loss (warm amber field-note panel, below NED)
  \node[warmnote,anchor=north west,text width=44mm] at ({bx[2]-0.10:.2f},{BY-0.28:.2f}) (fr)
    {{Reporting a fix runs the chain \emph{{back}}; done carelessly, this
      quietly loses precision (the outdoor-tracking chapter).}};
  \draw[warmlead] (fr.north west) to[bend left=22] (ned.south);
\end{{tikzpicture}}
"""

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "note": "TikZ line-art (illustration/TikZ), no measured data; 3-D globe "
                "geometry computed in Python (orthographic camera, same convention "
                "as 05_ecef_geodetic) + a clean local iso for the NED zoom, emitted "
                "as screen-space 2-D coords for occlusion control. (1) compact globe "
                "with ECEF triad + anchor A; at A the inward normal (Down, teal) is "
                "drawn into the Earth with the geocentric line A->O dotted as a foil "
                "(Down visibly misses the centre). (2) magnified NED tangent plane at "
                "A: North (tangent, meridian/pole), East (tangent, eastward), Down "
                "(inward normal, into Earth); gravity g drawn COLLINEAR with Down "
                "(Ch1 NED g^n=(0,0,+g)); N x E = D. (3) footer pipeline geodetic "
                "-> ECEF (closed form) -> NED (rotate to A + translate), reverse "
                "ECEF->geodetic iterative (Bowring); amber forward-ref panel to Ch6 "
                "precision loss. HARD RULE: Down = ellipsoid normal (not to centre), "
                "gravity collinear with Down (the historic gravity!=Down defect "
                "class). Oblateness exaggerated (disclosed). Concept/physics figure "
                "-> navigation-gps (Nova) sign-off.",
    },
    seed=None,
    params={"ellipsoid_equatorial_A": A, "drawn_flattening": FLAT,
            "camera_az_deg": 20.0, "camera_el_deg": 20.0,
            "anchor_geodetic_lat_deg": 44.0, "anchor_geodetic_lon_deg": 34.0,
            "ned_zoom_iso_basis": {"N": bN.tolist(), "E": bE.tolist(), "D": bD.tolist()},
            "style_source": "book/figures/tikzstyle.tex"},
)
