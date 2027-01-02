# 3.3 Continuous Vibration: Motors, HVAC, and the Road

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed pages 119 to 121.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/continuous-vibration/>

> **Key Idea**
>
> Vibration is a standing hum that shows up as lines or humps in the spectrum. Find it first, then notch it out or cancel it adaptively, at a phase cost. Its oscillation is recoverable; the constant bias it can leave behind is not.

Where a tap is a single event, vibration is a standing condition. A drone’s motors, a car’s engine and tires, an HVAC blower, a robot’s own actuators: each drives a persistent oscillation into the mount that rides on the inertial signal for as long as the machine runs. Unlike an impulse, it does not stand out sample by sample. It hides inside the signal’s ordinary amplitude and reveals itself only in the frequency domain, as one or more lines, a motor turning at a fixed rate, or a broad hump, road roughness, sitting on top of the motion spectrum.

Two facts from chapter 1 bound what this section is allowed to claim, and it is worth stating them before proposing any filter. First, if the vibration energy sat above your Nyquist frequency and your anti-alias filter did not stop it, it has already folded into the motion band and is gone (section 1.8.6). No filter here recovers it, because the information was destroyed at sampling. Second, the first defense against vibration is mechanical and was covered as placement: stiff mounting, isolation, keeping the sensor off the resonant part of the board (section 1.8.3). This section picks up only what is left after both of those: real vibration energy, correctly sampled, sitting inside the band alongside the motion, which you now have to suppress without damaging the motion it overlaps.

## 3.3.1 Characterize before you filter

You cannot notch a line you have not located. The first step is always a power spectral density of a representative corrupted segment, read against what you know about the platform. A brushless motor at a known rate puts a line at a predictable frequency and its harmonics. An engine idles at a band that moves with throttle. Road vibration is broad and shifts with speed. The spectrum tells you which of these you have, whether the offending energy is a narrow line you can excise or a broadband hump tangled with the motion, and, critically, whether the vibration lives outside the motion band, a clean kill, or inside it, a costly compromise. Figure 3.4 shows the before and after for a real vehicle segment.

![PSD of a vibration-corrupted segment with the line marked, and the post-filter PSD](../img/04_vibration_psd.svg)

**Figure 3.4.** Power spectral density of a real vibration-corrupted vehicle inertial segment. A vehicle vibration line near $15\,\mathrm{Hz}$ stands clear of the low-frequency motion band; a notch removes it, here by about $14\,\mathrm{dB}$, while leaving the motion and the broadband floor, at a phase cost near the notch that the text describes. Real comma2k19 vehicle log. Source: `book/figures/04_vibration_psd.py`.

## 3.3.2 Fixed and adaptive notches

When the offending energy is a narrow line at a known, stable frequency $f_0$, the direct tool is a notch filter: a filter with a deep, narrow null at $f_0$ and near-unity gain everywhere else. A second-order digital notch has the form

$$
H(z) = \frac{1 - 2\cos(\omega_0)\,z^{-1} + z^{-2}} {1 - 2r\cos(\omega_0)\,z^{-1} + r^{2} z^{-2}}, \qquad \omega_0 = 2\pi f_0 / f_s, \tag{3.2}
$$

where $f_s$ is the sample rate and the pole radius $r$, just inside the unit circle, sets the notch width: $r$ close to $1$ gives a narrow, surgical null, a smaller $r$ a wider, gentler one. Equation (3.2) places its zeros exactly on the unit circle at $\pm\omega_0$ to kill the line, and its poles just inside at the same angle to keep the rest of the response flat.

The notch is cheap and effective, and it is not free. A null at $f_0$ drags the phase around $f_0$, and if any real motion lives near that frequency the notch delays and distorts it. This is the honest cost the skeptic asks about: narrower notches confine the damage to a smaller band but ring longer in time, wider notches settle faster but chew a bigger hole in the spectrum. There is no setting that removes an in-band line for free. When the motion and the vibration genuinely overlap in frequency, notching trades a vibration error for a phase error, and whether that is a good trade depends on what the downstream estimator does with phase.

Real machines rarely hold a fixed rate. When $f_0$ drifts, an engine changing speed or a motor under varying load, a fixed notch slips off the line and stops working. The fix is to let the filter track. An adaptive filter adjusts its own coefficients to cancel the correlated interference as its frequency wanders. The least-mean-squares update is the standard workhorse,

$$
\boldsymbol{w}_{t+1} = \boldsymbol{w}_t + \mu \, e_t \, \boldsymbol{x}_t, \tag{3.3}
$$

