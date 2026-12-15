"""Figure: gravity pins two degrees of freedom and leaves heading free
(fig:cs-heading-dof), sec:cs-attitude.

ILLUSTRATION (TikZ, no cache). Geometry is computed here in Python and emitted
as SCREEN-SPACE 2-D TikZ, the same pattern as the Ch5 frame figures, because
that is what buys exact painter's-order control: the DESIGN.md occlusion rule
is a hard rule on iso scenes and this drawing has a ring that must pass BEHIND
the device rather than through it.

CONVENTION, checked at sec:af-representations BEFORE drawing rather than after
(the book has already shipped one gravity-direction error):
  * the book is NED, and gravity is along $+$Down;
  * at rest the accelerometer senses SPECIFIC FORCE, which points UP, opposite
    gravity (03-attitude-filters: "the negated normalized specific force ...
    points down at rest because the sensed force points up").
The drawing therefore puts the gravity arrow COLLINEAR with the local vertical,
pointing down, and labels the up-pointing arrow as the sensed specific force
rather than as gravity. The two are drawn on ONE vertical line so that
"opposite" is a fact of the drawing and not of a caption.

THE MAGNETOMETER SELECTS, IT DOES NOT PIN A THIRD AXIS. Panel (b) draws one
horizontal field arrow choosing one member of the ring. There is no triad
anywhere in this figure, deliberately.

Owed: Tracer and Kalman sign off (section 6 domain sign-off applies).

Run:  python3 book/figures/10_heading_dof.py
"""
import math

from provenance import write_prov
from tikz_compile import compile_tikz

NAME = "10_heading_dof"

# --- isometric screen projection --------------------------------------------
# axes: n = north, e = east, up = -down. Camera sits south-west and above, so
# larger (n + e) plots UP-SCREEN and is FARTHER from the viewer. Painter's
# order therefore runs from large (n + e) to small.
CX, CY = 0.866, 0.5


def P(n, e, up, ox=0.0):
    return (ox + CX * (e - n), CY * (e + n) + up)


def depth(n, e):
    """Larger means farther from the camera."""
    return n + e


R = 15.5          # ring radius, mm
PLANE = 19.0      # half-width of the tangent plane
H = 31.0          # top of the vertical arrow pair, above the device
RIN = 8.2         # heading arrows start OUTSIDE the device, never through it
SLAB = 6.4        # device half-length
PSI = [90.0 * k + 22.5 for k in range(4)] + [90.0 * k + 67.5 for k in range(4)]
PSI.sort()
SELECTED = 112.5  # the heading the field picks out in panel (b)


def fmt(pt):
    return "(%.2f,%.2f)" % pt


def ring_pts(t0, t1, ox, steps=48):
    return [P(R * math.cos(math.radians(t)), R * math.sin(math.radians(t)), 0.0, ox)
            for t in [t0 + (t1 - t0) * i / steps for i in range(steps + 1)]]


def path(pts, style):
    return r"\draw[%s] %s;" % (style, " -- ".join(fmt(p) for p in pts))


def device(ox, psi):
    """A small phone-like slab lying on the plane, its long axis along psi."""
    c, s = math.cos(math.radians(psi)), math.sin(math.radians(psi))
    hl, hw, th = SLAB, SLAB * 0.55, 1.5
    corners = [(+hl, +hw), (+hl, -hw), (-hl, -hw), (-hl, +hw)]
    top = [P(x * c - y * s, x * s + y * c, th, ox) for x, y in corners]
    bot = [P(x * c - y * s, x * s + y * c, 0.0, ox) for x, y in corners]
    out = []
    # side walls first (they sit under the top face), then the top face
    for i in range(4):
        j = (i + 1) % 4
        quad = [top[i], top[j], bot[j], bot[i]]
        out.append(r"\fill[figslate!22] %s -- cycle;" % " -- ".join(fmt(p) for p in quad))
        out.append(path(quad + [top[i]], "figslate!55, line width=0.4pt"))
    out.append(r"\fill[figslate!13] %s -- cycle;" % " -- ".join(fmt(p) for p in top))
    out.append(path(top + [top[0]], "figslate!70, line width=0.6pt"))
    return out


