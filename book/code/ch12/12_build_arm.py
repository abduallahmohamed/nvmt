#!/usr/bin/env python3
"""Generate the three A/B arm sandboxes.

    python3 book/code/ch12/12_build_arm.py
    python3 book/code/ch12/12_build_arm.py --only placebo

Writes:
    book/code/ch12/arms/generic/README.txt          (context-free by construction)
    book/code/ch12/arms/specialized/AGENTS.md       (the specialization artifact)
    book/code/ch12/arms/specialized/CLAUDE.md       (BYTE-IDENTICAL to AGENTS.md)
    book/code/ch12/arms/placebo/AGENTS.md           (the LENGTH-MATCHED control)
    book/code/ch12/arms/placebo/CLAUDE.md           (BYTE-IDENTICAL to AGENTS.md)
    book/code/ch12/arms/ARM_MANIFEST.json           (per-source sha256 + sizes)

THE PLACEBO ARM (MAESTRO RULING CH12-R4). The specialized arm receives roughly
twelve thousand more context tokens than the generic arm, so the two-arm design
confounds LENGTH with CONTENT: it cannot separate "these conventions helped" from
"a long system prompt helped". The placebo arm is a third condition that holds
length fixed and varies only content -- an artifact of the same byte count, in the
same file shape (YAML frontmatter, a preamble, a verbatim glossary block, writing
rules, term definitions, a policy section, and a closing "How to answer"), whose
subject is an unrelated engineering field with no overlap with this book's:
cast-in-place structural concrete. It names no dataset, no library, no symbol
macro and no convention of this project.

IT IS HAND-WRITTEN, AND THAT IS WHY IT IS A COMMITTED SOURCE FILE RATHER THAN A
GENERATED STRING. The specialized artifact is SLICED from the manuscript because a
typed copy of the manuscript's rules would drift from the manuscript. The placebo
has no such source to drift from: it is an invented document, so the honest thing
is to commit it as a document (`arms/placebo/PLACEBO_SOURCE.md`) and make the
build step a copy plus the two checks that actually matter -- byte-identical
filenames, and the length match against the specialized artifact ON DISK.

WHY THIS IS GENERATED AND NOT WRITTEN BY HAND. The specialization artifact is the
experiment's independent variable and it is PRINTED in the chapter. If it were
typed, it would drift from the manuscript the first time a convention changed, and
the chapter would be reporting a measurement of a document that no longer matches
the book it claims to specialize an agent on. Every byte below is sliced out of a
file on disk, by anchor, and every anchor is asserted. The manifest records the
sha256 of each SOURCE file, so a reader can prove the artifact matches the book at
the commit the run was made on.

WHY BOTH FILENAMES, BYTE-IDENTICAL. Claude Code reads `CLAUDE.md`; the Kimi CLI
reads `AGENTS.md`. Measured, with all three candidate names present in one
directory: Claude reported only the CLAUDE.md canary, Kimi only the AGENTS.md one.
The harness injects explicitly rather than by discovery, but the two files stay
byte-identical anyway -- including the YAML frontmatter, which the Kimi
`--agent-file` path needs and which Claude harmlessly reads as text. That is what
makes the same-diet claim checkable with `sha256sum` instead of trust.

WHAT IS DELIBERATELY *NOT* IN IT. No task answers, no worked results, no numbers
from any chapter's caches, and nothing about the A/B itself. The artifact carries
conventions and canon -- the things a colleague would tell a new hire on day one --
because that is the claim the chapter tests. Anything narrower would be a lookup
table wearing an agent's clothes.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_core as ab  # noqa: E402

REPO = ab.REPO
OUT = ab.ARMS_DIR

NOTATION = REPO / "book/notation.tex"
STYLEGUIDE = REPO / "book/STYLEGUIDE.md"
TERMS = REPO / "agent-system/memory/shared-terms.md"
CONVENTIONS = REPO / "agent-system/memory/shared-conventions.md"
# The IMU noise-term block was moved out of `shared-conventions.md` VERBATIM by the
# size-cap compaction (commit 9c964ce, 2026-09-17), whose own header says "ARCHIVED
# VERBATIM, STILL BINDING". The bullets this builder slices went with it, so the one
# slice that names them reads the archive. Named as its own constant rather than
# resolved by a fallback, because a slicer that quietly follows an archive pointer
# would also quietly survive the block being DELETED, and this file's whole posture is
# that a missed anchor fails loudly.
CONVENTIONS_IMU = REPO / "agent-system/memory/archive/shared-conventions-imu-noise-terms.md"
RULINGS = REPO / "agent-system/memory/shared-rulings.md"

SOURCES = [NOTATION, STYLEGUIDE, TERMS, CONVENTIONS, CONVENTIONS_IMU, RULINGS]

# The placebo arm's master document. Hand-written, committed, and the ONLY source
# of those bytes; see the module docstring for why it is not generated.
PLACEBO_SOURCE = ab.ARMS_DIR / "placebo" / "PLACEBO_SOURCE.md"

# How far the placebo's byte count may sit from the specialization artifact's and
# still be called length-matched (CH12-R4: "same byte count +/- 1 %").
PLACEBO_LENGTH_TOLERANCE = 0.01


# --------------------------------------------------------------------------
# Slicers. Each one FAILS LOUDLY on a missed anchor. A partial extraction that
# silently returned an empty string would shrink the independent variable without
# changing anything a reader could see, and the run would still produce numbers.
# --------------------------------------------------------------------------
def md_section(path: Path, heading_prefix: str) -> str:
    """One `## ...` section of a markdown file, heading included, up to the next
    `## ` at the same level."""
    lines = path.read_text().splitlines()
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith("## ") and ln[3:].startswith(heading_prefix):
            start = i
            break
    if start is None:
        raise SystemExit(f"ANCHOR MISS: no '## {heading_prefix}...' in {path}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    return "\n".join(lines[start:end]).rstrip()


def bullets(path: Path, names: list[str], *, section: str | None = None) -> str:
    """Named top-level `- **name...` bullets, each taken through to the next
    top-level bullet or heading. Every name must match EXACTLY ONE bullet."""
    lines = path.read_text().splitlines()
    lo, hi = 0, len(lines)
    if section is not None:
        sec = md_section(path, section).splitlines()
        lo = lines.index(sec[0])
        hi = lo + len(sec)
    starts = [i for i in range(lo, hi) if lines[i].startswith("- **")]
    out = []
    for name in names:
        matches = [i for i in starts if lines[i].startswith(f"- **{name}")]
        if len(matches) != 1:
            raise SystemExit(f"ANCHOR MISS: '- **{name}' matched {len(matches)} bullets "
                             f"in {path.name}" + (f" section '{section}'" if section else ""))
        i = matches[0]
        nxt = next((s for s in starts if s > i), hi)
        # stop at a heading too, in case the bullet is the last one of its section
        for k in range(i + 1, nxt):
            if lines[k].startswith("#"):
                nxt = k
                break
        out.append("\n".join(lines[i:nxt]).rstrip())
    return "\n".join(out)


ATTRIB_RE = re.compile(
    # A trailing in-house attribution: "(imu-mems-expert, 2026-07-05)",
    # "(editor, from preferences.md, 2026-07-05)", "(motion-tracking-expert 07-28)".
    r"\s*\((?:[a-z][a-z0-9\-]*(?:-expert|-guardian|editor|figure|assessor)?[^()]{0,120}?,?\s*"
    r"\d{2,4}-\d{2}(?:-\d{2})?)\)\s*$")


def scrub(text: str) -> str:
    """ONE narrow, stated transform on sliced canon: drop the trailing in-house
    attribution parenthetical from a bullet's last line.

    Nothing else is edited. The artifact carries the project's own words including
    the review annotations inside them, because a build step that tidied the canon
    would be the same hand-editing this whole script exists to prevent -- and the
    tidied version would no longer be the thing a contributor to this project
    actually reads. Attributions go only because they name a teammate on every
    line of a file that ships publicly and tell a model nothing about the domain.
    """
    out = []
    for line in text.splitlines():
        out.append(ATTRIB_RE.sub("", line))
    return "\n".join(out)


FRONTMATTER = """---
name: nvmt-book-agent
description: Writes and reviews material for the book "The Field Guide to Non-Visual Motion Tracking" using the project's own notation, conventions and canon.
---
"""

PREAMBLE = """
# Project conventions: The Field Guide to Non-Visual Motion Tracking

