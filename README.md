<p align="center">
  <a href="https://abduallahmohamed.com/nvmt/"><img src="docs/img/readme/banner.gif" alt="Animated map. A tracker that uses only inertial sensors drifts kilometers away. One that also uses GPS stays on the path, drifts when the GPS is blocked, and recovers when it returns." width="100%"></a>
</p>

<p align="center">
  <a href="https://abduallahmohamed.com/nvmt/"><img src="https://img.shields.io/badge/Website-abduallahmohamed.com%2Fnvmt-1f6f66?style=for-the-badge" alt="Website: abduallahmohamed.com/nvmt"></a>
  <a href="https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-preprint.pdf"><img src="https://img.shields.io/badge/Read-full_PDF-b4761f?style=for-the-badge" alt="Read the full PDF"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Code-MIT-26302f?style=for-the-badge" alt="Code: MIT licence"></a>
</p>

<p align="center">
  <b>Abduallah Mohamed</b> and <b>Christian Claudel</b> · AI: GPT, Claude, Kimi<br>
  <a href="#what-you-will-learn">What you will learn</a> · <a href="#what-we-found">What we found</a> · <a href="#try-it-in-two-minutes">Try it</a> · <a href="#chapters">Chapters</a> · <a href="#inside-the-code">Code</a> · <a href="#written-with-a-team-of-agents">Agents</a> · <a href="#cite-it">Cite</a>
</p>

---

**How do you know where something is, and which way it is heading, without a camera?** Phones, watches, cars and robots answer that
question all day with small, noisy sensors. This book shows how. It starts inside the sensor and ends with a tracker running in the
field, and every experiment in it comes with code you can run.

The banner above is the tracker from this repository, on simulated motion. Inertial sensors alone end up kilometers away. Adding GPS
keeps the track within a meter or two. When the GPS is blocked for thirty seconds the track drifts, and when it returns the track recovers.

