# 5.8 Conditioning and Enhancing the GNSS Signal

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed pages 204 to 205.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/conditioning-and-enhancing-the-gnss-signal/>

> **Key Idea**
>
> Clean the signal before any filter sees it. Five defenses, cheapest first: mask weak and low satellites, weight the rest, gate weak geometry, exclude outliers that disagree with the others, and solve robustly. The output is a cleaned fix plus a trust flag.

The last section left the reader with an outlier-prone, biased, non-Gaussian signal, and a warning that a fusion filter will swallow it whole and report confidence it has not earned. The response is to clean the signal before it reaches any filter. This section builds that cleaner, a standalone GNSS conditioning module that sits between the receiver and the tracker, exactly parallel to the IMU and magnetometer conditioning module of the signal-conditioning chapter (chapter 3). It is the chapter’s shipped deliverable. It is also, deliberately, a first version: it does what a filter should not be asked to do, and later chapters make it smarter.

## 5.8.1 A ladder of defenses

The defenses run from cheap and universal to more involved, and a practical module applies them in order.

The first line is to *mask by signal quality*. Every satellite comes with a carrier-to-noise-density ratio (C/N0), the receiver’s per-satellite signal-strength number in dB-Hz, and an elevation angle. Low-elevation satellites and weak signals are exactly the ones prone to multipath and NLOS, so dropping any satellite below an elevation cutoff or a C/N0 threshold removes the worst offenders before they enter the fix. It costs almost nothing.

The second line is to *weight rather than discard*. A hard mask is blunt, so instead of only cutting satellites, weight each one by its elevation and C/N0 when solving for position, letting the strong, high satellites dominate and the marginal ones contribute little. This is the cheapest way to respect that not all measurements deserve equal trust.

The third line is to *gate on geometry*. Even with good signals, a fix built on a clustered set of satellites is fragile. Compute the DOP of section 5.7.2 and flag or reject any fix whose geometry is too weak to trust, rather than reporting a confident position the geometry cannot support.

The fourth line is to *detect and exclude outliers*. When there is redundancy, more than the four satellites a fix strictly needs, the measurements can check each other. Solve the position, then look at the residuals, how far each satellite’s pseudorange sits from the consensus the others agree on. A satellite with a residual far larger than the rest is the likely NLOS culprit; remove it and re-solve. This is the receiver autonomous integrity monitoring idea of section 5.7, applied as a cleaning step.

The fifth line is to *make the estimate itself robust*. Ordinary least squares gives every residual quadratic weight, so one large outlier dominates the fit. A robust estimator, such as a Huber M-estimator, grows only linearly for large residuals, so an outlier that slips past the earlier gates still cannot drag the solution far.[215]

> **Field Note: Reject before you fuse**
>
> Letting the downstream filter absorb bad fixes by inflating its measurement covariance fails for the reason section 5.6 gave: multipath and NLOS errors are biased, not just large. An outlier gate upstream removes the bad measurement; a wider covariance downstream merely trusts it a little less while still believing it. Clean the signal first, then fuse what survives.

## 5.8.2 The module

The module takes raw per-satellite measurements for each epoch, applies the five defenses above (the geometry gate last, on the satellites that survive), and emits a cleaned fix together with a quality flag: how many satellites it rejected, the geometry it was left with, and how far to trust the result. The tracker of chapter 6 is built to take a per-epoch flag of this kind, downweighting or skipping an epoch the conditioner marked untrustworthy instead of discovering the problem the hard way.

> **Code Pointer: The GNSS conditioning module**
>
> The module lives in the book’s package as the GNSS counterpart to the inertial conditioner. Its flag deliberately mirrors the health flag the inertial conditioning module emits, so a downstream consumer reads one common interface for both sensors.

Two honest limits. The module cleans a fix, it does not manufacture satellites: when the sky is starved, no gate recovers a geometry that is not there, and the right output is a low-confidence flag, not a confident wrong answer. And it is stateless, judging each epoch on its own. Carrying trust across time, so a history of good fixes informs the next one, is the filter’s job, and the reason this module is the floor rather than the ceiling.

## References

[215] Daniel Medina, Haoqing Li, Jordi Vilà-Valls, and Pau Closas. Robust statistics for GNSS positioning under harsh conditions: A useful tool? *Sensors*, 19(24):5402, 2019. doi: [10.3390/s19245402](https://doi.org/10.3390/s19245402).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Conditioning and Enhancing the GNSS Signal", Section 5.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/conditioning-and-enhancing-the-gnss-signal/

```bibtex
@incollection{mohamed2026nvmt-5-8-conditioning-and-enhancing-the-gnss-signal,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Conditioning and Enhancing the GNSS Signal}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {204--205},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/conditioning-and-enhancing-the-gnss-signal/}
}
```

## For AI agents

- What this is: Section 5.8 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/conditioning-and-enhancing-the-gnss-signal/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/conditioning-and-enhancing-the-gnss-signal/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
