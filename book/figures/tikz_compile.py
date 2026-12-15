"""Shared standalone-TikZ compiler for diagram figure scripts (figure agent).

Compiles a `tikzpicture` body to a vector PDF in `figures/out/`, via a real
`pdflatex` subprocess run in a scratch dir, `\\input`-ing the SAME shared
`book/figures/tikzstyle.tex` (bookblock/booksum/bookline/... styles) that the
main book preamble uses — one diagram theme, one pass. Extra TikZ libraries
(patterns, decorations, shapes) are loaded ONLY in this standalone wrapper,
never added to `tikzstyle.tex`/`preamble.tex` (those stay minimal so the
shared style file is safe to `\\input` book-wide without new dependencies —
see the note in `tikzstyle.tex`).

Usage:
    from tikz_compile import compile_tikz
    compile_tikz("01_accel_proofmass", r'''
      \\begin{tikzpicture}
        ...
      \\end{tikzpicture}
    ''')
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

from plotstyle import OUT, HERE

TIKZSTYLE = HERE / "tikzstyle.tex"
KIT = HERE / "illustration_kit.tex"

# The shared diagram theme (tikzstyle.tex) plus the reusable illustration KIT
# (illustration_kit.tex: isometric actors -- axes, slabs, chips, ground planes,
# right-hand curl). Both are \input ONLY here, in the standalone compile
# wrapper, so the chapter build never needs them (it only \includegraphics the
# compiled PDFs) and tikzstyle.tex stays minimal + safe to \input book-wide.
# WHY lmodern IS IN THE WRAPPER, and it is a correctness fix rather than a
# nicety. Computer Modern ships DESIGN SIZES (5, 6, 7, 8, 9, 10 pt ...), so a
# bare `\fontsize{6.4}{7.4}\selectfont` in a diagram SNAPS DOWN to the 6 pt
# design size and lands at 5.978 pt in the PDF -- under the 6 pt page floor in
# book/figures/DESIGN.md, silently, while the source says 6.4. Every TikZ figure
# in this book was affected and none of them said so; Vista measured it out of
# the content stream. Latin Modern is CM's continuously scalable successor, so an
# authored size is the size that renders, and it is ALSO the family plotstyle.py
# already names for every data figure ("Latin Modern Roman") -- so the diagrams
# and the plots are now the same typeface rather than near-identical ones.
#
# NOTE FOR THE NEXT EDITOR: this string is %-formatted, so any literal percent
# inside it must be doubled. A LaTeX comment written here with a single % breaks
# the module at import, and because the figure scripts are run with output
# redirected that failure looks exactly like a successful no-op re-render.
PREAMBLE = r"""\documentclass[tikz,border=3pt]{standalone}
\usepackage{lmodern}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,bm}
%% ⚠ DIAGRAM LABELS DO NOT HYPHENATE. A node is a LABEL, not a paragraph: a
%% box narrow enough to break "misalign." into "mis-align." has told you the box
%% is too narrow, and the hyphen reads as a typo rather than as typesetting.
%% Turning it off makes that pressure visible as a wrap instead of hiding it.
\hyphenpenalty=10000
\exhyphenpenalty=10000
\usetikzlibrary{arrows.meta,positioning,calc,shapes.geometric,
                patterns,decorations.pathmorphing,decorations.markings,shadows,
                fit,backgrounds}
\input{%s}
\input{%s}
\begin{document}
""" % (TIKZSTYLE.as_posix(), KIT.as_posix())

POSTAMBLE = r"""
\end{document}
"""


def compile_tikz(name: str, body: str) -> Path:
    """Write `body` (one or more tikzpicture blocks) into a standalone
    document, compile with pdflatex, copy the result to figures/out/<name>.pdf.
    Raises CalledProcessError (with captured log) on a LaTeX failure."""
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        texfile = tdp / f"{name}.tex"
        texfile.write_text(PREAMBLE + body + POSTAMBLE)
        try:
            subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", texfile.name],
                cwd=tdp, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
        except subprocess.CalledProcessError as e:
            log = (tdp / f"{name}.log")
            msg = log.read_text(errors="replace")[-4000:] if log.exists() else e.output.decode(errors="replace")
            raise RuntimeError(f"pdflatex failed for {name}:\n{msg}") from e
        pdf = tdp / f"{name}.pdf"
        out_path = OUT / f"{name}.pdf"
        shutil.copy(pdf, out_path)
    print(f"wrote {out_path}")
    return out_path
