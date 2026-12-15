r"""Figure: 3D / isometric PCB placement diagram (fig:board-placement).

ISOMETRIC redesign (2026-07-07): replaces the flat top-down diagram with a
genuine 3-D board view using the shared illustration KIT (illustration_kit.tex
`bookiso` + `\isoslab`). The argument is spatial, so a 3-D board reads it best:

  - a PCB (green extruded slab) carries the noisy subsystems -- speaker,
    processor, battery, display connector, radio/antenna -- as small coral
    extruded blocks clustered at ONE end, sitting on a coral keep-out (EMI)
    zone tinted on the board top;
  - the MAGNETOMETER sits alone in a QUIET CORNER at the far end (teal zone),
    obviously far from every noise source, with a clearance dimension arrow
    spanning the gap;
  - the IMU sits on a stiff MOUNTING BOSS (a raised pedestal), away from the
    flexy board edge.

The display-ON -> heading-glitch co-timing story lives ONLY in a small 2-D
inset below the board (a schematic, not a logged trace), so the main board
stays a clean placement illustration.

Occlusion is painter's-ordered: the board slab first, then the zone tints, then
the component blocks drawn BACK-to-FRONT (by descending screen height key
0.45*x - 0.38*y) so a nearer block correctly occludes one behind it. Component
labels are upright (screen-coord scope) with short leaders, placed in clear
space around the board.

TikZ diagram (no numeric data to cache); `.prov.json` sidecar still emitted per
the mandatory figure-provenance ruling. Conceptual layout illustration (no
physical vector asserted) -> a quick imu-mems glance that the "quiet corner far
from noise + IMU on a stiff boss" placement logic reads sensibly is welcome; no
formal sign-off owed.

Run:  python3 figures/01_board_placement.py
"""
from tikz_compile import compile_tikz
from provenance import write_prov

NAME = "01_board_placement"

# ---- isometric projection (bookiso), for computing upright label anchors ----
def proj(x, y, z):
    return (0.80 * x + 0.92 * y, 0.45 * x - 0.38 * y - 1.00 * z)


# ---- components: name, x0, y0, dx, dy, height, kind ----
# kind drives the fill: 'noise' (coral), 'mag' (teal), 'imu' (slate).
NOISE = [
    ("speaker",            0.5, 0.4, 1.2, 1.1, 0.50),
    ("processor",          0.5, 2.9, 1.2, 1.3, 0.75),
    ("battery",            2.1, 0.4, 1.5, 1.6, 0.60),
    ("display\\connector", 2.2, 3.1, 1.4, 1.0, 0.32),
    ("radio /\\antenna",   3.9, 3.4, 1.0, 1.1, 0.46),
]
BOARD = dict(x0=0.0, y0=0.0, dx=8.3, dy=5.0, h=0.22)
MAG = dict(name="magnetometer", x0=6.4, y0=3.0, dx=1.3, dy=1.2, h=0.40)
IMU = dict(name="IMU", x0=5.6, y0=0.5, dx=1.3, dy=1.3, h=0.34)
BOSS_H = 0.85   # stiff mounting boss (pedestal) height under the IMU


def slab(x0, y0, oz, dx, dy, dz, topfill, sidefill):
    return (f"  \\isoslab{{{x0:.3f}}}{{{y0:.3f}}}{{{oz:.3f}}}"
            f"{{{dx:.3f}}}{{{dy:.3f}}}{{{dz:.3f}}}{{{topfill}}}{{{sidefill}}}\n")


def zone(x0, y0, x1, y1, fill, edge):
    """Tinted keep-out / quiet region on the board top face (z=-0.005)."""
    z = -0.005
    return (f"  \\fill[{fill}] ({x0:.2f},{y0:.2f},{z}) -- ({x1:.2f},{y0:.2f},{z})"
            f" -- ({x1:.2f},{y1:.2f},{z}) -- ({x0:.2f},{y1:.2f},{z}) -- cycle;\n"
            f"  \\draw[{edge}, dashed, line width=0.5pt, line join=round]"
            f" ({x0:.2f},{y0:.2f},{z}) -- ({x1:.2f},{y0:.2f},{z})"
            f" -- ({x1:.2f},{y1:.2f},{z}) -- ({x0:.2f},{y1:.2f},{z}) -- cycle;\n")


