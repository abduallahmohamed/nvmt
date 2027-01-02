# 2.5 Case Study: Online Magnetometer Calibration on Real Data

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 2, Online Calibration. Printed pages 107 to 109.  
Web page: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/case-study/>

> **Key Idea**
>
> One real dataset, end to end: a tracker recovers an added hard-iron offset, absorbs a magnet attached to the device, rejects samples disturbed by one fixed in the room, and passes the inclination check. The gate needs a settled estimate first.

We close the magnetometer section the way the book closes every chapter, on one dataset carried end to end. This case study is the magnetometer’s capstone; the IMU and the duality carried their worked examples inline, in their own sections. The data is a set of rotation trials recorded with a consumer-grade nine-axis unit whose magnetometer reports in physical microtesla, at a fixed indoor site in Berlin, with optical motion-capture attitude available as ground truth [172]. Crucially for this chapter, the trials include two deliberate disturbance conditions: a small permanent magnet *rigidly attached* to the device, which is a controlled body-fixed hard-iron offset, and a magnet *fixed in the environment* that the device rotates near, which is a transient disturbance. The two let us test the distinction of section 2.2.6 on real measurements instead of asserting it.

**Setup.** The site’s geomagnetic reference comes from the World Magnetic Model at the Berlin coordinates, and the indoor calibrated field radius comes out well below the model value. That gap is a real lesson, not an error. A building attenuates and distorts the field inside it, so a self-consistent indoor calibration does not have to match the outdoor WMM number, and the absolute-$F$ check of section 2.2.11 has to be read with the environment in mind. A low norm here is the building talking, not necessarily a bad calibration.

> **Result: Berlin reference versus indoor fit**
>
> WMM at the Berlin site: total intensity $49.83\,\mu\mathrm{T}$, declination $+4.43^\circ$, inclination $67.98^\circ$. Indoor calibrated field radius $44.2\,\mu\mathrm{T}$, about $11\%$ below the model.

**(1) Convergence.** The clean sensor’s native hard-iron is far too small to watch a tracker converge, so this demonstration adds a known hard-iron offset to a real fast-rotation log and asks the recursive tracker to recover it. Starting from a zero-bias seed, the estimate settles onto the injected offset within seconds and agrees with the offline batch fit on the same log. The corrected samples move from a wandering magnitude onto a flat one at the fitted radius (fig. 2.1). The injected offset is disclosed in the figure caption: the rotation data is real, and the hard-iron is controlled so that the convergence is visible at all.

> **Result: Convergence from a zero seed**
>
> Native hard-iron about $0.14\,\mu\mathrm{T}$. Injected $(15,\,-10,\,8)\,\mu\mathrm{T}$, magnitude $19.7\,\mu\mathrm{T}$. Within $1\,\mu\mathrm{T}$ of it in $5.39\,\mathrm{s}$; final error $0.135\,\mu\mathrm{T}$; matches the offline batch fit to about $10^{-7}\,\mu\mathrm{T}$.

**(2) Bias versus transient.** The disturbance trials use a real magnet. With the magnet attached to the device, a body-fixed offset, the gated tracker absorbs it correctly: it recovers a modest hard-iron, gates only a few samples, and tightens the field-norm residual. With the gate off it absorbs nearly the same offset.

With the magnet instead fixed in the environment while the device rotates past it, the added field is not body-fixed, so the samples it disturbs do not fit the sphere that the rest of the trial fits (fig. 2.2). The gate can pick them out only if the estimate is already good. So the gate stays off until the bias estimate has stayed within $1\,\mu\mathrm{T}$ for $5\,\mathrm{s}$ and the device has turned through enough orientations (section 2.2.2). This rule was fixed on four undisturbed trials. On three more undisturbed trials the gate then rejected nothing.

Two trials have the magnet in the room. The final bias is scored against the device’s own bias, the mean batch fit of the four undisturbed trials. On the first trial the gate helps. It rejects a small share of samples, nearly all of them bad (at least $5\,\mu\mathrm{T}$ off the device’s own sphere), and the final bias moves from outside the spread of the reference to inside it. The second trial is a tie: the gated run ends slightly further off, and both runs are within that spread.

