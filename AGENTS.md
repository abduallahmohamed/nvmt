# Guide for coding agents

This repository holds the code, figure scripts and stored results of *The Field Guide to Non-Visual Motion Tracking* by Abduallah
Mohamed and Christian Claudel. Website: https://abduallahmohamed.com/nvmt/. Plain-text summary: https://abduallahmohamed.com/nvmt/llms.txt

## Set up and test

```bash
cd book/code
pip install -e ".[test]"
NVMT_FAST=1 python -m pytest tests/test_tracker.py   # quick check
NVMT_FAST=1 python -m pytest                         # everything, about 20 minutes, downloads about 50 MB once
```

Python 3.10 or newer. Scripts whose names start with a number are run, not imported: `NVMT_FAST=1 python 01_noise_budget.py`.

## Use the library for someone

```bash
cd book/code && pip install .
nvmt setups                      # ready setups and what each was tested on
nvmt init my.yaml                # commented setup file
nvmt check my.yaml --imu imu.csv --gps gps.csv     # units, axes, gaps, clocks: do this first
nvmt run my.yaml --imu imu.csv --gps gps.csv -o track.csv
nvmt options --chapter 4 ; nvmt flags ; nvmt formats ; nvmt platforms
```

Ask for the sensor's axis directions and units; do not guess them. `NOT CHECKED` is not `OK`. Heading stays unknown without a compass, a
given start heading, or a vehicle that moves the way it points. `LIBRARY.md` is generated: change the registry in `nvmt/options.py` or
`nvmt/reference.py` instead.

## Where things are

| Path | What it is |
|---|---|
| `book/code/nvmt/` | The library people install: setups, sensor settings, live tracker, command line. Guide: `book/code/LIBRARY.md` |
| `book/code/examples/` | Runnable examples of `nvmt`, with short real recordings |
| `book/code/sim/` | The shared code under it: sensor models, filters, trackers, dataset loaders, metrics |
| `book/code/timing/` | Sensors at different rates, and late measurements |
| `book/code/prediction/` | Forecasting, and the complete tracker |
| `book/code/NN_*.py` and `book/code/ch10/` to `ch13/` | One script per experiment. The README's chapter table maps them to chapters |
| `book/figures/data/` | Stored results. Each `.npz` has a `.prov.json` that names its script and source |
| `book/figures/*.py` | Draw figures from the stored results. They need LaTeX |
| `docs/` | The website. Generated: do not edit by hand |

## Conventions that cause bugs when ignored

- Navigation frame is north, east, **down** (NED). Body frame is forward, right, **down**.
- An accelerometer at rest reads **minus g** on the down axis (specific force), not zero.
- Quaternions are scalar first and rotate body to navigation.
- Gyroscope in rad/s, acceleration in m/s², magnetic field in µT, unless a name says otherwise.
- The tracker's attitude error is in **body** axes. For heading uncertainty use `sim/heading.py`, never `P_diag[8]`.
- A measurement has the time it was **taken** and the time it **arrived**. Use the first.

## Rules for changes

- Keep random seeds fixed, and report the median, 90th percentile and worst case, never only an average.
- Do not edit files under `book/figures/data/` by hand. Run the script that makes them.
- Some files, such as `book/code/sim/tracker.py`, are recorded by hash in stored evaluations. Extend them from a new file instead.
- Code is under the MIT licence. The book's text and figures are not: see `LICENSE-BOOK.md`.
- `agent-system/AGENTS.md` describes the agents that wrote the book. It is not a guide to this code.