> [!NOTE]
> This is a free **preprint** (December 2026), not the final edition. A printed edition is planned.
> Read it at **[abduallahmohamed.com/nvmt](https://abduallahmohamed.com/nvmt/)**.

## What you will learn

<table>
<tr>
<td width="33%" valign="top"><img src="docs/img/readme/card-01.jpg" alt="A sensor resting on a table, with its axes and the forces it feels"><br><b>Know your sensors</b><br>What an accelerometer really measures, why gyroscopes drift, what bends a compass, and how to calibrate all three.</td>
<td width="33%" valign="top"><img src="docs/img/readme/card-05.jpg" alt="Satellite signals bouncing between buildings on their way to a pedestrian"><br><b>Fuse them</b><br>Build the filters that combine inertial sensors with satellites, including in cities where signals bounce off buildings.</td>
<td width="33%" valign="top"><img src="docs/img/readme/card-08.jpg" alt="Density plot of walking speed against change of heading"><br><b>Add learning, carefully</b><br>Train motion models from data, and test them against simple baselines that are set up just as well.</td>
</tr>
<tr>
<td valign="top"><img src="docs/img/readme/card-09.jpg" alt="A pedestrian who may cross the road or enter a shop. The average of the two futures is neither"><br><b>Predict what comes next</b><br>Why the average of two possible futures is a place nobody goes, and when a forecast is worth using.</td>
<td valign="top"><img src="docs/img/readme/card-12.jpg" alt="Two possible headings before evidence arrives, and one after"><br><b>Start from nothing</b><br>What to do in the first seconds, before the device knows where it is or which way it points.</td>
<td valign="top"><img src="docs/img/readme/card-15.jpg" alt="A loop of stages: ship, observe, detect the gap, collect, version, change"><br><b>Keep it working</b><br>Watch a tracker in the field without ground truth, and let AI agents propose fixes that a fixed gate accepts or rejects.</td>
</tr>
</table>

## What we found

Some results surprised us, and some did not flatter our own methods. We printed those too.

| Question | What the measurements showed | Chapter |
|---|---|---|
| Does a trained motion model beat a simple one? | **Not on our data.** With the same inputs, a well-tuned constant-velocity model beat our network overall. | 8 |
| How fast does a tracker get lost without GPS? | On a real walk, a thirty-second outage moved the position by a median of about **145 m**. | 6 |
| Does learning help when the GPS is gone? | **Yes.** After sixty seconds without it, the median sideways error fell from **68 m** to between **13 and 28 m**. This is one walker on three recordings. | 9 |
| Does standing still help a tracker find its heading? | **No.** The uncertainty crept up while the person stood, then fell from about 21° to 7° within twenty seconds of walking. | 6 |
| Can a safety check make things worse? | **Yes.** Switched on too early, a magnetometer check rejected **87%** of the samples, and nearly all of those were good. | 2 |
| Can AI agents repair the tracker on their own? | **Not yet.** Agents and an automatic tuner proposed five repairs. Four cured the fault, and none passed the release gate. | 15 |

Each result comes from a few recordings, and the chapter says exactly which. Read them as evidence, not as laws.

## Try it in two minutes

```bash
git clone https://github.com/abduallahmohamed/nvmt.git
cd nvmt/book/code
pip install -e .
```

Then save this as `outage.py` and run it. It simulates two minutes of motion, blocks the GPS for thirty seconds, and measures the tracker:

```python
import numpy as np
from sim.tracker import LooselyCoupledEKF, simulate_tracker_scenario

t, gyro, accel, fixes, truth = simulate_tracker_scenario(duration_s=120, gps_gap=(60, 90), seed=0)

track = LooselyCoupledEKF().run(t, gyro, accel, fixes, q0=truth["quat"][0],
                                p0=fixes[0].pos_ned, v0=fixes[0].vel_ned)

error = np.linalg.norm(track.pos[:, :2] - truth["pos"][:, :2], axis=1)
for name, a, b in [("GPS on", 10, 60), ("GPS blocked", 60, 90), ("GPS back", 95, 120)]:
    e = error[(t >= a) & (t < b)]
    print(f"{name:12s} median {np.median(e):6.2f} m   worst {e.max():7.2f} m")
```

```text
GPS on       median   0.78 m   worst    1.67 m
GPS blocked  median  10.01 m   worst   34.89 m
GPS back     median   0.90 m   worst    1.40 m
```

**Things to try:** make the outage longer, raise `gyro_bias`, or set `gps_pos_std=10` for a poor receiver.

## Chapters

Every chapter is its own PDF. Numbers in square brackets point to the [reference list](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-references.pdf).

| # | Chapter | Read | Code |
|:-:|---|---|---|
| | **Start here** | | |
| 0 | **Introduction**<br>What the book covers and how to read it | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch00-introduction.pdf)<br>6&nbsp;pages |  |
| | **Sensors** | | |
| 1 | **Inside the IMU**<br>How accelerometers, gyroscopes and magnetometers work, fail and get calibrated | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch01-inside-the-imu.pdf)<br>80&nbsp;pages | [`01_*.py`](book/code/) |
| 2 | **Online Calibration**<br>Keeping sensors calibrated while they are in use | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch02-online-calibration.pdf)<br>40&nbsp;pages | [`02_*.py`](book/code/) |
| 3 | **Conditioning the Signal**<br>Repairing spikes, clipping and vibration | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch03-conditioning-the-signal.pdf)<br>31&nbsp;pages | [`04_*.py`](book/code/) |
| | **Classical tracking** | | |
| 4 | **Attitude Filters**<br>Which way is up, and which way is north | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch04-attitude-filters.pdf)<br>46&nbsp;pages | [`03_*.py`](book/code/) |
| 5 | **GNSS: The Signal from Space**<br>Where satellite positions come from, and when not to trust them | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch05-gnss.pdf)<br>33&nbsp;pages | [`05_*.py`](book/code/) |
| 6 | **Outdoor Tracking**<br>Inertial sensors and GPS in one tracker, on a real walk | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch06-outdoor-tracking.pdf)<br>48&nbsp;pages | [`06_*.py`](book/code/) |
| 7 | **Classical Motion Models**<br>Simple models of how people and cars move | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch07-classical-motion-models.pdf)<br>26&nbsp;pages | [`07_*.py`](book/code/) |
| | **Learning and fusion** | | |
| 8 | **Learned Motion Models**<br>What a network learns from inertial data, compared fairly with simple models | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch08-learned-motion-models.pdf)<br>83&nbsp;pages | [`07_*.py`](book/code/) |
| 9 | **Motion Prediction**<br>Forecasting what comes next, and when it helps | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch09-motion-prediction.pdf)<br>49&nbsp;pages | [`09p_*.py`](book/code/), [`prediction/`](book/code/prediction/) |
| 10 | **Tightly-Coupled Fusion**<br>One filter that uses raw satellite measurements | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch10-tightly-coupled-fusion.pdf)<br>64&nbsp;pages | [`09_*.py`](book/code/) |
| 11 | **Multirate Fusion and Delayed Measurements**<br>Sensors that run at different speeds and report late | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch11-multirate-fusion-and-delayed-measurements.pdf)<br>25&nbsp;pages | [`10_*.py`](book/code/), [`timing/`](book/code/timing/) |
| 12 | **Cold Start**<br>Making the first estimate, and what a bad one costs | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch12-cold-start.pdf)<br>61&nbsp;pages | [`ch10/`](book/code/ch10/) |
| | **In the field, and with agents** | | |
| 13 | **Production Assessment**<br>Knowing how a tracker is doing without ground truth | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch13-production-assessment.pdf)<br>70&nbsp;pages | [`ch11/`](book/code/ch11/) |
| 14 | **Specialized Agents**<br>Teaching an AI model your field, and measuring if it helped | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch14-specialized-agents.pdf)<br>57&nbsp;pages | [`ch12/`](book/code/ch12/) |
| 15 | **The Self-Improving Loop**<br>Agents propose fixes; a gate they cannot move decides | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch15-the-self-improving-loop.pdf)<br>54&nbsp;pages | [`ch13/`](book/code/ch13/) |
| 16 | **Conclusion**<br>What the measurements showed, and what is still open | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch16-conclusion.pdf)<br>9&nbsp;pages |  |

