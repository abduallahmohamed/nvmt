# 4.11 Case Study: The Full Pipeline End-to-End on Real Data

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 176 to 177.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/case-study/>

> **Key Idea**
>
> The whole pipeline runs on real recordings. Calibration removes deliberately injected sensor errors and cuts large heading errors more than threefold; a simple magnetic gate trims the worst heading errors during a magnet event while the typical error barely moves.

We close the chapter the way the book closes every chapter, on one dataset carried end to end. Where section 4.5 ranked the methods for breadth, this runs the whole pipeline for depth: raw sensors in, calibration and a chosen filter applied, attitude out, on a clean trial and a disturbance trial, against optical ground truth. Figure 4.9 is that run, both trials against truth. It is the proof that calibration and filter together work on real data, disturbance and all.

![Heading error of the full pipeline against optical ground truth over a clean trial and a disturbance trial, with the disturbance-rejection gate visibly holding heading through the magnet event](../img/03_case_study.svg)

**Figure 4.9.** The capstone pipeline end to end on real data. Heading error of the capstone pipeline (raw samples, calibration fitted on the trial’s own data, 9DOF Kalman filter) against optical ground truth, on a clean trial and on a disturbance trial with the field-norm gate switched on and off. On the clean trial a controlled miscalibration (hard-iron $(15,-10,8)\,\mu\mathrm{T}$, gyroscope bias $(2,-1.5,1)\,\mathrm{deg/s}$) is injected and recovered by the calibration fits; through the magnet event the gate trims the modest heading tail an ungated but resilient filter would otherwise carry. Real BROAD data [172]. Source: `book/figures/03_case_study.py`.

The data is two trials from a consumer nine-axis unit recorded against optical motion-capture truth at a fixed indoor site [172], including a trial with the device moved past a magnet fixed in the room, a controlled magnetic disturbance. We run the capstone pipeline (section 4.10) with calibration fitted on the trial’s own data and a 9DOF Kalman filter, with the field-norm gate switched on and off on the disturbance trial.

**Clean trial, and what calibration buys.** To show the calibration stack earning its place we inject a controlled miscalibration into the clean trial, a hard-iron offset of $(15,\,-10,\,8)\,\mu\mathrm{T}$ and a gyroscope bias of $(2,\,-1.5,\,1)\,\mathrm{deg/s}$, and ask the pipeline to recover it. The recorded data is real; the miscalibration is controlled, and disclosed in the figure caption, so the calibration has something to remove. With calibration on, the fits of chapter 2, each run once over the recording, recover the injected errors closely, and the pipeline turns raw samples into attitude at a heading P90 of $5.48^\circ$ against optical truth. Disable the calibration and the same filter runs at $18.55^\circ$ heading P90, so the calibration chain is worth about $3.4\times$ in end-to-end accuracy.

> **Result: Clean trial, calibration on**
>
> Recovered hard-iron $(14.8,\,-10.2,\,8.1)\,\mu\mathrm{T}$ and gyroscope bias $(1.94,\,-1.62,\,1.0)\,\mathrm{deg/s}$. Heading error P50 $1.69^\circ$, P90 $5.48^\circ$; inclination P50 $3.52^\circ$, P90 $5.39^\circ$, against optical truth.

**Disturbance trial.** When the device passes the magnet, the magnetometer’s field norm breaks exactly as section 2.2.10 predicts, and the gate, which watches that norm alone, reacts, rejecting about $4\%$ of samples. The honest result is a modest one. With rejection on, heading error sits at P50 $1.74^\circ$ and a worst-case tail of $6.93^\circ$; with rejection off, the median rises only to $1.85^\circ$ and the tail to $7.99^\circ$. On these brief stationary-magnet events a resilient multiplicative EKF is not helpless without the gate, so the gate trims the tail rather than rescuing a diverging filter, and we decline to make the filter artificially fragile to manufacture a larger effect. A purpose-built adaptive rejection does more: fig. 4.6 showed the tuning-free filter’s dedicated scheme cutting the same class of error markedly, and a simple binary gate on an already-strong MEKF is the honest, gentler end of that idea, not a weaker result from the same lever. The lesson survives at its real size: the median barely moves either way, the now-familiar sign that a bare average would miss the disturbance entirely, and the gate earns its keep in the tail, where a longer or stronger disturbance than these brief trials carry is exactly what it is there to catch. Reusing chapter 2’s field-norm signal at the filter level is proven on real data here, at the size the data actually shows, not asserted.

## References

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: The Full Pipeline End-to-End on Real Data", Section 4.11 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/case-study/

```bibtex
@incollection{mohamed2026nvmt-4-11-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: The Full Pipeline End-to-End on Real Data}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {176--177},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/case-study/}
}
```

## For AI agents

- What this is: Section 4.11 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