# ---------- assemble the board scene ----------
scene = ""
# 1) board slab (top at z=0, extrudes to +z away from viewer)
scene += slab(BOARD["x0"], BOARD["y0"], 0.0, BOARD["dx"], BOARD["dy"], BOARD["h"],
              "figsage!16", "figsage!30")
# 2) zone tints on the board top (under the components)
scene += zone(0.25, 0.20, 5.15, 4.65, "figcoral!13", "figcoral!70")   # keep-out (EMI)
scene += zone(6.05, 2.75, 8.05, 4.70, "figteal!15", "figteal!70")     # quiet corner

# 3) mounting boss under the IMU (drawn before the IMU chip; it is the tallest
#    structure so it sits at the back of the draw order by its key anyway)
boss = dict(x0=IMU["x0"] - 0.05, y0=IMU["y0"] - 0.05,
            dx=IMU["dx"] + 0.10, dy=IMU["dy"] + 0.10, h=BOSS_H)

# 4) collect all blocks with a back-to-front key = 0.45*xc - 0.38*yc (desc)
blocks = []
for name, x0, y0, dx, dy, h in NOISE:
    blocks.append(("noise", name, x0, y0, dx, dy, h))
blocks.append(("mag", MAG["name"], MAG["x0"], MAG["y0"], MAG["dx"], MAG["dy"], MAG["h"]))
# the IMU boss + chip are drawn as a pair, keyed on the chip centre
blocks.append(("imu", IMU["name"], IMU["x0"], IMU["y0"], IMU["dx"], IMU["dy"], IMU["h"]))

def key(b):
    _, _, x0, y0, dx, dy, _ = b
    xc, yc = x0 + dx / 2, y0 + dy / 2
    return 0.45 * xc - 0.38 * yc

blocks.sort(key=key, reverse=True)   # back (high) first

FILLS = {
    "noise": ("figcoral!24", "figcoral!42"),
    "mag":   ("figteal!30", "figteal!48"),
    "imu":   ("figslate!26", "figslate!42"),
}
label_anchors = {}   # name -> (sx, sy) top-centre screen point (z=-h)
for kind, name, x0, y0, dx, dy, h in blocks:
    if kind == "imu":
        # boss pedestal first (behind/under), then the IMU chip on its top.
        # boss extrudes UP toward viewer to height BOSS_H: top face at z=-BOSS_H
        scene += slab(boss["x0"], boss["y0"], -BOSS_H, boss["dx"], boss["dy"], BOSS_H,
                      "figgray!22", "figgray!38")
        # IMU chip sits on the boss top (z=-BOSS_H), extrudes a further h
        tf, sf = FILLS["imu"]
        scene += slab(x0, y0, -BOSS_H - h, dx, dy, h, tf, sf)
        xc, yc = x0 + dx / 2, y0 + dy / 2
        # top face is at z=-(BOSS_H+h) (toward viewer) -> pass the true z
        label_anchors[name] = proj(xc, yc, -(BOSS_H + h))
    else:
        tf, sf = FILLS[kind]
        scene += slab(x0, y0, -h, dx, dy, h, tf, sf)
        xc, yc = x0 + dx / 2, y0 + dy / 2
        label_anchors[name] = proj(xc, yc, -h)   # top face z=-h (toward viewer)

# ---- clearance dimension arrow on the board top, keep-out edge -> mag ----
cl_a = proj(5.15, 3.55, -0.02)
cl_b = proj(6.35, 3.55, -0.02)
cl_mid = ((cl_a[0] + cl_b[0]) / 2, (cl_a[1] + cl_b[1]) / 2)

# ---- upright labels (screen-coord scope). Hand-placed leaders for clarity. ----
# Each entry: (text, color/opts, screen x, screen y, anchor, leader-to screen pt or None)
def L(text, opts, sx, sy, anchor, leadto=None):
    node = (f"    \\node[{opts}, anchor={anchor}] (callout) at ({sx:.2f},{sy:.2f}) {{{text}}};\n")
    if leadto is not None:
        node += (f"    \\draw[figgray, line width=0.4pt] (callout) -- "
                 f"({leadto[0]:.2f},{leadto[1]:.2f});\n")
    return node

lab = ""
NB = r"font=\scriptsize, figink, align=center"
# The three broad faces hold their names; the narrow display/radio faces
# have two separate external callout lanes below the board, with short leaders.
for _nm in ("speaker", "processor", "battery"):
    a = label_anchors[_nm]
    lab += L(_nm, NB, a[0], a[1], "center")
