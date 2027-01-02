# 13.5 Per-Sensor Health at Fleet Scale

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 549 to 551.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/per-sensor-health-at-fleet-scale/>

> **Key Idea**
>
> Health must be reported per sensor, because the remedy is per sensor. Read over different populations, one per-sensor number separates a bad unit, a bad revision and a bad design, and every check it needs already works without truth.

A product that reports one health number is telling you the least useful thing it knows. When that number goes red the next question is always the same, and an aggregate cannot answer it: which sensor, and is this one device, one hardware revision, or the design? Health has to be per sensor, because the remedy is per sensor. A gyroscope whose estimated bias has walked outside its expected band is a calibration and aging question. A magnetometer whose field norm no longer matches the reference is an environment or a hard-iron question. A receiver whose visible satellites are squeezed into the strip of sky a street canyon leaves open is neither, and no amount of calibration of the inertial pair changes what the sky is offering. Report the geometry rather than the count, because a count is not what scales the error (section 5.7), and note that the remedy is architectural rather than a calibration: tight coupling is what keeps using those measurements when a position solution is out of reach (section 10.3). Collapsing those three into one score destroys exactly the information that decides what to do next.

The second reason only appears at scale. One per-sensor statistic, read over different populations, separates three cases a single device never can. One unit is behaving badly, which is a support ticket. One revision is behaving badly, which is section 13.8. Every unit is behaving badly, which means the design is wrong and the bench noise budget of table 1.2 was optimistic. Same number, three verdicts, and the only thing that changed is the population you read it over.

## 13.5.1 What Each Sensor Can Say Without Truth

Every check this section needs is already built. The inertial pair reports the stillness-gated bias estimate per axis (section 2.3.1) carrying the die temperature it was taken at (section 2.3.4), the at-rest residual measured against the white-noise floor the Allan analysis established (section 2.3.5, section 1.7.2), the count of saturated and clipped samples (section 3.5), the rate at which the signal health flag fires (section 3.7), and the result and margin of the part’s own built-in self-test where it offers one [122]. The magnetometer reports the field norm and the inclination self-consistency check (section 2.2.10), the fraction of each session spent under a disturbance, the magnitude of the hard-iron estimate (section 2.2.5), and the age of the calibration actually in use (section 2.2.12). The satellite receiver reports its per-epoch quality flag (section 5.8), the satellites it held, and how long the first fix took (section 5.5).

Two entries belong to the device rather than to any one sensor. The first is the timing chain: missing samples, and how far the delivered rate sat from the configured one (section 1.8.7, section 1.8.6). The second is the supply rail, its minimum and its mean over the session plus a count of brown-out events, and it is the only item on the whole list this book has not built somewhere else. Section 13.8 explains why it is worth the bytes.

Not one of these needs a reference trajectory. That is not a coincidence, it is the selection rule: each was introduced in its own chapter to answer “is this any good” without truth, which is precisely the question a shipped device has to answer about itself. Report each as a distribution over sessions in the percentiles section 6.6 already defines, never as a mean, for the reason section 8.6.4 gives: the interesting devices live in the tail and a mean is owned by the bulk.

## 13.5.2 The Calibrator’s Own State Is the Richest Signal

The neatest reuse in this chapter costs nothing to collect. A device running the online calibration of chapter 2 is already estimating gyroscope and accelerometer bias, accelerometer scale, and the hard-iron and soft-iron terms, continuously, as a side effect of working properly. Those estimates are the sensor’s own opinion of how far it has drifted from the factory. Reporting them is a few scalars per session, and the compute is already spent.

This is the hinge the rest of the chapter turns on. A calibration state is a health signal on a session timescale, a hardware-revision signal when you group it by revision, and an aging measurement when you group it by device age. The last of those is section 13.9, and it is the reason the calibrator earns its place in the telemetry schema even for a product whose accuracy is fine.

## 13.5.3 Rates, Not Events

Send rates and counts over a session, not the events themselves. An event log is unbounded, it grows with how hard the user worked the device, and two sessions of different lengths cannot be compared without dividing by something anyway. A count normalized by session duration or sample count survives aggregation: it can be averaged over a fleet, split by revision, and compared across releases, which is what a fleet statistic is for. Fix the window at the session boundary and say so in the schema, because a rate whose denominator is ambiguous will be silently mixed with one whose denominator is different, and nothing about the resulting number looks wrong.

Per-sensor health telemetry is about hardware. A bias vector, a still-window residual, a clipping count and a rail minimum carry no trajectory: they say how the silicon is behaving, not where it went or what its owner did, which makes this family the cheapest part of the schema to defend, and is why an accuracy series is often harder to ship than a health series that is more diagnostic.

> **Field Note: A calibration state can fingerprint a device**
>
> At full precision a calibration state is close to unique to a device [366], so it can link one device’s sessions even while revealing nothing about where they happened (section 13.4). Quantize each scalar to the resolution the question needs: a bias to the nearest tenth of the value that would worry you answers every question here.

## 13.5.4 What a Health Signal Cannot Tell You

A health signal says a sensor is behaving unusually. It does not say the output is wrong, and it certainly does not say the position is wrong. The two failures are different and both are common. A device can fire its magnetic disturbance flag for a whole session and still track perfectly, because the estimator down-weighted the magnetometer exactly as designed and the other sensors carried the session. That is a healthy system reporting an unhealthy sensor, and treating it as a defect wastes an engineer’s week.

The converse is worse and it is this chapter’s running theme. Every sensor can look healthy while the system is confidently wrong, because the checks in this section are self-consistency checks and a wrong answer that is internally consistent passes all of them. Section 12.8 is the single-session version of that failure, where a confident initialization is simply wrong and the filter’s own statistics endorse it. The fleet version is the same thing with more decimal places. Read health telemetry as what it is, an instrument for finding hardware that has changed, and keep the cross-checks of section 13.3 for the question of whether the answer is any good.

## References

[122] Gergely Hantos, David Flynn, and Marc P. Y. Desmulliez. Built-in self-test (BIST) methods for MEMS: A review. *Micromachines*, 12(1):40, 2021. doi: [10.3390/mi12010040](https://doi.org/10.3390/mi12010040). Article 40; open access, CC BY 4.0.

[366] Jiexin Zhang, Alastair R. Beresford, and Ian Sheret. SensorID: Sensor calibration fingerprinting for smartphones. In *2019 IEEE Symposium on Security and Privacy (SP)*, pages 638–655. IEEE, 2019. doi: [10.1109/SP.2019.00072](https://doi.org/10.1109/SP.2019.00072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Per-Sensor Health at Fleet Scale", Section 13.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/per-sensor-health-at-fleet-scale/

```bibtex
@incollection{mohamed2026nvmt-13-5-per-sensor-health-at-fleet-scale,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Per-Sensor Health at Fleet Scale}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {549--551},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/per-sensor-health-at-fleet-scale/}
}
```

## For AI agents

- What this is: Section 13.5 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/per-sensor-health-at-fleet-scale/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/per-sensor-health-at-fleet-scale/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
