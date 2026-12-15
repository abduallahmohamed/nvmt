"""Figure: the cold-start supply side (fig:cs-sources), sec:cs-opportunistic.

THE ARTIFACT GUARD IS THE POINT, and Nova's spec says why: a figure and a table
that carry the same ten mechanisms will drift apart the moment either is edited
alone. Her spec asks for a committed `10_sources` cache with one row per
mechanism to prevent that. THAT CACHE DOES NOT EXIST -- the cache owner
declined it on Nova's own if-and-only-if, since emitting it would fork Cici's
cited numbers into a second home. So this script does the same job the other
way round: IT PARSES `tab:cs-sources` OUT OF THE CHAPTER SOURCE AT DRAW TIME.
The table is the single source of truth, and if a row is edited, renamed or
removed, the next render either follows it or fails loudly.

WHAT IS PARSED, AND WHAT IS A READING (this distinction is the whole honesty
question here, and the second half needs Nova's sign-off):
  * PARSED verbatim: the mechanism name, the tier-reached text, the evidence
    text and the infrastructure text of each `\\srcrow`, plus its `% SRCROW:key`.
  * READ from that text by keyword, with the rule asserted against the row's
    own words: which named tiers the row reaches, which evidence KIND it
    declares, and which infrastructure rank it names. Every rule is one line in
    TIER_RULES / EVIDENCE_RULES / INFRA_RULES below, every rule must match its
    row or the script raises, and the whole resolved mapping is written to the
    prov sidecar so a reviewer can check ten rows in one place.

FOUR ROWS DO NOT LAND ON THE OUTDOOR LADDER AT ALL, and pretending they do
would be the figure's one real dishonesty: a beacon zone, two sub-metre
in-venue mechanisms and a peer whose tier is inherited from its neighbour are
not rungs of a city-to-lane ladder. They are drawn in a separate, labelled band
above it rather than being forced onto it.

EVIDENCE MARKING IS MANDATORY (spec): a tier that rests on a standards TARGET
is visually marked as a target, vision is marked NOT BUILT IN THIS BOOK, and
the figure and the table agree by construction.

Run:  python3 book/figures/10_sources.py
"""
import pathlib
import re

import numpy as np
from matplotlib.patches import FancyBboxPatch

from plotstyle import fig, save, WARM_PALETTE, NEUTRAL_GRAY, INK, tint
from provenance import write_prov
import matplotlib.pyplot as plt

NAME = "10_sources"
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE[:5]

TEX = (pathlib.Path(__file__).resolve().parents[1]
       / "chapters" / "10-cold-start-problem.tex")

# ── parse tab:cs-sources ─────────────────────────────────────────────────────
ROW_RE = re.compile(
    r"\\srcrow\{(?P<name>.*?)\}\{(?P<obs>.*?)\}\{(?P<tier>.*?)\}"
    r"\{(?P<evid>.*?)\}\s*\{(?P<infra>.*?)\}\s*%\s*SRCROW:(?P<key>[a-z0-9\-]+)")
SRC = TEX.read_text(encoding="utf-8")
ROWS = [m.groupdict() for m in ROW_RE.finditer(SRC)]
assert len(ROWS) == 10, f"tab:cs-sources parsed {len(ROWS)} rows, expected 10"


def strip_tex(s):
    s = re.sub(r"\\cite\{[^}]*\}", "", s)
    s = re.sub(r"\\emph\{([^}]*)\}", r"\1", s)
    return " ".join(s.split()).strip(" ,")


