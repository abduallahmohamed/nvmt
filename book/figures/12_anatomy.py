"""Figure: the anatomy of a specialized agent (fig:sa-anatomy), sec:sa-anatomy.

ILLUSTRATION (TikZ, warm block kit). NO CACHE, and none is possible: this
drawing is the chapter's own decomposition, not a measurement. Every string on
it is quoted from the section it illustrates.

WHAT IT ARGUES (one thing): a specialized agent is one general model plus five
FILES, and the two things worth being pedantic about are WHERE each file sits
relative to the agent and WHEN it loads. Those are the two claims the spec
calls load-bearing, and both are carried by POSITION rather than by a label:
the gates sit outside the boundary, and memory is the only block that crosses
it.

FOUR CORRECTNESS CONSTRAINTS FROM THE SPEC, each of which shaped the drawing:
 1. THE GATES ARE OUTSIDE THE AGENT, acting on its output. A check the agent
    controls is not a check, so the gate block sits beyond the agent's border
    and the output arrow crosses that border to reach it.
 2. MEMORY CROSSES THE SESSION BOUNDARY. The agent region's bottom edge IS the
    session boundary, drawn as a dashed rule that runs the width of the
    picture; the memory block is centred ON it, half above and half below.
    Everything else stops at the line.
 3. NO PIPELINE, NO QUEUE, NOTHING THAT RUNS ITSELF. That is the next
    chapter's subject and a figure must not promise it. In particular the gate
    has NO return arrow to the agent: a rejected output is drawn as an output
    that does not ship, not as a loop the agent runs on itself.
 4. THE MODEL IS ONE BLOCK, generic, with no internals and no product name.
    It is drawn in NEUTRAL GRAY while the five artifacts are drawn in the
    book's structure colour, which inverts the usual expectation in exactly
    the way the section argues: the model is the part you did not write.

THE LOAD-AND-COST TAG ON EVERY BLOCK IS QUOTED, NOT INVENTED. The section
distinguishes always-on context ("read into the model at the start of every
session, whether or not the task needs them") from looked-up artifacts ("they
sit on disk, cost nothing until something triggers them"). Three of the five
tags come straight from prose in this chapter:
  - role instructions   always-on            (sec:sa-anatomy, the pedantic paragraph)
  - domain corpus       index on, body looked up
                        ("what you owe it is the book's index and the project's
                         rules, and a way to reach the rest when it needs to")
  - memory              index on, entries looked up
                        (sec:sa-memory: "whose index is loaded at the start of
                         every conversation while its individual entries are
                         read on demand")
  - gates               outside; no context cost at all (they run on the output)
TOOLS IS THE ONE PART WITH NO LOAD TAG, AND THAT IS A RULING RATHER THAN AN
OMISSION (Neo, 2026-08-22). I first drew tools on the load axis by analogy with
the vendor scheme the chapter quotes for on-demand capabilities, and flagged it
as the only tag on this drawing that was an inference rather than a quotation.
Neo ruled the analogy out: the always-on/looked-up distinction stays OFF tools,
and the block carries the sentence the chapter actually argues in two sections
(sec:sa-anatomy and sec:sa-safety), "a permission boundary, not a capability".
So the tools tag is set in GRAY and not in amber. Amber is the cost axis on
this drawing and nothing else, and a tag that is not on that axis must not wear
its colour: four amber tags and one gray one is what the ruling looks like in
ink. THE FLAG IS DISCHARGED AND RETIRED EVERYWHERE it was written -- this
docstring, the sidecar note, the sidecar params, the FIGURES.md row and the
status board -- because a flag has five homes, and a correction that outlives
the problem it describes is the same defect class as the problem.

LAYOUT PLAN (one centre, four corners, one exit; back to front):
  z0  the session rule (dashed, full width) and the agent region (soft tint).
  z1  the four artifact blocks at the four corners of the model, the model at
      the centre, the gate block outside the right-hand border.
  z2  the four short diagonal feeds into the model (a symmetric X, so no feed
      crosses another or passes through a block), the output arrow east, and
      the gate's two outcomes.
  z3  the labels: the region's own name top left, the two session-side labels
      at the left where the rule is otherwise bare, the amber cost key, and
      the memory note in the bottom-right quarter, which is the only large
      empty area and is exactly where the leader can reach memory's east face.
COLLISION SCAN DONE ON PAPER: the four feeds occupy the four diagonal gaps and
touch nothing; the output arrow runs along y = the model's centre, where the
only thing between the model and the gate is the region border it is meant to
cross; the "held back" arrow drops into the gap between the gate and the
memory note; the memory block is drawn AFTER the session rule with an opaque
fill, so the rule stops at its edges and resumes on the other side, which is
what makes "crossing" read as crossing rather than as a line drawn over a box.

SIGNED OFF: Neo, 2026-08-22 -- the five parts and BOTH load-bearing placements
(gates outside the agent, memory crossing the session boundary) as drawn, plus
the tools ruling above. Still owed: CODY, that the parts match what
book/code/ch12/ and this repository's own agent files implement.

Run:  python3 book/figures/12_anatomy.py
"""
from provenance import write_prov
from tikz_compile import compile_tikz

