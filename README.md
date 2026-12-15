# The Field Guide to Non-Visual Motion Tracking

**From Sensors to Self-Improving Systems**
Abduallah Mohamed and Christian Claudel (AI: GPT, Claude, Kimi)

How to track motion without a camera: inertial sensors, magnetometers, satellite positioning, filters, learned motion models,
and what happens after the product ships.

- **Website:** https://abduallahmohamed.github.io/nvmt/
- **Read the preprint:** [full PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-preprint.pdf), or one
  chapter at a time from the [latest release](https://github.com/abduallahmohamed/nvmt/releases/latest)

This is a **preprint**, not the final edition. A printed edition is planned.

## What is here

| Folder | What it holds |
|---|---|
| `book/code/` | The code behind the book: trackers, filters, sensor models, dataset loaders and one script per experiment |
| `book/figures/` | The scripts that draw the figures, and the stored results they read (`data/`) |
| `.claude/`, `agent-system/` | The AI agents that helped write the book, and the rules they worked under. Start with [HOW-WE-WROTE-IT.md](HOW-WE-WROTE-IT.md) |
| `docs/` | The website |

The LaTeX source of the book is not included.

## Run the code

```bash
git clone https://github.com/abduallahmohamed/nvmt.git
cd nvmt/book/code
pip install -e ".[test]"
NVMT_FAST=1 pytest
```

You do not need to download any dataset: the small stored results are included. The full test run takes about 20 minutes on a
laptop. A few tests are skipped because they need a large dataset or the book's unpublished source.
See [book/code/README.md](book/code/README.md) for more.

## Found a mistake?

Please [open an issue](https://github.com/abduallahmohamed/nvmt/issues) with the chapter, section and what looks wrong.

## Licences

| Part | Terms |
|---|---|
| Book text, figures and PDF | © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. See [LICENSE-BOOK.md](LICENSE-BOOK.md) |
| Code and agent files | [MIT](LICENSE) |
| Results derived from public datasets | Each dataset keeps its own licence. See [DATA-LICENSES.md](DATA-LICENSES.md) |

To cite the book, use the "Cite this repository" button, or [CITATION.cff](CITATION.cff).
