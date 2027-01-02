# 13.9 Sensors Age

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 571 to 575.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/sensors-age/>

> **Key Idea**
>
> Aging moves a sensor’s offset and scale, not its noise, and it does so in ways no trend fits. One log cannot see it; the online calibrator’s estimates, grouped by device age across the fleet, can.

A sensor’s specification is a promise about a part that has not been used yet. The device a customer holds in the second year has been somewhere else entirely. It sat in a warehouse, possibly hot, possibly humid. It was carried across the world. It was soldered, which means it was heated to a few hundred degrees and then cooled, and the stress that reflow locked into the package has been relaxing ever since (table 13.3). It was dropped, more than once. It has been through a few thousand thermal cycles, because every session is a warm-up and every night is a cool-down (section 1.8.5). None of that is abuse. That is a product working normally, and all of it moves the sensor.

The intuitive story about what happens next is wrong in a specific and useful way. The expectation is that an aging part gets noisier, that the silicon somehow wears out and the signal gets grainier. Measured aging does not do that. What moves is the *offset* and the *scale factor*: where zero sits, and how much output you get per unit of input. Those are the deterministic terms of section 1.7.1, and they are exactly the terms a calibration exists to remove. The stochastic floor, the noise density and the in-run bias instability the Allan analysis of section 1.7.2 measures, is set by thermomechanical physics inside the package that a decade of ordinary use does not much change.

The best measured evidence that offset and scale are the terms that move runs four and a half years, from late 2013 to the middle of 2018, across four consumer accelerometers, two of each of two part numbers [195]. Offsets moved by $0.13$ to $0.42\,\%$ of nominal and scale factors by $0.11$ to $0.23\,\%$, giving a worst acceleration error of $0.38$ to $0.81\,\%$ of full range. Carry that denominator with the number. The same paper also reports errors of up to $2.18\,\%$ when the reference is gravity rather than full range, and a reader who meets one figure without its normalization will compare it with the other.

Two findings matter more than the magnitudes. The drift was not linear, not exponential, and not systematic in any form the authors could fit, so aging is not a trend you extrapolate from two calibrations. And two of the four units stopped working properly by the end of the study. They were the two that shared a part number, they failed almost at the same time, and no cause was ever identified. That is the part of aging no error model contains, and it is not in anyone’s noise budget.

The contrast that looks like a reassurance is not one. The same group later ran a $48\,\mathrm{h}$ constant-temperature soak on the same part number as half of those units, and published the offset drift on all three axes: $0.02\,\%$, $0.03\,\%$, and $0.20\,\%$ [196]. The first two are the reassurance. The third is the axis that carries gravity in a tilt sensor, which is where you would expect the worst case, and $0.20\,\%$ sits inside the $0.13$ to $0.42\,\%$ band that four and a half years produced. On that axis, two days on a bench moved the offset as far as years moved some units. A short soak therefore neither bounds long-term drift nor rules it out. Read at its headline it is a null result, read at its worst axis it is not, and that gap is the whole reason a summary needs its own worst case rather than a caveat.

A rising noise floor does happen. It is just a different failure. The noise floor of a resonant sensor is set by its damping, and damping is set by the pressure inside the sealed cavity, so a noise floor that climbs is telling you the seal is going [353], or the getter that maintains the vacuum is saturating. That is rare. Rare is exactly what makes it valuable: a signal that almost never moves for benign reasons is a signal you can put a threshold on and trust. So the two facts belong together, in this order. Aging moves bias and scale, which is the common case and needs a tracker. A rising noise floor is a rare hermeticity signature, which is the uncommon case and makes an excellent flag. The flag is also cheap to carry, which is the last thing that has to be true of any telemetry: estimating the noise floor does not require the offline curve of section 1.7.2, because recursive formulations update the same statistic sample by sample without keeping the log [218].

