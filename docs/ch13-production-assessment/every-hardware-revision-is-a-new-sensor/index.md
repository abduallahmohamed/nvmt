# 13.8 Every Hardware Revision Is a New Sensor

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 567 to 570.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/every-hardware-revision-is-a-new-sensor/>

> **Key Idea**
>
> The same part on a new board is a new sensor. A noisier supply rail or a stiffer mount moves the sensor’s offsets; the accuracy dashboard cannot see it, but the per-sensor health scalars, grouped by hardware revision, can.

A hardware revision is a new sensor until it proves otherwise. That reads like an exaggeration and it is not. The same part number, on a different board, inside a different enclosure, beside a different set of neighbours, does not have the same numbers. The failure pattern is specific enough to recognize from across the room. The team assumes the next revision inherits the last one’s performance, because the estimator did not change and the part did not change. Something goes off. Nobody can explain it, the metric is worse in a way that looks like bad luck, the investigation stalls, and then somebody finds the mechanism and it is completely obvious in hindsight.

Here is the chain that started this section, in the order it actually happens. A new module lands on the board. It draws current from a rail the sensors share. The rail is no longer as quiet as it was. The inertial parts see a supply that moves, and their outputs move with it. Tracking gets worse. Nothing in the estimator’s own view explains any of it, because from inside the filter the data is only slightly worse than usual and slightly worse than usual is what field data always looks like.

It is worth being precise about which version of this bites, because the obvious one is not the dangerous one. If the rail sags far enough that a part drops below its operating voltage, the part resets or stops reporting. That failure is loud, fast to find, and usually caught during bring-up. The invisible version is supply ripple. The new load switches at some frequency, the ripple rides on a rail that measures perfectly clean on a bench meter, and the sensor rejects it only finitely well. What the part’s supply rejection fails to reject arrives at the output as an offset. A rail that is clean under a meter is not necessarily clean in the band the sensor cares about, and the datasheet rates the two separately for exactly that reason.

**What fifty millivolts of ripple buys.** A current consumer inertial part publishes its supply rejection as an offset per unit of ripple, measured with a $50\,\mathrm{mV}$ sine between $100\,\mathrm{Hz}$ and $1\,\mathrm{MHz}$: under $8\,\mathrm{mg}$ on the accelerometer and $0.40\,^\circ/\mathrm{s}$ on the gyroscope [38]. Put those next to the same part’s own noise, $1.51\,\mathrm{mg}$ root-mean-square for the accelerometer in an $80\,\mathrm{Hz}$ band and $0.09\,^\circ/\mathrm{s}$ root-mean-square for the gyroscope in a $74.6\,\mathrm{Hz}$ band, both at a $200\,\mathrm{Hz}$ output data rate. The ripple-induced offset is about five times the accelerometer’s noise and about four and a half times the gyroscope’s. Put them instead next to the lifetime offset budgets of section 13.9, $\pm 20\,\mathrm{mg}$ and $\pm 0.5\,^\circ/\mathrm{s}$, and one badly filtered rail consumes two fifths of the accelerometer’s entire service-life budget and four fifths of the gyroscope’s. The same datasheet separately publishes a supply *drift* coefficient, under $0.5\,\mathrm{mg}$ per volt and $0.02\,^\circ/\mathrm{s}$ per volt over the full supply range. That is a different quantity: a slow response to where the rail sits, not a response to ripple in a stated band. The two are not convertible and their ratio means nothing. Keep them apart, and keep track of which one is the trap: it is the ripple figure, the first one, that explains a rail passing every static check and still moving the sensor.

Now the part that makes this a telemetry problem rather than a hardware problem. An offset of that size, injected into real recorded sessions and run through this book’s own filter, moves the session accuracy statistic by less than a tenth of a degree against a session-to-session spread more than thirty times larger. In an accuracy series it is invisible, and no amount of staring at the dashboard will surface it. The same sessions, read through the stillness-gated bias scalar of section 13.5, separate cleanly by revision (fig. 13.6). Two instruments, one defect, and only one of them can see it.

![Two panels over the same eight sessions under two hardware revisions, each session drawn as a line joining its two runs: the accuracy statistic, where the revisions overlap inside the ordinary session-to-session spread, and the per-sensor health statistic, where every pair moves the same way and the two arms separate](../img/11_hardware.svg)

**Figure 13.6.** Why a hardware revision is a new sensor, and why the accuracy dashboard is the wrong place to look for one. Both panels hold the same eight real recorded sessions from the BROAD attitude corpus [172], run twice through the same filter with the same gains and drawn as pairs; the only difference is a constant per-axis offset of the size a published supply-rejection figure buys for $50\,\mathrm{mV}$ of in-band ripple [38], so the trials and their spread are measured and the offset is injected and disclosed. On the accuracy statistic (left) the revision costs under a tenth of a degree against a session-to-session spread more than thirty times larger, and the two populations are indistinguishable; the shaded band takes its width from that measured spread over the corpus’ thirty-nine trials and is centred on the unmodified arm for reference, so read its width and not its position. On the per-sensor health statistic (right) every pair moves the same way and the two arms separate. Eight pairs are enough to show that separation and not enough to set a threshold from it, which is why no cut is drawn. Source: `book/figures/11_hardware.py`.

Every symptom in this section arrives at the filter wearing the same costume. A supply offset looks like bias, board strain looks like bias, and a hotter neighbour looks like bias sliding with temperature. The filter responds correctly to all of them, by leaning less on the affected sensor and letting its uncertainty grow a little, which is why the failure is quiet: asking an estimator to name the cause is asking the wrong component. The cause is visible one level down, in the per-sensor scalars of section 13.5, grouped by the hardware revision the record already carries, and a schema without a hardware-revision field cannot perform that grouping at any price.

