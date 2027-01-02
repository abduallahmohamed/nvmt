# Chapter 1. Inside the IMU: Accelerometer, Gyroscope, Magnetometer

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 6 to 73.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/>

How MEMS accelerometers, gyroscopes and magnetometers work, what their raw readings mean, and what goes wrong: bias, scale error, noise, temperature and magnetic disturbance. Covers Allan variance, datasheets, calibration by hand, and why small sensor errors become large position errors once they are integrated.

[PDF, 68 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch01-inside-the-imu.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

Every navigation system is a machine for turning bad measurements into a good estimate. This book spends most of its pages on the good-estimate half: filters, motion models, learned priors. But that machinery only ever works if you understand the bad-measurement half first. So we start at the sensor. An inertial measurement unit (IMU) is a small chip, or a small board, that reports three things: linear acceleration, angular rate, and (usually) the local magnetic field. None of the three is reported cleanly. By the end of this chapter you will be able to read an IMU datasheet and know which numbers matter, read an Allan-variance plot and name the noise processes hiding in a static log, run a basic calibration, and choose a sensor grade and a mounting point for a real pedestrian-tracking product. All of that before we ever write down a filter.

## Sections

- [1.1 Why Start at the Sensor](why-start-at-the-sensor/index.md), p. 6
- [1.2 Reference Frames and Sign Conventions](reference-frames-and-sign-conventions/index.md), p. 7
- [1.3 The Accelerometer](the-accelerometer/index.md), p. 10
- [1.4 The Gyroscope](the-gyroscope/index.md), p. 22
- [1.5 Integration Consequences: Why Small Errors Become Big Drift](integration-consequences/index.md), p. 30
- [1.6 The Magnetometer](the-magnetometer/index.md), p. 35
- [1.7 Assessing a Sensor Before You Trust It](assessing-a-sensor-before-you-trust-it/index.md), p. 47
- [1.8 Design and Placement Choices](design-and-placement-choices/index.md), p. 52
- [1.9 Case Study: First Contact with a Real IMU Log](case-study/index.md), p. 67
- [1.10 Takeaways and What’s Next](takeaways-and-whats-next/index.md), p. 72

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Inside the IMU: Accelerometer, Gyroscope, Magnetometer", Chapter 1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/

```bibtex
@incollection{mohamed2026nvmt-inside-the-imu,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Inside the IMU: Accelerometer, Gyroscope, Magnetometer}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {6--73},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/}
}
```

## For AI agents

- What this is: The opening page of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