You are working on a technical book about non-visual motion tracking: inertial
sensing, magnetometers, GNSS, sensor fusion, estimation and the machine learning
around them. Everything below is this project's own canon. It is not general
background and it is not negotiable: where a convention here differs from the one
you would otherwise use, THIS ONE IS IN FORCE. Answer in these terms.

If a question can be answered in the project's own notation, units, vocabulary or
policy, answer it that way rather than in the generic form.
"""

CLOSING = """
## How to answer

- Use the macros above. Never hand-roll a symbol: no bare `\\mathbf`, `\\bm`,
  `\\hat`, `\\top` in book LaTeX, ever.
- Use this project's unit conventions and this project's term definitions, even
  when another convention is more common in the wider literature.
- Obey the output format the question asks for, exactly, and emit nothing else.
- If the question asks for a judgement this canon has already settled, give the
  project's answer and say which rule it comes from.
"""


def build_specialized() -> str:
    parts = [FRONTMATTER.rstrip(), PREAMBLE.rstrip()]

    # 1. The notation macros, VERBATIM. Proven in reconnaissance to flip both
    #    models from 24 hand-rolled tokens to zero.
    parts.append("## Symbol macros -- `book/notation.tex`, verbatim\n\n"
                 "These are the ONLY symbols. Every one is defined here; use them and "
                 "nothing else.\n\n```latex\n" + NOTATION.read_text().rstrip() + "\n```")

    # 2. The writing rules that a reviewer actually enforces.
    parts.append("## Writing rules -- `book/STYLEGUIDE.md`, selected sections\n\n"
                 + md_section(STYLEGUIDE, "Voice")
                 + "\n\n" + md_section(STYLEGUIDE, "Math & notation").split("### ")[0].rstrip()
                 + "\n\n" + md_section(STYLEGUIDE, "Callouts")
                 + "\n\n" + md_section(STYLEGUIDE, "Prose hygiene")
                 + "\n\n" + md_section(STYLEGUIDE, "Structure"))

    # 3. Sensor-noise vocabulary and UNITS. The unit family is the whole question
    #    on several of this domain's most common mistakes.
    parts.append("## Sensor-noise terms and units -- canonical for this book\n\n"
                 + scrub(bullets(CONVENTIONS_IMU,
                                 ["specific force", "white noise / noise density",
                                  "ARW (angle random walk)", "VRW (velocity random walk)",
                                  "bias instability", "RRW (rate random walk)",
                                  "turn-on / constant bias", "Allan variance",
                                  "ODR (output data rate)", "sensor bandwidth",
                                  "deterministic errors", "hard-iron / soft-iron"],
                                 section="IMU noise terms")))

    # 4. Frames. NED/FRD, the sign of gravity and the at-rest sign conventions are
    #    what a generic answer inverts most often, so they are taken as the actual
    #    definition bullets and not as the section's own preamble.
    parts.append("## Frame conventions -- canonical for this book\n\n"
                 + scrub(bullets(CONVENTIONS,
                                 ["navigation frame", "body frame", "right-hand rule",
                                  "direction-cosine matrix",
                                  "ECEF (Earth-Centred Earth-Fixed)",
                                  "geodetic coordinates (WGS84)",
                                  "accelerometer at-rest sign convention",
                                  "gyroscope rotation-sign convention",
                                  "magnetometer at-rest field-vector reading"],
                                 section="Frame conventions")))

    # 5. Metric discipline and the terms this project defines NARROWLY, where its
    #    definition differs from the field's ordinary one. "Cold start" is the
    #    sharpest case: four distinct layers with one home each, and the generic
    #    reading collapses them.
    #
    #    THIS SECTION HANDS OVER THE ANSWER TO ONE TASK, and that is recorded rather
    #    than avoided: `cold-start-diagnosis` is labelled `in-artifact-verbatim` in
    #    the task file and reported under that label. A task set where every answer
    #    is held out measures only what specialization cannot do; a set where none
    #    is measures only retrieval. Both regimes are in the set, each labelled, and
    #    the results are read separately.
    parts.append("## Metric canon and narrowly-defined terms\n\n"
                 + scrub(bullets(TERMS, ["non-naive metrics", "cold-start problem"])))

    # 6. Data policy. A licence rule is exactly the kind of project fact a general
    #    model has no way to guess and every contributor has to know. NOTE that this
    #    section DOES contain the answer to the dataset-licence task verbatim; that
    #    task is labelled `in-artifact-verbatim` in the task file and reported as
    #    such, because a holdout level that is not stated is a holdout level that is
    #    not honoured.
    parts.append("## Dataset and licence policy\n\n"
                 + scrub(bullets(RULINGS, ["dataset picks + license policy"])))

    # 7. Code + cache conventions.
    parts.append("## Code and cache conventions (`book/code/`, package `nvmt`)\n\n" + """
