# 1.1 Why Start at the Sensor

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed page 6.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/why-start-at-the-sensor/>

> **Key Idea**
>
> A filter knows only how far to trust each sensor and its own prediction. Those trust numbers come from the sensor physics in this chapter, and fixing an error at the sensor is the cheapest accuracy you can buy.

A Kalman filter does not know physics. It knows two numbers per sensor: how much it should trust a measurement, and how much it should trust its own prediction. Those two numbers are the measurement-noise covariance and the process-noise covariance, and they are not magic constants. They are quantitative claims about how the sensor behaves, and every one of them traces back to a physical effect described in this chapter. Tune a filter with the wrong noise numbers and it will either ignore good data or chase bad data. Neither failure looks like a sensor problem when you are staring at a diverging trajectory, which is exactly why it wastes weeks.

Starting at the sensor is not academic tidiness; it is the cheapest place to buy accuracy. A better mounting point, a five-minute calibration, or a correctly read datasheet routinely buys more real-world accuracy than a month of filter tuning, because it attacks the error at the source instead of modeling around it. The opposite is also true. A harsh-environment failure is almost always a sensor effect that some earlier chapter’s noise model failed to account for: heading that drifts in a stairwell, position that runs away when the phone goes in a pocket. We will meet those failures repeatedly in later chapters. This chapter is the reference they point back to.

The plan is concrete. We take each of the three sensors in turn: how it physically works, what goes wrong with it, and how large those errors actually are in units you can put in a budget. After the two inertial sensors we stop to show what integrating them costs, and why that cost is unbounded rather than merely large (section 1.5). We then build one shared vocabulary for noise (section 1.7.1) and one tool for measuring it, the Allan variance (section 1.7.2), and run a full worked assessment on a real device (section 1.7.4). We close with the engineering choices that surround the chip: grade and cost, where to mount it, and how to timestamp it. The noise budget we produce at the end is the direct input to the state-estimation chapter, where those numbers finally become a filter’s $\boldsymbol{Q}$ and $\boldsymbol{R}$.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Why Start at the Sensor", Section 1.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/why-start-at-the-sensor/

```bibtex
@incollection{mohamed2026nvmt-1-1-why-start-at-the-sensor,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Why Start at the Sensor}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {6},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/why-start-at-the-sensor/}
}
```

## For AI agents

- What this is: Section 1.1 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/why-start-at-the-sensor/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/why-start-at-the-sensor/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
