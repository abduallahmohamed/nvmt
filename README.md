<p align="center">
  <a href="https://abduallahmohamed.com/nvmt/"><img src="docs/img/readme/banner.gif" alt="Animated map of a walk that ends where it began. A tracker that uses only inertial sensors drifts 68 meters away. One that also uses GPS closes the loop, even though the GPS is blocked for part of the way." width="100%"></a>
</p>

<p align="center">
  <a href="https://abduallahmohamed.com/nvmt/"><img src="https://img.shields.io/badge/Website-abduallahmohamed.com%2Fnvmt-1f6f66?style=for-the-badge" alt="Website: abduallahmohamed.com/nvmt"></a>
  <a href="https://abduallahmohamed.com/nvmt/read/"><img src="https://img.shields.io/badge/Read-online-1f6f66?style=for-the-badge" alt="Read the book online"></a>
  <a href="https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-preprint.pdf"><img src="https://img.shields.io/badge/Read-full_PDF-b4761f?style=for-the-badge" alt="Read the full PDF"></a>
  <a href="https://www.amazon.com/dp/B0HXDVM5HX"><img src="https://img.shields.io/badge/Paperback-black_and_white-26302f?style=for-the-badge&logo=amazon" alt="Paperback on Amazon, black-and-white edition"></a>
  <a href="https://www.amazon.com/dp/B0HXDWRL1S"><img src="https://img.shields.io/badge/Paperback-color-b4761f?style=for-the-badge&logo=amazon" alt="Paperback on Amazon, color edition"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Code-MIT-26302f?style=for-the-badge" alt="Code: MIT licence"></a>
</p>