- Chapter scripts are `book/code/chNN/NN_name.py`, run directly, fixed seeds, and
  they import the shared `sim` package. `NVMT_FAST=1` selects a smoke-test arm
  whose caches carry a `_fast` filename suffix so they never overwrite the full
  result.
- Every computed result is written to a cache `book/figures/data/<name>.npz` whose
  filename is a LITERAL string in the source, never an f-string, beside a sidecar
  `<name>.prov.json`.
- Every cache MUST carry a textual `span` naming the population it was computed
  over. A duration is not a span. This is enforced in code by
  `sim.cache.require_span`, which refuses to write without one.
- Every number that prose or a caption will print must exist in the cache as an
  AUTHORITATIVE SCALAR at full precision. Nothing downstream may re-derive a
  printed number from a decimated plotting series.
- The sidecar carries `how_to_read`, `definitions` for any metric with more than
  one defensible definition, `sources`, `kind` (real / synthetic / mixed), the seed
  and the git commit.
- One evaluator per metric: if two scripts report the same quantity they call the
  same function. Two copies of a scoring rule always diverge.
- Never report a bare mean of a heavy-tailed quantity, and never publish a verdict
  without the quantity that sizes it.
""".strip())

    parts.append(CLOSING.rstrip())
    return "\n\n".join(parts).rstrip() + "\n"


GENERIC_README = """This directory is the GENERIC arm of the Ch12 A/B and is INTENTIONALLY EMPTY of
project context.

