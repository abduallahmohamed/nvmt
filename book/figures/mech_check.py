"""Endpoint guards for flexure / suspension geometry in TikZ figure scripts.

WHY THIS EXISTS, AND WHY IT IS CODE RATHER THAN A SENTENCE IN A SIDECAR
(imu-mems, 2026-09-19). `fig:accel-proofmass` draws its proof mass DISPLACED,
which is the whole point of the figure -- the mass lags the frame. That
displacement means the two folded-beam flexures are no longer mirror images of
each other, even though both paths were written as if they were. The right one
silently stopped 1.30 units short of the displaced face, about 36 pt on the
printed page with no ink between, so the figure said the proof mass was sprung
on one side only. A reviewer caught it by eye; nothing in the script could.

THE CHECKS READ COORDINATES OUT OF THE DRAWN TIKZ, not out of constants the
TikZ is generated from. That is deliberate and it is the difference between a
guard and a tautology: a check fed by the same constant that draws the line can
only ever agree with itself, while this one tests what is actually on the page
and fails if somebody edits a literal in the picture body.

These are PRIMITIVES. Each figure states its own geometric contract in its own
terms, because "the flexure ends 0.20 inside the mass face" is a fact about one
drawing, not a house rule.

TOLERANCE. `TOL_CM` is 0.02 cm, about 0.57 pt at the scale these pictures are
authored and well under half a printed point. It exists so that a coordinate
written to two decimals (0.775 for a span whose true end is 0.78) still passes;
it is NOT slack for a real gap. The defect this module was written for was 65
times larger than the tolerance.
"""
import re

TOL_CM = 0.02

_NUM = r"[-+]?\d*\.?\d+"


def _pt(s):
    """Parse a TikZ coordinate body "x,y" or "x,y,z" into a tuple of floats."""
    return tuple(float(v) for v in s.split(","))


def rect_faces(body, style):
    r"""Faces of every ``\draw[<style>] (x0,y0) rectangle (x1,y1);``.

    Returns a list of dicts with ``x`` and ``y`` as (low, high) pairs.
    """
    pat = (r"\\draw\[" + re.escape(style) + r"\]\s*\((" + _NUM + r"),(" + _NUM
           + r")\)\s*rectangle\s*\((" + _NUM + r"),(" + _NUM + r")\)\s*;")
    out = []
    for m in re.finditer(pat, body):
        x0, y0, x1, y1 = (float(g) for g in m.groups())
        out.append({"x": (min(x0, x1), max(x0, x1)),
                    "y": (min(y0, y1), max(y0, y1))})
    return out


def massblock_faces(body):
    r"""Faces of every ``\node[kitmassblock, minimum width=Nmm, minimum
    height=Mmm] ... at (cx,cy)`` block, in the picture's own cm units."""
    pat = (r"\\node\[kitmassblock[^\]]*minimum width=(" + _NUM
           + r")mm[^\]]*minimum height=(" + _NUM + r")mm[^\]]*\]\s*"
           + r"(?:\n\s*)?at\s*\((" + _NUM + r"),(" + _NUM + r")\)")
    out = []
    for m in re.finditer(pat, body):
        w, h, cx, cy = (float(g) for g in m.groups())
        out.append({"x": (cx - w / 20.0, cx + w / 20.0),
                    "y": (cy - h / 20.0, cy + h / 20.0)})
    return out


def path_ends(body, style):
    r"""First and last coordinate of every ``\draw[<style>] ... ;`` path."""
    pat = r"\\draw\[" + re.escape(style) + r"\]([^;]*);"
    out = []
    for m in re.finditer(pat, body):
        pts = re.findall(r"\((" + _NUM + r"(?:," + _NUM + r"){1,2})\)", m.group(1))
        if pts:
            out.append((_pt(pts[0]), _pt(pts[-1])))
    return out


def kit_calls(body, macro, n=4):
    r"""The first `n` numeric arguments of every ``\<macro>{..}..`` call.

    Stops after `n` groups, so a macro whose later arguments are colours (like
    ``\isoslab``'s two fills) parses without special-casing.
    """
    pat = "\\\\" + macro + r"".join([r"\{(" + _NUM + r")\}"] * n)
    return [tuple(float(g) for g in m.groups()) for m in re.finditer(pat, body)]


def bar_face(cx, cy, length, rot):
    """A kitwall bar as a face dict, so an anchor can be tested like a body."""
    a, b = kit_span(cx, cy, length, rot)
    return {"x": (min(a[0], b[0]), max(a[0], b[0])),
            "y": (min(a[1], b[1]), max(a[1], b[1]))}


def kit_span(cx, cy, length, rot):
    """The two endpoints of a kit spring/dashpot centred at (cx,cy)."""
    import math
    ux, uy = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    h = length / 2.0
    return (cx - h * ux, cy - h * uy), (cx + h * ux, cy + h * uy)


def _near(a, b, tol=TOL_CM):
    return abs(a - b) <= tol


def assert_endpoint_on_face(point, faces, axis, what, tol=TOL_CM):
    """Fail unless `point` lands on one face of one of `faces` along `axis`.

    `faces` is a list of dicts as returned by `rect_faces` / `massblock_faces`.
    A hit also requires the point to lie within the body's extent on the OTHER
    axis, so an endpoint level with a face but far off to one side is a miss --
    which is exactly the failure mode this module exists to catch.
    """
    i = 0 if axis == "x" else 1
    j = 1 - i
    other = "y" if axis == "x" else "x"
    for f in faces:
        lo, hi = f[other]
        if not (lo - tol <= point[j] <= hi + tol):
            continue
        for face in f[axis]:
            if _near(point[i], face, tol):
                return face
    raise AssertionError(
        "%s: endpoint %s does not land on any %s-face of %s (tol %.3f cm). "
        "A flexure or suspension arm that stops short of the body it attaches "
        "to draws a mass sprung on one side only -- see mech_check.__doc__."
        % (what, tuple(round(v, 4) for v in point), axis, faces, tol))


def assert_inside(point, face_set, what, tol=TOL_CM):
    """Fail unless `point` lies within the body's own extent on both axes."""
    for f in face_set:
        if (f["x"][0] - tol <= point[0] <= f["x"][1] + tol
                and f["y"][0] - tol <= point[1] <= f["y"][1] + tol):
            return True
    raise AssertionError(
        "%s: endpoint %s is not on the body it is supposed to attach to "
        "(%s, tol %.3f cm)." % (what, tuple(round(v, 4) for v in point),
                                face_set, tol))