NAME = "12_anatomy"

# The session boundary is the agent region's own bottom edge: a session is the
# agent's lifetime, so the two lines are the same line. Memory is centred on it.
SESSION_Y = 24.0
REGION = (0.0, SESSION_Y, 78.0, 96.0)      # x0, y0, x1, y1
MODEL_XY = (38.0, 56.0)
GATE_XY = (96.0, 58.0)

# (node, x, y, title, load-and-cost tag, already line-broken)
# NO DESCRIPTION LINE. The spec asks for the five parts NAMED and each one
# labelled with when it loads and what it therefore costs, and that is all it
# asks for: the descriptions live in the paragraph the float sits beside. A
# first draft carried a sentence per block, and the blocks came out 40 mm wide
# and 30 mm tall, which broke the region open and put four labels through their
# neighbours. Cutting what the caption already owns fixed the layout AND the
# figure, which is the usual order of those two things.
PARTS = [
    ("role", 19.0, 78.0, "role instructions",
     r"always on,\\billed on every call", "cost"),
    ("corpus", 59.0, 78.0, "domain corpus",
     r"index always on,\\the body looked up", "cost"),
    # TOOLS IS NOT ON THE COST AXIS, by ruling, so its tag is a gray note and
    # not an amber one. See the docstring. The four artifact blocks went from a
    # 24 mm to a 26 mm text width for this one tag: at 24 mm "a permission
    # boundary," wrapped INSIDE the noun phrase, and a line break between "a
    # permission" and "boundary" is a worse defect than two spare millimetres.
    ("tools", 19.0, 36.0, "tools",
     r"a permission boundary,\\not a capability", "note"),
    ("memory", 59.0, SESSION_Y, "memory",
     r"index always on,\\entries read on demand", "cost"),
]
# AMBER IS THE COST AXIS AND NOTHING ELSE. A part that is not on that axis gets
# a gray note instead, so the colour keeps meaning one thing and a reader can
# see at a glance which parts are billed in context and which are not that kind
# of object at all. Four amber tags and one gray one is the ruling, in ink.
TAG = {"cost": r"\fontsize{6.4}{7.4}\selectfont\itshape\color{figambertext} ",
       "note": r"\fontsize{6.4}{7.4}\selectfont\itshape\color{figgray} "}
SMALL = r"\fontsize{6.4}{7.4}\selectfont "

body = [r"\begin{tikzpicture}[x=1mm, y=1mm]"]

# ── z0: the session rule, then the agent region on top of it ────────────────
body.append(
    r"\draw[figgray!65, line width=0.7pt, dash pattern=on 2.4pt off 1.8pt] "
    r"(-2,%.1f) -- (118,%.1f);" % (SESSION_Y, SESSION_Y))
body.append(
    r"\fill[figgray!4, rounded corners=4pt] (%.1f,%.1f) rectangle (%.1f,%.1f);"
    % REGION)
# The region's border is drawn OPEN AT THE BOTTOM. Its bottom edge and the
# session rule are the same reference, and a solid border laid along a dashed
# rule is that reference drawn twice: the eye reads two boundaries where the
# figure means one.
body.append(
    r"\draw[figgray!42, line width=0.7pt, rounded corners=4pt] "
    r"(%.1f,%.1f) -- (%.1f,%.1f) -- (%.1f,%.1f) -- (%.1f,%.1f);"
    % (REGION[0], REGION[1], REGION[0], REGION[3], REGION[2], REGION[3],
       REGION[2], REGION[1]))
