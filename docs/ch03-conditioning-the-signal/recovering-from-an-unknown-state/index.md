# 3.7 Recovering from an Unknown State

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed pages 133 to 134.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/recovering-from-an-unknown-state/>

> **Key Idea**
>
> After a disturbance, assume you no longer know the true signal or whether the calibration holds. Detect it, stop trusting the bad stretch, re-establish a trusted baseline, and hand the filter a per-sample health flag instead of a guess.

Each section so far produced a detector: an impulse test, a spectral signature, a rail flag, a broken invariant. This section is the policy that consumes them. The premise is that after a disturbance you are, for some stretch, in an *unknown state*. You do not know the true signal under the corruption, and you may not know whether your calibration still holds. The wrong response is to keep emitting numbers as if nothing happened. The right response is a discipline with four moves, and it is the same discipline whether the disturbance was a tap, a burst of vibration, a clip, or a stress step.

First, *detect that you are in it*. That is what every prior section built. The value of a detector is not that it cleans the signal; it is that it changes the system’s belief about its own data from trusted to suspect. Second, *stop trusting the corrupted stretch*. Do not feed reconstructed-past-what-is-honest values into calibration or the filter; a fabricated value is worse than an absent one, because the estimator cannot tell it is fabricated. Third, *re-establish a trusted baseline* using the invariants the book has accumulated: a stillness window re-zeros the gyro (section 2.3.1), the specific-force magnitude $\lVert \boldsymbol{f} \rVert = g$ and the field magnitude $\lVert \tilde{\boldsymbol{m}} \rVert = F$ sanity-check the accelerometer and magnetometer, and a persistent break in any of them says the calibration, not the signal, is what needs resetting. Fourth, *hand the filter a health flag, not a guess*. The estimator that chapter 4 builds will know what to do with a gap: coast on prediction, widen covariance, gate the suspect measurement, re-converge when good data returns (section 4.8). What it cannot do is recognize a confident fabricated value. So the conditioning stage’s most important output is not the cleaned signal, it is the per-sample quality flag that tells the filter when to believe it.

This is how industry frames the same idea under the name fault detection, isolation, and recovery. Large redundant systems, an aircraft with a cluster of inertial units, can vote a faulty sensor out and keep flying on the others. [63] A single low-cost unit, which is the book’s usual setting, has no sibling to vote against, so its equivalent is exactly the signal-health screening above: detect the fault on the one stream you have, isolate the affected stretch, and recover by re-baselining and flagging rather than by redundancy. The machinery differs, the discipline is identical. Notice, too, that the recursive-median idea from section 3.2 reappears here as a front-end that keeps impulsive outliers from tripping the fault logic in the first place. [65] Detection, isolation, and recovery are not three chapters; they are one loop this chapter has been building all along.

> **Code Pointer**
>
> The conditioning module (`book/code`, package `nvmt`) emits, per sample, a conditioned value and a scalar quality flag: impulse rejected, vibration suppressed, rail flagged, invariant broken. The outdoor tracker of chapter 6 reads that flag to coast or down-weight exactly when the input is untrustworthy.

## References

[63] Egidio D’Amato, Vito Antonio Nardi, Immacolata Notaro, and Valerio Scordamaglia. A particle filtering approach for fault detection and isolation of UAV IMU sensors: Design, implementation and sensitivity analysis. *Sensors*, 21(9):3066, 2021. doi: [10.3390/s21093066](https://doi.org/10.3390/s21093066).

[65] Élcio Jeronimo de Oliveira, Ijar Milagre da Fonseca, and Hélio Koiti Kuga. Fault detection and isolation in inertial measurement units based on $\chi^2$-CUSUM and wavelet packet. *Mathematical Problems in Engineering*, 2013:869293, 2013. doi: [10.1155/2013/869293](https://doi.org/10.1155/2013/869293).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Recovering from an Unknown State", Section 3.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/recovering-from-an-unknown-state/

```bibtex
@incollection{mohamed2026nvmt-3-7-recovering-from-an-unknown-state,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Recovering from an Unknown State}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {133--134},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/recovering-from-an-unknown-state/}
}
```

## For AI agents

- What this is: Section 3.7 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/recovering-from-an-unknown-state/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/recovering-from-an-unknown-state/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
