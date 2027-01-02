# 10.4 Per-Satellite Integrity and Correlated Errors

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 407 to 411.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/per-satellite-integrity-and-correlated-errors/>

> **Key Idea**
>
> Per-satellite fusion judges each satellite with its own test, so one bad signal is rejected and the epoch survives. The position-level gate mostly passes the fault. Errors correlated over time need their own state or differencing, and that state works in a loose filter too.

Section 6.7 gave the loosely-coupled tracker a gate. Form the Mahalanobis distance of the incoming fix against the filter’s own prediction, and if it is too far away, throw it out. That gate works, but it has one structural weakness that no amount of tuning fixes: it judges the whole epoch at once. The receiver has already blended every satellite it used into three numbers. When one reflected signal has corrupted that blend, the only option is to discard everything, including the four or six perfectly good satellites that were mixed in with the bad one. In a canyon the bad satellite is a persistent feature of the street, so throwing away every epoch that contains one means throwing away the whole street.

And discarding is the better of the two outcomes. An epoch-level statistic only fires when the blended position looks wrong enough. A single satellite biased by tens of meters often does not move a blended position that far. So the more common result is that the fix passes and the contamination enters the state unchallenged. Figure 10.4 shows precisely that. At almost every faulted epoch the position-level test passes, and the tracker accepts a fix displaced by a median of six and a half meters. A test that cannot see which satellite is wrong is not merely coarse. Often it does not fire at all.

**One statistic per satellite.** Fusing per satellite gives each satellite its own scalar residual, so each gets its own test. Form the residual’s normalized square, $\boldsymbol{\nu}_k^2/S_k$, where $S_k = \boldsymbol{h}_k^{\!\top} \boldsymbol{P} \boldsymbol{h}_k + \sigma_k^2$ is the variance the filter expects that residual to have. If the satellite is behaving, that quantity follows a chi-square distribution with a single degree of freedom. The thresholds are therefore 3.84 at the ninety-fifth percentile and 6.63 at the ninety-ninth. Those are the same two confidence levels section 6.6 already adopted. A horizontal position needed two degrees of freedom, where the corresponding numbers were 5.99 and 9.21.

Those are the nominal levels, and an operational gate is usually set looser than any of them. Rejecting a good measurement costs you accuracy on every clean epoch, while the faults you are hunting are rare. So a gate tuned to the nominal level throws away far more good data than bad. The implementation behind fig. 10.4 gates at 10.83, the one-degree-of-freedom point for 99.9 percent. On that run it rejects one clean measurement in a thousand while still catching 97 percent of the faulted ones. Quote a gate with the level it was set at, not the level its distribution is named after. Figure 10.4 shows one epoch tested this way beside the same epoch judged as a whole.

Weighting is the other half of the same idea, and it costs nothing. Section 5.7 showed that two quantities the receiver already reports strongly predict a satellite’s expected range error: its carrier-to-noise density ratio and its elevation. Low, weak satellites are the ones arriving through obstructions and reflections. So $\sigma_k$ should not be a constant. Set it per satellite from those two indicators, and the filter relies most on the satellites that deserve it before any test rejects anything. Rejection then becomes the second line of defence rather than the first. This is the same ladder section 5.8 built outside the filter. It now operates inside it, on the individual measurements rather than on the solved position.

**The redundancy is not just the satellite count.** This test can work in situations where chapter 5’s snapshot integrity check cannot. A standalone receiver testing its own consistency has only the satellites themselves to work with. With four unknowns, it needs five satellites before a fault can even be detected and six before the faulty one can be identified. That is why section 5.7.2 warned that a four-satellite fix is unmonitored rather than merely marginal [240]. A filter brings something the snapshot does not have: a prediction that was formed without reference to this epoch’s satellites at all. The inertial propagation is itself evidence, so the filter can test a satellite with far fewer other satellites in view [110].