The counter-demonstration is to switch the gate on too early. At a fixed $6\,\mathrm{s}$ on the first trial, the estimate is still far off. The gate then rejects most of the samples, nearly all of them good, and the error is locked in. A rejection rate means nothing until you check whether the rejected samples were bad.

> **Result: Attached versus environmental magnet**
>
> Attached at $5\,\mathrm{cm}$: hard-iron $4.45\,\mu\mathrm{T}$ ($4.23$ with the gate off), $3.5\%$ gated, norm residual P90 $5.71\to3.44\,\mu\mathrm{T}$. Environmental, first trial: norm swings $12.8$ to $76.6\,\mu\mathrm{T}$, $3.2\%$ gated, $97\%$ of those bad; final bias error $0.9\,\mu\mathrm{T}$, against $1.7$ with the gate off. Second trial: $1.3\%$ gated; $0.5$ against $0.3$. Reference spread: up to $1.0\,\mu\mathrm{T}$.

> **Result: Gate on too early**
>
> First environmental trial, gate on at a fixed $6\,\mathrm{s}$: $87\%$ of samples gated, $97\%$ of those good; final bias error $33\,\mu\mathrm{T}$.

**(3) Verdict, no reference then with reference.** The no-reference check is the inclination variation of section 2.2.10: on the attached-magnet trial, calibration tightens the inclination-error spread at both the median and the P90. The with-reference check then confirms the result against the WMM: the calibrated mean inclination agrees with the model to about a degree. A cheaper on-device version needs no attitude filter at all, and it is a distinct signal from the attitude-referenced inclination spread the figure plots. Instead of comparing the recovered field against an external attitude estimate, it takes the angle directly between the raw accelerometer and magnetometer vectors, and the standard deviation of that dip separates the two conditions on its own.

> **Result: Inclination verdict**
>
> Attached trial, inclination error: median $2.55^\circ\to2.26^\circ$, P90 $6.70^\circ\to5.45^\circ$. Calibrated mean $69.2^\circ$ against the model’s $67.98^\circ$, about $1.2^\circ$ apart. Raw accelerometer-magnetometer dip standard deviation: $9.5^\circ$ hard-iron, $23.5^\circ$ transient.

**(4) Metrics, and why the middle lies.** Reported the book’s way, each trial’s field-norm error after calibration is given as median, P90 and max, over every sample, rejected ones included. The environmental trial is the cautionary tale. Its median and its P90 are both smaller than the attached-magnet case, while its max is far larger. A bare median, or even a P90, would call the environmental trial the cleaner result. Only the max shows that some of its samples fit no common sphere. That is exactly why this book never reports a mean alone.

> **Result: Field-norm error after calibration**
>
> Gated tracker, attached trial: median $1.35\,\mu\mathrm{T}$, P90 $3.44\,\mu\mathrm{T}$, max $6.33\,\mu\mathrm{T}$. First environmental trial: median $0.86\,\mu\mathrm{T}$, P90 $2.27\,\mu\mathrm{T}$, max $32.2\,\mu\mathrm{T}$; with the gate off, $1.63$, $3.57$ and $31.5\,\mu\mathrm{T}$.

These numbers are what the chapter’s two figures, introduced earlier with the concepts they illustrate, show on real data. Figure 2.1 is the online bias estimate converging over a rotation and the corrected magnitude settling onto the fitted radius. Figure 2.2 sets the attached magnet the calibrator absorbs beside the environmental magnet whose disturbed samples it rejects. Both run on the real rotation trials; the convergence demonstration adds a controlled hard-iron offset to the real data so the settling is visible, and its figure caption says so.

## References

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: Online Magnetometer Calibration on Real Data", Section 2.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch02-online-calibration/case-study/

```bibtex
@incollection{mohamed2026nvmt-2-5-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: Online Magnetometer Calibration on Real Data}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {2},
  pages     = {107--109},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch02-online-calibration/case-study/}
}
```

## For AI agents

- What this is: Section 2.5 of Chapter 2, Online Calibration, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch02-online-calibration/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/02_mag_online_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/02_mag_online_calibration.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
