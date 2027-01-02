# 4.7 Temperature and the Filter

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 167 to 168.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/temperature-and-the-filter/>

> **Key Idea**
>
> Heat shifts the gyroscope bias. Subtract the predictable part from a stored temperature table before the filter sees the sample; let the filter’s bias estimate absorb the rest, loosening it while the device warms up.

Temperature moves the sensors, and the sensor-level story is already told: the offset temperature coefficients of section 1.8.5 drag the gyroscope and accelerometer bias as the die heats, the heating and cooling curves do not retrace, and section 2.3.4 showed how a standalone calibrator should adapt to the temperature *rate*. Inside the filter, temperature is not a nuisance to mention and move past; it is a large part of why the bias state exists, and there are two complementary places to handle it.

**Feedforward: correct what you can predict.** The repeatable part of the thermal drift is known ahead of time. Section 2.3.6 tabled the bias against die temperature; apply that table *before* the filter sees the sample, subtracting the looked-up bias for the current temperature. This feedforward correction removes the deterministic bulk of the drift, so the filter’s bias state is left tracking only the residual the table could not predict, the hysteresis and the unit-to-unit variation. Feedforward does the coarse work cheaply; the filter does the fine.

**In-filter tracking: let the bias state absorb the residual.** Whatever thermal drift survives the table lands on the gyroscope-bias state, and the filter tracks it exactly as it tracks any slow bias walk, through the innovations the accelerometer and magnetometer supply. The bias state *is* the thermal tracker; there is no separate machinery. What temperature changes is the tuning. The bias moves as fast as temperature drives it, and temperature moves fastest in the first minutes after power-on, so the process noise on the bias state must scale with the temperature rate: inflate the bias-state $\boldsymbol{Q}$ while the die is slewing, scaling it with $(\mathrm{d}T/\mathrm{d}t)^2$ since $\boldsymbol{Q}$ is a variance and the drift it must absorb grows with the rate, and lower it once the temperature settles. A $\boldsymbol{Q}$ tuned for a thermally settled device lags the warm-up transient and leaks that lag straight into heading, which is why the worst attitude errors of a session often fall in its first minutes.

**Tag the estimate, and re-seed on a big swing.** A bias estimate is only valid near the temperature at which it was learned. Stamp each with the die temperature it was taken at, and if the temperature later swings far from that stamp, a cold device carried outdoors, a phone heating under load, do not trust the stale value: re-seed the bias state from the temperature table at the new temperature and let the filter refine from there. This is the discipline section 2.3.4 applied to the standalone calibrator, now closed inside the filter.

The through-line is that temperature is not a separate subsystem. Chapter 1 measured the coefficients, chapter 2 built the table and the rate-aware adaptation, and this chapter’s bias state is where they cash out: the feedforward table removes the predictable drift, the bias state absorbs the rest, and its process noise tracks the thermal rate. Freeze any one of those and the heading pays for it.

> **Field Note: Let the bias state breathe during warm-up**
>
> A fixed bias-state process noise either tracks the warm-up and stays jittery forever, or is smooth forever and lags the warm-up (section 2.3.4). Raise the bias-state $\boldsymbol{Q}$ while the die is slewing, lower it once it settles, and log die temperature alongside the IMU so the filter can see the transient coming.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Temperature and the Filter", Section 4.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/temperature-and-the-filter/

```bibtex
@incollection{mohamed2026nvmt-4-7-temperature-and-the-filter,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Temperature and the Filter}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {167--168},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/temperature-and-the-filter/}
}
```

## For AI agents

- What this is: Section 4.7 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/temperature-and-the-filter/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/temperature-and-the-filter/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
