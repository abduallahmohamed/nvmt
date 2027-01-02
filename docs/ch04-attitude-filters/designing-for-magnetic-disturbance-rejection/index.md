# 4.6 Designing for Magnetic Disturbance Rejection

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed pages 165 to 166.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/designing-for-magnetic-disturbance-rejection/>

> **Key Idea**
>
> A clean magnetic field keeps a fixed strength and dip. When either changes, the filter drops or down-weights the magnetometer and coasts on the gyroscope until the field recovers. The same trick guards the accelerometer when the device accelerates hard.

The 9DOF configuration’s one weakness is the magnetometer, and this section designs against it. The signals that tell a clean field from a disturbed one are not new. They are exactly the ones chapter 2 built at the calibration level: the field-norm check and the inclination-angle self-consistency of section 2.2.10, the distinction between a body-fixed bias and a passing transient of section 2.2.6, and the indoor trust rule of section 1.6.6. We reuse those signals wholesale and do not re-derive them. What is new here is what the *filter* does with them.

![Heading error through a real magnetic-disturbance trial, with and without rejection: without rejection the disturbance swings heading; with the inclination-consistency gate the filter coasts on the gyroscope and heading holds](../img/03_disturbance_rejection.svg)

**Figure 4.6.** Magnetic-disturbance rejection at the filter level, shown with a purpose-built rejection scheme. On a real trial with a magnet fixed in the environment, the tuning-free reference filter’s built-in rejection [171] cuts the heading error clearly: with rejection off the error drifts to a median of $2.77^\circ$ and a worst case of $10.5^\circ$; with rejection on it holds to $1.53^\circ$ and $4.9^\circ$. The filter detects the broken field-norm and inclination invariants (section 2.2.10) and coasts on the gyroscope through the event. A dedicated adaptive rejection earns its place here; the case study (section 4.11) shows the gentler end of the same idea, a simple field-norm gate on an already-robust filter, where the gain is real but modest. Real BROAD disturbance trial [172]. Source: `book/figures/03_disturbance_rejection.py`.

A clean field holds two invariants no matter how the device turns: its magnitude stays at the local field strength, and its inclination, the dip angle it makes with gravity, stays at the local value. When either breaks, the magnetometer is disturbed and its heading reference is untrustworthy for as long as the disturbance lasts. The filter has three levers, in increasing sophistication. It can *gate* the magnetometer update, dropping it entirely while the sample fails the check. It can *adapt* the magnetometer measurement noise, inflating $\boldsymbol{R}$ in proportion to how far the invariants have drifted, so a mildly disturbed sample is downweighted rather than discarded. Or it can *coast*, holding heading on the gyroscope through the disturbance, which is just the complementary principle again: when the absolute reference is untrustworthy, lean on the short-term sensor until it recovers. The disturbance-in-the-state Kalman filter of [266] and the adaptive, observability-analyzed filter of [272] formalize the middle lever, and the modern reference filter reverts cleanly to gyro-only heading when it detects a disturbance [171]; fig. 4.6 shows what that coasting buys on a real disturbance trial.

The design tension is a familiar one. Gate too eagerly and you throw away good heading updates, letting the gyroscope drift when the field was fine. Gate too reluctantly and a single steel doorframe yanks the heading before you react. The honest middle is tuned against the real disturbance rate the device sees, exactly as section 2.2.12 tuned the calibrator’s adapt rate, and the same non-naive reporting applies: a rejection scheme that looks good at the median and fails at the P90 fails precisely on the disturbances you deployed it to survive.

**The same design, for the accelerometer under motion.** The magnetometer is not the only reference that goes bad, and section 4.5 already showed the other one biting: sustained linear acceleration corrupts the accelerometer’s gravity reference, and a filter that keeps trusting it through a hard maneuver is pulled off its tilt. This is the DC trap section 3.4.1 met at the signal level: a sustained acceleration shares gravity’s band, so no filter upstream can separate the two, and what is left is the filter’s own move. The three levers carry over unchanged, one reference away. *Detect* the bad samples with that section’s magnitude test plus a short-window variance check: a reading far from $g$ or a noisy window means the device is accelerating, not resting in gravity. *Down-weight or gate* the accelerometer update while that holds, inflating its $\boldsymbol{R}$ or dropping it. And *coast* on the gyroscope through the maneuver, exactly as heading coasts through a magnetic disturbance. This accelerometer rest-detection is what lets the tuning-free reference filter survive the fast-motion trials that broke the complementary filter in section 4.5, and it is why a production attitude filter gates *both* of its references, the magnetometer when the field is disturbed and the accelerometer when the device is accelerating, not only the one this section is named for.

> **Warning: A disturbance absorbed is a heading corrupted**
>
> Section 2.2.6’s lesson one level up: absorb a disturbed magnetometer sample into the attitude and the heading turns toward a field that is not there, staying wrong until a clean update pulls it back, long after the doorframe is behind you. A sample that fails the field-norm or inclination check is evidence about the environment, not the orientation; it must never move the heading.

## References

[171] Daniel Laidig and Thomas Seel. VQF: Highly accurate IMU orientation estimation with bias estimation and magnetic disturbance rejection. *Information Fusion*, 91:187–204, 2023. doi: [10.1016/j.inffus.2022.10.014](https://doi.org/10.1016/j.inffus.2022.10.014). Preprint: [arXiv:2203.17024](https://arxiv.org/abs/2203.17024).

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[266] Daniel Roetenberg, Henk J. Luinge, Chris T. M. Baten, and Peter H. Veltink. Compensation of magnetic disturbances improves inertial and magnetic sensing of human body segment orientation. *IEEE Transactions on Neural Systems and Rehabilitation Engineering*, 13(3):395–405, 2005. doi: [10.1109/TNSRE.2005.847353](https://doi.org/10.1109/TNSRE.2005.847353).

[272] Angelo M. Sabatini. Kalman-filter-based orientation determination using inertial/magnetic sensors: Observability analysis and performance evaluation. *Sensors*, 11(10):9182–9206, 2011. doi: [10.3390/s111009182](https://doi.org/10.3390/s111009182).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Designing for Magnetic Disturbance Rejection", Section 4.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/designing-for-magnetic-disturbance-rejection/

```bibtex
@incollection{mohamed2026nvmt-4-6-designing-for-magnetic-disturbance-rejection,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Designing for Magnetic Disturbance Rejection}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {165--166},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/designing-for-magnetic-disturbance-rejection/}
}
```

## For AI agents

- What this is: Section 4.6 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/designing-for-magnetic-disturbance-rejection/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/designing-for-magnetic-disturbance-rejection/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