That same advantage has a weakness. A filter tests a measurement against its own prediction, so it can quietly absorb a fault that grows no faster than the states themselves. The prediction bends to follow the fault, the residual stays small, and the gate never fires. Slow faults are precisely the ones per-epoch gating is worst at.

The remedy is not a better threshold. One option is a longer memory: a monitor that accumulates residual behaviour over a window rather than judging each epoch fresh. The other is a different test altogether, and its named form is solution separation. Instead of asking whether a residual is surprising, it computes the estimate from all the measurements and again with each suspect one held out, and asks whether the answers have drifted apart. A fault the innovation test has already absorbed into the state still moves the full solution away from the sub-solution that never saw it [333].

> **Warning: A rejected satellite is cheap; an accepted bad one is not**
>
> Skipping one scalar update makes rejection cheap, but order matters. A satellite processed after a faulty one is tested against a state the fault already shifted, so the faulty one can pass and a good one be gated out. An undetected fault also contaminates the state, so the next epoch’s tests are corrupted too [332]. The coupling that spreads good information (section 10.3) spreads bad information just as readily.

![Reject the satellite, keep the epoch. Each satellite carries its own normalised innovation and its own gate, so the one corrupted measurement is excluded and the other six still correct the filter.](../img/09_integrity.svg)

**Figure 10.4.** Reject the satellite, keep the epoch. Each satellite carries its own normalised innovation and its own gate, so the one corrupted measurement is excluded and the other six still correct the filter. The two tests in the top row are deliberately on separate axes with separate degrees of freedom. They are different tests, and the per-satellite gate does not apply to the whole fix. The per-satellite gate is drawn at the operational threshold rather than at either confidence level quoted above; the end of this section explains the difference. The position-level statistic of section 6.7 passes here. So the contaminated fix is not discarded but accepted, and the tracker takes a position displaced by a median of six and a half meters. Below, the same filter with the gate disabled. The fault drives the error out to several meters and keeps shifting the innovations for ten seconds after it ends, because an accepted fault does not stay in its own epoch. Synthetic scenario with an injected fault. Source: `book/figures/09_integrity.py`.

Rejecting a bad satellite deals with a measurement that is wrong. The harder case is a measurement that is not wrong at all, merely not independent of the one before it. A satellite’s range error is dominated by the atmosphere the signal passed through and the surroundings it reflected off, and neither of those changes completely between epochs. Section 5.7 established that the error persists over tens of seconds to minutes. Handling it is the second thing the loosely-coupled tracker could not do. Chapter 6 could only inflate its measurement covariance until the filter trusted the fixes less, and it deferred the rigorous remedies to a tighter-coupled filter. This section supplies them.

**The direction of the error is the part to get right.** A filter fed a correlated sequence while assuming independence counts the same evidence repeatedly. Each measurement is treated as new when much of it is the previous measurement restated. The covariance then shrinks faster than the error does, and the filter becomes over-confident. That is the dangerous direction, because an over-confident filter rejects the good measurements that would have corrected it. Section 6.6’s consistency statistics exist to expose that failure. Equation (8.2) already worked out how much a correlated sequence over-counts, for a learned motion model’s successive windows. That identity is about correlated sequences and not about motion models, so it applies here unchanged. With satellites, though, we can do better than inflating a covariance. We know the physical shape of the correlation, so we can model it.

First, over-confidence affects a number this section has already printed. The chi-square values above are *confidence levels*: they say how often a healthy measurement should fail the test. An operational threshold also has to survive the filter’s own bad moments. Consider a filter that has drifted through a long stretch of poor visibility when the sky reopens. It carries an error its covariance does not admit, so every satellite’s residual looks impossible at once. The whole epoch is rejected, and the filter is locked out of precisely the measurements that would have rescued it. It then drifts further, which makes the next epoch worse.

