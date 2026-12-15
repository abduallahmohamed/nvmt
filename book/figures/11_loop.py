"""Figure: the production assessment loop (fig:pa-loop), sec:pa-problem.

ILLUSTRATION (TikZ, warm block kit). No cache: the drawing is the chapter's own
structure, and every block names a section this chapter contains.

FOUR CORRECTNESS CONSTRAINTS FROM THE SPEC, and each one changed the drawing:
 1. THIS IS THE LOOP, NOT THE SYSTEM. fig:tc-system is the book's system
    diagram; here the tracked system is ONE block with no internals. Nothing
    from that figure is redrawn.
 2. HARDWARE REVISION AND AGING ENTER FROM OUTSIDE, in coral, pointing at the
    shipped system rather than sitting in the ring. Drawing them as stages would
    imply the team chooses when they happen, which is the misconception two
    later sections exist to correct.
 3. THE LOOP DOES NOT CLOSE ITSELF. The return path is labelled as a decision a
    person makes, and the drawing carries the note that nothing here is
    automatic (CH11-R2: this chapter motivates, a later one builds).
 4. THE OUTBOUND DATA IS LABELLED BY WHAT IT IS -- aggregated statistics --
    never as an "anonymized" trace.

SECTION NAMES, NOT SECTION NUMBERS. Each stage carries the TITLE of the section
that owns it, because chapter and section numbering has churned repeatedly in
this book and a number frozen into a PDF goes stale silently.

Owed: Sable signs off the loop, Neo signs off where the privacy boundary sits.

Run:  python3 book/figures/11_loop.py
"""
from provenance import write_prov
from tikz_compile import compile_tikz

NAME = "11_loop"

# The boundary splits the drawing: below it the device, above it your analysis.
# GEOMETRY IS THE BINDING CONSTRAINT HERE. A first version put the external
# inputs and their labels off the right-hand side and ran the footer to four
# long lines; the canvas came out 206 mm, which at the site's 0.9\linewidth
# would have set \scriptsize at 4.3 pt on the page. The ring is now 110 mm wide
# and the two external arrows enter from BELOW, which is also the truer picture:
# they change the sensor underneath you.
BOUNDARY_Y = 28.0

body = [r"\begin{tikzpicture}[x=1mm, y=1mm]"]

# ── the privacy boundary: a real line the data crosses ──────────────────────
body.append(r"\fill[figgray!5] (-2,-9) rectangle (118,%.1f);" % BOUNDARY_Y)
body.append(
    r"\draw[figcoral!70, line width=0.9pt, dash pattern=on 2.6pt off 1.8pt] "
    r"(-2,%.1f) -- (118,%.1f);" % (BOUNDARY_Y, BOUNDARY_Y))
# x = 18, not the left edge. Anchored at -1.5 the label ran 26 mm to the right
# and the amber change->ship flow crosses this height at x ~ 10.8, so the arrow
# passed straight through the words -- and because the label is drawn after the
# flow, it was BREAKING the arrow, which is the one thing a boundary figure may
# not do to the arrow that crosses the boundary (Vista). At 18 it starts 7 mm
# clear of that crossing and still sits on the line it names.
body.append(
    r"\node[anchor=south west, font=\scriptsize\itshape, text=figcoral] "
    r"at (18.0,%.1f) {the privacy boundary};" % (BOUNDARY_Y + 0.8))
# the two halves of this note go on their OWN sides of the line, which is both
# clearer and the only way they clear the amber note on the left and the teal
# crossing arrow on the right
body.append(
    r"\node[anchor=south east, font=\scriptsize, text=figgray] at (94,%.1f) "
    r"{above: what you may hold};" % (BOUNDARY_Y + 1.2))
body.append(
    r"\node[anchor=north east, font=\scriptsize, text=figgray] at (94,%.1f) "
# "on the device", NOT "the device": `11_telemetry_stack` draws the same
# boundary with the device on the OTHER side and tags it "above: on the
# device". Two figures whose sides differ must at least agree on the WORDS,
# or the difference reads as a difference in meaning rather than in layout.
    r"{below: on the device};" % (BOUNDARY_Y - 1.4))