DX = 70.0         # panel spacing: the two tangent planes must not intersect
PANELS = [(0.0, "(a) gravity alone", False),
          (DX, "(b) with a magnetic reference", True)]
body = [r"\begin{tikzpicture}[x=1mm, y=1mm]"]

for ox, title, selected in PANELS:
    # 1. the tangent plane, with a little depth in the shading
    quad = [P(-PLANE, -PLANE, 0, ox), P(-PLANE, PLANE, 0, ox),
            P(PLANE, PLANE, 0, ox), P(PLANE, -PLANE, 0, ox)]
    body.append(r"\shade[top color=figsage!17, bottom color=figsage!4] "
                + " -- ".join(fmt(p) for p in quad) + " -- cycle;")
    body.append(path(quad + [quad[0]], "figsage!35, line width=0.4pt"))

    # 2. FAR half of the ring (the half the device will occlude)
    body.append(path(ring_pts(-45, 135, ox),
                     "figslate!40, line width=0.6pt, "
                     "dash pattern=on 1.4pt off 1.2pt"))

    # 3. candidate headings, far ones first
    far = sorted(PSI, key=lambda t: -depth(math.cos(math.radians(t)),
                                           math.sin(math.radians(t))))
    for t in far:
        if depth(math.cos(math.radians(t)), math.sin(math.radians(t))) <= 0:
            continue
        tip = P(R * math.cos(math.radians(t)), R * math.sin(math.radians(t)), 0.0, ox)
        sel = selected and abs(t - SELECTED) < 1e-6
        col = "figteal" if sel else ("figslate!22" if selected else "figslate!45")
        lw = 1.1 if sel else 0.7
        body.append(r"\draw[-{Latex[length=1.7mm]}, %s, line width=%.2fpt] %s -- %s;"
                    % (col, lw, fmt(P(RIN * math.cos(math.radians(t)),
                                     RIN * math.sin(math.radians(t)), 0.9, ox)),
                       fmt(tip)))

    # 4. the vertical pair, on ONE line: gravity down, sensed specific force up
    # ONE vertical line carries both arrows, in opposite directions and in
    # non-overlapping segments of it, so "opposite" is a fact of the drawing.
    # The gravity head stops clear of the slab or it disappears into the device.
    body.append(r"\draw[figgray!45, line width=0.4pt, dash pattern=on 1.0pt off 1.2pt] %s -- %s;"
                % (fmt(P(0, 0, 4.0, ox)), fmt(P(0, 0, H + 2.5, ox))))
    body.append(r"\draw[-{Latex[length=2.2mm]}, figcoral, line width=1.15pt] %s -- %s;"
                % (fmt(P(0, 0, 17.5, ox)), fmt(P(0, 0, 6.5, ox))))
    body.append(r"\draw[-{Latex[length=2.2mm]}, figteal!75, line width=1.0pt] %s -- %s;"
                % (fmt(P(0, 0, 19.8, ox)), fmt(P(0, 0, H, ox))))

    # 5. the device itself, which occludes whatever passes behind it
    body.extend(device(ox, SELECTED if selected else 22.5))

    # 6. NEAR half of the ring, and the near candidate headings, in front
    body.append(path(ring_pts(135, 315, ox),
                     "figslate!40, line width=0.6pt, "
                     "dash pattern=on 1.4pt off 1.2pt"))
    for t in PSI:
        if depth(math.cos(math.radians(t)), math.sin(math.radians(t))) > 0:
            continue
        tip = P(R * math.cos(math.radians(t)), R * math.sin(math.radians(t)), 0.0, ox)
        sel = selected and abs(t - SELECTED) < 1e-6
        col = "figteal" if sel else ("figslate!22" if selected else "figslate!45")
        lw = 1.1 if sel else 0.7
        body.append(r"\draw[-{Latex[length=1.7mm]}, %s, line width=%.2fpt] %s -- %s;"
                    % (col, lw, fmt(P(RIN * math.cos(math.radians(t)),
                                     RIN * math.sin(math.radians(t)), 0.9, ox)),
                       fmt(tip)))

    body.append(r"\node[anchor=north, font=\scriptsize, text=figink] at (%.2f,%.2f) {%s};"
                % (ox, -2 * PLANE * CY - 5.0, title))