<p align="center">
  <b><a href="https://abduallahmohamed.com/">Abduallah Mohamed</a></b> (<a href="https://www.linkedin.com/in/abduallah">LinkedIn</a>) and <b><a href="https://caee.utexas.edu/person/christian-claudel/">Christian Claudel</a></b> (<a href="https://www.linkedin.com/in/christian-claudel-bb4a956/">LinkedIn</a>)<br>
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
> The PDF is free (preprint, December 2026). The printed book is on Amazon: **[black-and-white edition](https://www.amazon.com/dp/B0HXDVM5HX)** and **[color edition](https://www.amazon.com/dp/B0HXDWRL1S)**.
> Read it online at **[abduallahmohamed.com/nvmt/read](https://abduallahmohamed.com/nvmt/read/)**, one page per section, or get the PDF at **[abduallahmohamed.com/nvmt](https://abduallahmohamed.com/nvmt/)**.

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
python -m pip install --upgrade nvmt==0.6.0
```

The example below is the full loop on a real drive, with the sensor fixed in the car: an IMU at 100 Hz, wheel speed at 20 Hz and
GPS at 10 Hz. Each GPS fix reaches the tracker 0.2 s after it was measured, and GPS disappears for 30 s, as in a tunnel. The
tracker rewinds for the late fixes, carries on through the gap, and says how sure it is at every step.

```bash
git clone https://github.com/abduallahmohamed/nvmt.git     # for the sample recordings
python nvmt/book/code/examples/sensor_loop.py
```

```python
import heapq
import nvmt

imu = nvmt.read_sensor("imu", "comma_drive_imu.csv")        # 100 Hz
wheel = nvmt.read_sensor("wheel", "comma_drive_wheel.csv")  # 20 Hz
gps = nvmt.read_sensor("gps", "comma_drive_gps.csv")        # 10 Hz

tracker = nvmt.Config.setup("car_gps_wheels").tracker()     # a ready setup: IMU + GPS + wheel speed

LATE, GAP = 0.2, (20.0, 50.0)         # GPS delay in seconds, and a stretch with no GPS at all
events = heapq.merge(                 # every sample in the order it ARRIVES
    ((t, "imu", i) for i, t in enumerate(imu["t"])),
    ((t, "wheel", i) for i, t in enumerate(wheel["t"])),
    ((t + LATE, "gps", i) for i, t in enumerate(gps["t"]) if not GAP[0] <= t <= GAP[1]))

for now, sensor, i in events:
    if sensor == "imu":
        tracker.add_imu(imu["t"][i], imu["gyro"][i], imu["accel"][i])
    elif sensor == "wheel":
        tracker.add_wheel_speed(wheel["t"][i], wheel["wheel"][i])
    else:   # the time given is when the fix was MEASURED, so the tracker puts it back there
        tracker.add_gps(gps["t"][i], gps["lat"][i], gps["lon"][i], gps["alt"][i],
                        speed=gps["speed"][i], course=gps["course"][i])
    s = tracker.state                 # status, position, speed, and how sure the tracker is
    ahead = tracker.predict(2.0)      # where it will be in two seconds, with its own error

print(tracker.flag_counts)            # what the tracker noticed along the way
```

```text
  20 s  tracking  37.715599 -122.471055  speed 12.0 m/s  position +- 2.0 m  2 s ahead +-2.3 m
  35 s  coasting  37.716704 -122.472051  speed  4.7 m/s  position +- 6.5 m  2 s ahead +-10.5 m
  55 s  tracking  37.715957 -122.472328  speed 18.2 m/s  position +- 2.1 m  2 s ahead +-2.3 m
```

Inside the GPS gap the status turns to `coasting` and the stated error grows; when fixes return it shrinks again.
For a one-line run on files, use `nvmt run setup.yaml --imu imu.csv --gps gps.csv -o track.csv --plot track.png`.

The **[full worked example](#full-worked-example-on-a-real-drive)** near the end of this page compares four sets of sensors through a GPS
outage, checks whether the stated error can be trusted, and measures what late GPS costs, with charts.

| Ready setups | Tested on |
|---|---|
| Walking, car, car with wheel speed, low power, orientation with or without a compass | Real recordings |
| Robot, drone, boat | Simulation and experimental hardware replays in the source preview. No independent position truth. |

Run `nvmt check` on your data first: it looks for wrong units, axes and clocks. The **[library guide](book/code/LIBRARY.md)** covers
setup, live use, every option by chapter, measured accuracy and the limits. It is for learning and prototypes, not for safety.

### Tracker review · 2 January 2027

**[nvmt 0.6.0](https://pypi.org/project/nvmt/0.6.0/)** corrects clock handling, replay of delayed wheel and steering readings, sensor calibration and walking through GPS outages.

| Walking condition | 0.5.0 | 0.6.0 |
|---|---:|---:|
| 30 seconds without GPS | 12.32 m | 8.04 m |
| 60 seconds without GPS | 25.55 m | 18.55 m |

Each entry is the median of six walks’ 90th-percentile horizontal errors during outages. Some routes got worse. With continuous GPS, 0.6.0 and GPS alone were close at 4.34 and 4.33 m. Online compass calibration settled on 28 of 39 BROAD recordings. The other 11 lacked enough rotation.

Use `nvmt.ClockSync` to align device clocks and `nvmt.PositionCalibration` to check horizontal uncertainty on separate recordings. See the [benchmark and limitations](book/code/LIBRARY.md#tracker-review) and [software corrections](ERRATA.md#companion-software-2-january-2027). The online chapters and PDF carry a dated supplement. Both paperbacks retain their original text.

## Try an experiment

Open `book/code/examples/sensor_loop.py` and change one thing at a time:

- **Later GPS:** set `LATE = 2.0`. The tracker still rewinds each fix to the moment it was measured.
- **Longer tunnel:** set `GAP = (10.0, 55.0)` and watch the stated error grow while the status is `coasting`.
- **No wheel speed:** use the setup `car_gps` and drop the wheel lines. The error in the gap then peaks at about 19 m instead of 9 m.

More examples are in the same folder: sensors that change rate while running (`changing_rates.py`), a walk replayed
live (`live_stream.py`), every stage measured on real walks (`full_system.py`), and the measurements behind the charts below (`walkthrough.py`).

### What happened on other devices?

The [field review](book/code/FIELD-REVIEW.md) covers new phone recordings, matched forecasts, restricted raw GPS and hardware replays. The IMU helped in one of four phone outage comparisons. A misaligned dashboard phone produced errors of hundreds of metres. Check the mounting before interpreting the results.

The [0.6.1.dev0 source preview](book/code/LIBRARY.md#source-preview-after-060) adds input checks, reports the sensors used by each pass and handles uncertain starts. PyPI still installs 0.6.0.

## Chapters

See the [chapter-by-chapter package coverage and remaining validation work](book/code/COVERAGE.md).

Every chapter is its own PDF. Numbers in square brackets point to the [reference list](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-references.pdf).

| # | Chapter | Read | Code |
|:-:|---|---|---|
| | **Start here** | | |
| 0 | **Introduction**<br>What the book covers and how to read it | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch00-introduction.pdf)<br>6&nbsp;pages |  |
| | **Sensors** | | |
| 1 | **Inside the IMU**<br>How accelerometers, gyroscopes and magnetometers work, fail and get calibrated | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch01-inside-the-imu.pdf)<br>69&nbsp;pages | [`01_*.py`](book/code/) |
| 2 | **Online Calibration**<br>Keeping sensors calibrated while they are in use | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch02-online-calibration.pdf)<br>39&nbsp;pages | [`02_*.py`](book/code/) |
| 3 | **Conditioning the Signal**<br>Repairing spikes, clipping and vibration | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch03-conditioning-the-signal.pdf)<br>29&nbsp;pages | [`04_*.py`](book/code/) |
| | **Classical tracking** | | |
| 4 | **Attitude Filters**<br>Which way is up, and which way is north | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch04-attitude-filters.pdf)<br>42&nbsp;pages | [`03_*.py`](book/code/) |
| 5 | **GNSS: The Signal from Space**<br>Where satellite positions come from, and when not to trust them | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch05-gnss.pdf)<br>31&nbsp;pages | [`05_*.py`](book/code/) |
| 6 | **Outdoor Tracking**<br>Inertial sensors and GPS in one tracker, on a real walk | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch06-outdoor-tracking.pdf)<br>43&nbsp;pages | [`06_*.py`](book/code/) |
| 7 | **Classical Motion Models**<br>Simple models of how people and cars move | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch07-classical-motion-models.pdf)<br>30&nbsp;pages | [`07_*.py`](book/code/) |
| | **Learning and fusion** | | |
| 8 | **Learned Motion Models**<br>What a network learns from inertial data, compared fairly with simple models | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch08-learned-motion-models.pdf)<br>72&nbsp;pages | [`07_*.py`](book/code/) |
| 9 | **Motion Prediction**<br>Forecasting what comes next, and when it helps | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch09-motion-prediction.pdf)<br>45&nbsp;pages | [`09p_*.py`](book/code/), [`prediction/`](book/code/prediction/) |
| 10 | **Tightly-Coupled Fusion**<br>One filter that uses raw satellite measurements | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch10-tightly-coupled-fusion.pdf)<br>58&nbsp;pages | [`09_*.py`](book/code/) |
| 11 | **Multirate Fusion and Delayed Measurements**<br>Sensors that run at different speeds and report late | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch11-multirate-fusion-and-delayed-measurements.pdf)<br>27&nbsp;pages | [`10_*.py`](book/code/), [`timing/`](book/code/timing/) |
| 12 | **Cold Start**<br>Making the first estimate, and what a bad one costs | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch12-cold-start.pdf)<br>55&nbsp;pages | [`ch10/`](book/code/ch10/) |
| | **In the field, and with agents** | | |
| 13 | **Production Assessment**<br>Knowing how a tracker is doing without ground truth | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch13-production-assessment.pdf)<br>62&nbsp;pages | [`ch11/`](book/code/ch11/) |
| 14 | **Specialized Agents**<br>Teaching an AI model your field, and measuring if it helped | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch14-specialized-agents.pdf)<br>51&nbsp;pages | [`ch12/`](book/code/ch12/) |
| 15 | **The Self-Improving Loop**<br>Agents propose fixes; a gate they cannot move decides | [PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch15-the-self-improving-loop.pdf)<br>49&nbsp;pages | [`ch13/`](book/code/ch13/) |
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

## Full worked example on a real drive

One script runs the whole system on a real one-minute drive and measures it: `book/code/examples/walkthrough.py`.
The sensor is fixed in the car. Errors are against the data set's own fused position, which used the same GPS, so read
them as agreement with a good reference and not as survey truth.

```bash
python -m pip install --upgrade nvmt==0.6.0 matplotlib
git clone https://github.com/abduallahmohamed/nvmt.git
python nvmt/book/code/examples/walkthrough.py
```

### 1. With GPS, every setup is about as good

With steady GPS the typical error is **1.6 to 1.8 m** for all four sets of sensors below. Extra sensors do not show their worth until GPS goes away.

### 2. Thirty seconds without GPS

GPS is switched off from 20 s to 50 s, as in a tunnel. The numbers are the error that 9 in 10 moments of the gap stay below (P90).

| Sensors | With GPS (typical) | 30 s without GPS (P90) |
|---|---|---|
| GPS only | 1.7 m | **133 m** |
| GPS + IMU | 1.6 m | **14 m** |
| GPS + IMU + wheel speed | 1.7 m | 9 m |
| GPS + wheel speed + steering | 1.8 m | 7 m |

<img src="docs/img/readme/drive-gap.png" alt="Error during 30 seconds without GPS: GPS only 133 m, GPS and IMU 14 m, with wheel speed 9 m, wheel speed and steering 7 m" width="760">

<img src="docs/img/readme/drive-error.png" alt="Largest error so far after GPS is lost: GPS only reaches 195 m, GPS and IMU 19 m, with wheel speed 9 m" width="760">

- **GPS alone has nothing to go on,** so it keeps driving straight and ends up 195 m away.
- **The IMU makes the biggest difference:** it feels the turns and the braking. The tracker also knows that a car goes where it points.
- **Wheel speed steadies it further:** under 10 m for the whole gap. With the IMU alone the track is closer at first, then slips by about 15 m in a bend.

This drive went well. In the 0.6.0 benchmark, the median P90 with GPS + IMU was 16 m over 42 one-minute segments from 13 drives in the same vehicle. The worst P90 was 273 m when the car drove off after losing GPS.

### 3. Can you trust the error the tracker states?

Both columns are the root mean square over the gap, so they can be compared.

| Sensors | Real error in the gap | What the tracker stated | Verdict |
|---|---|---|---|
| GPS only | 73 m | 70 m | About right |
| GPS + IMU | 7 m | 26 m | Very cautious |
| GPS + IMU + wheel speed | 5 m | 8 m | About right |
| GPS + wheel speed + steering | 5 m | 1 m | **Too confident** |

The setup without an IMU was a little more accurate but claimed almost four times more certainty than it had. A number like that is worth checking
before you build on it.

### 4. Late GPS

At driving speed a delay matters. Here every fix arrives 0.5 s late.

<img src="docs/img/readme/drive-late.png" alt="Typical error with GPS on time, late and reported, late and not reported" width="760">

With measurement times and enough retained history, replay kept the typical error at 1.7 m on this drive. If it is not told, the typical error goes from 1.7 m to 4.6 m.

### 5. On foot: a minute without GPS

This test is a real walk with a hand-held sensor, measured against a foot-mounted reference system (`examples/walk_walkthrough.py`). GPS is switched off for
60 s at four different moments. On foot the tracker holds the last walking speed and turns with the gyroscope. The library also has a small neural network that reads
the IMU of a walking person instead (needs `pip install "nvmt[learned]"`).

| | GPS only | IMU, no aid | Hold the speed (default) | Learned walking model |
|---|---|---|---|---|
| Error in the gap (P90), middle of four gaps | 73 m | 73 m | **9 m** | 16 m |
| Range over the four gaps | 40.2 to 92.1 m | 40.2 to 92.1 m | 4.5 to 22.2 m | 9.8 to 21.7 m |

<img src="docs/img/readme/walk-gap.png" alt="Error during a minute without GPS on a walk: GPS only 73 m, IMU with no aid 73 m, holding the speed 9 m, learned model 16 m" width="760">

<img src="docs/img/readme/walk-map.png" alt="Map of one minute without GPS on the walk: the track from GPS alone goes straight on, the track with an IMU follows the turns" width="760">

The learned model beat holding speed in one of these four gaps, the one starting at 140 s. It trained on two walks by another person. With no aid and an unknown heading, the tracker coasts straight. To isolate the effect of learned motion, compare it with holding speed, which also follows gyro turns. The six-walk benchmark uses a different gap schedule and reference alignment.

### What to take from it

Measure each piece against a simple baseline before trusting it, and check that the stated error covers the true one.
These are single runs on one drive and one walk, and both were used while the library was developed, so treat the numbers as an example of the method and not as a benchmark.
The **[library guide](book/code/LIBRARY.md)** has the results on more recordings.

## Written with a team of agents

Two people set the direction and made the decisions. One orchestrator and fourteen specialist AI agents drafted, coded, drew and checked
each other's work. You can read the instructions they worked from:

- **[How we wrote it](HOW-WE-WROTE-IT.md)**: the short story, and what we would do again
- **[The fourteen agents](.claude/agents)**: from the inertial sensor expert to the citation checker
- **[The rules](agent-system/RULES.md)** and the **[chapter playbook](agent-system/CHAPTER-PLAYBOOK.md)**: mostly written after something went wrong

Chapters 14 and 15 measure how well this works, and where it does not.

## Errata

We re-ran the book's experiments in January 2027 and found claims that need correcting, mostly in chapters 6, 9, 10 and 12. They are listed in **[ERRATA.md](ERRATA.md)**, and on the [website](https://abduallahmohamed.com/nvmt/errata/). The online edition (web version and PDF) was corrected on 2 January 2027; the paperbacks carry the first text.

## Found a mistake?

Please [open an issue](https://github.com/abduallahmohamed/nvmt/issues) with the chapter, the section and what looks wrong. This is a preprint, so it can still be fixed.

## Cite it

```bibtex
@book{mohamed2026nvmt,
  title     = {The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems},
  author    = {Mohamed, Abduallah and Claudel, Christian},
  year      = {2026},
  publisher = {Independently published},
  isbn      = {9798153036342},
  note      = {Black-and-white edition. Color edition: ISBN 9798153040776},
  url       = {https://abduallahmohamed.com/nvmt/}
}
```

## Licences

| Part | Terms |
|---|---|
| Book text, figures and PDF | © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. Free to read and to link to. [Details](LICENSE-BOOK.md) |
| Code and agent files | [MIT](LICENSE) |
| Results from public datasets | Each dataset keeps its own licence. [List and credits](DATA-LICENSES.md) |

The book's LaTeX source is not included.