<sub>Some code folders keep the numbers from an earlier chapter order. The last column is the right guide.</sub>

## Inside the code

`book/code/sim` is a small library you can use in your own projects. These are good places to start:

| You want to | Look at |
|---|---|
| Track a person or vehicle with IMU and GPS | [`sim/tracker.py`](book/code/sim/tracker.py) |
| Use raw satellite ranges, even with fewer than four satellites | [`sim/tight.py`](book/code/sim/tight.py) |
| Estimate orientation | [`sim/attitude.py`](book/code/sim/attitude.py) |
| Measure sensor noise with Allan variance | [`sim/allan.py`](book/code/sim/allan.py) |
| Repair spikes, clipping and vibration | [`sim/conditioning.py`](book/code/sim/conditioning.py) |
| Switch between motion models | [`sim/imm.py`](book/code/sim/imm.py) |
| Smooth over a window of time | [`sim/smoother.py`](book/code/sim/smoother.py) |
| Load public datasets | [`sim/loaders/`](book/code/sim/loaders) |
| Report errors without hiding the bad cases | [`sim/metrics.py`](book/code/sim/metrics.py) |

<details>
<summary><b>Run an experiment, redraw a figure, or run the tests</b></summary>

<br>

Run any script on its own. `NVMT_FAST=1` gives a quick version:

```bash
NVMT_FAST=1 python3 book/code/01_noise_budget.py
```

Figures are drawn from the stored results in `book/figures/data/`. Each result has a `.prov.json` file beside it that names the
script and data behind it. Drawing needs a LaTeX installation:

```bash
mkdir -p book/figures/out && python3 book/figures/06_coldstart.py
```

Run the tests. This takes about 20 minutes on a laptop:

```bash
cd book/code
pip install -e ".[test]"
NVMT_FAST=1 pytest
```

Some tests are skipped because they need a large dataset or the book's unpublished source.

</details>

## Written with a team of agents

Two people set the direction and made the decisions. One orchestrator and fourteen specialist AI agents drafted, coded, drew and checked
each other's work. You can read the instructions they worked from:

- **[How we wrote it](HOW-WE-WROTE-IT.md)**: the short story, and what we would do again
- **[The fourteen agents](.claude/agents)**: from the inertial sensor expert to the citation checker
- **[The rules](agent-system/RULES.md)** and the **[chapter playbook](agent-system/CHAPTER-PLAYBOOK.md)**: mostly written after something went wrong

Chapters 14 and 15 measure how well this works, and where it does not.

## Found a mistake?

Please [open an issue](https://github.com/abduallahmohamed/nvmt/issues) with the chapter, the section and what looks wrong. This is a preprint, so it can still be fixed.

## Cite it

```bibtex
@book{mohamed2026nvmt,
  title  = {The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems},
  author = {Mohamed, Abduallah and Claudel, Christian},
  year   = {2026},
  note   = {Preprint},
  url    = {https://abduallahmohamed.com/nvmt/}
}
```

## Licences

| Part | Terms |
|---|---|
| Book text, figures and PDF | © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. Free to read and to link to. [Details](LICENSE-BOOK.md) |
| Code and agent files | [MIT](LICENSE) |
| Results from public datasets | Each dataset keeps its own licence. [List and credits](DATA-LICENSES.md) |

The book's LaTeX source is not included.