> **Field Note: Vibration wears the same costume**
>
> A new vibration source looks like noise, and after rectification it looks like bias again (section 3.3).

## 13.8.1 The Package Is Part of the Sensor

Power is only the loudest of the paths. The mechanisms themselves belong to section 1.8.4 and section 3.6, which own package stress, board flex, and substrate compliance, and to section 1.8.5, which owns the operating thermal profile. This section adds one thing to them: those mechanisms are not fixed properties of a part, they are properties of an assembly, and an assembly is what a revision changes. A stiffener added under a connector, a screw torqued to a new specification, a board that went from four layers to six, a different enclosure plastic, a shield can that was not there before. None of that appears in a component change list, and all of it reaches the die.

The link is quantitative, which is what makes it worth measuring rather than worrying about. A current consumer part publishes an offset shift per unit of board strain, so strain that reaches the package converts into bias at a rate you can look up (table 13.3). Read that coefficient for what it is: a typical value measured over a handful of parts, not a guaranteed bound, so it sizes a mechanism rather than capping it. The number that is missing is how much strain your particular assembly applies, and that is a mechanical measurement rather than a datasheet lookup. The practical consequence is the one section 1.8.4 already states from the other end: a noise budget measured on an evaluation board is a floor, and the production assembly can only move it the wrong way. A revision is a new assembly. Re-measure.

**Table 13.3.** What a hardware revision changes underneath a sensor. Each row names the mechanism, what a revision typically changes to trigger it, how fast it acts, and what it does to the numbers. The mechanisms themselves are owned by the chapters in the first column; the contribution here is the last two columns, which are what a fleet sees. Read down the timescale column and the same table also lists the paths that keep acting after the device ships (section 13.9).

| Mechanism (home) | What a revision changes | Timescale | What it does to the numbers |
| --- | --- | --- | --- |
| Package and die-attach stress (section 1.8.4, section 3.6) | Mount, screw torque, stiffener, board thickness, reflow profile | At assembly, then relaxing for weeks to years | Per-axis offset step in both inertial sensors. Typical published coupling for a current consumer part: $0.010\,\mathrm{mg}$ per microstrain on the accelerometer and $0.0015\,^\circ/\mathrm{s}$ per microstrain on the gyroscope [38] |
| Board flex in use (section 1.8.4) | Enclosure stiffness, button placement, where the board is screwed down | Seconds, whenever the user presses or squeezes | Transient offset steps that look like motion, and a health flag that fires without a motion cause |
| Thermal path (section 1.8.5) | A neighbour that dissipates power, copper pour, shield can, enclosure material | Minutes to a whole session | Bias and scale slide along their temperature coefficients, and the validity window of a frozen calibration shrinks |
| Supply quality (this section) | A new load on a shared rail, a different regulator, a switching frequency that moved into the band | Instant, whenever the load is active | Offset set by the part’s supply rejection in that band. A different quantity from the slow response to where the rail sits, which is rated separately and in different units |
| Magnetic and electromagnetic neighbours (section 1.8.3, section 3.6) | A speaker, motor, camera, high-current trace, or a component that got magnetized in assembly | Instant while active; permanent once magnetized | Hard-iron step and a raised magnetic disturbance rate. The inertial pair is largely spared, which is itself the diagnostic |
| Vibration path (section 3.3) | A new fan, motor or haptic, or a softer substrate under the board | While the source runs | In-band vibration the filters can attack, plus the rectified part that arrives as a constant offset and cannot be filtered out |

## 13.8.2 Practice: Version Everything, Compare Before You Ship

The discipline that makes all of this tractable is unglamorous and cheap. Every telemetry record carries the hardware revision and the firmware build, alongside the model and dataset versions of section 13.7. Every metric is read per revision before it is read in aggregate, because a fleet is a mixture of revisions and a mixture’s mean belongs to whichever revision is most numerous that month. A new revision earns a bring-up comparison against the current one on the same statistics before it ships to anyone, which is a use for the health scalars long before there is a fleet to aggregate them over. And the noise budget of table 1.2 is re-measured on the new assembly rather than inherited from the old one, because inheriting it is the assumption this whole section exists to break.

There is an honest ending to this. Sometimes the mechanism is never found. The revision behaves differently, the difference is stable and reproducible, and after a week of looking nobody can say why. Shipping a per-revision configuration at that point is legitimate engineering: the numbers are real, the fix is bounded, and the alternative is holding a release for a curiosity. It becomes debt at a specific moment, and the moment is worth naming. It is debt when the configuration is a magic constant nobody can justify, when it is copied forward into the next revision because it was there, or when it silently compensates for a defect that is still getting worse underneath it. Record what the configuration compensates for, what evidence set it, and what would have to be true for it to be removed. A per-revision constant with that note attached is a decision. Without it, it is a fossil.

## References

[38] Bosch Sensortec GmbH. BMI270: 6-axis, smart, low-power inertial measurement unit for high-performance applications — datasheet. Document BST-BMI270-DS000-08, revision 1.6, March 2026. URL <https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf>.

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Every Hardware Revision Is a New Sensor", Section 13.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/every-hardware-revision-is-a-new-sensor/

```bibtex
@incollection{mohamed2026nvmt-13-8-every-hardware-revision-is-a-new-sensor,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Every Hardware Revision Is a New Sensor}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {567--570},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/every-hardware-revision-is-a-new-sensor/}
}
```

## For AI agents

- What this is: Section 13.8 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/every-hardware-revision-is-a-new-sensor/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/every-hardware-revision-is-a-new-sensor/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
