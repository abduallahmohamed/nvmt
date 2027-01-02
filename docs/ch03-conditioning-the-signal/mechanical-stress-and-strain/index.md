# 3.6 Mechanical Stress and Strain: When the Mount Corrupts the Sensor

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed pages 131 to 132.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/mechanical-stress-and-strain/>

> **Key Idea**
>
> Squeeze, flex, or re-seat the mount and the sensor’s zero shifts with no visible event in the waveform. You catch it by broken consistency checks, not by shape, and the response is to re-calibrate, not to filter.

The subtlest “data collection gone wrong” is the one with no visible event in the signal’s shape. The device is clamped a little too hard, a mounting screw is torqued unevenly, the board flexes as the case warms, or someone re-seats the unit between runs. Nothing spikes and nothing rails. Instead the sensor’s own zero shifts, quietly, because the package is now under a mechanical stress it was not calibrated under. This is distinct from the thermal and EMI effects of chapter 1: the cause is mechanical, and it can appear at constant temperature with no field nearby.

## 3.6.1 The inertial side: package stress moves the bias

A MEMS inertial sensor is a tiny mechanical structure whose rest position defines its zero. Stress applied to the package, through the die attach, the solder joints, or a flexing board, transmits into that structure and moves the zero. The result is a shift in bias, and to a lesser degree in scale factor, that is repeatable for a given stress state and changes when the stress changes. The effect is well documented in the reliability literature: package and mounting stress is a recognized contributor to zero-rate-output drift in MEMS gyroscopes, which is why manufacturers specify controlled solder profiles and a stress-relaxation wait before factory calibration, and why a board redesign that moves a mounting hole can move the bias. [101, 351] At the extreme, mechanical shock is a stress event of its own. A controlled drop test on a three-axis MEMS gyroscope measured a bias shift of $-5.76\%$, a scale-factor shift of $-1.02\%$, and a quadrature-error shift of $-3.74\%$ after a single $6000\,g$ shock [83], a permanent step rather than a transient. Push harder and the structure itself fails: published shock testing puts functional failure, from stiction or a fractured comb, at around a few thousand $g$, and outright package failure at roughly twice that [180]. That frames how much margin a consumer part really has against a tile-floor drop.

You do not see the stress; you see its consequence, so detection is by consistency rather than by waveform. A body-fixed bias step is what a re-seat or a torqued mount produces: the sensor’s rest reading jumps to a new constant and stays there. That is exactly the signature the online bias tracking of chapter 2 is built to catch. A stillness-gated bias estimate that suddenly disagrees with its own recent history, by more than its noise floor allows, is announcing that the zero moved (section 2.3.1). The conditioning increment here is to read that disagreement as a *stress event*, a step change in the calibration itself, rather than as drift to be slowly absorbed. Slowly absorbing a step bakes the mount’s new error into your model; recognizing it as an event lets you re-baseline deliberately.

## 3.6.2 The magnetometer side: two mechanisms, one signature

Mechanical stress reaches the magnetometer through two distinct paths, and it is worth keeping them separate because they call for different responses. The first is intrinsic to the sensor die: stress on a solid-state magnetic sensor changes its offset and its sensitivity through the same package-stress physics that moves an inertial bias, a stress-dependent shift in the sensing element itself. [118] The second is geometric and external: any mechanical change that moves the sensor relative to the ferrous and magnetized parts around it, a re-seat, a bent bracket, a shock that re-magnetizes a nearby component, changes the hard-iron and soft-iron field the sensor sees. That is not a change in the sensor at all. It is a change in the calibration’s assumptions, and it means the hard-iron offset you fit last is now wrong.

Both mechanisms show the same diagnostic signature, which is what makes the magnetometer easy to check. A correct calibration keeps two invariants: the corrected field magnitude equals the local reference $F$ (the norm check, section 1.6.4), and the inclination matches the local geomagnetic dip. A stress event breaks them. When the corrected norm or the inclination departs its reference and stays off it, the calibration has expired. The response follows the mechanism. A geometric shift is a new hard-iron, so the correct action is to re-run the online hard-iron estimation of chapter 2 against the current mount (section 2.2.5), not to treat the disturbance as a transient to gate. A transient passes and the invariants recover on their own; a stress event persists, and the invariants only recover after you re-baseline. Telling the two apart is exactly the persistence test the calibration chapter already gave you. Figure 3.8 shows the shared mechanical signature: at a single mount event the inertial bias steps and the magnetometer’s field norm breaks together.

![a stress event: simultaneous IMU bias step and magnetometer field-norm break (documented-synthetic)](../img/04_stress.svg)

**Figure 3.8.** At one mechanical event the inertial bias steps to a new constant and the corrected magnetometer norm departs from its reference, the two signatures of a mount under stress. The board-flex model is documented-synthetic; no commercial-safe real stress dataset exists, and this is disclosed in the provenance sidecar. Source: `book/figures/04_stress.py`.

> **Field Note: A calibration has an expiry date, and it is stamped “re-mount”**
>
> After a re-seat, a tightened bracket, or a hard knock, treat the calibration as invalid by default: check the bias against its history and the field norm and inclination against the reference, then re-baseline. Read over months, the same check reveals aging sensors (section 13.9); read across hardware revisions, a changed assembly (section 13.8).

## References

[83] Rui Feng, Jiong Wang, Wei Qiao, Fu Wang, Ming Zhou, Xinglian Shang, Lei Yu, Liuhui Zhou, and Shuwen Guo. Real-time built-in self-test of MEMS gyroscope based on quadrature error signal. *Micromachines*, 12(9):1115, 2021. doi: [10.3390/mi12091115](https://doi.org/10.3390/mi12091115).

[101] Waqas Amin Gill, Ian Howard, Ilyas Mazhar, and Kristoffer McKee. A review of MEMS vibrating gyroscopes and their reliability issues in harsh environments. *Sensors*, 22(19):7405, 2022. doi: [10.3390/s22197405](https://doi.org/10.3390/s22197405).

[118] Bruno Hälg. Piezo-Hall coefficients of $n$-type silicon. *Journal of Applied Physics*, 64(1):276–282, 1988. doi: [10.1063/1.341422](https://doi.org/10.1063/1.341422).

[180] Jue Li, Mikael Broas, Joonas Makkonen, Toni T. Mattila, Jussi Hokka, and Mervi Paulasto-Kröckel. Shock impact reliability and failure analysis of a three-axis MEMS gyroscope. *Journal of Microelectromechanical Systems*, 23(2):347–355, 2014. doi: [10.1109/JMEMS.2013.2273802](https://doi.org/10.1109/JMEMS.2013.2273802).

[351] Pengfei Xu, Zhenyu Wei, Lu Jia, Yongmei Zhao, Guowei Han, Chaowei Si, Jin Ning, and Fuhua Yang. ZRO drift reduction of MEMS gyroscopes via internal and packaging stress release. *Micromachines*, 12(11):1329, 2021. doi: [10.3390/mi12111329](https://doi.org/10.3390/mi12111329).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Mechanical Stress and Strain: When the Mount Corrupts the Sensor", Section 3.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/mechanical-stress-and-strain/

```bibtex
@incollection{mohamed2026nvmt-3-6-mechanical-stress-and-strain,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Mechanical Stress and Strain: When the Mount Corrupts the Sensor}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {131--132},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/mechanical-stress-and-strain/}
}
```

## For AI agents

- What this is: Section 3.6 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/mechanical-stress-and-strain/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/mechanical-stress-and-strain/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