# labels: short ones beside their arrows, the sentences in one footer band
gxu, gyu = P(0, 0, 26.0, 0.0)
gxd, gyd = P(0, 0, 15.2, 0.0)   # clear of the ring arc's top (v = 11)
body.append(r"\node[anchor=west, font=\scriptsize, text=figteal!75, align=left, "
            r"fill=white, inner sep=1.0pt] "
            r"at (%.2f,%.2f) {specific force\\at rest};" % (gxu + 2.0, gyu))
# fill=white like its specific-force sibling + a touch more clearance: the
# ring arc's top passes right behind this label (Vista 2026-08-26 (a) flag;
# pixel check: no glyph strike, but the clearance was ~5 pt and the arc ghosts
# through the unbacked text).
# Exterior upper-left callout: no plane edge is masked.
body.append(r"\node[anchor=east, font=\scriptsize, text=figcoral, align=right, "
            r"inner sep=1.2pt] (gravitylabel) "
            r"at (-10,26) {gravity,\\along $+$Down};")
body.append(r"\draw[figcoral!65, line width=0.4pt] (gravitylabel.south east) "
            r"to[out=-50,in=180] (-0.7,14.0);")

sx, sy = P(R * math.cos(math.radians(SELECTED)), R * math.sin(math.radians(SELECTED)),
           0.0, DX)
body.append(r"\draw[figteal!55, line width=0.4pt] (%.2f,%.2f) -- (%.2f,%.2f);"
            % (sx + 3.4, sy + 7.1, sx + 1.0, sy + 1.1))
body.append(r"\node[anchor=south west, font=\scriptsize, text=figteal, align=left, "
            r"inner sep=1.0pt] "
            r"at (%.2f,%.2f) {the field\\selects one};" % (sx + 3.0, sy + 7.4))

body.append(r"\end{tikzpicture}")

compile_tikz(NAME, "\n".join(body))

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "generator": "illustration/TikZ, geometry computed in this script and "
                     "emitted as screen-space 2-D for painter's-order control",
        "dataset": "none: concept illustration, no corpus",
        "version": f"book/figures/{NAME}.py",
        "license": "n/a",
        "cached_array": None,
        "note": "CONVENTION CHECKED BEFORE DRAWING (sec:af-representations, "
                "03-attitude-filters): the book is NED, gravity is along +Down, "
                "and the accelerometer senses SPECIFIC FORCE, which points UP at "
                "rest. The gravity arrow is drawn collinear with the local "
                "vertical and pointing down; the up arrow is labelled specific "
                "force, never gravity; both sit on ONE dashed vertical so that "
                "'opposite' is a property of the drawing. OCCLUSION: the ring is "
                "split at its far/near halves and the candidate-heading arrows "
                "are painted far-first, then the device, then the near half, so "
                "the ring passes BEHIND the device and no arrow slices through "
                "it. NO TRIAD anywhere: the magnetometer arrow SELECTS a member "
                "of the ring rather than pinning a third axis. Domain sign-off "
                "owed: Tracer, and Kalman.",
    },
    seed=None,
    params={
        "projection": "isometric, u = 0.866 (e - n), v = 0.5 (e + n) + up",
        "ring_radius_mm": R,
        "candidate_headings_deg": PSI,
        "selected_heading_deg": SELECTED,
        "gravity_direction": "+Down (collinear with the local vertical)",
        "up_arrow": "specific force sensed at rest (= -gravity)",
    },
)
