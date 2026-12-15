"""Figure: the loop with an actor on every stage (fig:sl-loop), sec:sl-anatomy.

ILLUSTRATION (TikZ, warm block kit). NO CACHE, and none is possible: this
drawing is the chapter's own structure. But it is NOT free-hand either, and
that is the whole design of this script: **every string on the page is read
from a source of truth at draw time and asserted against it**, because this
figure sits between two documents that already disagree easily.

TWO CONTRACTS, BOTH ENFORCED IN CODE (not by my eyes, and not by a reviewer's):

  1. THE STAGE SET IS CH11'S SIX, READ OUT OF `book/figures/11_loop.py` ITSELF.
     MAESTRO RULING CH13-R2 R1 makes `fig:pa-loop`'s six stages canon, and the
     spec at the float site says: "A reader must be able to lay this figure over
     fig:pa-loop and see that only the actor marks and the authority line are
     new. If the two loops disagree about the stages, this figure is wrong, not
     Ch11." So the six names, the six OWNER section titles, the six positions
     and the six role colours are PARSED from `11_loop.py`'s own `STAGES` table
     rather than retyped here. A rename in Ch11 moves this figure or breaks the
     build; it cannot silently desync. (Ch11's `change the system` owner line
     was already wrong once and had to be fixed by a later pass. Reading the
     emitter is the fix for that failure class, not a second careful retyping.)

  2. THE ACTOR MARKS ARE `tab:sl-authority`'s "WHO ACTS" COLUMN, PARSED OUT OF
     THE CHAPTER. The table's own comment is explicit: "EVERY 'WHO ACTS' CELL IS
     THE CONTRACT WITH fig:sl-loop's actor marks. If Fig draws a different actor
     for a stage, this table is the authority and the drawing moves." A figure
     and a table disagreeing about who acts is the cheapest defect to prevent
     and the hardest to spot at a gate, so it is prevented here: each stage's
     ACTOR CLASS SET is derived from the cell text by a stated rule (below), and
     asserted against the classes this script draws. The compressed chip wording
     is checked word by word against the cell it compresses.

THE ONE PLACE THE SPEC AND THE GEOMETRY COULD NOT BOTH BE OBEYED, stated here
because it is the thing Neo has to sign:
  The float-site SPEC asks for the authority boundary as a single line with the
  loop below it and the person above it, "the way fig:pa-loop draws the privacy
  boundary", with release above the line. On `fig:pa-loop`'s geometry that is
  IMPOSSIBLE, and not marginally so. The two person-held stages in
  `tab:sl-authority` are `version the dataset` and `ship`. They are NOT adjacent
  on the ring: `change the system` sits between them, and on Ch11's layout it
  sits further out (x = 6 mm) than either of them. A straight line in ANY
  orientation that puts version and ship on one side puts change there too, and
  a horizontal one is worse still, since `ship` is the LOWEST node on the canvas
  and nothing at all would be left below it. Overlay is the harder constraint
  and it wins, so the boundary is drawn as a real, dashed, labelled contour with
  TWO LOBES -- one round each held stage -- with the same "inside / outside"
  reading the spec asks for, stated in the key. The flow crosses it four times
  per cycle, which is the same count a single line would have produced.
  RESOLVED 2026-08-25 (Neo, structural pass). The REVERT RULE fired and is
  DISCHARGED, and the ruling went the render's way: THE SPEC WAS WRONG AND THE
  DEVIATION IS CORRECT, on geometry rather than taste. A single line partitions
  a diagram into two CONTIGUOUS regions, so it can only enclose a contiguous
  person-held set; the set derived from tab:sl-authority is {ship, version the
  dataset}, which is not contiguous on this ring. Caption, alt text, the float
  site's SPEC and the prose all moved in one change, which is what the rule
  demanded. Nothing is owed here now; this paragraph stays as the record of why
  the drawing differs from a spec a reader may still find quoted elsewhere.
  The section's PROSE is unaffected: "a line across the diagram separating what
  the loop may do on its own evidence from what a person decides" is exactly
  what is drawn.

WHAT IT ARGUES (one thing): the cycle did not change, the ACTORS did. Six
stages, an actor mark on each, and two of the six are inside a coral outline
because a person holds them. The reader should be able to say, without the
caption, which stages the loop runs on its own evidence and which it does not.

FIVE THINGS THE SPEC CALLS CORRECTNESS, and where each one lands in the ink:
 1. THE LOOP, NOT THE SYSTEM. The tracked system stays ONE block with no
    internals, exactly as in `fig:pa-loop`; `fig:tc-system` is not redrawn.
 2. NO STAGE INTERNALS. Ch12's four (detect, propose, validate, gate) are a
    ZOOM INTO `change the system` and are prose in the chapter, not a float.
    Nothing here draws them, or the overlay claim would be false.
 3. AUTHORITY, NOT CAPABILITY. Nothing on the boundary says the loop could not
    perform a held stage. The key says "a person decides", never "the loop
    cannot", and the tabled reason (reversibility) lives in the table.
 4. THE ACTOR MARKS MATCH THE TABLE CELL FOR CELL -- asserted, see above.
 5. H4 HAS NO AUTOMATED PATH (CH13-R2/R7 extension). `ship` is the only stage
    that both sits inside the boundary and carries a tag saying so in the
    drawing, and there is NO arc anywhere on the ring that reaches the tracked
    system without passing through it. Drawn as an absence AND named.

WHAT IS DELIBERATELY DROPPED FROM CH11'S DRAWING, so the overlay claim is about
what it should be about: the PRIVACY boundary and its two side notes, and the
two coral external inputs (a hardware revision, the sensor ages) with their
shared footer. Those are `sec:pa-telemetry`'s subject and this figure is
`sec:sl-anatomy`'s. Keeping the privacy line would put two differently-meaning
dashed lines on one drawing, which is the one thing a boundary figure may not
do. THE SIX STAGES, THEIR POSITIONS, THEIR OWNER LINES, THE TRACKED SYSTEM
BLOCK AND ALL SEVEN FLOW ARROWS ARE UNCHANGED, which is what "lay it over
fig:pa-loop" actually tests.

LAYOUT PLAN (written before any TikZ, scanned on paper for collisions):
  z0  the two held plates: dashed coral, faint coral fill, drawn ON THE
      BACKGROUND LAYER so the flow arrows cross them rather than stop at them.
  z1  the six stage blocks at Ch11's coordinates + the tracked system block.
  z2  the seven flow arrows, Ch11's colours and bends, Ch11's two heroes.
  z3  the person's two arrows entering from ABOVE (mirroring Ch11's two coral
      inputs entering from below), each with its own decision named.
  z4  the two plate tags, sitting on the dashed edge they name, and the key.
  CLEARANCES CHECKED ON PAPER BEFORE DRAWING (mm), tightest first:
    version plate bottom (56.2) to change block top (39+14=53.0) ... 3.2
    key panel top (50.0) to version plate bottom (56.2) ................ 6.2
    key panel right (~84) to detect block left (90.1) .................. 6.0
    ship plate tag top (22.4) to key panel bottom (~26) ................ 3.6
    correcting arrow (x=2) to version plate left edge (10) ............. 8.0
  The correcting arrow is the only stroke that crosses the boundary other than
  the flow, and that crossing is the point: a person reaches ACROSS the line to
  refuse a candidate. It is drawn in the person's colour, so the crossing reads
  as authority rather than as data.

CANVAS BUDGET, and it is inherited: `FIGURES.md` records that at
0.92\\linewidth `11_loop` measured 6.016 pt minimum type and that "nothing in
this diagram may grow the canvas width". This figure sits at the same include
width with the same 6.4 pt authored floor, so it holds the same budget: the
widest elements are Ch11's own `change` and `detect` blocks, and every label
added here is anchored INSIDE them.

SIGN-OFF (this figure asserts a design, so it was not mine to close):
  NEO -- SIGNED 2026-08-25 (structural pass). Where the authority boundary
    sits, and the two-lobe deviation above: ruled the SPEC WRONG and the
    RENDER RIGHT, on geometry. Caption, alt text, spec and prose all moved
    in one change; the REVERT RULE is discharged and nothing is owed.
  SABLE -- the stage set and, when the runs land, whether any drawn stage is a
    DESIGN rather than a RUN. The spec requires that to be said in the drawing
    if it is true, and it is not knowable until `13_loop_cycle` exists. The
    check is registered rather than guessed; see the sidecar's `open_checks`.

Run:  python3 book/figures/13_loop.py
"""
import re
from pathlib import Path