body.append(
    r"\node[anchor=north, align=center, font=\scriptsize\itshape, "
    r"text=figgray] at (%.1f,%.1f) {the specialized agent};"
    % (0.5 * (REGION[0] + REGION[2]), REGION[3] - 1.2))
# the cost model, in the section's own words, under the region's own name
body.append(
    r"\node[anchor=north, align=center, text=figambertext, font=%s] at "
    r"(%.1f,%.1f) {written once, paid for on every task};"
    % (SMALL, 0.5 * (REGION[0] + REGION[2]), REGION[3] - 5.4))

# ── z1: the four artifacts, the model, the gate ─────────────────────────────
for nm, x, y, title, tag, kind in PARTS:
    body.append(
        rf"\node[warmblock, draw=figslate, fill=figslate!10, text width=26mm, "
        rf"align=center, inner sep=4.5pt, minimum height=0mm] ({nm}) at ({x},{y}) "
        rf"{{\textbf{{\scriptsize {title}}}\\[1.6pt]{{{TAG[kind]}{tag}}}}};")

# ONE block, no internals, no product name, and deliberately the plainest thing
# on the page: the model is the part you did not write.
body.append(
    r"\node[warminput, text width=24mm, align=center, inner sep=4.5pt, "
    r"minimum height=0mm] (model) at (%.1f,%.1f) "
    r"{\textbf{\scriptsize a general model}\\[1.6pt]"
    r"{%sthe same weights everyone else gets}};" % (MODEL_XY + (SMALL,)))

# the gates: OUTSIDE the region, acting on what comes out of it
body.append(
    r"\node[warmblock, draw=figteal, fill=figteal!10, text width=26mm, "
    r"align=center, inner sep=4.5pt, minimum height=0mm] (gate) at (%.1f,%.1f) "
    r"{\textbf{\scriptsize gates}\\[1.6pt]"
    r"{%schecks that the agent does not control}\\[1.6pt]"
    r"{%soutside it, and free of its context}};"
    % (GATE_XY + (SMALL, TAG["cost"])))

# ── z2: the four feeds, the output, the two outcomes ────────────────────────
# a symmetric X into the model: each feed owns one diagonal gap and crosses
# nothing. Corner anchors are used so a feed leaves and lands on a corner
# rather than cutting across the face of its own block.
for nm, corner_from, corner_to in (
        ("role", "south east", "north west"),
        ("corpus", "south west", "north east"),
        ("tools", "north east", "south west"),
        ("memory", "north west", "south east")):
    body.append(
        rf"\draw[warmflow, figslate] ({nm}.{corner_from}) -- (model.{corner_to});")

body.append(r"\draw[warmflowhero, figteal] (model.east) -- (gate.west);")
body.append(
    r"\node[anchor=south, text=figteal, font=%s] at (%.1f,%.1f) {its output};"
    % (SMALL, 0.5 * (MODEL_XY[0] + 12.0 + GATE_XY[0] - 13.0), MODEL_XY[1] + 1.4))
# NO return arrow to the agent. A loop would promise the next chapter's
# subject, so a rejected output is drawn as an output that does not ship.
body.append(r"\draw[warmflow, figteal] (gate.east) -- ++(8,0);")
body.append(
    r"\node[anchor=north west, text=figteal, font=%s] at "
    r"([xshift=1mm,yshift=-2mm]gate.east) "
    r"{it ships};" % SMALL)
body.append(r"\draw[warmflow, figcoral] (gate.south) -- ++(0,-10);")
body.append(
    r"\node[anchor=north, align=center, text=figcoral, font=%s] at "
    r"(%.1f,%.1f) {or it does not,\\and the agent has no say};"
    % (SMALL, GATE_XY[0], MODEL_XY[1] - 12.0 - 10.0))

# ── z3: the session-side labels and the memory note ─────────────────────────
# both sides of the rule are NAMED, and they are named in one note so the two
# names cannot drift apart in a later edit.
body.append(
    r"\node[anchor=north west, align=left, text width=75mm, text=figgray, font=%s] at "
    r"(-1.5,%.1f) {above the line: inside one session; below it: what "
    r"survives one.\\everything above is re-assembled from files at the "
    r"start of the next.};" % (SMALL, SESSION_Y - 13.0))
body.append(
    r"\node[warmnote, text width=32mm, align=left, anchor=north east, "
    r"font=%s] (memnote) at (117,%.1f) {read at the start of the run, "
    r"appended at its close: the only part that is not rebuilt};"
    % (SMALL, SESSION_Y - 5.0))