This was measured on one synthetic drive, repeated with forty different sets of sensor noise and with the process noise left at its nominal value. A track counts as lost when its median error over the final open-sky segment is above a hundred metres. Gating at the ninety-fifth percentile loses the track in $24$ of the forty runs, at the ninety-ninth in $15$, and at the 99.9th in $10$. A wider gate helps, and it is not a cure. Setting the process noise to four times nominal, as section 10.11 does, helps more: on the same forty runs the losses fall to one, none and none. Chapter 6 already made this separation at the position level: it quoted the ninety-fifth and ninety-ninth percentiles as confidence levels while gating at the 99.9th. The same separation applies here per satellite. Pick the threshold for the worst state your filter will legitimately be in, not for the best one.

Over-confidence is not the only price. The second is easier to miss because it does not look like a covariance problem at all: a neglected correlation can *bias* an estimated state outright. Land-vehicle navigation supplies a clean example. The errors in successive odometer pulse increments are correlated. A filter that treats them as independent produces a lever-arm estimate that converges confidently to the wrong value, and the named repair is stochastic cloning [235]. Section 8.7.2 built that same machinery for a learned motion model’s window [225]. The general lesson is this: when an augmented state settles somewhere and stays there, a correlation you did not model is among the first things to suspect. From the outside, this failure looks like a wrong answer held confidently.

**Remedy one: give the correlated error its own state.** The natural model for an error that decays toward zero over a characteristic time is a first-order Gauss-Markov process, $\dot{b}_k = -b_k/\tau + w_k$, with $\tau$ the correlation time and $w_k$ white. Give each tracked satellite such a state and append it to eq. (10.2). Its column in the measurement row is a one, alongside the clock bias’s one, because both add directly to the range. The filter then estimates the slowly-varying part of each satellite’s error instead of treating it as noise.

Two properties of this augmentation decide whether it is worth having. The first is that, at any single epoch, a per-satellite bias cannot be told apart from that satellite’s own range: $m$ measurements cannot separate $m$ bias states from three position components and a clock. Nothing is observable instantaneously. The augmentation works because the states move differently over time. The bias moves slowly by construction, and position and clock move under their own dynamics. The inertial propagation also supplies a prediction that owes nothing to the satellites. So the correlation time is not a tuning knob here. It is the assumption that makes the estimate possible.

The second is bookkeeping that implementations routinely get wrong. Satellites rise and set, so these states are created and removed during operation. A newly acquired satellite’s bias state has to be initialized at the process’s stationary variance, $q\tau/2$ for driving density $q$, rather than at zero or at some inherited value. Initialize it too small and the filter will refuse the first corrections from a satellite it has every reason to trust.

> **Warning: A conservative parameter is not the same as a conservative filter**
>
> Picking the pessimistic end of a correlation time’s plausible range does not make the filter safe. The covariance is not monotone in the Gauss-Markov parameters, so bounding them does not bound the error. A guaranteed overbound needs a model built for that purpose [175]. Verify with the consistency statistics of section 6.6; cautious inputs do not guarantee cautious outputs.

**Remedy two: difference the correlation away.** The alternative is to stop modelling the correlated error and eliminate it. Subtracting consecutive measurements from the same satellite cancels whatever was common to both and leaves a residual that is much closer to white. The technique is old and well founded [45]. Section 10.2 showed its between-satellite version, which cancels the receiver clock instead of the atmosphere.

Differencing is not free either, and it has four specific costs. The differenced measurement is a function of two epochs, so it carries latency and must be handled as such. The subtraction is numerically delicate when the correlated part dominates. The filter’s parameters no longer mean what they meant, since the noise being described is a difference of noises. And the white part of the original error does not cancel. It adds, and an implementation that forgets this is under-weighting its own noise [245]. That same work is the source of the direction quoted above. On real kinematic data a standard filter’s covariance came out optimistic, while a consider-style treatment came out slightly pessimistic. That is the trade you should expect and the one you should prefer.

**Which one, and the thing this beat proves.** Augment when you want the error itself, for instance to hand a per-satellite bias estimate to a monitor. You must also be able to afford the states and have a defensible correlation time. Difference when the correlation is strong, you have no trustworthy $\tau$, and you care about consistency more than about the nuisance parameter’s value. Both beat inflating the covariance and hoping, which is what a filter without either does.

