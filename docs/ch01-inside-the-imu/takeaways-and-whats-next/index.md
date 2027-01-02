# 1.10 Takeaways and What’s Next

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 72 to 73.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/takeaways-and-whats-next/>

You can now do the four things this chapter set out to teach.

1. **Explain what each sensor measures and why it lies.** The accelerometer senses specific force, also called proper acceleration, not acceleration, with gravity always in the signal, so its errors reach position through a *double* integral and grow as $t^2$ from a constant bias and $t^{3/2}$ from white noise; the gyroscope senses rate via Coriolis coupling with respect to an inertial frame, and its errors reach heading through a single integral; the magnetometer senses a field that indoors is mostly not Earth’s. Gravity bounds roll and pitch. Nothing a MEMS part in the consumer and industrial grades of table 1.3 can resolve bounds heading, velocity, or position, and a tilt error leaks gravity straight into the horizontal channel, where a tilt drifting at the gyroscope’s bias rate grows position error as $t^3$ and overtakes both accelerometer terms within seconds (section 1.5).
2. **Read a datasheet.** You know which four numbers matter (range, noise density, in-run bias stability, bandwidth) and how to convert noise density into ARW/VRW and into an RMS at your bandwidth.
3. **Assess and calibrate a real device.** You can split errors into deterministic (removed by calibration) and stochastic (only characterized), run an Allan variance on a static log, read ARW / bias instability / RRW off the slopes, and assemble a noise budget with units (table 1.2). You can calibrate each sensor by hand: multi-position gravity fit for the accelerometer (section 1.3.4), rate-table or accelerometer-aided self-calibration for the gyroscope (section 1.4.4), and a sphere fit plus a World-Magnetic-Model norm check for the magnetometer (section 1.6.5). And you know why every one of those calibrations carries a temperature stamp.
4. **Choose grade, mounting, output rate, and board placement.** You can match IMU grade to required unaided drift time, pick a carry or platform-frame mount for the signal your algorithm needs, and choose an output data rate from the platform’s motion band and vibration hazards, clearing Nyquist without paying for a rate you will not use (section 1.8.6). You can place the sensor on the board against its EMI and vibration neighbors, reason about packaging and the device’s thermal profile, and timestamp sensors against a common clock so a later filter can trust them.

The chapters ahead put these numbers to work in order. Chapter 2 keeps this chapter’s calibrations alive after the device ships, re-estimating the magnetometer and inertial errors while the system runs. Chapter 3 shows when the raw signal itself must be cleaned before any estimator should see it. Chapter 4 is where the noise budget we just built stops being a table and becomes a working filter: the white-noise densities become the process-noise covariance $\boldsymbol{Q}$, the measurement noises become $\boldsymbol{R}$, and the drift we watched accumulate here finally gets bounded in attitude. Then the picture widens past the IMU alone. Two sensors, not one, carry a navigation system, and the IMU has a weakness we have named repeatedly: it drifts, and at the consumer and industrial grades nothing in it bounds heading, velocity, or position. Chapter 5 is the other half, an absolute position reference that does not drift but fails exactly where the IMU shines, in tunnels, canyons, and indoors, and chapter 6 fuses the two into a working outdoor tracker. Everything downstream trusts the numbers you now know how to earn.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways and What’s Next", Section 1.10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/takeaways-and-whats-next/

```bibtex
@incollection{mohamed2026nvmt-1-10-takeaways-and-whats-next,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways and What’s Next}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {72--73},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/takeaways-and-whats-next/}
}
```

## For AI agents

- What this is: Section 1.10 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/takeaways-and-whats-next/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/takeaways-and-whats-next/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
