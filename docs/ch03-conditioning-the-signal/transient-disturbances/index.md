# 3.2 Transient Disturbances: Taps, Knocks, and Impacts

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed pages 114 to 118.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/transient-disturbances/>

> **Key Idea**
>
> A tap is a rare, short, large spike, not noise. Averaging smears it; a median-based detector finds the few bad samples and replaces only those. A tap fills every frequency at once, so it is separable in time, never in frequency.

The most common corruption in handheld and wearable data is also the easiest to mistake for signal: a short, high-energy impulse. A finger taps the case. The phone is set down hard. A foot strikes pavement and the shock travels up the mount. Each event injects a spike that lasts a few milliseconds and reaches an amplitude the real motion never does. On an accelerometer a knock can hit several $g$; on a gyroscope the same mechanical shock couples through $g$-sensitivity into a phantom rotation (section 1.8.3). The spike is not noise in the statistical sense. It is a rare, structured, deterministic event riding on top of an otherwise well-behaved signal.

That distinction dictates the tool. Noise is small and everywhere, so you average it down. An impulse is large and localized, so averaging is exactly wrong: a mean or a low-pass filter spreads the spike’s energy across its whole window, replacing one bad sample with a dozen slightly-bad ones and smearing the true motion underneath. What you want is an operator that ignores the outlier instead of blending it in.

> **Field Note: A tap is not noise**
>
> A low-pass filter is linear: it spreads the impulse over its own impulse response, turning a one-sample error into a ringing tail while rounding off the real motion. Impulses call for a *nonlinear*, order-statistic tool. Match the tool to the corruption, not to your habit.

## 3.2.1 Detecting and repairing impulses

The order-statistic workhorse is the running median. Over a sliding window of half-width $k$, the median filter replaces each sample with the median of its neighborhood,

$$
y_t = \operatorname{med}\{x_{t-k}, \dots, x_{t}, \dots, x_{t+k}\}.
$$

Because the median is decided by the middle-ranked value, a single wild sample cannot move it: the spike is outvoted by the ordinary samples around it. The median filter removes impulses while preserving edges that a low-pass filter would round off, which is why it is the classical first reach for impulsive corruption. [119] Its cost is bluntness. It has one knob, the window width, and a window wide enough to erase a long spike will also flatten short real features.

The sharper tool separates the two decisions the median filter conflates: *which* samples are corrupt, and *what* to do about them. The Hampel filter makes the detection explicit. In the same sliding window it computes the median $m_t$ and the median absolute deviation (MAD) about it, scaled to estimate the local standard deviation,

$$
S_t = 1.4826 \cdot \operatorname{med}\bigl\{\, |x_i - m_t| \; : \; |i - t| \le k \,\bigr\}, \tag{3.1}
$$

where the constant $1.4826$ makes $S_t$ consistent with the standard deviation for Gaussian data. [242] A sample is declared an outlier when it sits more than $n_\sigma$ robust deviations (eq. (3.1)) from the local median, $|x_t - m_t| > n_\sigma S_t$, and only then is it replaced, by the median $m_t$. Samples that pass the test are left untouched. With $n_\sigma$ around $3$, the Hampel filter deletes genuine spikes and returns the real signal unmodified everywhere else, which is precisely what the median filter, editing every sample, fails to do. Both the median and the deviation are robust order statistics, so the detector does not itself get dragged off by the very spike it is trying to catch. Figure 3.2 shows the detector at work on a real tapped recording, with the flagged impulse windows shaded and the repaired trace laid over the corrupted one.

![tap-corrupted trace with detected impulse windows shaded and the repaired signal overlaid](../img/04_transients.svg)

**Figure 3.2.** A real tap-corrupted accelerometer trace from the BROAD tapping trial [172], with the Hampel-detected impulse windows shaded and the repaired signal overlaid. The shaded windows mark samples flagged on any axis of either sensor, so a window can show no change on the plotted axis. The sharp spike is repaired by the local median, and the surrounding rotation, which the median tracks, is left untouched. Right after the repaired sample comes a post-impact transient, which passes the Hampel test and is kept. The spike and its transient together span about ten milliseconds and are broadband. The flagged count in the panel is a count of samples, not taps: accelerometer or gyroscope flags on any axis, over the movement phase of the trial. The peak is the magnitude of the three-axis specific force. The case study (section 3.8) reuses this trial but counts accelerometer flags alone, with the detector run over the whole recording, so its count is a different statistic. Source: `book/figures/04_transients.py`.

Two practical points decide whether this helps or hurts in the field. First, the window must be short relative to the motion you care about and long relative to the impulse, a gap that exists for taps and footfalls because they are milliseconds against a motion band of a few hertz, but that closes if you widen the window carelessly. Second, the detector’s threshold $n_\sigma$ is a tradeoff you own: lower it and you catch small spikes at the risk of editing real peaks, raise it and you protect the peaks at the risk of passing a spike to the filter. Report the tradeoff honestly with the same non-naive metrics the book uses everywhere: the median residual will look clean long before the long tail does.