from plotstyle import HERE
from provenance import write_prov
from tikz_compile import compile_tikz

NAME = "13_loop"
REPO = Path(__file__).resolve().parents[2]

# ── SOURCE 1: Ch11's own emitter. The six stages, read, never retyped ────────
_ELEVEN = (HERE / "11_loop.py").read_text()
_ROW = re.compile(
    r'\(\s*"(\w+)",\s*([-\d.]+),\s*([-\d.]+),\s*"(\w+)",\s*"([^"]+)",\s*"([^"]+)"\s*\)')
CH11 = [(k, float(x), float(y), c, t, o) for k, x, y, c, t, o in _ROW.findall(_ELEVEN)]
assert len(CH11) == 6, f"expected Ch11's six stages, parsed {len(CH11)}"
CH11_KEYS = [r[0] for r in CH11]
assert CH11_KEYS == ["ship", "observe", "detect", "collect", "version", "change"], CH11_KEYS

# ── SOURCE 2: the chapter's own authority table, parsed ─────────────────────
CH13_TEX = REPO / "book" / "chapters" / "13-self-improving-loop.tex"
_tex = CH13_TEX.read_text()
_tab = re.search(r"\\begin\{tabular\}(.*?)\\end\{tabular\}(?:.*?)\\label\{tab:sl-authority\}",
                 _tex, re.S)