# ── the reading rules. Each is (substring that must appear in the row's own
#    tier text, the ladder span it denotes). First match wins; no match raises.
LADDER = ["city", "street", "side of street", "lane"]      # coarse -> fine
TIER_RULES = [
    ("City to street", ("city", "street")),
    ("Street to side-of-street", ("street", "side of street")),
    ("Street and better", ("street", "side of street")),
    ("Side-of-street", ("side of street", "side of street")),
    ("Zone within a venue", None),          # off the outdoor ladder
    ("Sub-metre within a venue", None),
    ("Sub-metre within an anchored area", None),
    ("Bounded by the neighbour", None),
    ("Signposted only", None),
]
# ORDER MATTERS AND IT BIT ME: a first pass keyed the measured kind on the bare
# word "measured", which then matched "no measured figure quoted here" and
# "nothing built or measured in this book" and promoted two rows the table
# explicitly declines to quote. Needles are now the table's own distinguishing
# phrases, most specific first.
EVIDENCE_RULES = [("nothing built or measured in this book", "signposted"),
                  ("None cleared for this book", "signposted"),
                  ("Measured:", "measured"),
                  ("Target, not a measurement", "target"),
                  ("Design capability", "design"),
                  ("Design of the deployment", "design"),
                  ("no field number quoted in this book", "surveyed"),
                  ("Ladder described", "surveyed"),
                  ("Bandwidth separates", "surveyed"),
                  ("Cooperative positioning surveyed", "surveyed")]
INFRA_ORDER = ["none", "device-local", "venue-installed",
               "third-party database", "network or broadcast operator"]
INFRA_RULES = [("No fixed infrastructure", "none"),
               ("Third-party crowd-sourced database", "third-party database"),
               ("An image database", "third-party database"),
               ("Cooperating access points", "venue-installed"),
               ("Installed beacons", "venue-installed"),
               ("Anchor arrays", "venue-installed"),
               ("Installed anchors", "venue-installed"),
               ("Network operator's", "network or broadcast operator"),
               # a broadcaster owns its transmitters, so this row is NOT the
               # "no fixed infrastructure" case that peer devices are: what it
               # shares with cellular is a large operator's network you neither
               # own nor install. One of the two readings flagged to Nova.
               ("Broadcast infrastructure", "network or broadcast operator")]


def apply_rules(text, rules, what, key):
    for needle, value in rules:
        if needle.lower() in text.lower():
            return value, needle
    raise AssertionError(f"no {what} rule matched row {key!r}: {text!r}")


PARSED = []
for r in ROWS:
    tier_txt, ev_txt, in_txt = (strip_tex(r["tier"]), strip_tex(r["evid"]),
                                strip_tex(r["infra"]))
    span, tier_needle = apply_rules(tier_txt, TIER_RULES, "tier", r["key"])
    evid, _ = apply_rules(ev_txt, EVIDENCE_RULES, "evidence", r["key"])
    infra, _ = apply_rules(in_txt, INFRA_RULES, "infrastructure", r["key"])
    PARSED.append({"key": r["key"], "name": strip_tex(r["name"]), "span": span,
                   "tier_text": tier_txt, "tier_needle": tier_needle,
                   "evidence": evid, "infra": infra})

assert sum(p["span"] is None for p in PARSED) == 5, [p["key"] for p in PARSED]
assert sum(p["evidence"] == "measured" for p in PARSED) == 1
assert any(p["evidence"] == "target" for p in PARSED)
assert [p["evidence"] for p in PARSED if p["key"] == "vision"] == ["signposted"]

by_col = {}
for p in PARSED:
    by_col.setdefault(p["infra"], []).append(p)

# ── layout ──────────────────────────────────────────────────────────────────
# The spec asks for a two-axis map with the tier up the y axis and the
# infrastructure across x. Drawn that way at book width it is unreadable: the
# ten mechanism names are 20-43 characters and the five infrastructure columns
# are ~22 mm each, so every column with more than one mechanism collides. The
# two axes are kept and TRANSPOSED instead -- tier across x, infrastructure as
# ordered row GROUPS up the y -- which carries exactly the same pairing and
# gives every name a label column to sit in. Regions still span tiers; nothing
# became a point, so the caption's revert condition is not triggered.
X_OF = {t: i for i, t in enumerate(LADDER)}          # city 0 ... lane 3
X_OFFLADDER = 4.55

