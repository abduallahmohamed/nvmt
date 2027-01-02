# 2.6 Takeaways and What’s Next

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 2, Online Calibration. Printed pages 110 to 111.  
Web page: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/takeaways-and-whats-next/>

This chapter turns the one-time bench calibration of chapter 1 into calibration that runs while the system runs, across the magnetometer and both inertial sensors. What the reader can now do:

- Explain why a bench calibration decays once the device ships, and separate what drifts (the additive hard-iron bias, and the gyroscope turn-on bias and accelerometer scale and bias, moved by re-mounting, new magnetic mass, and temperature) from what stays fixed (the soft-iron matrix and the sensor geometry, set once at the station).
- Write the online-calibration objective (eq. (2.2)) as driving corrected samples onto the field sphere, and pick from the zoo’s two classes for a real compute budget (table 2.1): the six attitude-independent methods (linear least squares, iterative refinement, batch, recursive least squares, the magnitude Kalman filter, and the gyro-coupled method), or the two orientation-needing ones (vector matching against a reference field, and in-filter augmented-state bias), trading attitude-independence for recovery of the alignment and heading errors the magnitude methods cannot see.
- Tell a calibratable body-fixed bias from an uncalibratable transient disturbance, and gate the transient out once the estimate has settled, instead of poisoning the calibration with it.
- Verify a calibration with no reference, through the variation of the recovered inclination, and with a reference, against the World Magnetic Model, and read how the environment, rural to urban canyon, changes how far to trust that reference.
- Calibrate the gyroscope online from a stand-still moment, with automatic stillness detection, a robust median, an Allan-floor stop rule, and a recursive tracker between windows, and the accelerometer from the gravity-magnitude constraint $\lVert\boldsymbol{f}\rVert = g$, recovering scale and bias but not alignment.
- Make the estimator temperature-aware, adapting to the rate of change and tabling the bias against die temperature, so a boot-time number does not go stale as the device warms.
- Co-calibrate the gyroscope and magnetometer at once through their duality, $\dot{\boldsymbol{m}} = -\,\boldsymbol{\omega}\times\boldsymbol{m}$, recovering hard-iron and gyroscope bias from a single rotation with no known field magnitude, while respecting that the gyroscope bias is the weaker, harder-observed parameter.

One thread stays open. Several methods here leaned on a 3DOF attitude filter as a black box, most visibly the inclination check that needs a down vector and the gyroscope-bias-from-innovation shortcut. The next chapter (chapter 3) first cleans the raw signal that filter will consume, and the filter itself is built in the chapter after it (chapter 4), where the recursive estimation machinery this chapter only borrowed the shape of is derived in full. The factor-graph formulation is compared against it in section 10.7, and the strapdown mechanization these calibrated signals feed is eq. (6.3), with the Earth-rate, transport-rate and gravity terms a long-range mechanization adds available in full in [110].

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways and What’s Next", Section 2.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch02-online-calibration/takeaways-and-whats-next/

```bibtex
@incollection{mohamed2026nvmt-2-6-takeaways-and-whats-next,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways and What’s Next}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {2},
  pages     = {110--111},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch02-online-calibration/takeaways-and-whats-next/}
}
```

## For AI agents

- What this is: Section 2.6 of Chapter 2, Online Calibration, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/takeaways-and-whats-next/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch02-online-calibration/takeaways-and-whats-next/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/02_mag_online_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/02_mag_online_calibration.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
