<p align="center">
  <a href="https://abduallahmohamed.com/nvmt/"><img src="docs/img/readme/banner.gif" alt="Animated map of a walk that ends where it began. A tracker that uses only inertial sensors drifts 68 meters away. One that also uses GPS closes the loop, even though the GPS is blocked for part of the way." width="100%"></a>
</p>

<p align="center">
  <a href="https://abduallahmohamed.com/nvmt/"><img src="https://img.shields.io/badge/Website-abduallahmohamed.com%2Fnvmt-1f6f66?style=for-the-badge" alt="Website: abduallahmohamed.com/nvmt"></a>
  <a href="https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-preprint.pdf"><img src="https://img.shields.io/badge/Read-full_PDF-b4761f?style=for-the-badge" alt="Read the full PDF"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Code-MIT-26302f?style=for-the-badge" alt="Code: MIT licence"></a>
</p>

<p align="center">
  <b>Abduallah Mohamed</b> and <b>Christian Claudel</b><br>
  AI: GPT, Claude, Kimi
</p>

<p align="center">
  <a href="#what-you-will-learn">What you will learn</a> · <a href="#use-it-with-your-own-sensors">Use the library</a> · <a href="#try-an-experiment">Try an experiment</a> · <a href="#chapters">Chapters</a> · <a href="#inside-the-code">Code</a> · <a href="#written-with-a-team-of-agents">Agents</a> · <a href="#cite-it">Cite</a>
</p>

---

**How do you know where something is, and which way it is heading, without a camera?** Phones, watches, cars and robots answer that
question all day with small, noisy sensors. This book shows how. It starts inside the sensor and ends with a tracker running in the
field, and every experiment in it comes with code you can run.

The banner above is the tracker from this repository, on a simulated two-minute walk that ends where it began. With inertial sensors
alone, even well-calibrated ones, the track ends up 68 meters off. With GPS it stays within 3 meters the whole way, including 22 seconds
when the GPS is blocked.

