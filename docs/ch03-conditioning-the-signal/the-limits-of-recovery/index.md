# 3.4 The Limits of Recovery: What Filtering Cannot Undo

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed pages 122 to 125.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/the-limits-of-recovery/>

> **Key Idea**
>
> Filtering recovers only corruption that is separable from the motion in time or frequency. Aliasing, vibration rectification, and clipping mix corruption in for good; then the honest move is detect, flag, and coast.

Every technique in this chapter rests on one precondition, and this short section states it so plainly that no later section can quietly violate it. Conditioning recovers a signal only when the corruption is *separable* from the motion. Separable in time, as an impulse is: rare, localized, distinguishable sample by sample. Or separable in frequency, as a vibration line is: concentrated where the motion is not. When corruption is separable you can find it and remove it, and the sections on taps and vibration are two instances of exactly that. When it is not separable, because it was mixed into the signal irreversibly before you saw it, there is no filter that undoes it. You can only detect that it happened, refuse to trust the affected samples, and tell the downstream estimator so.

> **Definition: Recoverable versus unrecoverable corruption**
>
> **Recoverable**: corruption separable from the motion in time (impulsive spikes) or in frequency (band-limited vibration outside, or cleanly beside, the motion band). A filter can isolate and remove it.
> **Unrecoverable**: corruption folded, rectified, or railed before the sample was stored, so it is now algebraically inseparable from the true signal: aliased energy, vibration-rectified DC bias, and hard clipping. No downstream filter recovers it; the correct response is detect, flag, and coast.

Three mechanisms put corruption permanently on the unrecoverable side, and each has appeared already. Aliasing folds energy from above the Nyquist frequency down into the band at sampling time (section 1.8.6); the fold is many-to-one, so the original frequency cannot be reconstructed, and the aliased content is now identical in every measurable way to real in-band motion. Hard clipping discards the part of the waveform beyond the sensor’s range; the true peak height simply was not recorded, and section 3.5 shows how little of it a reconstruction can honestly recover.

The third mechanism is vibration rectification, and it is worth the two lines of algebra because it is the least obvious. Let the accelerometer have a small even-order nonlinearity, so that a true input $a$ is reported as $a + k_2 a^2$ to lowest order. Drive it with a zero-mean vibration $a(t)$ with $\operatorname{\mathbb{E}}[a] = 0$. The reported signal’s mean is

$$
\operatorname{\mathbb{E}}\bigl[a + k_2 a^2\bigr] = k_2 \, \operatorname{\mathbb{E}}[a^2] = k_2 \, \sigma_a^2, \tag{3.4}
$$

a constant offset proportional to the vibration power $\sigma_a^2$, from an input whose average was zero. Equation (3.4) is why vibration rectification cannot be filtered out: the rectified term is a genuine DC component of the recorded signal, indistinguishable from an honest bias, and any high-pass or notch that removed it would remove real bias information too. The oscillation that produced it is recoverable; the bias it left is not. The defense is upstream, in part selection, range, and mechanical isolation, exactly where section 3.3 pointed. [247]

## 3.4.1 The hardest limit: a disturbance at DC

> **Key Idea**
>
> At zero frequency the disturbance and the reference you need share one band: gravity on the accelerometer, the bias on the gyroscope. No filter can split them. Detect, cross-check an independent reference, and gate.

The three mechanisms above share a deeper root, and isolating it explains the single hardest case a conditioning stage faces: a disturbance that lands at zero frequency, right on top of the reference the estimator depends on. Separability in frequency does not just weaken near DC. It disappears there, because two signals that are both constant cannot be told apart by any filter. Figure 3.5 lays this out on the frequency axis for both inertial sensors.

![Schematic of the frequency axis for both inertial sensors.](../img/04_dc_limit.svg)