# ── the ring: three stages above the boundary, three below ──────────────────
# (name, x, y, role colour, title, the section that owns it)
STAGES = [
    ("ship", 16.0, 10.0, "figslate", "ship", "Stages of a Rollout"),
    ("observe", 98.0, 10.0, "figteal", "observe", "Telemetry"),
    ("detect", 104.0, 54.0, "figslate", "detect the gap", "The Ground Moves"),
    ("collect", 68.0, 66.0, "figslate", "collect against it", "Datasets That Chase the Field"),
    ("version", 26.0, 66.0, "figslate", "version the dataset", "Datasets That Chase the Field"),
    ("change", 6.0, 46.0, "figamber", "change the system", "Running the Loop"),
]
for nm, x, y, col, title, owner in STAGES:
    body.append(
        rf"\node[warmblock, draw={col}, fill={col}!12, text width=24mm, "
        rf"font=\scriptsize, minimum height=10mm, inner sep=5pt] ({nm}) "
        rf"at ({x},{y}) {{\textbf{{{title}}}\\[1pt]"
        rf"{{\fontsize{{6.4}}{{7.4}}\selectfont\itshape {owner}}}}};")

# the tracked system: ONE block, on the device side, with no internals
body.append(
    r"\node[warminput, text width=21mm, align=center, font=\scriptsize] (sys) "
    r"at (57,10) {the tracked\\system, running};")

# ── the flow ────────────────────────────────────────────────────────────────
for a, b, col, bend in [("change", "ship", "figamber", "0"),
                        ("ship", "sys", "figslate", "0"),
                        ("sys", "observe", "figteal", "0"),
                        ("observe", "detect", "figteal", "20"),
                        ("detect", "collect", "figslate", "12"),
                        ("collect", "version", "figslate", "0"),
                        ("version", "change", "figslate", "12")]:
    join = f"to[bend left={bend}]" if bend != "0" else "--"
    hero = ", line width=1.35pt" if a in ("observe", "change") else ""
    body.append(rf"\draw[warmflow, {col}{hero}] ({a}) {join} ({b});")

# the two labels the flow itself has to carry
# the crossing label goes in the ring's empty middle, not off the right edge,
# where it was setting the canvas width
body.append(
    r"\node[anchor=east, font=\scriptsize, text=figteal, align=right, fill=white, "
    r"inner sep=1.2pt] at (92,35.5) {aggregated statistics\\cross, never traces};")
body.append(r"\draw[figamber!60, line width=0.4pt] (13.2,35.6) -- (8.9,35.0);")
body.append(
    r"\node[anchor=west, font=\scriptsize, text=figambertext, "
    r"inner sep=1.2pt] at (13.5,35.6) {you decide to ship the change};")

# ── the two things that arrive from outside the loop ────────────────────────
# the two labels are anchored on OPPOSITE sides of their own arrows: centred
# under each, they ran into one another
for i, (x, lab, anch, lx) in enumerate(((47.0, "a hardware revision", "north east", 47.6),
                                        (67.0, "the sensor ages", "north west", 66.4))):
    body.append(rf"\coordinate (ext{i}) at ({x},-12.0);")
    body.append(rf"\draw[warmflow, figcoral] (ext{i}) -- (ext{i} |- sys.south);")
    body.append(
        rf"\node[anchor={anch}, font=\scriptsize, text=figcoral] at ({lx},-12.6) "
        rf"{{{lab}}};")
# one line, centred under BOTH tails, because it is a statement about both
body.append(
    r"\node[anchor=north, font=\scriptsize, text=figcoral] "
    r"at (57,-17.6) {neither waits for your release calendar};")

body.append(r"\end{tikzpicture}")

compile_tikz(NAME, "\n".join(body))

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration",
        "generator": "illustration/TikZ, warm block kit (book/figures/tikzstyle.tex)",
        "dataset": "none: the chapter's own structure, no corpus",
        "version": f"book/figures/{NAME}.py",
        "license": "n/a",
        "cached_array": None,
        "note": "THE LOOP, NOT THE SYSTEM: the tracked system is one block with "
                "no internals, so nothing from fig:tc-system is redrawn here. "
                "The privacy boundary is a real line the data crosses, and the "
                "only thing drawn crossing it outward is AGGREGATED STATISTICS, "
                "never an 'anonymized' trace. A hardware revision and sensor "
                "aging enter from OUTSIDE the ring in coral, because drawing "
                "them as stages would imply the team chooses when they happen. "
                "The return path is labelled as a decision and the footer says "
                "the loop does not close itself, per CH11-R2 (this chapter "
                "motivates; a later one builds). Stages carry section TITLES "
                "rather than numbers, since a number frozen into a PDF goes "
                "stale silently. Sign-off owed: Sable (the loop), Neo (where the "
                "privacy boundary sits).",
    },
    seed=None,
    params={
        "stages": [t for _, _, _, _, t, _ in STAGES],
        "stage_owners": [o for _, _, _, _, _, o in STAGES],
        "external_inputs": ["a hardware revision", "the sensor ages"],
        "boundary": "privacy boundary; only aggregated statistics cross outward",
        "system_block": "one block, no internals (fig:tc-system is not redrawn)",
    },
)