**The lifetime numbers were there all along.** Read the header above a consumer inertial datasheet’s specification tables before reading the tables. On a current part it states that unless stated otherwise, the given values are over lifetime, operating temperature and voltage ranges [38]. That one sentence changes what the tables mean. The zero-g offset bound of $\pm 20\,\mathrm{mg}$ and the zero-rate offset bound of $\pm 0.5\,^\circ/\mathrm{s}$ that sections 1.3.3 and 1.4.3 use to size a consumer part are not turn-on numbers. They are the manufacturer’s statement about where the offset is allowed to sit at any point in the part’s service life. The part is permitted to age into them, and if it does, it still meets its specification. The same header is worth reading one clause further: the minimum and maximum values in those tables are $\pm 3\sigma$ figures [38]. A limit of that kind describes the spread of a population of parts, not a wall that a particular unit in the field cannot cross.

Put $\pm 0.5\,^\circ/\mathrm{s}$ into the units table 1.3 uses and it is $1800\,^\circ/\mathrm{h}$, which sits above the whole consumer bias-instability band in that table. The two numbers answer different questions. Bias instability asks how far the bias wanders within one run. The lifetime bound asks where it may sit across years. The second is much the larger allowance, and it is the one nobody plots. The same datasheet also publishes the remedy and its payoff. Running the part’s in-field re-trim procedure takes the gyroscope’s sensitivity error over lifetime from $\pm 2\,\%$ down to $\pm 0.4\,\%$, a factor of five, on the part the customer is already holding [38].

Here is the consequence that decides which instrument you use. Over one log, a service-life offset is a constant. The Allan deviation is built from differences between adjacent cluster averages, and differencing annihilates a constant exactly, so an aged part and a fresh one produce the same Allan curve. This is not a small effect that we failed to detect. It is a structural blindness: the statistic section 1.7.2 taught cannot see the quantity this section is about, by construction. Aging is a difference between logs separated by years, and an Allan deviation characterizes one log.

The instrument that can see it is the one already running. A device executing the online calibration of chapter 2 estimates gyroscope bias from stand-still moments, accelerometer bias and scale from the gravity constraint, and the hard-iron term from the field norm. Those are the quantities that age. Adding a constant to a still-window mean moves the mean by that constant, which is the whole mechanism: the stillness-gated bias estimate is matched to the aging term as exactly as the Allan curve is blind to it. Group a fleet’s calibration reports by device age and the aging curve is already drawn (fig. 13.7). Nobody had to instrument anything, and section 2.2.12, which noted calibration drift over a service life as a production concern for later, gets its answer here: the persisted calibration is the running record, and the fleet’s copy of it is the measurement.

![Three panels on one injected lifetime drift: Allan deviation curves in which each epoch’s aged curve lies on its own clean curve while the four epochs themselves spread into a band that widens at long averaging times, the stillness-gated bias estimate tracking the injected walk inside the published lifetime bound, and the white-noise term staying flat under the bias while rising under an injected noise floor](../img/11_aging.svg)

**Figure 13.7.** Aging read off the calibrator, and not off the Allan curve. All three panels run on one real stationary log from a consumer-grade chip, the `imu-static` sequence of the TUM VI benchmark [287], into which a lifetime bias walk has been injected whose endpoint is drawn at random inside that part class’s published over-lifetime offset bound [38] (here at most $12\,\mathrm{mg}$ of $20$ and $0.39$ of $0.5$ degrees per second); the log and its noise are measured, the aging is synthetic and the path between epochs is a modelling choice, because no commercially usable corpus of repeated calibrations across a device’s life exists. In (a), upper left, each epoch’s aged curve (dotted) lies on its own clean curve, and it must, since differencing removes a constant offset exactly. The four epochs do not lie on each other. They are four one-hour slices of the same undisturbed log, about $5\,\%$ apart at the median averaging time and $121\,\%$ apart at $\tau = 900\,\mathrm{s}$, where only four clusters fit in an hour and the statistic is barely determined. That band, and not the coincident pair, is the panel’s measured content, and it is the bar any claimed aging signal would have to clear. In (b), the two stacked axes on the right, the same drift is followed exactly by the stillness-gated bias estimate the device already computes, because a constant added to a still-window mean is precisely what that estimate reads; the walk stays inside the published bound throughout, and only differences are plotted, since the carrier’s accelerometer is uncalibrated raw output. In (c), lower left, the white-noise term ignores a bias at the full lifetime bound and rises with an injected noise floor, which is why a noise floor is a rare and therefore trustworthy flag rather than the normal aging mode. Source: `book/figures/11_aging.py`.

