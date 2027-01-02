# 1.5 Integration Consequences: Why Small Errors Become Big Drift

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 30 to 34.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/integration-consequences/>

> **Key Idea**
>
> Integration turns small sensor errors into errors that keep growing: heading drifts with time, position faster still, and a tilt that keeps growing with gyroscope bias leaks gravity into position fastest of all. Only an outside reference the system can actually sense stops the growth.

Attitude comes from integrating rate: $\theta(t)=\int_0^t \omega\,dt$. Position comes from integrating specific force twice. Both integrals are unforgiving, and this section is where the chapter says exactly how unforgiving, before we ever mechanize either one properly in section 6.2. Take the gyroscope first, then the accelerometer, then the coupling that makes the gyroscope’s error the accelerometer’s problem.

**The gyroscope: linear from bias, square-root from noise.** Two effects stack. A *constant* bias $b_g$ integrates into an angle error that grows *linearly*: $\Delta\theta = b_g\,t$. A gyroscope bias of $6\,^\circ/\mathrm{h}$, excellent for its class, is only $0.0017\,^\circ/\mathrm{s}$. Yet run it for a minute and heading is already off by $0.1^\circ$, for ten minutes by $1^\circ$, and the error never stops climbing because nothing in pure integration pushes it back.

The *white* noise integrates into the angle random walk introduced above: the heading uncertainty grows as

$$
\sigma_\theta(t) = \mathrm{ARW}\,\sqrt{t}. \tag{1.11}
$$

By eq. (1.11), with a good industrial gyro’s $0.18\,^\circ/\sqrt{\mathrm{h}}$, after one hour the one-sigma heading spread from noise alone is only $0.18^\circ$, while the bias-instability term keeps wandering underneath it. The lesson is the ranking. Over seconds, ARW dominates. Over minutes to tens of minutes, bias instability dominates. The constant part, if left uncalibrated, beats both from the first fraction of a second. This is why a gyroscope cannot hold heading indefinitely, and why every practical system leans on an absolute heading reference, a magnetometer or a Global Navigation Satellite System (GNSS) course, to bound the drift. We make this concrete with a naive-integration experiment on a static log in fig. 1.14. The mechanization that does this properly is eq. (6.3), and the Earth-rate, transport-rate and gravity terms a long-range system carries on top of it are set out in full by [110].

![Integrating a stationary gyroscope, with true rate zero, still yields a heading that walks away: linearly from constant bias, and as sqrtt from white noise. This is why unaided gyro heading is only trustworthy over short windows.](../img/01_gyro_drift.svg)

**Figure 1.14.** Integrating a stationary gyroscope, with true rate zero, still yields a heading that walks away: linearly from constant bias, and as $\sqrt{t}$ from white noise. This is why unaided gyro heading is only trustworthy over short windows. Panel (a) is the synthetic static log (large injected turn-on bias); panel (b) is the real TUM VI `imu-static` log [287] after a $60\,\mathrm{s}$ boot-time bias calibration, so its residual drift is what survives that calibration. Source: `book/figures/01_gyro_drift.py`.

**The accelerometer, one integration deeper.** Everything above has an accelerometer twin, and the twin is worse, because position is the *double* integral of specific force. Every exponent goes up by one. A constant accelerometer bias $b_a$ grows into a velocity error $b_a t$ and a position error $\tfrac{1}{2}b_a t^2$, the quadratic growth section 1.3.3 already named the most damaging accelerometer error. White accelerometer noise does to velocity exactly what angle random walk does to heading. Its coefficient is the *velocity random walk* (VRW), the accelerometer’s twin of ARW and a number every datasheet carries, and the velocity uncertainty it produces grows as the square root of time,

$$
\sigma_v(t) = \mathrm{VRW}\,\sqrt{t}, \tag{1.12}
$$

and integrating that walk once more turns the square root into a three-halves power,

$$
\sigma_p(t) = \frac{\mathrm{VRW}}{\sqrt{3}}\,t^{3/2}. \tag{1.13}
$$

So the four growth laws a practitioner needs are $t$ and $\sqrt{t}$ for heading, and $t^2$ and $t^{3/2}$ for position. None of them levels off.

Put one device’s published numbers through eqs. (1.12) and (1.13) and the ranking falls out. The industrial part whose specification sits in table 1.1 declares a VRW of $0.041\,(\mathrm{m/s})/\sqrt{\mathrm{h}}$, so after one minute of unaided integration its white noise alone has spread velocity by about $5\,\mathrm{mm/s}$ and position by about $0.18\,\mathrm{m}$. The same part declares an in-run bias stability of $40\,\mu\mathrm{g}$. Treat that as the scale of the residual bias a calibration leaves behind and hold it constant across the minute, which is fair at this horizon because the bias-instability process is slow by definition (section 1.7.1). It is worth about $0.71\,\mathrm{m}$ of position over that minute, nearly four times the noise term, and the two curves cross at about four seconds. Below that, noise dominates. Above it, bias does, and its lead keeps widening because $t^2$ outruns $t^{3/2}$. This is the accelerometer’s version of the ranking above, and it is why an unaided dead-reckoned position is measured in seconds of usefulness rather than minutes.

**The coupling: a tilt error spends gravity.** The two sensors do not fail independently, and the way they couple is the most important fact in this section. An accelerometer reports specific force in its own axes, so before you can integrate a horizontal acceleration you have to subtract gravity, and to subtract gravity you have to know which way is down. That is the gyroscope’s job. Get down wrong by a small tilt angle $\epsilon$ and a slice of gravity, $g\sin\epsilon\approx g\epsilon$, appears in the horizontal channel as an acceleration that was never there. Gravity is large, which is what makes the mistake expensive. One milliradian of tilt, about $0.06^\circ$, leaks almost exactly $1\,\mathrm{mg}$, roughly twenty-five times the in-run bias of the part we just budgeted.