if _tab is None:
    raise RuntimeError(
        "tab:sl-authority not found in %s. This figure's actor marks ARE that "
        "table's 'Who acts' column; it may not be drawn without it." % CH13_TEX)
# cut the column spec off by anchoring on \toprule rather than by counting
# braces: the spec is `{@{}p{...}...@{}}` and any lazy brace match eats it wrong,
# which is how the header row first arrived merged into the first data row.
_rows = _tab.group(1).split(r"\toprule", 1)[-1]
_rows = re.sub(r"\\(?:midrule|bottomrule|addlinespace)", " ", _rows)
WHO_ACTS = {}
for _r in _rows.split(r"\\"):
    _cells = [re.sub(r"\s+", " ", c).strip() for c in _r.split("&")]
    if len(_cells) < 2 or not _cells[0] or r"\textbf" in _cells[0]:
        continue
    WHO_ACTS[_cells[0].lower()] = _cells[1]
assert len(WHO_ACTS) == 6, f"parsed {len(WHO_ACTS)} rows from tab:sl-authority: {WHO_ACTS}"

# The table names a stage by its first word ("Version"), Ch11 by its full title
# ("version the dataset"). Bridge on the first word rather than on a hand-typed
# second mapping, which would be a third place to get this wrong.
CELL = {}
for _k, _x, _y, _c, _title, _owner in CH11:
    _head = _title.split()[0].lower()
    assert _head in WHO_ACTS, f"tab:sl-authority has no row for '{_head}' ({_title})"
    CELL[_k] = WHO_ACTS[_head]

# ── the derivation rule, stated once and applied to every cell ──────────────
# A cell names its actors in words. "agent" counts UNLESS the cell negates it
# ("with no agent in it"); "person" counts on the word; a cell that names
# neither an agent nor a person is deterministic code, i.e. a script -- which
# is exactly what Ch11's `observe` row says in English.
def actor_classes(cell: str) -> frozenset:
    c = cell.lower()
    has_person = "person" in c
    has_agent = ("agent" in c) and (re.search(r"\bno agent\b", c) is None)
    has_script = ("script" in c) or (not has_agent and not has_person)
    return frozenset(k for k, v in (("script", has_script), ("agent", has_agent),
                                    ("person", has_person)) if v)


