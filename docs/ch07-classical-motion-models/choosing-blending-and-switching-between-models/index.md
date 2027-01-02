# 7.3 Choosing, Blending, and Switching Between Models

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 7, Classical Motion Models. Printed pages 267 to 270.  
Web page: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/choosing-blending-and-switching-between-models/>

> **Key Idea**
>
> Start simple and move up only when the filter’s errors keep leaning one way. Prefer a real platform limit to extra states, which need motion that reveals them. When the motion changes character, blend several models, but only ones the measurements can tell apart.

Section 7.2 laid out the options. This section is about picking one, and about what to do when the honest answer is that no single one will do. Table 7.2 is the catalogue compressed to one page, each model against what it assumes, where it wins and how it fails; the rest of this section is the reasoning that turns those rows into a choice. It is the page to come back to later, when the question is not what these models are but which one this platform needs.

**Table 7.2.** The model-selection table. State size counts the motion states per instance, excluding whatever else the filter carries. Read the assumption column as the specification for $\boldsymbol{Q}$: what a model assumes away is what its process noise has to absorb, and that is a quantity to set from platform physics rather than from trial and error. No numbers are given because the right value is a property of the platform, not of the model.

| Model | States | Assumes | Wins when | Fails when |
| --- | --- | --- | --- | --- |
| Constant velocity | 6 | velocity persists; acceleration unmodelled | motion is benign, or as the baseline any alternative must beat | sustained manoeuvres lag the truth |
| Gauss-Markov acceleration | 9 | acceleration decays with a correlation time | manoeuvres last about as long as the correlation time | motion is benign; extra states add noise and slow settling |
| Coordinated turn | 5 (2D) | speed held, heading rate wanders | vehicles and aircraft that turn at roughly constant speed | motion is straight; the turn rate goes singular |
| Kinematic bicycle | 3 + inputs | rolling without slip; no lateral motion | the steering and wheel-speed signals are available and trustworthy | tyres slip, or the bus signals are late or scaled wrong |
| Differential drive | 3 + inputs | both wheels roll without slip | short-range indoor robots with encoders | wheels slip, or the geometry is uncalibrated |
| Quadrotor with drag | 6 + drag | thrust along one body axis; first-order rotor drag | the drag coefficient is calibrated for the flight regime | aggressive flight changes the aerodynamics |
| Step-based pedestrian | 2 + heading | walking is periodic; step length maps to acceleration range | the subject walks near the calibrated gait | speed leaves the fitted range, or heading drifts |

## 7.3.1 The Selection Logic

Start at constant velocity. The burden of proof belongs to the alternative, and the reason is not conservatism for its own sake. Equation (7.1) has two properties nothing else in the catalogue matches: every one of its states is observable from position measurements alone, and its failure mode is a lag that the process noise honestly advertises. Escalate when the evidence says to, and the evidence is the innovation sequence. A model that is wrong does not merely produce large innovations, it produces *correlated* ones, a run of residuals with the same sign as the filter is dragged behind a manoeuvre it cannot represent. That signature, not the size of any single residual, is what justifies a bigger state.

When escalating, prefer a genuine platform constraint over a higher-order generic model. A bicycle model that knows a car cannot slide sideways removes a degree of freedom of error outright, whereas a constant-acceleration model merely widens the space of motions it can represent and pays for that width everywhere. Constraints subtract error. Extra states add capacity, and capacity has to be paid for out of the same measurements.

Nothing about that payment is free, which is the part model-selection discussions usually skip. Every state added must be *excited* by the motion to be estimated at all. The observability ladder of section 2.3.3 makes the general point for calibration states, and it applies here without modification: an acceleration state cannot be identified from motion that never accelerates, and a turn-rate state cannot be identified from a straight line. Motion that fails to excite a state does not produce a slightly worse estimate of it. It produces an unconstrained one, drifting on process noise while the filter reports a covariance that may or may not reflect that, which is exactly the ill-posed-motion failure of section 4.8.

> **Rule of thumb**
>
> Escalate only on correlated residuals, not merely large ones. Before adding a state, name the motion that makes it observable and check your deployment contains it.

