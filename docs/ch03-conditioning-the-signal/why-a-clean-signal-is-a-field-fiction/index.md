# 3.1 Why a Clean Signal Is a Field Fiction

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed page 113.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/why-a-clean-signal-is-a-field-fiction/>

> **Key Idea**
>
> Field data arrives corrupted from outside the sensor: knocks, motor hum, flat-topped peaks, stress on the mount. Conditioning catches that corruption before calibration and the filter see it. Ask of each disturbance whether it is separable from the motion.

Bench data lies to you in a comfortable direction. On a still table, in a quiet room, the only thing wrong with an accelerometer is the sensor itself, and chapter 2 gave you the tools to fix that. Deployed data lies in every other direction at once. The mount transmits vibration and stress. The environment adds fields and impacts. The user pockets the device, sets it on a running engine, and drops it on tile. None of this is a sensor defect. The part is doing exactly what it was built to do: it faithfully reports a specific force and an angular rate that now include a tap, a motor line, and a bias step from a torqued screw. Calibration cannot help, because there is nothing miscalibrated. The signal is corrupted upstream of the state you actually want.

It helps to name three jobs that beginners blur together, because the chapter only makes sense once they are separate.

> **Definition: Three distinct jobs on the signal chain**
>
> **Calibration** removes the sensor’s own systematic errors: bias, scale, axis misalignment, temperature drift. It is a property of the device (chapter 2).
> **Conditioning** (this chapter) removes corruption that entered from outside: impacts, vibration, saturation, mechanical stress on the package. It acts on the raw signal, before the estimator.
> **Filtering** (chapter 4) fuses the conditioned, calibrated signal into a state estimate and defends it at the state level: coasting through a dropout, rejecting an outlying measurement, re-converging after a fault.

The three jobs form a pipeline, and this chapter’s job is to catch corruption early in it. Figure 3.1 draws that pipeline: the raw sensor feeds conditioning, which feeds calibration, which feeds the filter, which produces the state. Transients, vibration, and mechanical stress all strike the sensor itself, and conditioning is where they are caught, before calibration or the filter sees them. Each needs a different tool. Reaching for the filter’s coast logic to fix a tap, or for a low-pass filter to fix a bias step, is a category error that this chapter exists to prevent.

![Conditioning sits between the raw sensor and calibration. Transients, continuous vibration, and mechanical stress all strike the sensor, and conditioning is where they are caught. Each demands a different recovery tool.](../img/04_signal_chain.svg)

**Figure 3.1.** Conditioning sits between the raw sensor and calibration. Transients, continuous vibration, and mechanical stress all strike the sensor, and conditioning is where they are caught. Each demands a different recovery tool. Downstream calibration and filtering both assume the corruption has already been caught here. Mechanical stress is only detected at this stage, and its remedy is recalibration (section 3.6). Source: `book/figures/04_signal_chain.py`.

The organizing idea for everything that follows is a single question asked of each disturbance: *is the corruption separable from the motion?* If a tap is rare, large, and short compared with the motion band, it is separable in time. If a motor hums at a fixed frequency outside the band the motion occupies, it is separable in frequency. Separable corruption is recoverable, and the rest of the chapter is a catalog of how. Corruption that is not separable, because it was folded onto the signal at sampling, rectified into a bias, or clipped off at the rail, is not recoverable by any filter. Section 3.4 makes that boundary precise. Hold onto the question as you read the technique sections, because the honest answer decides whether you are recovering a signal or fabricating one.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Why a Clean Signal Is a Field Fiction", Section 3.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/why-a-clean-signal-is-a-field-fiction/

```bibtex
@incollection{mohamed2026nvmt-3-1-why-a-clean-signal-is-a-field-fiction,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Why a Clean Signal Is a Field Fiction}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {113},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/why-a-clean-signal-is-a-field-fiction/}
}
```

## For AI agents

- What this is: Section 3.1 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/why-a-clean-signal-is-a-field-fiction/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/why-a-clean-signal-is-a-field-fiction/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