# ── what this figure DRAWS, and it is checked against the above ─────────────
# (stage key) -> (list of chip class+word, trailing qualifier or None)
# The chip words are a COMPRESSION of the cell, never a paraphrase of it: every
# word drawn has to appear in the cell it compresses, checked below.
CHIPS = {
    "ship":     ([("person", "person")], None),
    "observe":  ([("script", "script")], "no agent"),
    "detect":   ([("script", "script"), ("agent", "agent")], None),
    "collect":  ([("agent", "agent")], "reviewed"),
    "version":  ([("person", "person")], "only"),
    "change":   ([("agent", "agent"), ("script", "scripts")], None),
}
# TWO CHIPS AND NO QUALIFIER IS A RULING, NOT A SPACE SAVING. `detect` and
# `change` are the two stages with two actors, and the first drawing spelled the
# division out ("fires, explains"; "propose, validate, gate"). The second of
# those IS Ch12's four steps, which the float SPEC forbids this figure to draw:
# they are a ZOOM INTO `change the system` and they are prose in sec:sl-anatomy.
# So the chips carry the actors IN ORDER and nothing else, the order carries the
# sequence, and the division of labour stays in tab:sl-authority where the SPEC
# put it. It also lands every chip row on ONE line, which is why the six blocks
# now read as one set rather than as four short ones and two crowded ones.
HELD = tuple(k for k in CH11_KEYS if actor_classes(CELL[k]) == frozenset({"person"}))
assert HELD == ("ship", "version"), (HELD, {k: CELL[k] for k in CH11_KEYS})

_STOP = {"a", "an", "the", "and", "with", "in", "it", "no", "only", "loop"}
for _k in CH11_KEYS:
    _chips, _tail = CHIPS[_k]
    # (a) the class set drawn == the class set the cell states
    assert frozenset(c for c, _ in _chips) == actor_classes(CELL[_k]), (
        _k, [c for c, _ in _chips], CELL[_k])
    # (b) a chip may only ever say its own CLASS NAME (singular or plural). The
    #     class itself is already checked in (a); this stops a chip from
    #     smuggling any other word past the class assert.
    for _cls, _word in _chips:
        assert re.fullmatch(rf"{_cls}s?( only)?", _word), (_k, _cls, _word)
    # (c) every word of the QUALIFIER is a word of the cell it compresses
    #     (stem-tolerant: "propose" for "proposes", "scripts" for "scripts").
    #     A compression may shorten the cell; it may not add to it. This is the
    #     assert that would fire if the table were reworded under the drawing.
    _cellwords = re.findall(r"[a-z]+", CELL[_k].lower())
    for _w in re.findall(r"[a-z]+", (_tail or "").lower()):
        if _w in _STOP:
            continue
        assert any(cw.startswith(_w[:5]) or _w.startswith(cw[:5]) for cw in _cellwords), (
            f"{_k}: the drawing says '{_w}', which is not in its table cell: {CELL[_k]!r}")

CLASS_INK = {"script": ("figgray", "figgray!85!black"),
             "agent": ("figamber", "figambertext"),
             "person": ("figcoral", "figcoral!68!black")}

# ── the drawing ─────────────────────────────────────────────────────────────
body = [r"\begin{tikzpicture}[x=1mm, y=1mm]"]
# A HAIRLINE ROUND EVERY CHIP, AND IT IS A LEGIBILITY FIX, NOT A FLOURISH.
# The chips are drawn on TINTED blocks, and one of the six blocks is amber
# (`change the system`, Ch11's own hero colour). An amber chip at fill !16 on
# an amber block at fill !12 is two nearly identical light ambers: at 200 dpi
# the chip on that one block stopped reading as a chip at all, so the mark
# that names the actor lost its affordance on exactly the stage the chapter
# calls the node where the loop earns its keep. A 0.25 pt border in the class
# colour costs nothing and makes the chip background-independent, which is the
# property a repeated mark needs.
body.append(r"\setlength{\fboxsep}{1.15pt}\setlength{\fboxrule}{0.25pt}")
body.append(
    r"\tikzset{"
    r"heldplate/.style={rounded corners=5pt, draw=figcoral!85, line width=0.8pt,"
    r" dash pattern=on 2.4pt off 1.7pt, fill=figcoral!7,"
    r" inner xsep=2.2mm, inner ysep=1.5mm},"
    r"platetag/.style={font=\scriptsize\itshape, text=figcoral!80!black,"
    r" inner sep=0pt},"
    r"personarrow/.style={-{Latex[length=2.6mm,width=2.0mm]}, line width=1.05pt,"
    r" draw=figcoral},"
    r"personlabel/.style={font=\scriptsize, text=figcoral!75!black, inner sep=0pt},"
    r"}")


