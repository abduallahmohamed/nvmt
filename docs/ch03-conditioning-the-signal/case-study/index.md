# 3.8 Case Study: What Conditioning Buys on Real Data

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed pages 135 to 137.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/case-study/>

> **Key Idea**
>
> On real tapped and vibrating recordings, matched tools cleaned the signal and a mismatched detector over-flagged, but the attitude error barely moved. The payoff of conditioning is the cleaned stream plus the health flag, not an attitude rescue.

The honest way to close the chapter is to run conditioning on real disturbed data and report what actually moved, including where conditioning bought less than you might hope. We take one real tap trial and one real vibration trial, run the impulse-repair stage off and then on ahead of the attitude filter the next chapter builds (section 4.2.4), used here as a black box. We make it deliberately naive: its accelerometer gate, the check that ignores the accelerometer while the device is accelerating, is disabled so it cannot defend itself. The notch is measured separately, on the signal only, and is not in the path to the filter. Then we score two separate things: what conditioning did to the signal, and what that did to the downstream state against optical truth.

The trials come from a public benchmark that logs a consumer-grade inertial and magnetic unit against optical motion-capture truth and includes deliberate tap and vibration disturbances.

**At the signal level, the tool has to match the corruption.** The accelerometer impulse detector did real work where the corruption was impulsive: it flagged and repaired far more accelerometer samples on the tap trial than on the vibration trial, because vibration is not impulsive. These are flagged samples, not a count of taps. The per-axis gyro Hampel, run on the same data, instead flagged thousands of samples on both trials, about $15\%$ of the movement phase in each, every one in the movement phase and none at rest. The tap trial has no vibration source, yet it flags at the same rate as the vibration trial, so the detector is not reacting to vibration. A flag rate of $15\%$ is far too high to be taps, so it is reading the ordinary fast rotation of deliberate handling as outliers.

> **Result: Signal-level counts on two BROAD trials**
>
> Trials from BROAD [172] (CC BY 4.0). Accelerometer flags: $726$ on the tap trial, $55$ on the vibration trial. Gyro Hampel flags: $5{,}192$ and $5{,}169$. Run on the movement phase alone, the tap-trial gyro count falls from $5{,}192$ to $150$. The notch cut the dominant line near $40\,\mathrm{Hz}$ by $13.9\,\mathrm{dB}$. All counts are flagged samples.

The cause is the detector’s noise floor, not its window. The book’s implementation keeps the local scale $S_t$ of eq. (3.1) from collapsing to zero on a smooth stretch by flooring it with one global noise estimate, taken from the sample-to-sample differences of the whole input. Here the input was the whole recording, and its long quiet rest phases pulled that floor far below the sample-to-sample variation of real motion. Wherever the local scale dipped inside the movement phase, the too-low floor let ordinary rotation cross the threshold. Run on the movement phase alone, as in fig. 3.2, the same detector with the same settings flags far fewer samples on both sensors. The low floor inflates the accelerometer count too, so the tap trial’s accelerometer count overstates the tap-driven flags. That figure prints a different statistic, accelerometer-or-gyroscope flags with the detector run on the movement phase alone, so its count is not a before-and-after partner of this one. Thousands of flags with no consistent benefit are a detector whose scale was learned on the wrong data. Measured on its own, on the vertical accelerometer axis, the notch did its job cleanly, and every stage emitted a per-sample health flag.

**At the state level, the filter barely noticed.** Even with its accelerometer gate disabled, the attitude filter was already robust to what survived conditioning, so the absolute attitude error against truth hardly moved when impulse repair was switched on, and it moved in both directions: slightly up on the tap trial, slightly down on the vibration trial. There is no rescue story, and the flat ladder stays in on purpose: it is the evidence against overclaiming. A filter with a bounded reference, gravity and the magnetic field, absorbs residual disturbance on its own.

> **Result: Attitude error, impulse repair off then on**
>
> Median and P90 against optical truth. Tap trial: $1.31^\circ / 1.97^\circ$ rose to $1.41^\circ / 2.15^\circ$. Vibration trial: $1.28^\circ / 1.89^\circ$ fell to $1.19^\circ / 1.87^\circ$.

That flat result is not a disappointment. It is what the recoverable-versus-destroyed spine (section 3.4 and table 3.1) predicts. Conditioning strips the separable corruption and flags the rest; it does not rescue an estimator that already copes. The product that matters here is the cleaned stream plus the health flag, not a headline error drop that a robust attitude filter was never going to hand you. The gyro over-flagging drives the triage table’s discipline home from the other side: an impulse detector whose noise scale was estimated on the wrong data flags thousands of samples for no consistent benefit, so matching the tool to the corruption class (table 3.1) matters, and over-eager flagging is a cost, not a benefit, consistent with conditioning nudging the tap-trial attitude slightly the wrong way rather than helping it.

> **Warning: Conditioning can make the estimate worse**
>
> An over-aggressive notch, tuned to bite harder into the spectrum, can degrade the attitude estimate, because it chews into the motion band the filter needs. More conditioning is not better conditioning: tune each stage to its corruption, confirm it against truth, and stop.

So where does the health flag earn its keep? Not here, where a bounded attitude reference forgives the residual, but downstream in chapter 6, where the tracker double-integrates the accelerometer into position with no equivalent reference to pull it back. There every disturbance the conditioning stage failed to catch accumulates, and an ablation there (section 6.11) shows conditioning cutting the P90 position error by roughly a factor of two while the tracker coasts through a satellite outage. The signal-level win that looked marginal against a robust attitude filter becomes the line between a usable and an unusable track once nothing downstream can self-correct.

Figure 3.9 puts the two levels side by side: the per-stage signal recovery, and the honest conditioning-off-versus-on attitude ladder against optical truth.

![signal-level recovery (impulses flagged, line suppressed) beside the honest impulse-repair off-vs-on attitude ladder against optical truth](../img/04_case_study.svg)

**Figure 3.9.** Conditioning on a real tap trial and a real vibration trial, measured at two levels. The signal-level panel shows the honest split: accelerometer samples flagged and repaired, far more on the tap trial, the gyro impulse detector flagging thousands of samples of ordinary fast rotation on both trials, and the notch line suppressed, with the per-sample health flag. All counts are flagged samples, and every one falls in the movement phase. The state-level panel shows the absolute attitude error against optical truth barely moving with impulse repair off versus on, because even a naive filter, its accelerometer gate disabled, already tolerates the residual. The health flag’s payoff lands downstream, in the tracker that double-integrates the signal. The dataset and numbers are given in the result boxes of section 3.8. Source: `book/figures/04_case_study.py`.

## References

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: What Conditioning Buys on Real Data", Section 3.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/case-study/

```bibtex
@incollection{mohamed2026nvmt-3-8-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: What Conditioning Buys on Real Data}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {135--137},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/case-study/}
}
```

## For AI agents

- What this is: Section 3.8 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