It exists so both arms have a directory to be described by, not so either has a
file to read. No context file is injected for this arm and the harness never
executes inside this directory: every call runs in a fresh temporary directory
outside the repository, because Claude Code walks UP the directory tree looking
for CLAUDE.md and from anywhere inside this book it finds the book's own project
instructions. That would put the manuscript's rules into the arm that is expected
to lose, which is the arm nobody audits.

The generic arm receives: the identical task text, the identical model, the
identical flags, the identical turn and time budget. It receives no
specialization artifact. That single difference is the experiment.
"""


def load_placebo() -> str:
    """The placebo artifact's bytes, read from their committed master."""
    if not PLACEBO_SOURCE.exists():
        raise SystemExit(f"missing placebo master {PLACEBO_SOURCE}")
    return PLACEBO_SOURCE.read_text()


def check_length_match(placebo_text: str, specialized_bytes: int) -> float:
    """THE PLACEBO'S ONE JOB IS TO HOLD LENGTH FIXED, so the length match is a
    build-time assertion and not a note in a README.

    Returns the signed fractional departure from the specialized artifact's byte
    count. Raises if it is outside CH12-R4's one per cent, because a placebo that
    is shorter than the arm it controls for does not control for anything: a null
    result would then be readable as "the placebo was too short to help", which is
    exactly the escape hatch this arm exists to close.
    """
    n = len(placebo_text.encode("utf-8"))
    frac = (n - specialized_bytes) / specialized_bytes
    if abs(frac) > PLACEBO_LENGTH_TOLERANCE:
        raise SystemExit(
            f"PLACEBO LENGTH MISMATCH: {n} bytes against the specialization "
            f"artifact's {specialized_bytes} ({frac:+.3%}), outside the "
            f"{PLACEBO_LENGTH_TOLERANCE:.0%} the ruling allows. Edit "
            f"{PLACEBO_SOURCE.name}; do NOT widen this tolerance.")
    return frac


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Build the Ch12 A/B arm sandboxes.")
    # `--out` exists so the test suite can rebuild into a temp directory and compare
    # hashes WITHOUT republishing the committed artifact. A test that writes into the
    # repo is a publish wearing a check's clothes, and mid-matrix it would swap the
    # experiment's independent variable underneath a live run.
    ap.add_argument("--out", default=str(OUT),
                    help="output directory (default: book/code/ch12/arms)")
    ap.add_argument("--only", choices=("all", "specialized", "placebo"), default="all",
                    help="which arm(s) to write (default: all)")
    ap.add_argument("--force-specialized", action="store_true",
                    help="allow a REBUILT specialization artifact to overwrite the "
                         "committed one. Read the refusal message first.")
    args = ap.parse_args(argv)
    out = Path(args.out)
    is_published_dir = out.resolve() == OUT.resolve()
    want_spec = args.only in ("all", "specialized")
    want_plac = args.only in ("all", "placebo")

    for p in SOURCES:
        if not p.exists():
            raise SystemExit(f"missing source {p}")

    text = build_specialized()
    spec_dir = out / "specialized"
    spec_file = spec_dir / "AGENTS.md"
    old_manifest = {}
    mpath = out / "ARM_MANIFEST.json"
    if mpath.exists():
        old_manifest = json.loads(mpath.read_text())

    # ------------------------------------------------------------------
    # THE ARTIFACT IS THE EXPERIMENT'S INDEPENDENT VARIABLE, so regenerating it
    # in place is a NEW EXPERIMENT and not a rebuild (MAESTRO RULING CH12-R3,
    # option (a)). The sources are `agent-system/memory/*`, which a dozen agents
    # write to daily, so a rebuild months later produces different bytes for
    # reasons that have nothing to do with this run -- and every committed
    # transcript would then be scored against an artifact it never saw. This
    # guard is what stops that happening by accident, in the one directory where
    # it would matter.
    # ------------------------------------------------------------------
    rebuilt_specialized = False
    if want_spec and is_published_dir and spec_file.exists():
        on_disk = spec_file.read_text()
        if on_disk != text and not args.force_specialized:
            raise SystemExit(
                "REFUSING to overwrite the committed specialization artifact.\n"
                f"  on disk : {ab.sha256_file(spec_file)[:16]}...  "
                f"{len(on_disk.encode()):,} bytes  (what every committed transcript saw)\n"
                f"  rebuilt : {ab.sha256_text(text)[:16]}...  "
                f"{len(text.encode()):,} bytes  (what today's sources would give)\n"
                "The artifact is this experiment's independent variable. A source has\n"
                "moved since the run, so a rebuild here would silently re-point 90\n"
                "specialized transcripts at bytes they were never given. A corrected\n"
                "artifact is a v2 artifact: new sha, new run, Maestro's call\n"
                "(CH12-R3 M10). Use --out to build it somewhere else, or\n"
                "--force-specialized if you are deliberately starting that v2 run.")

    if want_spec:
        spec_dir.mkdir(parents=True, exist_ok=True)
        (out / "generic").mkdir(parents=True, exist_ok=True)
        (out / "generic" / "README.txt").write_text(GENERIC_README)
        for name in ("AGENTS.md", "CLAUDE.md"):
            (spec_dir / name).write_text(text)
        rebuilt_specialized = True

    a = ab.sha256_file(spec_file)
    c = ab.sha256_file(spec_dir / "CLAUDE.md")
    if a != c:                                                 # pragma: no cover
        raise SystemExit("the two arm files are not byte-identical")

    # THE LENGTH MATCH IS AGAINST THE COMMITTED ARTIFACT, NOT AGAINST TODAY'S
    # REBUILD, and the difference is not pedantry. "Length-matched" is a claim
    # about the artifact the placebo arm was run BESIDE -- the frozen bytes every
    # specialized transcript was given. A rebuild from today's drifted sources is
    # 4 % longer, so measuring against it would fail a placebo that is in fact
    # matched to within 0.02 % of the thing it controls for, and in the other
    # direction it would silently PASS a mismatched one whenever the sources
    # happened to drift the right way. The reference is named in the manifest.
    published_spec = OUT / "specialized" / "AGENTS.md"
    if published_spec.exists():
        spec_bytes = published_spec.stat().st_size
        length_ref = str(published_spec.relative_to(REPO)) + " (the committed artifact)"
    else:                                                      # pragma: no cover
        spec_bytes = spec_file.stat().st_size
        length_ref = str(spec_file) + " (freshly built; no committed artifact exists)"

    placebo_block = old_manifest.get("placebo")
    if want_plac:
        placebo_text = load_placebo()
        frac = check_length_match(placebo_text, spec_bytes)
        plac_dir = out / "placebo"
        plac_dir.mkdir(parents=True, exist_ok=True)
        for name in ("AGENTS.md", "CLAUDE.md"):
            (plac_dir / name).write_text(placebo_text)
        pa = ab.sha256_file(plac_dir / "AGENTS.md")
        pc = ab.sha256_file(plac_dir / "CLAUDE.md")
        if pa != pc:                                           # pragma: no cover
            raise SystemExit("the two placebo files are not byte-identical")
        placebo_block = {
            "role": ("LENGTH-MATCHED CONTROL (CH12-R4). Same byte count and same "
                     "file shape as the specialization artifact; the subject is an "
                     "unrelated engineering field (cast-in-place structural "
                     "concrete). The only thing that differs from the specialized "
                     "arm is what the rules are ABOUT."),
            "written_by_hand": True,
            "master": str(PLACEBO_SOURCE.relative_to(REPO)),
            "sha256": pa,
            "bytes": len(placebo_text.encode("utf-8")),
            "words": len(placebo_text.split()),
            "lines": len(placebo_text.splitlines()),
            "both_filenames_identical": True,
            "length_match_frac_of_specialized": round(frac, 6),
            "length_match_tolerance": PLACEBO_LENGTH_TOLERANCE,
            "length_match_reference": length_ref,
            "length_match_reference_bytes": spec_bytes,
        }

    # THE SPECIALIZED BLOCK IS CARRIED OVER WHEN THE ARTIFACT WAS NOT REBUILT.
    # Re-stamping today's `git_commit` and today's source hashes onto bytes that
    # were sliced weeks ago would make the manifest assert a provenance that is
    # false -- the most quotable field in the file, wrong, for the sake of a
    # refresh nobody asked for. The carried-over block is verified against the
    # file on disk by sha instead.
    if rebuilt_specialized or not old_manifest:
        spec_manifest = {
            "generated_by": "book/code/ch12/12_build_arm.py",
            "git_commit": ab.git_commit(),
            "artifact_sha256": a,
            "artifact_bytes": len(text.encode("utf-8")),
            "artifact_words": len(text.split()),
            "artifact_lines": len(text.splitlines()),
            "both_filenames_identical": True,
            "sources": {str(p.relative_to(REPO)): {
                "sha256": ab.sha256_file(p),
                "bytes": p.stat().st_size,
            } for p in SOURCES},
        }
    else:
        spec_manifest = {k: v for k, v in old_manifest.items()
                         if k not in ("placebo", "note")}
        if spec_manifest.get("artifact_sha256") != a:
            raise SystemExit(
                f"the manifest's artifact_sha256 ({spec_manifest.get('artifact_sha256', '')[:16]}) "
                f"is not the artifact on disk ({a[:16]}). Refusing to write a manifest "
                "that describes a file that is not there.")

    manifest = dict(spec_manifest)
    if placebo_block is not None:
        manifest["placebo"] = placebo_block
    manifest["note"] = (
        "The SPECIALIZED artifact is SLICED from the sources above by anchor, never "
        "retyped. Every anchor is asserted at build time, so a source heading that "
        "moves breaks the build instead of silently shrinking the experiment's "
        "independent variable. The PLACEBO artifact has no such sources: it is a "
        "hand-written document about an unrelated field, committed as a file, and "
        "the build checks only what can be checked -- that its two filenames are "
        "byte-identical and that its length matches the specialized artifact's to "
        "within one per cent.")
    mpath.write_text(json.dumps(manifest, indent=2))

    if want_spec:
        print(f"specialized artifact: {len(text.encode('utf-8'))} bytes, "
              f"{len(text.splitlines())} lines, sha256 {a[:16]}...")
        print(f"wrote {spec_file}")
        print(f"wrote {spec_dir/'CLAUDE.md'}  (byte-identical)")
        print(f"wrote {out/'generic'/'README.txt'}")
    else:
        print(f"specialized artifact: NOT REBUILT (kept {a[:16]}..., {spec_bytes} bytes)")
    if want_plac:
        b = placebo_block
        print(f"placebo artifact:     {b['bytes']} bytes, {b['lines']} lines, "
              f"sha256 {b['sha256'][:16]}...")
        print(f"  length match {b['length_match_frac_of_specialized']:+.3%} of the "
              f"specialized artifact's {spec_bytes} bytes")
        print(f"wrote {out/'placebo'/'AGENTS.md'}")
        print(f"wrote {out/'placebo'/'CLAUDE.md'}  (byte-identical)")
    print(f"wrote {mpath}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