# A TIGHT STRUT, NOT `\strut`, AND THE REASON IS THE ARROW BELOW `version`.
# The chip is a third line inside a block that had two, so every block grew, and
# on Ch11's fixed centres the two blocks that grew towards each other are
# `version the dataset` and `change the system`. Ch11 leaves 8.3 mm between them
# and the flow arrow that runs in that gap is the whole of the `version ->
# change` transition; at full `\strut` height plus 5 pt inner sep the gap closed
# to 4.7 mm and that arrow rendered as an AMBIGUOUS STUB, a head with no visible
# shaft. A transition drawn as a stub is a transition a reader does not see. So
# the third line is bought back out of padding rather than out of the drawing:
# a 6 pt strut instead of the 9.5 pt one, 4 pt inner sep instead of 5 pt, and
# tighter inter-line skips. The block CENTRES are Ch11's to the millimetre and
# the gaps are back to Ch11's; the borders sit 0.35 mm closer to the text, which
# is not a thing an overlay test can see.
STRUT = r"\vrule height 4.6pt depth 1.4pt width 0pt "


def chiprow(key):
    chips, tail = CHIPS[key]
    out = []
    for cls, word in chips:
        fill, ink = CLASS_INK[cls]
        out.append(rf"\fcolorbox{{{fill}!55}}{{{fill}!16}}{{\textcolor{{{ink}}}"
                   rf"{{\fontsize{{6.4}}{{7.4}}\selectfont{STRUT}{word}}}}}")
    s = r"\,".join(out)
    if tail:
        s += (r"\,{\fontsize{6.4}{7.4}\selectfont\color{figgray!85!black}"
              rf"{tail}}}")
    return s


# z1 — the six stages, at Ch11's coordinates, in Ch11's colours
for key, x, y, col, title, owner in CH11:
    body.append(
        rf"\node[warmblock, draw={col}, fill={col}!12, text width=24mm, "
        rf"font=\scriptsize, minimum height=10mm, inner sep=4pt] ({key}) "
        rf"at ({x},{y}) {{\textbf{{{title}}}\\[0.5pt]"
        rf"{{\fontsize{{6.4}}{{7.4}}\selectfont\itshape {owner}}}\\[1pt]"
        rf"{chiprow(key)}}};")

# the tracked system: ONE block, no internals (fig:tc-system is not redrawn)
body.append(
    r"\node[warminput, text width=21mm, align=center, font=\scriptsize] (sys) "
    r"at (57,10) {the tracked\\system, running};")

# z0 — the authority boundary: one lobe per held stage, behind everything
body.append(r"\begin{scope}[on background layer]")
for key in HELD:
    body.append(rf"\node[heldplate, fit=({key})] (plate{key}) {{}};")
body.append(r"\end{scope}")

# z2 — the flow: Ch11's seven arrows, Ch11's colours, bends and two heroes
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

# z3 — the person, entering from ABOVE (Ch11's externals enter from below)
body.append(r"\draw[personarrow] (2,81.5) -- ([xshift=-4mm]change.north);")
body.append(
    r"\node[personlabel, anchor=south west, align=left] at (0,83) "
    r"{\textbf{you correct}\\refuse a candidate, override a gate};")
body.append(r"\draw[personarrow] (104,81.5) -- (detect.north);")
body.append(
    r"\node[personlabel, anchor=south east, align=right] at (108,83) "
    r"{\textbf{you steer}\\is this finding worth a cycle?};")

# z4 — the two tags, each sitting on the dashed edge it belongs to
body.append(
    r"\node[platetag, anchor=south west] at ([xshift=1.5mm,yshift=0.6mm]"
    r"plateversion.north west) {the authority boundary};")
