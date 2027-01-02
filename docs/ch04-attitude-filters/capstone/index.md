# 4.10 Capstone: The Configurable Attitude Pipeline

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 174 to 175.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/capstone/>

> **Key Idea**
>
> Calibration and filtering become one program: raw samples in, attitude out. Each choice the chapter taught, which calibration runs, whether to use the magnetometer, which filter, how hard to gate, is a configuration setting.

The calibration of chapter 2 and the filters of this chapter compose into one system, and this section presents it as a single configurable pipeline. The conditioning of chapter 3 sits upstream of it and is not part of this run. Raw IMU, accelerometer, and magnetometer samples enter; a configurable calibration stack applies three fits from chapter 2, a stillness gyroscope-bias estimate, an accelerometer scale-and-bias fit, and a hard-iron sphere fit, each switchable and each run once over the recorded samples; a configurable 3DOF filter, the complementary, gradient-descent, Kalman, or tuning-free reference filter, with an optional field-norm gate on the Kalman filter, turns the calibrated signals into orientation; and a robust attitude estimate comes out. Figure 4.8 is the whole path in one diagram. The point of the pipeline is that the reader stops assembling these pieces by hand. The calibration that chapter 2 taught and the filter this chapter built are the same code path, wired once and driven by configuration.

The configuration surface is where the earlier chapters cash out. You choose which calibration fits run (any of the three, or none for raw samples), whether the magnetometer is used at all (the 6DOF-versus-9DOF fork of section 4.3), which filter runs (the accuracy-versus-cost trade of tables 4.1 and 4.3), and how aggressively disturbance is gated (section 4.6). Each knob is a decision the earlier sections taught you how to make. The result is the running system the reader carries into the GNSS and motion-tracking chapters, where the attitude it produces becomes an input to a larger estimator.

> **Code Pointer: The configurable attitude pipeline**
>
> `book/code/03_attitude_pipeline` (MIT `nvmt` package): one entry point takes raw IMU, accelerometer, and magnetometer streams, applies the switchable calibration fits, runs a selectable 3DOF filter, and outputs a calibrated, optionally disturbance-gated attitude. Fixed seeds, deterministic, tested; the case study below runs it end to end.

![Block diagram of the configurable pipeline: raw IMU, accelerometer, and magnetometer enter a switchable calibration stack of three fits, then a method-selectable 3DOF filter, producing a robust attitude, with the configuration knobs annotated on each block](../img/03_pipeline.svg)

**Figure 4.8.** The capstone pipeline. Raw sensors enter a configurable calibration stack (a gyroscope-bias estimate, an accelerometer scale-and-bias fit, and a hard-iron sphere fit from chapter 2, each switchable), then a method-selectable 3DOF filter (section 4.2), producing a robust attitude. Every configuration knob, which calibration fits run, 6DOF or 9DOF, filter choice, disturbance-gating aggressiveness, is a decision the earlier sections taught. Source: `book/figures/03_pipeline.py`.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Capstone: The Configurable Attitude Pipeline", Section 4.10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/capstone/

```bibtex
@incollection{mohamed2026nvmt-4-10-capstone,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Capstone: The Configurable Attitude Pipeline}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {174--175},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/capstone/}
}
```

## For AI agents

- What this is: Section 4.10 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/capstone/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/capstone/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