**Figure 3.5.** Schematic of the frequency axis for both inertial sensors. On the accelerometer (top), the gravity reference lives at and just above DC, exactly where a sustained linear acceleration also sits, so no linear filter separates them: high-passing to remove the disturbance removes the reference too, while a brief, higher-frequency transient sits outside the band and is separable by a low-pass. On the gyroscope (bottom), the same trap holds at DC as well: the bias band near DC is shared by slow drift, a genuine slow rotation, and the bias the estimator is trying to track, while faster rotations stay usable. Separability returns only away from DC. Conceptual schematic, not measured data. Source: `book/figures/04_dc_limit.py`.

Start with the accelerometer, where the reference is gravity. Gravity is a constant, so in a still device it is a pure DC (zero-frequency) component of the specific force, and in a slowly tilting one it varies only at the tilt rate, low in the band. The attitude filter of chapter 4 will lean on exactly this: it will read the accelerometer’s low-frequency content as the direction of “down,” its gravity reference, and low-pass the faster motion away [203]. That low-frequency band is what makes the accelerometer trustworthy over the long run, and it is also where a low-frequency disturbance does the most damage. Suppose the device holds a sustained linear acceleration, a car on an on-ramp pulling a steady $2\,\mathrm{m/s^2}$ for several seconds. The accelerometer measures specific force, which sums gravity and the vehicle’s own acceleration and cannot separate the two (section 1.7.1). Vectorially the $2\,\mathrm{m/s^2}$ horizontal component adds to the $9.81\,\mathrm{m/s^2}$ of gravity and tilts the apparent down by $\arctan(2 / 9.81) \approx 11.5^\circ$. Because the acceleration is sustained, it lives at DC alongside gravity, and no filter separates them: high-pass to remove the disturbance and you remove the gravity reference with it; low-pass to keep gravity and you keep the disturbance.

A magnitude check catches the gross case but cannot undo it. This acceleration pushes the specific force to $\lVert\boldsymbol{f}\rVert = \sqrt{2^2 + 9.81^2} \approx 10.0\,\mathrm{m/s^2}$, a few percent above $g$, enough for a $\lVert\boldsymbol{f}\rVert = g$ test to flag the reading as contaminated. But flagging is all it can do. It cannot recover the true down direction, so the honest response is to gate the accelerometer and coast, not to filter the disturbance out. A magnitude-preserving disturbance, though, slips the check entirely: the accelerations satisfying $\lVert\boldsymbol{a}\rVert^2 = 2\,\boldsymbol{a}\cdot\boldsymbol{g}$ form a sphere in acceleration space along which the contaminated specific force still has magnitude exactly $g$, so a magnitude gate cannot see any of them. A purely horizontal acceleration like the on-ramp is not one of these, which is why the gate caught it; the blind spot is a sustained acceleration with the right component along gravity.

This is why a brief bump is recoverable but a sustained acceleration is not, even with the gate. A short, high-frequency transient sits above the gravity band: the filter’s own low-pass rejects it, or the magnitude test gates a single sample and coasts a moment. A sustained disturbance is different in kind. It shares the gravity band, so the only defense is to gate the accelerometer for its whole duration and coast on the gyroscope, which drifts the longer the reference is withheld. The same fate meets the DC bias that vibration rectification leaves behind (eq. (3.4)) and any slow thermal or stress-induced zero shift: each is inseparable in frequency from the reference itself, and the limit is worst at DC, relaxing only as the disturbance climbs away from it.