Now feed the gyroscope’s own drift into that. If the tilt error grows linearly as $\epsilon = b_g t$, the leaked acceleration is $g\,b_g\,t$, and the position error is its double integral,

$$
\Delta p(t) = \tfrac{1}{6}\,g\,b_g\,t^{3},
$$

cubic in time. The exponent belongs to the condition, not to the mechanism: this cubic is what a tilt error *growing* at the gyroscope’s bias rate costs, while a tilt error held *constant* leaks a constant acceleration and costs the familiar $t^{2}$, which is the form a tracker coasting on a fixed attitude error meets (section 6.2). Take the same $6\,^\circ/\mathrm{h}$ bias as above, now about a *horizontal* axis so that it tilts the estimated down direction instead of the heading. It reaches $0.1^\circ$ in a minute, and over that minute it is worth about $10\,\mathrm{m}$ of position, against the $0.71\,\mathrm{m}$ the accelerometer’s own bias contributes. So on the minute scale, in an unaided inertial system, the gyroscope and not the accelerometer is what ruins your position, and it does it through the accelerometer’s channel. That is why this book spends more effort on attitude than a reader arriving from a position problem expects.

One condition belongs with every growth law in this section, because without it they read far too kindly. All of them describe a coast that begins from a perfectly known state: no attitude error, no velocity error, and no error sources but the ones named. A real filter begins coasting from whatever error it was already carrying when its corrections stopped, and a standing tilt dominates everything budgeted here. Two degrees of tilt, an unremarkable attitude error for a device carried on a person, leaks a constant $0.34\,\mathrm{m/s^2}$ and is worth roughly $150\,\mathrm{m}$ in thirty seconds, against the meter-scale numbers above. So a tracker that coasts on its inertial sensors through a real outage can drift much further than this budget alone predicts (section 6.9). The difference is the error the filter brought with it, not a failure of these laws. Nor is that drift the price of every outage: on foot, holding the last reported speed and course drifts far less (table 6.3).

**Why the error is unbounded, and what is not.** There is a name for what is happening, and it has to be said precisely, because the blanket version of it is false. The quantity you are accumulating is never the quantity the sensor measures: a gyroscope reports rate and you want angle, an accelerometer reports specific force and you want velocity and position. Where nothing else constrains the accumulated value, many different error histories produce exactly the same record of rates and specific forces, so the data cannot say which one you are living in. In estimation language that state is *unobservable*, and an unobservable state has nothing pulling it back. That is the real content of the word *drift*: not a large error, but an error with no mechanism bounding it. It is three separate claims, though, and the first is the one a blanket statement throws away.

- **Roll and pitch are bounded whenever gravity is visible.** Gravity is an absolute vertical and the accelerometer measures it, so tilt error cannot grow without limit. Whenever the motion is quiet enough that specific force is mostly gravity, the measurement says which way down is and the tilt error is pulled back. Separating gravity from real acceleration is the whole craft of chapter 4, and it is why an attitude filter holds roll and pitch steady while heading walks away.
- **Heading is unobservable without a second reference vector.** Gravity pins two of the three attitude degrees of freedom and says nothing about the third, so rotation about the vertical has no reference a part of this grade can see. There is one in principle, the Earth’s own rotation, and section 12.3 shows what it is worth: the horizontal Earth rate is about $10.6\,^\circ/\mathrm{h}$ at mid-latitudes, so a gyroscope whose bias instability is $6\,^\circ/\mathrm{h}$ is being asked to resolve a signal less than twice its own drift, and it recovers north only to tens of degrees. Heading therefore drifts at the gyroscope’s bias rate until a magnetometer, a satellite-derived course, a known motion constraint, or a gyroscope good enough to sense the Earth turning supplies a second direction (section 4.1.1).
- **Velocity and position are unobservable from inertial data alone.** Nothing in a record of specific force pins where you are, so both grow by the laws above until something external lands, and what lands decides what is bounded. A velocity aid, such as a GNSS velocity fix or the zero-velocity update (ZUPT) that asserts velocity is zero during the stance phase of a footstep, bounds velocity and slows position growth, but position stays a free constant of integration until a position-class measurement pins it: a GNSS fix (chapter 5), ultra-wideband ranging to fixed anchors, a camera matched against a map, or wheel odometry snapped to a map.

The pattern is worth carrying out of this chapter. An inertial system is bounded exactly where it has an absolute reference it can actually resolve, and unbounded everywhere else. Gravity buys two angles for free. Everything else has to be paid for with another sensor, or with a better one.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[287] David Schubert, Thore Goll, Nikolaus Demmel, Vladyslav Usenko, Jörg Stückler, and Daniel Cremers. The TUM VI benchmark for evaluating visual-inertial odometry. In *2018 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, pages 1680–1687, 2018. doi: [10.1109/IROS.2018.8593419](https://doi.org/10.1109/IROS.2018.8593419).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Integration Consequences: Why Small Errors Become Big Drift", Section 1.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/integration-consequences/

```bibtex
@incollection{mohamed2026nvmt-1-5-integration-consequences,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Integration Consequences: Why Small Errors Become Big Drift}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {30--34},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/integration-consequences/}
}
```

## For AI agents

- What this is: Section 1.5 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/integration-consequences/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/integration-consequences/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