> [!NOTE]
> This is a free **preprint** (December 2026), not the final edition. A printed edition is planned.
> Read it at **[abduallahmohamed.com/nvmt](https://abduallahmohamed.com/nvmt/)**.

## What you will learn

<table>
<tr>
<td width="33%" valign="top"><a href="docs/img/readme/card-01.png"><img src="docs/img/readme/card-01.png" alt="A sensor resting on a table, with its axes and the forces it feels"></a><br><b>Know your sensors</b><br>What an accelerometer really measures, why gyroscopes drift, what bends a compass, and how to calibrate all three.</td>
<td width="33%" valign="top"><a href="docs/img/readme/card-05.png"><img src="docs/img/readme/card-05.png" alt="Satellite signals bouncing between buildings on their way to a pedestrian"></a><br><b>Fuse them</b><br>Build the filters that combine inertial sensors with satellites, including in cities where signals bounce off buildings.</td>
<td width="33%" valign="top"><a href="docs/img/readme/card-08.png"><img src="docs/img/readme/card-08.png" alt="Density plot of walking speed against change of heading"></a><br><b>Add learning, carefully</b><br>Train motion models from data, and test them against simple baselines that are set up just as well.</td>
</tr>
<tr>
<td valign="top"><a href="docs/img/readme/card-09.png"><img src="docs/img/readme/card-09.png" alt="A pedestrian who may cross the road or enter a shop. The average of the two futures is neither"></a><br><b>Predict what comes next</b><br>Why the average of two possible futures is a place nobody goes, and when a forecast is worth using.</td>
<td valign="top"><a href="docs/img/readme/card-12.png"><img src="docs/img/readme/card-12.png" alt="Two possible headings before evidence arrives, and one after"></a><br><b>Start from nothing</b><br>What to do in the first seconds, before the device knows where it is or which way it points.</td>
<td valign="top"><a href="docs/img/readme/card-15.png"><img src="docs/img/readme/card-15.png" alt="A loop of stages: ship, observe, detect the gap, collect, version, change"></a><br><b>Keep it working</b><br>Watch a tracker in the field without ground truth, and let AI agents propose fixes that a fixed gate accepts or rejects.</td>
</tr>
</table>

## Use it with your own sensors

`nvmt` is a Python library built from the book's code. Describe your sensors, then give it a recording or a live stream from an IMU, GPS,
compass, barometer or wheel speed sensor. Sensors can run at different rates, change rate while running, and report late.

```bash
pip install nvmt
```

The example below is the full loop on a real hand-held walk: an IMU at 50 Hz, a barometer at 5 Hz and GPS at 1 Hz. Each GPS fix
reaches the tracker 0.3 s after it was measured, and ten seconds of fixes are lost on the way. The tracker rewinds for the late
fixes, carries on through the gap, and says how sure it is at every step.

```bash
git clone https://github.com/abduallahmohamed/nvmt.git     # for the sample recordings
python nvmt/book/code/examples/sensor_loop.py
```

```python
import heapq
import nvmt

imu = nvmt.read_sensor("imu", "uliss_walk_imu.csv")      # 50 Hz
gps = nvmt.read_sensor("gps", "uliss_walk_gps.csv")      # 1 Hz
baro = nvmt.read_sensor("baro", "uliss_walk_baro.csv")   # 5 Hz

tracker = nvmt.Config({"platform": "person", "gps": {}, "baro": {"unit": "Pa"},
                       "imu": {"preset": "industrial", "axes": "FLU", "rate_hz": 50}}).tracker()

LATE, GAP = 0.3, (200.0, 210.0)       # GPS delay in seconds, and a stretch with no GPS at all
events = heapq.merge(                 # every sample in the order it ARRIVES
    ((t, "imu", i) for i, t in enumerate(imu["t"])),
    ((t, "baro", i) for i, t in enumerate(baro["t"])),
    ((t + LATE, "gps", i) for i, t in enumerate(gps["t"]) if not GAP[0] <= t <= GAP[1]))

for now, sensor, i in events:
    if sensor == "imu":
        tracker.add_imu(imu["t"][i], imu["gyro"][i], imu["accel"][i])
    elif sensor == "baro":
        tracker.add_baro(baro["t"][i], baro["value"][i])
    else:   # the time given is when the fix was MEASURED, so the tracker puts it back there
        tracker.add_gps(gps["t"][i], gps["lat"][i], gps["lon"][i], gps["alt"][i], h_acc=gps["h_acc"][i])
    s = tracker.state                 # status, position, speed, and how sure the tracker is
    ahead = tracker.predict(2.0)      # where it will be in two seconds, with its own error

print(tracker.flag_counts)            # what the tracker noticed along the way
```

```text
  191 s  tracking  47.154231 -1.645590  speed 1.3 m/s  position +- 0.8 m  2 s ahead +-1.3 m
  206 s  coasting  47.154325 -1.645571  speed 1.4 m/s  position +- 4.6 m  2 s ahead +-7.0 m
  221 s  tracking  47.154372 -1.645622  speed 0.7 m/s  position +- 2.2 m  2 s ahead +-2.8 m
```

Inside the GPS gap the status turns to `coasting` and the stated error grows; when fixes return it shrinks again.
For a one-line run on files, use `nvmt run setup.yaml --imu imu.csv --gps gps.csv -o track.csv --plot track.png`.

The **[full worked example](#full-worked-example-on-a-real-walk)** near the end of this page measures the error against a reference, removes one stage at a time, and compares three ways to get through a GPS outage, with charts.

| Ready setups | Tested on |
|---|---|
| Walking, car, car with wheel speed, low power, orientation with or without a compass | Real recordings |
| Robot, drone, boat | Simulation only |

Run `nvmt check` on your data first: it looks for wrong units, axes and clocks. The **[library guide](book/code/LIBRARY.md)** covers
setup, live use, every option by chapter, measured accuracy and the limits. It is for learning and prototypes, not for safety.

## Try an experiment

Open `book/code/examples/sensor_loop.py` and change one thing at a time:

- **Later GPS:** set `LATE = 2.0`. The tracker still rewinds each fix to the moment it was measured.
- **Longer outage:** set `GAP = (200.0, 260.0)` and watch the stated error grow while the status is `coasting`.
- **Fewer sensors:** remove the barometer from the setup and from the loop.

The measurements behind the charts below come from `walkthrough.py`. More examples are in the same folder: sensors that change rate while running (`changing_rates.py`), a real car drive with
wheel speed (`car_drive.py`), and every stage of the system measured on real walks (`full_system.py`).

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

`nvmt` is built on `book/code/sim`, where the methods themselves live. These are good places to start:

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

Run the tests. This takes about 20 minutes on a laptop, and downloads about 50 MB of public recordings the first time:

```bash
cd book/code
pip install -e ".[test]"
NVMT_FAST=1 pytest
```

Some tests are skipped because they need a large dataset or the book's unpublished source.

</details>

## Full worked example on a real walk

One script runs the whole system on a real hand-held walk and measures it: `book/code/examples/walkthrough.py`.
Every error is against a foot-mounted reference system that did not use this GPS. The walk is 260 s long; the person stands still for the first 45 s.

```bash
pip install "nvmt[learned]" matplotlib      # the learned walking model needs PyTorch
git clone https://github.com/abduallahmohamed/nvmt.git
python nvmt/book/code/examples/walkthrough.py
```

### 1. Accuracy, and whether the stated error is honest

With the IMU and GPS, the horizontal error while walking is **0.45 m typical (P50) and 0.90 m in bad moments (P90)**.
The tracker also says how large its error could be (the shaded area, twice its stated error). The real error stayed inside it **99% of the time**, so that number is safe to act on, and somewhat cautious. Both curves are five-second averages.

<img src="docs/img/readme/walk-error.png" alt="The real error over time stays below the error the tracker says it could have" width="760">

### 2. Ablation: what each stage changes

| Setup | P50 (m) | P90 (m) | Reading |
|---|---|---|---|
| Plain: IMU + GPS | 0.45 | 0.90 | The baseline |
| + zero-velocity updates (the default) | 0.45 | 0.90 | No change on this walk |
| + spike cleaning | 0.83 | 1.52 | **Worse.** It removes real motion of a hand-held device, so it is off by default |
| + 12 Hz notch filter | 0.45 | 0.90 | No change |
| GPS 2 s late, tracker told when each fix was measured | 0.77 | 1.67 | The tracker rewinds and places each fix where it belongs |
| GPS 2 s late, tracker not told | 2.48 | 3.14 | **Three times worse** than rewinding |

Two stages that sound helpful did nothing here and one made things worse. That is why the library reports each stage separately and keeps the harmful one off.

<img src="docs/img/readme/walk-ablation.png" alt="Error for each setup of the ablation" width="760">

### 3. A 60 s GPS outage, three ways to get through it

GPS is switched off for 60 s at four different moments. The table gives the P90 error inside the gap, and in brackets the error the tracker stated at the end of the gap.

| Gap starts at | IMU alone | Hold the last speed | Learned walking model |
|---|---|---|---|
| 60 s | 291 m (says 639 m) | 19 m (says 38 m) | 22 m (says 32 m) |
| 100 s | 167 m (says 334 m) | 15 m (says 32 m) | 14 m (says 23 m) |
| 140 s | 124 m (says 311 m) | 13 m (says 31 m) | 16 m (says 23 m) |
| 180 s | 93 m (says 273 m) | 14 m (says 30 m) | 18 m (says 23 m) |

- **The IMU alone drifts by 90 to 290 m in a minute** (146 m in the middle of the four gaps). An inertial sensor of this grade cannot carry position through an outage by itself.
- **Either aid cuts that to 13 to 22 m** (15 m and 17 m in the middle). Holding the last speed is one line of logic; the learned model is a small neural network that reads the IMU.
- **The learned model did not beat the simple rule here.** It was better in one gap of four. It was trained on two walks by a different person and had never seen this one. The book's chapter 8 is about exactly this comparison.
- **The stated error was larger than the P90 error in every case,** so the tracker did not claim to be surer than it was.

<img src="docs/img/readme/walk-gap.png" alt="P90 error inside a 60 second GPS gap for three gap aids" width="760">

The chart shows the middle value of the four gaps. Below is the gap that starts at 100 s, on the map:

<img src="docs/img/readme/walk-map.png" alt="Map of the walk with the three tracks inside the GPS gap" width="760">

### What to take from it

Measure each piece against a simple baseline before trusting it, and check that the stated error covers the true one. These are single runs on one walk by one person, so treat the numbers as an example of the method and not as a benchmark. The **[library guide](book/code/LIBRARY.md)** has the results on more recordings.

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