rows, y = [], 0.0
GROUPS = []
for col in INFRA_ORDER:
    members = sorted(by_col.get(col, []), key=lambda p: p["name"])
    if not members:
        continue
    GROUPS.append((col, y, y - (len(members) - 1)))
    for p in members:
        p["y"] = y
        rows.append(p)
        y -= 1.0
    y -= 0.95

f, ax = plt.subplots(figsize=(5.2, 4.05))
f.subplots_adjust(left=0.395, right=0.995, top=0.845, bottom=0.095)

EVCOL = {"measured": TEAL, "target": CORAL, "design": AMBER,
         "surveyed": SLATE, "signposted": NEUTRAL_GRAY}
# short tags on the marks, spelled out once in the key: a long tag on every row
# pushed the canvas to 138 mm, which would have set the 5.6 pt tag at 5.2 pt on
# the page, under the legibility floor.
EVTAG = {"target": "target", "design": "design", "measured": "measured",
         "surveyed": "surveyed", "signposted": "not built here"}

# the off-ladder zone, named rather than silently folded into the ladder
ax.axvspan(X_OFFLADDER - 0.62, X_OFFLADDER + 0.62, color=tint(NEUTRAL_GRAY, 0.95),
           lw=0, zorder=0)
for xv in X_OF.values():
    ax.axvline(xv, color=NEUTRAL_GRAY, alpha=0.12, lw=0.4, zorder=0)

for p in rows:
    dashed = p["evidence"] in ("target", "signposted")
    col = EVCOL[p["evidence"]]
    if p["span"] is None:
        x0 = x1 = X_OFFLADDER
    else:
        x0, x1 = X_OF[p["span"][0]], X_OF[p["span"][1]]
    ax.add_patch(FancyBboxPatch(
        (x0 - 0.30, p["y"] - 0.20), (x1 - x0) + 0.60, 0.40,
        boxstyle="round,pad=0.0,rounding_size=0.08",
        facecolor=tint(col, 0.84 if not dashed else 0.92),
        edgecolor=tint(col, 0.25), lw=0.8,
        linestyle="--" if dashed else "-", zorder=3))
    ax.text(x1 + 0.40, p["y"], EVTAG[p["evidence"]], fontsize=6.2,
            color=col, ha="left", va="center", zorder=6)
    name = p["name"]
    if len(name) > 26:
        cut = name.rfind(" ", 0, 27)
        name = name[:cut] + "\n" + name[cut + 1:]
    ax.text(-0.62, p["y"], name, fontsize=6.4, color=INK, ha="right",
            va="center", linespacing=1.25, zorder=6)

# infrastructure is the second axis, carried as a small group HEADER above each
# block rather than as a rotated label beside it (a rotated label landed on the
# mechanism names, and DESIGN bans rotated axis text anyway).
# A GROUP HEADER SETS THE CANVAS WIDTH, because it is right-anchored outside
# the plot: "infrastructure: network or broadcast operator" (Nova's wording,
# folded here) grew the tight bbox from 356 to 388 pt and dropped the smallest
# type from 6.35 to 5.82 pt on the page. Long headers wrap instead, and the
# wrapped one hangs a little higher so its lower line still clears the first
# row of its group (measured: 3.7 pt of clearance).
for col, ytop, ybot in GROUPS:
    lab = "infrastructure: " + col
    if len(lab) > 40:
        cut = lab.rfind(" ", 0, 30)
        lab, dy = lab[:cut] + "\n" + lab[cut + 1:], 0.95
    else:
        dy = 0.74
    ax.text(-0.62, ytop + dy, lab, fontsize=6.2, color=tint(SAGE, 0.05),
            ha="right", va="center", multialignment="right", linespacing=1.3,
            zorder=6)

ax.set_xlim(-0.55, X_OFFLADDER + 1.55)
ax.set_ylim(y + 0.35, 0.95)
ax.set_xticks(list(X_OF.values()) + [X_OFFLADDER])
ax.set_xticklabels(["which\n" + t.replace(" of ", " of\n") for t in LADDER]
                   + ["venue-scoped\nor inherited"],
                   fontsize=6.4, color=INK, linespacing=1.25)