This also confirms the chapter’s thesis. Nothing about a correlated-error state requires raw pseudoranges. A loosely-coupled filter fusing finished position fixes could carry a correlated-error state for the fix itself, on exactly this pattern, and would be better for it. The remedy is a move along the state-scope axis of section 10.1, and it is available whether or not you moved along the interface axis at all. Per-satellite gating genuinely needed raw measurements. This does not. One section holds two remedies on two different axes, and that is what it means for the axes to be independent.

## References

[45] A. E. Bryson, Jr. and L. J. Henrikson. Estimation using sampled data containing sequentially correlated noise. *Journal of Spacecraft and Rockets*, 5(6):662–665, 1968. doi: [10.2514/3.29327](https://doi.org/10.2514/3.29327).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[175] Steven Langel, Omar García Crespillo, and Mathieu Joerger. Overbounding the effect of uncertain Gauss-Markov noise in Kalman filtering. *NAVIGATION*, 68(2):259–276, 2021. doi: [10.1002/navi.419](https://doi.org/10.1002/navi.419).

[225] Anastasios I. Mourikis, Stergios I. Roumeliotis, and Joel W. Burdick. SC-KF mobile robot localization: A stochastic cloning Kalman filter for processing relative-state measurements. *IEEE Transactions on Robotics*, 23(4):717–730, 2007. doi: [10.1109/TRO.2007.900610](https://doi.org/10.1109/TRO.2007.900610).

[235] Wei Ouyang, Yuanxin Wu, and Hongyue Chen. INS/odometer land navigation by accurate measurement modeling and multiple-model adaptive estimation. *IEEE Transactions on Aerospace and Electronic Systems*, 57(1):245–262, 2021. doi: [10.1109/TAES.2020.3011998](https://doi.org/10.1109/TAES.2020.3011998). Preprint [arXiv:2007.10543](https://arxiv.org/abs/2007.10543).

[240] Bradford W. Parkinson and Penina Axelrad. Autonomous GPS integrity monitoring using the pseudorange residual. *Navigation*, 35(2):255–274, 1988. doi: [10.1002/j.2161-4296.1988.tb00955.x](https://doi.org/10.1002/j.2161-4296.1988.tb00955.x).

[245] M. G. Petovello, K. O’Keefe, G. Lachapelle, and M. E. Cannon. Consideration of time-correlated errors in a Kalman filter applicable to GNSS. *Journal of Geodesy*, 83(1):51–56, 2009. doi: [10.1007/s00190-008-0231-z](https://doi.org/10.1007/s00190-008-0231-z).

[332] Shizhuang Wang, Xingqun Zhan, Yawei Zhai, and Baoyu Liu. Fault detection and exclusion for tightly coupled GNSS/INS system considering fault in state prediction. *Sensors*, 20(3):590, 2020. doi: [10.3390/s20030590](https://doi.org/10.3390/s20030590).

[333] Shizhuang Wang, Yawei Zhai, and Xingqun Zhan. Implementation of solution separation-based Kalman filter integrity monitoring against all-source faults for multi-sensor integrated navigation. *GPS Solutions*, 27(3):103, 2023. doi: [10.1007/s10291-023-01423-7](https://doi.org/10.1007/s10291-023-01423-7).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Per-Satellite Integrity and Correlated Errors", Section 10.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/per-satellite-integrity-and-correlated-errors/

```bibtex
@incollection{mohamed2026nvmt-10-4-per-satellite-integrity-and-correlated-errors,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Per-Satellite Integrity and Correlated Errors}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {407--411},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/per-satellite-integrity-and-correlated-errors/}
}
```

## For AI agents

- What this is: Section 10.4 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/per-satellite-integrity-and-correlated-errors/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/per-satellite-integrity-and-correlated-errors/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
