# 2.1 Why Calibration Cannot Stop at the Bench

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 2, Online Calibration. Printed page 75.  
Web page: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/why-calibration-cannot-stop-at-the-bench/>

> **Key Idea**
>
> A calibration done once at the factory does not stay done. Heat, new mountings, and age move the error terms, so they must be tracked while the device runs. Hard-iron and inertial biases drift; soft-iron mostly stays put.

Offline calibration buys its accuracy with control. You supply a known reference, gravity for the accelerometer, a fixed field magnitude for the magnetometer, and you supply known poses by hand. Both go away in the field. A user will not hold a wrist still on six faces. A car will not tumble. An aircraft will not fly a figure-eight so its magnetometer can see a full sphere. The poses you relied on are gone, and so is the quiet, clutter-free environment the bench gave you.

The reference terms do not sit still either. The clean split of chapter 1 still holds: deterministic errors are removable by calibration, stochastic errors are only characterized. But "removable" is not the same as "removed once." A bias you subtract at boot is correct at boot and slowly wrong after that. The die warms and its temperature coefficient drags the offset. The device is re-mounted next to a new steel bracket or a magnetized screw and acquires a fresh hard-iron term the factory never saw. Solder joints and magnets age. The deterministic terms you carefully removed creep back, and nothing on the bench can catch a drift that happens a week later in a parking garage. Something has to track them live.

Not everything drifts at the same rate, and that difference organizes the whole chapter. A magnetometer’s error has two calibratable parts. Soft-iron distortion is a property of the rigid assembly, the steel and ferrite fixed around the sensor on the board. It is stamped in at manufacture and it barely moves afterward, so it is a factory or station job, done once. Hard-iron bias is the part that changes: it follows whatever magnetic mass the device is near, and that changes every time the product is mounted, re-cased, or carried past something ferrous. Online calibration is mostly the business of chasing that drifting hard-iron term while leaving the stable soft-iron term where the factory set it.

The inertial sensors split the same way. The gyroscope’s turn-on bias and the accelerometer’s scale and bias are the deterministic terms that shift after boot, dragged mostly by temperature, and tracking them live is the job of the IMU half. The stochastic noise underneath is only characterized, never removed, exactly as chapter 1 set out.

None of this builds an estimator from scratch. Several of the methods below need to know the device’s orientation, and where they do, we assume a 3DOF attitude filter already exists and hands us a direction. The full recursive estimator, the one that turns a stream of measurements and a noise model into that orientation, is built in the attitude-filters chapter (chapter 4). Here we treat it as a black box: name the dependency wherever it appears, use the orientation it would provide, and keep moving.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Why Calibration Cannot Stop at the Bench", Section 2.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch02-online-calibration/why-calibration-cannot-stop-at-the-bench/

```bibtex
@incollection{mohamed2026nvmt-2-1-why-calibration-cannot-stop-at-the-bench,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Why Calibration Cannot Stop at the Bench}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {2},
  pages     = {75},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch02-online-calibration/why-calibration-cannot-stop-at-the-bench/}
}
```

## For AI agents

- What this is: Section 2.1 of Chapter 2, Online Calibration, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/why-calibration-cannot-stop-at-the-bench/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch02-online-calibration/why-calibration-cannot-stop-at-the-bench/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/02_mag_online_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/02_mag_online_calibration.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