> **Warning: Repair is not a licence to invent**
>
> The local median is a fair stand-in for one spike. Over a long run it is your model talking, not the sensor. When a knock swamps the window, flag the stretch rather than paint over it (section 3.7).

## 3.2.2 The tap in the frequency domain

The time-domain median is the right tool for a reason worth making explicit, because it is the same reason a notch is the wrong one. Look at a tap in the frequency domain and it has almost no single frequency to speak of. A pulse a few milliseconds long spreads its energy across the whole spectrum, out to roughly the reciprocal of its duration, hundreds of hertz for a millisecond-scale knock; in the limit an ideal impulse has a perfectly flat, white spectrum. There is no line to null, because the tap is not at any one frequency. It is at all of them at once, blanketing the motion band and everything above it.

That is precisely why a frequency-domain filter cannot help. A low-pass or a notch removes energy in a band, but the tap’s energy is in every band, so any filter aggressive enough to attenuate it would gut the real motion along with it. The tap is separable from the motion in *time*, where it is a rare, localized event, and not in frequency, where it is everywhere. That is the whole justification for the order-statistic detector: it works in the one domain where the corruption is actually separable.

A tap and a vibration line are duals across the time-frequency plane, and seeing both at once tells you which tool to reach for. A spectrogram, the magnitude of a short-time Fourier transform, plots energy against both time and frequency at once: a tap paints a vertical broadband stripe, energy at every frequency for one brief instant, while a motor or a controlled buzz collapses onto a single spectral line, energy at one frequency for all time. Real road vibration is messier than that clean line, a broadband roughness floor with removable lines riding on it rather than a single pure tone, which is why section 3.3 treats both a line and a broad hump. Its removable structure is still frequency-concentrated, though, and the tap remains the one thing that fills every frequency at a single instant. Figure 3.3 shows the contrast on real data. The vertical stripe is what a median or Hampel filter catches; the spectral line is what the notch of the next section removes. One caution carries over from chapter 1: a tap’s energy runs well past the motion band and even above the Nyquist frequency, so its high-frequency tail folds back into the band as aliasing (section 1.8.6), a fold no median filter can undo. Sample and anti-alias for the impacts you expect, not only for the motion you want.

![Time-frequency contrast of the two most common inertial corruptions.](../img/04_tap_spectrum.svg)

**Figure 3.3.** Time-frequency contrast of the two most common inertial corruptions. A tap deposits energy at every frequency for a single instant, here a broadband spectrum (spectral flatness $\approx 0.54$) over about $10\,\mathrm{ms}$, a vertical broadband stripe with no line to notch, so it is separable only in time, by the median or Hampel detector. A controlled vibration is its dual, a sharp spectral line, here near $39\,\mathrm{Hz}$, separable in frequency by the notch of section 3.3; real road vibration adds a broadband roughness floor beneath such lines. Real tapped and vibration-corrupted segments. Source: `book/figures/04_tap_spectrum.py`.

The magnetometer meets the same problem from the field side rather than the mechanical side, and it already has a home. A passing magnet or a switching current injects a transient into the field reading, and chapter 2 showed why you must detect and *gate* that transient rather than absorb it into a calibration (section 2.2.6). The impulse detector here is the inertial analog of that gate. The mechanism differs, a mechanical shock versus a magnetic disturbance, but the discipline is identical: recognize the event, refuse to trust the corrupted samples, and keep the event out of anything you estimate slowly.

## References

[119] Shipeng Han, Zhen Meng, Olatunji Omisore, Toluwanimi Akinyemi, and Yuepeng Yan. Random error reduction algorithms for MEMS inertial sensor accuracy improvement—a review. *Micromachines*, 11(11):1021, 2020. doi: [10.3390/mi11111021](https://doi.org/10.3390/mi11111021).

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[242] Ronald K. Pearson, Yrjö Neuvo, Jaakko Astola, and Moncef Gabbouj. Generalized Hampel filters. *EURASIP Journal on Advances in Signal Processing*, 2016(1):87, 2016. doi: [10.1186/s13634-016-0383-6](https://doi.org/10.1186/s13634-016-0383-6).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Transient Disturbances: Taps, Knocks, and Impacts", Section 3.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/transient-disturbances/

```bibtex
@incollection{mohamed2026nvmt-3-2-transient-disturbances,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Transient Disturbances: Taps, Knocks, and Impacts}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {114--118},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/transient-disturbances/}
}
```

## For AI agents

- What this is: Section 3.2 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/transient-disturbances/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/transient-disturbances/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
