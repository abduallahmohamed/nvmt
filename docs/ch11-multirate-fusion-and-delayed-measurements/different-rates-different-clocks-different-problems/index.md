# 11.1 Different Rates, Different Clocks, Different Problems

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 450 to 452.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/different-rates-different-clocks-different-problems/>

> **Key Idea**
>
> How often a sensor reports and how old its report is are separate questions. Every measurement needs the time it was taken, the time it arrived, and the time the estimate describes, all on one clock.

A sampling frequency says how often new evidence is generated. It says nothing about how long that evidence spends in a sensor, a transport link, or a queue. A slow sensor can deliver each measurement promptly. A fast sensor can deliver an entire block after the filter has passed every epoch in it. Lowering the rate does not correct that age, and raising it does not prevent it.



> **Definition: Three times belong in the interface**
>
> Let $t_m$ be the measurement or acquisition epoch on the estimator’s common clock; $t_a$ the arrival time at the fusion node; and $t_f$ the physical epoch represented by the filter state. The delivery latency is $t_a-t_m$ for one measurement; delivery jitter is the variation of that latency across measurements. The measurement’s age relative to the filter state is $t_f-t_m$. These differences are equal only when the filter represents the arrival-time present. A regular stream with interval $\Deltat_m$ has frequency $1/\Deltat_m$. Frequency and age answer different questions.

The distinction matters even without a late packet. A filter can sit behind wall-clock time because it intentionally buffers data. It can also publish a prediction beyond the last measurement it has received. A timestamp attached to the published state tells the consumer which of these it is reading. The difference between publication time and state epoch is the output age; it is not the execution time of the latest update.

> **Example: A slower sensor need not be a later sensor**
>
> Hypothetical streams: inertial at $200$ Hz ($5$ ms), position at $10$ Hz ($100$ ms). Delivered promptly, each fix is used once at its own epoch; unequal rates create no mismatch. A fix with $t_m=10.2$ s arriving while the state represents $t_f=10.5$ s is $0.3$ s old, whether its source makes ten or a hundred fixes per second.

Figure 11.1 separates the clocks visually. Alignment by acquisition time is what makes measurements comparable. Alignment by packet receipt need not describe the same world.

![Sampling period and measurement age answer different questions. (a) Hypothetical 200 Hz inertial and 10 Hz satellite streams produce observations at different intervals.](../img/10_timing_timeline.svg)

**Figure 11.1.** Sampling period and measurement age answer different questions. (a) Hypothetical $200$ Hz inertial and $10$ Hz satellite streams produce observations at different intervals. (b) Delivery latency ends at arrival, while the observation’s age relative to the filter ends at the epoch represented by the estimate. The schematic depicts a predictor with $t_f>t_a$; the two intervals coincide only when $t_f=t_a$. These are illustrative timings. Source: `book/figures/10_timing_timeline.py`.

Clock synchronization, introduced in section 1.8.7, comes before this subtraction. Subtracting a host timestamp from a device timestamp on an unrelated clock produces a number, but it need not produce a latency. A constant clock offset shifts all epochs; relative clock rate skew makes that shift change over a recording. Delivery jitter changes when a correctly stamped sample arrives. Establish or estimate the clock mapping, preserve acquisition timestamps, then handle delivery order.

**A real fix stamped at arrival.** The mistake is easy to make with real logs. The public comma2k19 driving logs[283] write each satellite fix when it arrives, not when it is valid, and our own timing audit found this only after the loader had used that log stamp as the fix epoch. On one open-sky highway segment the fix then trailed the vehicle by 3.8 m on average at 33 m/s, about 0.11 s of travel, and an early error figure read it as position scatter. Timing and a spatial offset separate when along-track error is regressed on speed: a latency shows up as a slope in seconds with an intercept near zero. In every segment with enough spread in speed to fit that line, the intercept stayed within 1.8 m. Cross-track error is blind to the lag, which is why section 5.7 quotes its open-sky spread across track. Each fix also carries its own Coordinated Universal Time (UTC) tag, 0.17 s before the log stamp on average and 0.09 to 0.27 s per segment. Aligning on that tag overcorrects by about 0.1 s, because the vehicle pose runs on a different time base, and with no independent truth nothing says which clock is right. A lag scan against the pose, pooled over 64 segments and 27 349 fixes, picks 0.0765 s and cuts the along-track root-mean-square (RMS) error from 2.2 to 1.1 m. The loader subtracts that one constant, keeps the raw arrival stamp in its own field, and discloses the constant as calibrated against the pose rather than measured.

There is another time hidden inside some sensors. A reported value may average an interval, or emerge from a causal filter with group delay. Its output timestamp must say whether it names the start, center, or end of that interval, and its measurement model must describe the same quantity. A packet receipt time does not remove the interval. Nor does a single corrected timestamp turn an interval average into a point observation during arbitrary motion. Chapter 3 supplies the conditioning mechanisms; here their consequence is that the estimator needs the temporal meaning of the value, not just a field called time.

> **Practice note**
>
> Keep acquisition time and arrival time as separate fields. Convert epochs to a common clock before ordering them. Preserve interval endpoints when the measurement describes an interval. The receiver-clock states of section 10.2 belong to the satellite observation model; they are not a substitute for this host-to-sensor timing contract.

## References

[283] Harald Schäfer, Eder Santana, Andrew Haden, and Riccardo Biasini. A commute in data: The comma2k19 dataset. [arXiv:1812.05752](https://arxiv.org/abs/1812.05752), 2018.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Different Rates, Different Clocks, Different Problems", Section 11.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/different-rates-different-clocks-different-problems/

```bibtex
@incollection{mohamed2026nvmt-11-1-different-rates-different-clocks-different-problems,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Different Rates, Different Clocks, Different Problems}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {450--452},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/different-rates-different-clocks-different-problems/}
}
```

## For AI agents

- What this is: Section 11.1 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/different-rates-different-clocks-different-problems/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/different-rates-different-clocks-different-problems/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