where $\boldsymbol{w}_t$ are the filter weights, $\boldsymbol{x}_t$ a reference correlated with the vibration, $e_t$ the residual after cancellation, and $\mu$ a step size trading convergence speed against steady-state error. Given a reference for the interference, a tachometer or wheel-speed signal, or even a self-generated oscillator locked to the tracked line, eq. (3.3) drives the weights to subtract whatever in the inertial signal correlates with that reference, and follows the line as it moves. This is the tool of choice for vehicle and motor vibration whose frequency changes with operating condition [310]. Where no external reference exists, spectral subtraction offers a reference-free alternative: estimate the vibration’s spectrum during a segment you believe is motion-quiet, then subtract that spectral template from the running signal. It is more fragile than a tracked notch, because it assumes the vibration spectrum you measured still holds, but it needs no tachometer.

## 3.3.3 When vibration becomes a bias

Vibration has a second, quieter effect that no notch or adaptive filter can touch, and it is important enough that the honesty section returns to it. A symmetric, zero-mean vibration should average to nothing. On a real accelerometer with any even-order nonlinearity it does not: the sensor rectifies part of the oscillation into a constant offset that looks exactly like a bias. This vibration rectification error grows with vibration power, and once it is in the signal it is indistinguishable from a real bias, so it cannot be filtered out after the fact. [247, 367] We derive it in section 3.4, where it takes its place on the destroyed side of the line. For now, note the asymmetry it creates: the oscillating part of vibration is recoverable by the filters above, but the DC shift it leaves behind is not, and the only real defense is upstream, choosing a part and a range that rectify less and keeping the vibration out of the sensor in the first place.

There is a related effect worth flagging without teaching here. Under vibration, the angular-rate and specific-force references you integrate to track attitude do not commute sample to sample, and the rectified cross-terms bias the integrated attitude. Correcting that is coning and sculling compensation. It belongs to the strapdown mechanization, whose form in this book is eq. (6.3) and whose full treatment, including the coning and sculling corrections themselves, is standard reference material [281, 282]. It is not signal conditioning. The point for this chapter is only the motivation: vibration bites even when its average is zero, which is one more reason to suppress it at the signal level and to respect the placement and sampling discipline that keeps it out.

> **Warning: Undersampled vibration is already lost**
>
> A line above the Nyquist frequency that escaped the anti-alias filter now masquerades as real motion at a lower frequency (section 1.8.6). When you find in-band energy you cannot explain, suspect aliasing before the motion, and check the sampling before you reach for a notch.

## References

[247] Long Pham and Anthony DeSimone. Vibration rectification in MEMS accelerometers. Analog Devices, Technical Article, 2017. URL <https://www.analog.com/en/resources/technical-articles/vibration-rectification-in-mems-accelerometers.html>.

[281] Paul G. Savage. Strapdown inertial navigation integration algorithm design part 1: Attitude algorithms. *Journal of Guidance, Control, and Dynamics*, 21(1):19–28, 1998. doi: [10.2514/2.4228](https://doi.org/10.2514/2.4228).

[282] Paul G. Savage. Strapdown inertial navigation integration algorithm design part 2: Velocity and position algorithms. *Journal of Guidance, Control, and Dynamics*, 21(2):208–221, 1998. doi: [10.2514/2.4242](https://doi.org/10.2514/2.4242).

[310] Bondan Suwandi, Teruaki Kitasuka, and Masayoshi Aritsugi. Vehicle vibration error compensation on IMU-accelerometer sensor using adaptive filter and low-pass filter approaches. *Journal of Information Processing*, 27:33–40, 2019. doi: [10.2197/ipsjjip.27.33](https://doi.org/10.2197/ipsjjip.27.33).

[367] Shaolin Zhang, Zhi Li, Qiu Wang, Yuanxia Yang, Yongzhen Wang, Wen He, Jinquan Liu, Liangcheng Tu, and Huafeng Liu. Analysis of the frequency-dependent vibration rectification error in area-variation-based capacitive MEMS accelerometers. *Micromachines*, 15(1):65, 2024. doi: [10.3390/mi15010065](https://doi.org/10.3390/mi15010065).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Continuous Vibration: Motors, HVAC, and the Road", Section 3.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/continuous-vibration/

```bibtex
@incollection{mohamed2026nvmt-3-3-continuous-vibration,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Continuous Vibration: Motors, HVAC, and the Road}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {119--121},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/continuous-vibration/}
}
```

## For AI agents

- What this is: Section 3.3 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/continuous-vibration/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/continuous-vibration/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