## 7.3.2 When One Model Cannot Cover the Sequence

A pedestrian walks, stops, turns, climbs stairs, and moves the device from a pocket to a hand. Those are not perturbations of one motion. They are different motions with different dynamics, and a single parameter set is a compromise that fits none of them well. The same is true of a vehicle that alternates between highway cruising and stop-and-go traffic. Two mechanisms handle this, and they differ in what they commit to.

*Hard switching* detects the mode and swaps the model. It is simple, cheap, and the estimate is always the output of exactly one model, which makes it easy to reason about and to debug. The cost is concentrated at the switch. A wrong decision applies confidently wrong dynamics, and the damage is worst precisely where mode detection is least reliable, in the transitions. Switching also introduces a discontinuity in the filter’s assumptions that the covariance does not naturally account for, so a hard switch usually needs a deliberate covariance inflation to stay honest.

*Soft blending* runs the models in parallel and mixes them. The interacting multiple model (IMM) filter is the standard construction [35].

> **Definition: Interacting multiple model (IMM) filter**
>
> A bank of filters, one per model, runs simultaneously. Each keeps a probability that its model is active, updated from how well it predicted the latest measurement, and the estimates combine into one probability-weighted mean and covariance. The name comes from the mixing step: before each cycle, every filter restarts from a probability-weighted blend of all the filters’ estimates under an assumed Markov transition matrix over the modes, so a dormant model’s filter is ready when the motion switches back [213].

The combined covariance must add the weighted spread of the member means to the weighted member covariances. Leave the spread out and a bank whose members disagree reports the confidence of a bank whose members agree.

The full mixing algebra is written out with the estimator machinery of section 10.7.3; what a practitioner needs here is the architecture, the fact that the mode probabilities are themselves a useful diagnostic output, and the cost, which is one filter per model per cycle.

Both mechanisms need to know which mode is active. A separate detector or classifier has its own latency and error rate, and it needs a window of data, so its answer arrives late; the IMM at least reads its mode probabilities from the filter’s own innovations. This book names an activity or carry-mode classifier as a dependency and does not build one.

Which models belong in the bank is a prior question, and it is settled by observability rather than by plausibility.

> **Result: A four-model bank on a real walk**
>
> Figure 7.3 runs a four-rung bank (stationary, two constant-velocity tunings, a coordinated turn) on a real walk with one-hertz fixes, mode probabilities from its own innovations. The stationary rung averages $0.84$ standing and $0.05$ walking. Across a forty-point tuning grid the turn rung never gains on the record’s $38$ turning fixes: once-a-second fixes with $0.71\,\mathrm{m}$ median error did not resolve this walker’s turn rate. Bank median: $0.79\,\mathrm{m}$; best single model in hindsight: $0.74\,\mathrm{m}$. Between fixes, both are scored without looking ahead: the latest estimate is carried forward with its own velocity.

> **Warning: Which knobs the tuning grid turned**
>
> The grid turned only *process* noise: turn-rate density across more than four orders of magnitude, crossed with the shared acceleration density. Measurement covariance stayed fixed, though this receiver’s fixes are about $2.8$ times tighter in variance than it reports; matching that is untested, and the observability mechanism does not depend on it.

On a real walk with one-hertz fixes, a four-model bank separated standing from walking but never responded to the turns (fig. 7.3). A rung whose distinguishing state the measurements cannot see costs one filter per cycle and adds no mode information, so before adding a model to a bank, name the measurement that will tell it apart from the model already there. Nor, on that record, does the bank beat the best single model chosen in hindsight, which is the coordinated-turn rung run alone, two centimeters ahead of the looser constant-velocity tuning. What the bank buys is not having to make the choice.

Mode switching is also where this chapter and the next one meet. A learned model trained across walking, stopping, and stair-climbing absorbs some of this switching implicitly: the network sees the inertial signature of the current motion and its output adapts without anyone declaring a mode. That is a genuine advantage, and it is bounded in a way worth stating early. An implicit switch is not inspectable, cannot be overridden when it is wrong, and holds only for modes represented in the training data. Section 8.2 makes the case for why this matters more than benchmark accuracy, and section 8.6 measures where the implicit switching breaks.