body.append(r"\draw[warmlead] (memnote.north west) to[bend right=16] (memory.south east);")

body.append(r"\end{tikzpicture}")

compile_tikz(NAME, "\n".join(body))

CAPTION_NOTE = (
    "The caption at the figure site is FINAL (Neo, 2026-08-22) and this "
    "drawing was built to it: five artifacts around one general model, the "
    "artifacts written once and paid for per task in context, memory the only "
    "part crossing the session boundary, and the gates outside the agent. No "
    "caption change is proposed."
)
ALT_TEXT_PROPOSAL = (
    "A general model sits at the centre of a soft-bordered region labelled "
    "the specialized agent. Four blocks stand at the corners around it and "
    "each feeds it: role instructions, a domain corpus, tools, and memory. "
    "Three of them carry a note saying when the artifact loads and what it "
    "therefore costs, from always-on context billed on every call to an "
    "index that is always on with a body that is looked up; the tools block "
    "carries no such note and says instead that it is a permission boundary "
    "rather than a capability. A dashed rule runs the full "
    "width of the picture at the region's lower edge and marks the end of a "
    "session; the memory block is the only one drawn sitting on that rule, "
    "half above it and half below. The model's output leaves the region "
    "through its right-hand border and reaches a gate block that sits "
    "outside the agent entirely, from which the output either ships or does "
    "not; no arrow returns from the gate to the agent."
)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration/TikZ",
        "dataset": "no numeric data and none possible: this is the chapter's "
                   "own five-part decomposition, drawn. Every string is "
                   "quoted or compressed from sec:sa-anatomy and sec:sa-memory "
                   "in book/chapters/12-specialized-agents.tex.",
        "version": "drawn against the chapter as of the 2026-08-22 draft",
        "license": "n/a (illustration)",
        "cached_array": None,
        "note": "THE TWO PLACEMENTS THE SPEC CALLS LOAD-BEARING ARE CARRIED BY "
                "POSITION, NOT BY A LABEL: the gate block sits outside the "
                "agent's border with the output arrow crossing that border to "
                "reach it, and the memory block is the only one centred on the "
                "session rule. The session rule is the agent region's own "
                "bottom edge, because a session is the agent's lifetime. NO "
                "RETURN ARROW FROM THE GATE: a loop would promise the next "
                "chapter's subject, which the spec forbids, so a rejected "
                "output is drawn as an output that does not ship. THE MODEL IS "
                "NEUTRAL GRAY while the five artifacts carry the book's "
                "structure colour, which is the section's own argument in ink: "
                "the model is the part you did not write. TOOLS CARRIES NO LOAD TAG, BY "
                "RULING (Neo, 2026-08-22) rather than by omission. It was "
                "first drawn on the load axis by analogy with the "
                "on-demand-capability scheme the chapter quotes, and flagged "
                "as the only tag on the drawing that was an inference rather "
                "than a quotation; the ruling keeps the always-on/looked-up "
                "distinction OFF tools and gives the block the sentence the "
                "chapter argues in two sections instead. It is therefore set "
                "in GRAY: amber is the cost axis here and nothing else, so a "
                "tag that is not on that axis may not wear its colour. The "
                "other four tags are sourced to named paragraphs, listed in "
                "the script docstring.",
    },
    seed=None,
    params={
        "parts_drawn": [p[3] for p in PARTS] + ["gates"],
        "tags_drawn": {p[3]: (p[4].replace(r"\\", " "), p[5]) for p in PARTS},
        "gate_tag_drawn": "outside it, and free of its context",
        "session_boundary_y_mm": SESSION_Y,
        "block_straddling_the_session_boundary": "memory",
        "blocks_outside_the_agent_region": ["gates"],
        "tools_tag_kind": "NOT a load-and-cost tag: Neo ruled the "
                          "always-on/looked-up distinction OFF tools, so the "
                          "block carries the chapter's own claim and is set in "
                          "gray rather than in the amber reserved for the cost "
                          "axis. Flag raised and discharged 2026-08-22.",
        "signed_off": "Neo, 2026-08-22: the five parts, both load-bearing "
                      "placements, and the tools ruling. Cody still owes the "
                      "check that the parts match what book/code/ch12/ and "
                      "this repository's agent files implement.",
        "caption_note": CAPTION_NOTE,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