## 13.9.1 What the Demonstration Is, and What It Is Not

Say the limit plainly, because a chapter about honest measurement cannot be coy about its own data. This book has no fleet and no multi-year corpus, and no dataset of repeated calibrations across a device’s service life exists under a licence it can use. So fig. 13.7 is a documented injection: a real stationary log from a consumer inertial part, into which a lifetime bias walk has been added whose endpoint is drawn inside that part class’s published over-lifetime offset bound. The carrier, its noise, its bias instability and its temperature behaviour are all measured. The aging is not. The path between the four epochs is a modelling choice, and the endpoint is only bounded by something a manufacturer published.

Within that scope, two of the three results are stronger than a measurement would be, because they are arithmetic rather than luck. The injected drift leaves the Allan deviation untouched, and it must, for the reason given above. The stillness-gated estimate recovers the drift exactly, and it must, for the same reason read the other way. Those are not experimental findings and this section does not dress them up as any. The experimental content is the third panel and one number in the first. The number is the curve’s own repeatability: different hours of the same undisturbed stationary log move the Allan deviation by a few percent at the median averaging time, and by very much more at the long averaging times, where an hour of data holds only a handful of clusters and the statistic is barely determined either way. That spread, not the agreement between the aged and the fresh arm, is what a claimed aging effect would have to clear. The third panel is a real contrast: a bias at the full lifetime bound moves the white-noise estimate not at all, while doubling the sample noise lifts it by about four fifths, which is substantial without being one for one, since that estimate carries more than the white-noise term.

That asymmetry is the argument for the flag, and it is worth stating in its strong form. The common failure, a bias that has drifted, cannot trip a noise-floor alarm. Not rarely, not usually, but never, because the statistic differences the bias away. So a noise-floor alarm that does fire is not competing with the most common thing that happens to aging sensors. That is what a low false-positive rate is made of, and it is why this one scalar is worth its bytes even though most devices will never move it.

## 13.9.2 Reading the Trend

One session’s bias estimate says nothing. The device was at some temperature, the still window was some length, and the number has an uncertainty. What carries information is the same device’s series against its own history, and its shape tells you which story you are in.

A *step* is an event. The bias sat in one place, moved once, and settled somewhere else. Something happened to the hardware: a drop, a repair, a re-seat, a case swapped out. It is not aging and treating it as aging will produce a nonsense rate. A *ramp* is aging: slow, in one direction more often than not, on a timescale of months. Note that it need not be monotone and should not be extrapolated far, because the underlying mechanisms are relaxations and there is no reason for them to be linear. One of those relaxations is measured directly: a plastic package takes up moisture from the air around it, the absorbed water swells the molding compound, and the swelling strains the die and drifts the offset [149]. A *repeating cycle*, especially one that lines up with the calendar, points outward rather than inward. The part is probably fine and the environment the fleet lives in is what moved. Confirm before acting: the cheapest test is whether the cycle appears in devices that have nothing else in common except where they are.

The calibration-state rows of table 13.2, the estimated bias, the scale factor and the hard-iron term, are what carries this reading, and not one of them needed a new measurement. Grouped by device they give you the shape above. Grouped by hardware revision they give you section 13.8. Grouped by device age they give you the aging curve. It is the same number every time, and only the grouping changes.

## 13.9.3 What a Team Actually Changes

Four things follow, and they are all cheap.

Widen what the filter assumes. The prior a device starts from, and how fast the estimator is allowed to move its bias states, should be functions of device age rather than constants baked in when the product was new. The fleet’s own calibration distribution by age is where those numbers come from, which is the entire practical payoff of collecting them.

Re-calibrate on a schedule the data justifies. A round number of months is an arbitrary schedule. The evidence-based one triggers when the fleet’s calibration distribution has moved by enough to matter for the decision the product makes, and the payoff for a part that ships an in-field re-trim procedure is published rather than hoped for.