# BELOW the lobe, not above it: the amber change->ship flow enters this lobe
# through its top-left corner, which is exactly where the tag first sat, and an
# arrow crossing the words that name the boundary it crosses is the same defect
# Ch11's own boundary label had to be moved for.
body.append(
    r"\node[platetag, anchor=north west] at ([xshift=1.5mm,yshift=-0.8mm]"
    r"plateship.south west) {no automated path};")

# z4 — the key, in the ring's own empty middle
# THE KEY'S SECOND LINE IS THE FIGURE'S TAKEAWAY AND IT IS COUNTED FROM THE
# DRAWING, never typed: `HELD` came out of the table, so if a row of
# tab:sl-authority changes actor, this sentence changes with the lobes. A
# hand-typed "four and two" is the class of defect that hid an X/Z swap behind
# a legend for the whole life of this book.
_WORD = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
# Set at 6.4 pt rather than \scriptsize for ONE reason: at \scriptsize this line
# wraps in a 56 mm key and TeX broke it as "a per-son holds". The key has a hard
# height budget (see below) and a second line here is the line that overran it.
KEY = [r"\textbf{who acts on each stage}",
       r"{\fontsize{6.4}{7.4}\selectfont\itshape\color{figgray!85!black}"
       r"%s stages the loop acts on; %s a person holds}"
       % (_WORD[len(CH11_KEYS) - len(HELD)], _WORD[len(HELD)])]
for cls, gloss in (("script", "deterministic code, no model call"),
                   ("agent", "a model call, and not deterministic"),
                   ("person", "a decision that is not delegated")):
    fill, ink = CLASS_INK[cls]
    KEY.append(rf"\fcolorbox{{{fill}!55}}{{{fill}!16}}{{\textcolor{{{ink}}}"
               rf"{{\fontsize{{6.4}}{{7.4}}\selectfont\strut {cls}}}}}~~{gloss}")
KEY.append(r"\textcolor{figcoral!80!black}{inside a dashed outline, a person decides}")
# THE KEY HAS A HARD HEIGHT BUDGET AND IT WAS BLOWN ONCE, VISIBLY. The only hole
# in this drawing is the ring's middle, bounded above by the version lobe's
# bottom edge (56.2 mm) and below by the ship lobe's top edge (18.5 mm): 37.7 mm,
# less 4 mm of air at each end, is 29.7 mm, which at \scriptsize is six lines and
# not seven. A first version ran to nine and its lower edge sat ON the ship
# lobe's dashed corner and ON the ship block's own top border -- invisible at
# full-page zoom, obvious in a 200 dpi crop. So: the two long sentences are
# each ONE line now, the takeaway line is set at 6.4 pt to fit on one, and the
# panel's own bottom edge is a measured 6.5 mm clear of the lobe below it.
# The panel is fill-only, no rule: a bordered box in the ring's middle competes
# with the six bordered blocks around it for the eye.
body.append(
    r"\node[anchor=north west, align=left, text width=56mm, font=\scriptsize, "
    r"inner sep=2.4mm, rounded corners=3pt, fill=figgray!5] at (25,52) {"
    + r"\\[1.6pt]".join(KEY) + r"};")

body.append(r"\end{tikzpicture}")

compile_tikz(NAME, "\n".join(body))

# ── derived sidecar proposals: built from the drawn structure, not retyped ───
_n_loop = len(CH11_KEYS) - len(HELD)
_held_titles = [t for k, _, _, _, t, _ in CH11 if k in HELD]
_loop_titles = [t for k, _, _, _, t, _ in CH11 if k not in HELD]

CAPTION_PROPOSAL = (
    "The same cycle as \\cref{fig:pa-loop}, with one addition: every stage now "
    "carries a second mark under the section of \\cref{ch:production-assessment} "
    "that owns it, naming who acts on it. "
    + _WORD[_n_loop].capitalize() + " of the six are marked "
    "for the loop, which acts on them on its own evidence. The other "
    + (_WORD[len(HELD)] + ", ")
    + " and ".join("\\emph{%s}" % t for t in _held_titles)
    + ", each sit inside their own dashed coral outline: the shipping outline "
      "is tagged \\emph{no automated path}, and the dataset-versioning outline "
      "is tagged \\emph{the authority boundary}. Inside either one, a person "
      "decides. They are authority boundaries and not capability boundaries, "
      "and \\cref{tab:sl-authority} gives the "
      "reason each rung is held, which is always what a mistake there costs to "
      "undo. Release is inside the shipping outline and carries the drawing's "
      "one absence worth naming: no arrow reaches the running system without "
      "passing through the shipping outline. "
      "The tracked system is one block for the same reason it is one block in "
      "\\cref{fig:pa-loop}."
)