The gyroscope has the same problem, and it sits at DC as well. Its near-DC content is owned by bias: the constant offset and the slow, correlated bias-instability wander that the calibration of chapter 2 estimates and subtracts (section 2.3.1). Anything else that lives near DC is trapped with it. A slowly varying spurious rate is indistinguishable from bias drift, whether it comes from a sustained specific force coupling through $g$-sensitivity into a phantom rotation (section 1.4.3), a thermal-transient or stress-relaxation drift, or the DC term a rectified vibration leaves on the rate channel, and the bias estimator absorbs it as if it were the sensor’s own zero. Worse, a genuinely slow, sustained rotation lives in that band too: a vehicle in a long, constant-rate turn produces a steady gyro reading that a bias estimator, left running, will happily swallow as bias and so corrupt the heading. At a constant rate the two are not merely similar, they are the same number, so no operation on the gyro stream alone can tell a steady turn from a steady bias. You cannot high-pass the near-DC band clean, either, because that would erase real slow rotations along with the drift. This is exactly why online bias estimation is gated to detected stillness (section 2.3.1) rather than run continuously: during motion the near-DC band is contested, and the honest recourse is not a filter but an independent cross-check, the gravity and magnetic references an attitude filter fuses (chapter 4), deciding whether the low-frequency rate is bias to remove or motion to keep.

Both cases are the aliasing lesson restated at the opposite end of the spectrum: when a disturbance shares a band with the signal you need, no linear filter separates them, and at DC the signal you need is the gravity reference on the accelerometer and the bias estimate on the gyroscope.

> **Result: A synthetic test on both sensors**
>
> High-passing a sustained accelerometer disturbance drives the tilt error from about $6^\circ$, if you simply accept the reading, to nearly $90^\circ$ at any cutoff: the gravity reference goes with it. On the gyroscope, trusting a slow turn and rejecting it as bias land within a fraction of a degree of each other, near $18^\circ$, because the two are the same signal.

Detect the condition, cross-check against an independent reference, and gate. Do not reach for a filter that cannot exist.

The triage in table 3.1 collapses the whole chapter into one at-a-glance table: what each corruption is, whether it is recoverable, the detector that catches it, and the response. Read the technique sections that follow against it, because saturation and mechanical stress both straddle the line, and the value of their detectors is precisely that they tell you which side you are on.

**Table 3.1.** Match the response to the corruption. Separable corruption (top) is removed; corruption that was folded, rectified, or railed (bottom) is detected and flagged, never fabricated back.

| Corruption | Recoverable? | Detector | Response |
| --- | --- | --- | --- |
| Impulse, tap | Yes, in time | Hampel, median (eq. (3.1)) | Reject and repair the spike |
| Band-limited vibration | Yes, in frequency | Spectral line | Notch or adaptive cancel (eqs. (3.2) and (3.3)) |
| Aliased energy | No | (was upstream) | Fix sampling (section 1.8.6); flag |
| Vibration rectification | No | Bias tracks vibration power (eq. (3.4)) | Reduce upstream; flag |
| Near-DC disturbance | No | Shares the gravity or bias band | Cross-check reference; gate, never high-pass (section 3.4.1) |
| Hard clipping | Short gaps only | Rail plus flat-top | Short-gap infill, else coast |
| Mechanical stress step | Triggers recal | Broken invariant | Re-baseline (chapter 2) |

The rule that falls out of this is the spine of the chapter. If the corruption is separable from the signal in time or frequency, recover it. If it has been folded, rectified, or railed, do not pretend to: detect it, flag it, and let the filter coast.

## References

[203] Robert Mahony, Tarek Hamel, and Jean-Michel Pflimlin. Nonlinear complementary filters on the special orthogonal group. *IEEE Transactions on Automatic Control*, 53(5):1203–1218, 2008. doi: [10.1109/TAC.2008.923738](https://doi.org/10.1109/TAC.2008.923738).

[247] Long Pham and Anthony DeSimone. Vibration rectification in MEMS accelerometers. Analog Devices, Technical Article, 2017. URL <https://www.analog.com/en/resources/technical-articles/vibration-rectification-in-mems-accelerometers.html>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Limits of Recovery: What Filtering Cannot Undo", Section 3.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/the-limits-of-recovery/

```bibtex
@incollection{mohamed2026nvmt-3-4-the-limits-of-recovery,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Limits of Recovery: What Filtering Cannot Undo}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {122--125},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/the-limits-of-recovery/}
}
```

## For AI agents

- What this is: Section 3.4 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/the-limits-of-recovery/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/the-limits-of-recovery/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