for _nm, sx, sy in [("display\\connector", 5.8, -2.0),
                     ("radio /\\antenna", 8.5, -1.2)]:
    a = label_anchors[_nm]
    lab += L(_nm.replace("\\", "\\\\"), NB, sx, sy, "north", a)

# role labels: magnetometer (above its chip) + quiet-corner note (to the right,
# outside the board), IMU + boss folded into ONE stacked label above the IMU.
mg = label_anchors["magnetometer"]
lab += L(r"\textbf{magnetometer}\\\scriptsize\itshape quiet corner, far from EMI",
         r"font=\footnotesize, figteal, align=center",
         mg[0] + 0.15, 3.35, "south", mg)
im = label_anchors["IMU"]
lab += L(r"\textbf{IMU}\\\scriptsize\itshape on a stiff mounting boss",
         r"font=\footnotesize, figslate, align=center",
         im[0], im[1] + 0.40, "south")

# keep-out zone label (above the board, upper-left); leader drops onto the EMPTY
# coral strip at the zone's front-left corner (left of the speaker) so it never
# crosses a component block.
ko_lead = proj(0.35, 0.35, -0.01)   # front-left corner of the coral zone (clear)
lab += L(r"keep-out (EMI) zone",
         r"font=\scriptsize\itshape, figcoral", 0.2, 2.25, "south",
         (ko_lead[0], ko_lead[1]))

# clearance label (above the dimension arrow, teal)
lab += L(r"clearance", r"font=\scriptsize, figteal",
         11.2, -0.10, "east", cl_mid)

BODY = r"""
\begin{tikzpicture}[bookiso]
@SCENE@
  % ---- clearance dimension arrow on the board top (keep-out edge -> mag) ----
  \draw[{Latex[length=2mm]}-{Latex[length=2mm]}, figteal, line width=0.8pt]
    (5.15,3.55,0.02) -- (6.35,3.55,0.02);

  % ---- upright labels + leaders (screen-coord scope) ----
  \begin{scope}[x={(1cm,0cm)}, y={(0cm,1cm)}]
@LAB@  \end{scope}

  % ================= inset: display-ON -> heading glitch (2-D schematic) =====
  % pushed well below the board's front corner (~screen y -2.1) so it never
  % overlaps the 3-D board.
  \begin{scope}[x=1cm, y=1cm, shift={(-0.3,-5.8)}]
    \draw[thick, rounded corners=1pt] (0,-0.70) rectangle (9.4,2.55);
    \node[font=\footnotesize\bfseries, anchor=north west] at (0.22,2.35)
      {Co-timing: display ON $\to$ heading glitch};
    % display-ON step
    \draw[figamber, thick] (0.5,1.32) -- (3.0,1.32) -- (3.0,1.58) -- (6.5,1.58);
    \node[figamber, font=\footnotesize, anchor=west] at (6.65,1.58) {display ON};
    % mag heading trace with a coincident glitch
    \draw[figslate, thick]
      (0.5,0.55) .. controls (1.4,0.6) and (2.4,0.5) .. (2.9,0.55)
      -- (3.0,1.00) -- (3.1,0.28)
      .. controls (3.8,0.55) and (5.4,0.5) .. (6.5,0.55);
    \node[figslate, font=\footnotesize, anchor=west] at (6.65,0.55) {mag heading};
    \draw[figgray, dashed] (3.0,0.15) -- (3.0,1.74);
    \node[font=\scriptsize, figink, anchor=north] at (4.7,-0.10)
      {glitch coincident with the display-ON edge (a transient, not calibratable)};
  \end{scope}
\end{tikzpicture}
"""

BODY = BODY.replace("@SCENE@", scene).replace("@LAB@", lab)

compile_tikz(NAME, BODY)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "diagram",
        "note": "conceptual 3-D/isometric TikZ schematic (illustration_kit bookiso + "
                "isoslab): PCB slab carrying noisy blocks (speaker/processor/battery/"
                "display connector/radio) on a coral keep-out (EMI) zone at one end, the "
                "magnetometer alone in a teal quiet corner far away (clearance dimension "
                "arrow), the IMU on a stiff mounting boss; display-ON->heading-glitch "
                "co-timing shown ONLY in a 2-D inset. Layout illustration, no physical "
                "vector asserted (imu-mems glance welcome, no formal sign-off). No data.",
    },
    seed=None,
    params={"style_source": "book/figures/tikzstyle.tex + illustration_kit.tex"},
)