Treat the noise budget as a function of age. Table 1.2 is a snapshot of a part in a state, and the state changes. A budget with no age axis silently describes the newest devices in the fleet, which are also the ones least likely to generate complaints.

Know when a device is finished. The published lifetime bound is a usable retirement threshold, because a calibration state that has walked outside it says the part is no longer meeting the specification the whole design was built on. Estimation does not fix an out-of-specification sensor, it only hides it for a while.

> **Warning: Do not persist the calibration to the sensor’s own memory**
>
> Writing section 2.2.12’s persisted seed into the sensor’s non-volatile memory is tempting. A current consumer part rates that memory for at most fourteen write cycles over the device’s life [38]: persisting on every boot exhausts it in fourteen boots, a fortnight at one power cycle a day. Persist to host storage (millions of writes) instead.

In practice the aging-aware noise budget is one table with an age column, and the change it drives is small and specific. Make the bias-state process noise and the initial bias uncertainty a lookup against device age, seeded from the fleet’s own calibration telemetry rather than from a datasheet. Recompute the budget of table 1.2 for the oldest decile of the fleet, not the mean, since that is the population your support queue is made of. Then re-check the assumption section 12.6 depends on: a warm start reads a persisted calibration, and the older the device, the more that seed is a historical record rather than a current fact. A stale-seed policy and an aging policy are the same policy, and a team that writes them separately will eventually have them disagree.

## References

[38] Bosch Sensortec GmbH. BMI270: 6-axis, smart, low-power inertial measurement unit for high-performance applications — datasheet. Document BST-BMI270-DS000-08, revision 1.6, March 2026. URL <https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf>.

[149] Clemens Jurgschat, Rolf Scheben, Imre Tóth, Torsten Ohms, Oliver Kohn, and André Zimmermann. Experimental investigation of moisture induced offset drifts on plastic packaged MEMS sensor devices. *Journal of Microelectromechanical Systems*, 31(4):653–663, 2022. doi: [10.1109/JMEMS.2022.3177165](https://doi.org/10.1109/JMEMS.2022.3177165).

[195] Sergiusz Łuczak, Maciej Zams, and Karol Bagiński. Selected aging effects in triaxial MEMS accelerometers. *Journal of Sensors*, 2019:1–11, 2019. doi: [10.1155/2019/5184907](https://doi.org/10.1155/2019/5184907). Article 5184907; open access, CC BY 4.0.

[196] Sergiusz Łuczak, Maciej Zams, Bogdan Dąbrowski, and Zbigniew Kusznierewicz. Tilt sensor with recalibration feature based on MEMS accelerometer. *Sensors*, 22(4):1504, 2022. doi: [10.3390/s22041504](https://doi.org/10.3390/s22041504). Article 1504; open access, CC BY 4.0.

[218] Zhiyong Miao, Feng Shen, Dingjie Xu, Kunpeng He, and Chunmiao Tian. Online estimation of Allan variance coefficients based on a neural-extended Kalman filter. *Sensors*, 15(2):2496–2524, 2015. doi: [10.3390/s150202496](https://doi.org/10.3390/s150202496). Open access, CC BY 4.0.

[287] David Schubert, Thore Goll, Nikolaus Demmel, Vladyslav Usenko, Jörg Stückler, and Daniel Cremers. The TUM VI benchmark for evaluating visual-inertial odometry. In *2018 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, pages 1680–1687, 2018. doi: [10.1109/IROS.2018.8593419](https://doi.org/10.1109/IROS.2018.8593419).

[353] Y. Xu, S. Liu, C. He, H. Wu, L. Cheng, Q. Huang, and G. Yan. Research on packaging reliability and quality factor degradation model for wafer-level vacuum sealing MEMS gyroscopes. *Micromachines*, 14(10):1956, 2023. doi: [10.3390/mi14101956](https://doi.org/10.3390/mi14101956). Open access, CC BY 4.0.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Sensors Age", Section 13.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/sensors-age/

```bibtex
@incollection{mohamed2026nvmt-13-9-sensors-age,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Sensors Age}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {571--575},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/sensors-age/}
}
```

## For AI agents

- What this is: Section 13.9 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/sensors-age/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/sensors-age/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
