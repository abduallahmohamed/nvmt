# Chapter 2. Online Calibration: Keeping the Magnetometer and IMU Honest in the Field

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 74 to 111.  
Web page: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/>

How to keep an IMU and a magnetometer calibrated while the device is being used. Covers detecting stillness, estimating gyroscope bias and hard iron while running, and telling a magnet attached to the device from one in the room. A real case study shows that a disturbance check only works once the estimate has settled.

[PDF, 38 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch02-online-calibration.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

The calibration of chapter 1 has a hidden assumption: that you can stop. You put the device on a bench, tumble it through six faces, wave it in a figure-eight, and read the error terms off the geometry. A shipped product never gets that luxury. The watch is on a wrist, the sensor is bolted inside a car, the module is buried in an airframe, and none of them will pause to be tumbled. Worse, the terms you removed at the factory do not stay removed. Temperature moves them, a new mounting picks up fresh magnetic mass, and the parts age. This chapter is about calibration that runs while the system runs. It moves in three parts. The magnetometer comes first, because its dominant error is the one that drifts most once the device leaves the bench. The inertial sensors, accelerometer and gyroscope, come second. And the third part is the duality that couples the gyroscope and magnetometer, calibrating both at once from how the field moves as the device turns. Throughout, wherever a method needs to know which way the device is pointing, we allow ourselves a 3DOF attitude filter as a black box: assume the orientation is available, use it, and build the filter that produces it later, in the attitude-filters chapter (chapter 4). No filter math lives in this chapter.

## Sections

- [2.1 Why Calibration Cannot Stop at the Bench](why-calibration-cannot-stop-at-the-bench/index.md), p. 75
- [2.2 Magnetometer Online Calibration](magnetometer-online-calibration/index.md), p. 76
- [2.3 IMU (Accelerometer and Gyroscope) Online Calibration](imu-accelerometer-and-gyroscope-online-calibration/index.md), p. 93
- [2.4 Gyroscope–Magnetometer Duality](gyroscope-magnetometer-duality/index.md), p. 103
- [2.5 Case Study: Online Magnetometer Calibration on Real Data](case-study/index.md), p. 107
- [2.6 Takeaways and What’s Next](takeaways-and-whats-next/index.md), p. 110

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Online Calibration: Keeping the Magnetometer and IMU Honest in the Field", Chapter 2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch02-online-calibration/

```bibtex
@incollection{mohamed2026nvmt-online-calibration,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Online Calibration: Keeping the Magnetometer and IMU Honest in the Field}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {2},
  pages     = {74--111},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch02-online-calibration/}
}
```

## For AI agents

- What this is: The opening page of Chapter 2, Online Calibration, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch02-online-calibration/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch02-online-calibration/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/02_mag_online_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/02_mag_online_calibration.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