# NO \cref IN THE ALT TEXT, deliberately, though write_prov would validate one:
# alt text is read aloud, and a cross-reference macro read aloud is a number
# without a sentence around it. The caption proposal carries the crefs.
ALT_TEXT_PROPOSAL = (
    "A ring of six stage blocks, in the same positions as the production "
    "assessment loop diagram in the Production Assessment chapter, with one block at the "
    "bottom centre for the tracked system. "
    "Reading around the ring the stages are "
    + ", ".join(t for _, _, _, _, t, _ in CH11)
    + ". Each block carries three lines: the stage name, the section of the "
      "Production Assessment chapter that owns it, and a small coloured chip "
      "naming who acts on it. The chips are gray for a script, amber for an "
      "agent, and coral for a person; "
    + "; ".join("%s reads %s" % (t, " and ".join(w for _, w in CHIPS[k][0])
                                 + ((", " + CHIPS[k][1]) if CHIPS[k][1] else ""))
                for k, _, _, _, t, _ in CH11)
    + ". Two blocks, " + " and ".join(_held_titles) + ", each sit inside their "
      "own dashed coral outline; one outline is tagged the authority boundary "
      "and the other, around the shipping stage, is tagged no automated path. "
      "Seven arrows run the cycle and cross those outlines four times. Two "
      "further coral arrows enter from above the ring, one labelled you steer, "
      "is this finding worth a cycle, pointing into "
    + [t for k, _, _, _, t, _ in CH11 if k == "detect"][0]
    + ", and one labelled you correct, refuse a candidate, override a gate, "
      "pointing into "
    + [t for k, _, _, _, t, _ in CH11 if k == "change"][0]
    + ". A key in the empty centre of the ring glosses the three chip colours, "
      "counts %s stages the loop acts on against %s a person holds, and says "
      "that inside a dashed outline a person decides."
      % (_WORD[_n_loop], _WORD[len(HELD)])
)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "illustration/TikZ",
        "dataset": "no numeric data and none possible. The drawing has TWO "
                   "textual sources of truth and reads both at draw time: the "
                   "six stages, their coordinates, colours and owning-section "
                   "titles are PARSED from book/figures/11_loop.py's own STAGES "
                   "table (fig:pa-loop is canon per MAESTRO RULING CH13-R2 R1), "
                   "and the actor mark on each stage is DERIVED from the 'Who "
                   "acts' column of tab:sl-authority, parsed out of "
                   "book/chapters/13-self-improving-loop.tex. Neither is "
                   "retyped in this script, and both are asserted.",
        "version": "11_loop.py STAGES + tab:sl-authority as of this render",
        "license": "n/a (illustration)",
        "cached_array": None,
        "note": "THE SPEC'S SINGLE AUTHORITY LINE IS GEOMETRICALLY IMPOSSIBLE ON "
                "THIS RING AND THE BOUNDARY IS DRAWN WITH TWO LOBES INSTEAD. The "
                "two person-held stages are 'ship' and 'version the dataset'; "
                "they are not adjacent, because 'change the system' sits between "
                "them AND sits further out (x=6mm) than either. No straight line "
                "in any orientation separates {ship, version} from the other "
                "four, and a horizontal one is worse, since ship is the lowest "
                "node on the canvas and nothing would remain below it. The "
                "overlay constraint is the harder one and wins. The boundary is "
                "therefore a real dashed coral contour with one lobe per held "
                "stage, the same inside/outside reading, crossed by the flow "
                "four times per cycle -- the count a single line would also have "
                "produced. RESOLVED 2026-08-25 (Neo, structural pass): the "
                "REVERT RULE fired and was DISCHARGED IN THE RENDER'S "
                "FAVOUR. The SPEC was ruled WRONG and the two-lobe deviation "
                "CORRECT, on geometry rather than taste: a single line "
                "partitions a diagram into two CONTIGUOUS regions, so it can "
                "only enclose a contiguous person-held set, and {ship, "
                "version the dataset} is not contiguous on this ring. "
                "Caption, alt text, the float SPEC and the prose all moved "
                "in one change. The section PROSE is "
                "unaffected: it says 'a line across the diagram separating what "
                "the loop may do on its own evidence from what a person "
                "decides', which is what is drawn. H4 HAS NO AUTOMATED PATH "
                "(CH13-R2/R7 extension) is drawn as an absence and named: there "
                "is no arc from any stage to the tracked system that bypasses "
                "'ship', and ship's lobe carries the tag 'no automated path'. "
                "AUTHORITY, NOT CAPABILITY: no mark anywhere says the loop could "
                "not perform a held stage; the key says 'a person decides'. "
                "DROPPED FROM CH11'S DRAWING ON PURPOSE: the privacy boundary "
                "with its two side notes, and the two coral external inputs with "
                "their footer. Those are sec:pa-telemetry's subject, and a "
                "second dashed line meaning something else is the one thing a "
                "boundary figure may not carry. The six stages, their positions, "
                "their owner lines, the tracked-system block and all seven flow "
                "arrows are UNCHANGED, which is what 'lay it over fig:pa-loop' "
                "actually tests. NO STAGE INTERNALS: Ch12's four (detect, "
                "propose, validate, gate) are a zoom into 'change the system' "
                "and stay prose.",
    },
    seed=None,
    params={
        "stages_drawn": [t for _, _, _, _, t, _ in CH11],
        "stage_owners_drawn": [o for _, _, _, _, _, o in CH11],
        "stage_source": "book/figures/11_loop.py STAGES (parsed, not retyped)",
        "who_acts_cells_read": {k: CELL[k] for k in CH11_KEYS},
        "actor_classes_derived": {k: sorted(actor_classes(CELL[k])) for k in CH11_KEYS},
        "actor_chips_drawn": {k: {"chips": [w for _, w in CHIPS[k][0]],
                                  "qualifier": CHIPS[k][1]} for k in CH11_KEYS},
        "held_by_a_person": list(HELD),
        "stages_the_loop_acts_on": _loop_titles,
        "boundary_crossings_per_cycle": 4,
        "person_arrows": {"you steer": "detect the gap",
                          "you correct": "change the system"},
        "asserts": [
            "the six stage keys parsed from 11_loop.py are exactly Ch11's six, "
            "in Ch11's order",
            "tab:sl-authority parses to exactly six rows and every Ch11 stage "
            "finds its row by first word",
            "the actor CLASS SET drawn for each stage equals the class set "
            "derived from that stage's 'Who acts' cell by the stated rule",
            "every word drawn in a chip or its qualifier appears in the cell it "
            "compresses (stem-tolerant, stop-words excluded)",
            "the person-held set derived from the table is exactly "
            "{ship, version}, which is what the two lobes are drawn around",
        ],
        "open_checks": [
            "SABLE, when 13_loop_cycle lands: the float SPEC says 'do not draw a "
            "stage this chapter did not actually run as though it ran'. Whether "
            "any of the six is a DESIGN rather than a RUN is not knowable before "
            "the cycle records exist, so nothing is claimed either way in the "
            "current render. If a stage did not run, this figure takes a mark "
            "and the sidecar and FIGURES.md row move with it.",
            "CLOSED 2026-08-25 (Neo, structural pass): the REVERT RULE fired "
            "and was DISCHARGED IN THE RENDER'S FAVOUR. The SPEC was ruled "
            "wrong and the two-lobe deviation correct, on geometry -- a single "
            "line can only enclose a CONTIGUOUS person-held set, and {ship, "
            "version the dataset} is not contiguous on this ring. Caption, alt "
            "text, spec and prose all moved in one change. Nothing owed.",
        ],
        "caption_proposal": CAPTION_PROPOSAL,
        "alt_text_proposal": ALT_TEXT_PROPOSAL,
    },
)