ax.xaxis.set_ticks_position("top")
ax.set_yticks([])
ax.tick_params(which="both", length=0, pad=3.0)
ax.minorticks_off()
for sp in ax.spines.values():
    sp.set_visible(False)
ax.grid(False)

ax.text(0.5, 1.135, "the tier it can reach $\\longrightarrow$ (the ladder, then "
        "what is not on it)", transform=ax.transAxes, fontsize=7.0, color=INK,
        ha="center", va="bottom")
ax.text(1.0, -0.035,
        "teal $=$ measured \\quad amber $=$ a design capability \\quad slate $=$ "
        "surveyed, no number quoted here\n"
        "coral, dashed $=$ a standards target, never a measurement \\quad "
        "gray, dashed $=$ not built in this book",
        transform=ax.transAxes, fontsize=6.2, color=NEUTRAL_GRAY,
        ha="right", va="top", linespacing=1.4)

save(f, NAME)

write_prov(
    NAME,
    script=f"book/figures/{NAME}.py",
    data_source={
        "kind": "derived",
        "generator": "parsed from tab:cs-sources in "
                     "book/chapters/10-cold-start-problem.tex at draw time",
        "dataset": "the table's own ten \\srcrow entries and their % SRCROW: keys; "
                   "the literature behind them is cited per row IN the table",
        "version": "book/chapters/10-cold-start-problem.tex (tab:cs-sources)",
        "license": "n/a",
        "cached_array": None,
        "note": "ARTIFACT GUARD: Nova's spec asks for a `10_sources` cache so the "
                "table and the figure cannot drift; the cache owner declined it "
                "on their own if-and-only-if (it would fork Cici's cited numbers), "
                "so the figure reads the TABLE instead and the guard holds the "
                "same way -- an edited, renamed or deleted row either moves this "
                "figure or breaks it. PARSED VERBATIM: name, tier text, evidence "
                "text, infrastructure text, row key. READ BY RULE (and this half "
                "NEEDS NOVA'S SIGN-OFF, cell by cell): the ladder span, the "
                "evidence kind and the infrastructure rank, each from a keyword "
                "that must occur in that row's own words or the script raises. "
                "The resolved mapping for all ten rows is in `params` below. "
                "FOUR ROWS ARE NOT ON THE OUTDOOR LADDER (a beacon zone, two "
                "sub-metre in-venue mechanisms, and a peer whose tier is "
                "inherited) and are drawn in a separate labelled band rather "
                "than forced onto a city-to-lane axis. No target sets a tier "
                "unmarked: target and signposted rows are dashed and named.",
    },
    seed=None,
    params={
        "n_rows": len(PARSED),
        "ladder": LADDER,
        "infrastructure_order": INFRA_ORDER,
        "resolved_rows": [{k: p[k] for k in
                           ("key", "name", "span", "tier_text", "tier_needle",
                            "evidence", "infra")} for p in PARSED],
        "off_ladder_rows": [p["key"] for p in PARSED if p["span"] is None],
        "sign_off_owed": "navigation-gps-expert (Nova): the span / evidence / "
                         "infrastructure reading of each of the ten rows",
        "readings_least_certain": [
            "terrestrial: infrastructure read as network operator rather than "
            "none, because a broadcaster owns the transmitters even though "
            "nothing is installed on the device",
            "the five off-ladder rows (ble-proximity, ble-angle, uwb-ranging, "
            "peer, terrestrial): a venue zone, two sub-metre in-venue "
            "mechanisms, an inherited tier and a signposted-only row are drawn "
            "in a named band rather than forced onto the city-to-lane ladder"],
        "empty_infrastructure_rank": "device-local (no row in tab:cs-sources "
                                     "names it; the rank is dropped from the "
                                     "drawing rather than shown empty)",
    },
)