The multiple-model idea travels well beyond pedestrian tracking. Land-vehicle navigation uses the same construction to adapt between motion regimes while aiding an inertial system with odometry and non-holonomic constraints [235]. The pedestrian line does the same thing at a smaller scale: rather than switching a whole motion model, it recognizes how the device is being carried and conditions *step detection* on that, which is mode switching applied to one component of the model [309]. On the pedestrian side more broadly, the model-driven and the data-driven approaches are now surveyed side by side [157], which is the bridge chapter 8 walks across.

![A bank can only track the modes its measurements can see. Top: the mode probabilities of a four-model bank across a measured pedestrian record that begins standing still, then walks and turns, aided by one-hertz satellite fixes.](../img/07_switching.svg)

**Figure 7.3.** A bank can only track the modes its measurements can see. Top: the mode probabilities of a four-model bank across a measured pedestrian record that begins standing still, then walks and turns, aided by one-hertz satellite fixes. Bottom: the position error of each single-model tracker over the same record. The stand-to-walk transition is decisive, the stationary rung averaging $0.84$ while standing and $0.05$ once walking; the coordinated-turn rung holds a share of the probability throughout but gains none when the walker turns, at any tuning tested: on this record, at this fix rate and accuracy, the fixes did not resolve a walking pedestrian’s turn rate. The bank does not beat the best single model picked in hindsight either ($0.79$ against $0.74\,\mathrm{m}$ at the median); what it buys is not having to pick. Errors between fixes carry the latest estimate forward and never use the next fix. Source: `book/figures/07_switching.py`.

## References

[35] H. A. P. Blom and Y. Bar-Shalom. The interacting multiple model algorithm for systems with Markovian switching coefficients. *IEEE Transactions on Automatic Control*, 33(8):780–783, 1988. doi: [10.1109/9.1299](https://doi.org/10.1109/9.1299).

[157] Itzik Klein. Pedestrian inertial navigation: An overview of model and data-driven approaches. *Results in Engineering*, 25:104077, 2025. doi: [10.1016/j.rineng.2025.104077](https://doi.org/10.1016/j.rineng.2025.104077). Preprint [arXiv:2407.21676](https://arxiv.org/abs/2407.21676).

[213] E. Mazor, A. Averbuch, Y. Bar-Shalom, and J. Dayan. Interacting multiple model methods in target tracking: A survey. *IEEE Transactions on Aerospace and Electronic Systems*, 34(1):103–123, 1998. doi: [10.1109/7.640267](https://doi.org/10.1109/7.640267).

[235] Wei Ouyang, Yuanxin Wu, and Hongyue Chen. INS/odometer land navigation by accurate measurement modeling and multiple-model adaptive estimation. *IEEE Transactions on Aerospace and Electronic Systems*, 57(1):245–262, 2021. doi: [10.1109/TAES.2020.3011998](https://doi.org/10.1109/TAES.2020.3011998). Preprint [arXiv:2007.10543](https://arxiv.org/abs/2007.10543).

[309] Melania Susi, Valérie Renaudin, and Gérard Lachapelle. Motion mode recognition and step detection algorithms for mobile phone users. *Sensors*, 13(2):1539–1562, 2013. doi: [10.3390/s130201539](https://doi.org/10.3390/s130201539).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Choosing, Blending, and Switching Between Models", Section 7.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/choosing-blending-and-switching-between-models/

```bibtex
@incollection{mohamed2026nvmt-7-3-choosing-blending-and-switching-between-models,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Choosing, Blending, and Switching Between Models}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {7},
  pages     = {267--270},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/choosing-blending-and-switching-between-models/}
}
```

## For AI agents

- What this is: Section 7.3 of Chapter 7, Classical Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/choosing-blending-and-switching-between-models/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/choosing-blending-and-switching-between-models/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/motion.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/motion.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
