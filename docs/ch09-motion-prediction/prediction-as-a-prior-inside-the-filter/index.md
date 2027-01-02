# 9.5 Prediction as a Prior Inside the Filter

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 376 to 379.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/prediction-as-a-prior-inside-the-filter/>

> **Key Idea**
>
> A forecast can enter the filter at four places; the default is a gated pseudo-measurement. It is evidence only if computed from something the filter has not used. Otherwise it shrinks the reported uncertainty with no new data, and only a consistency statistic sees that.

![The tracker this book has been building, unchanged, with a predictor attached at each place a forecast can enter it: into the propagation; as a pseudo-measurement through the same gate every other measurement passes (this chapter’s default); as the gate...](../img/09p_prior.svg)

**Figure 9.8.** The tracker this book has been building, unchanged, with a predictor attached at each place a forecast can enter it: into the propagation; as a pseudo-measurement through the same gate every other measurement passes (this chapter’s default); as the gate centre; and as an initialization prior. The predictor adds a path and replaces none. The dashed line from the posterior back into the predictor is this section’s hazard: a forecast computed from the filter’s own posterior carries no information the filter lacks. Schematic, not measured data. Source: `book/figures/09p_prior.py`.

How can a forecast enter the filter without making it overconfident?

## Four ports, and what each one costs

A forecast can enter an estimator at four places, called *ports* here (fig. 9.8). They differ in what they change and in what happens when the predictor is wrong.

- **Into the propagation.** The roll-out replaces or augments the filter’s process model (eq. (6.3)). When the predictor is wrong the filter’s prior is wrong, with no separate port to switch off.
- **As a pseudo-measurement.** The forecast is presented to the update as if it were a measurement, with the predictor’s covariance as $\boldsymbol{R}$. The gate of section 6.7 applies unchanged. If the gate rejects the forecast, what remains is the tracker without it, a failure you have already met.
- **As the gate centre.** The forecast positions and shapes the gate and never moves the state. It changes what the filter *accepts*, never what it *believes*. Video trackers are built on exactly this [31, 344], some with a learned motion model in the role [277].
- **As an initialization prior.** A forecast from an earlier session, or from where this platform habitually goes, can start a filter that has nothing. Section 12.6 owns that problem, and its rule governs this section too: never accept a prior tighter than its source declares.

The default is the pseudo-measurement, because a bad forecast can then be gated out or switched off.

## The admissibility rule, which decides more than the port does

A measurement earns its place in a filter by carrying information the filter does not already have. A satellite fix does. A forecast may or may not, and that depends entirely on what it was conditioned on, that is, what it was computed from.

> **Definition: When a forecast is admissible as evidence**
>
> A forecast is worth fusing exactly to the extent that it is conditioned on something the filter has not already used. Three cases behave completely differently. **Conditioned only on the filter’s own posterior:** no information the filter lacks. **Conditioned on sensor history the filter has already consumed:** no new observations, though possibly a useful re-expression of them. **Conditioned on something outside the filter:** unambiguously evidence, and fusing it is straightforwardly justified.

*First case.* A classical roll-out from the filter’s own position and velocity belongs here. When it uses the *same* dynamics the filter propagates with, it is the propagation step written a second time and counted twice. When the dynamics differ, as they do in this book’s own tracker, it still brings no new data, but it pulls the estimate toward the other model. That is a change of process model presented as a measurement.

*Second case.* A sequence predictor reading the same inertial window the filter integrated belongs here. It may express that window in a way the filter’s process model cannot, which is real and useful. It is also where double counting is hardest to see, because the output differs from the filter’s own extrapolation while carrying no independent data.

*Third case.* Three things belong here: a learned prior over trajectory shape fitted to a corpus the filter has never seen, a map, and another agent’s declared state.

So use the pseudo-measurement port only for a predictor whose conditioning reaches outside the filter, with a covariance sized to the part of its output that is new. A classical roll-out belongs in the propagation.

## The hazard, and why no accuracy metric can see it

Suppose the rule is ignored. A forecast derived from the filter’s own posterior is presented to the update as an independent observation. The filter then counts its own answer as a second opinion. The covariance update, restated from section 4.2.4, shows what happens:

$$
\boldsymbol{P}^{+} = (\boldsymbol{I} - \boldsymbol{K}\boldsymbol{H})\,\boldsymbol{P}^{-}, \qquad \boldsymbol{K} = \boldsymbol{P}^{-}\boldsymbol{H}^{\!\top}\bigl(\boldsymbol{H}\boldsymbol{P}^{-}\boldsymbol{H}^{\!\top} + \boldsymbol{R}\bigr)^{-1} . \tag{9.6}
$$

Notice what is missing: the measurement $\boldsymbol{z}$ appears in neither expression. Take the standard non-iterated filter, with $\boldsymbol{H}$ evaluated at the prior and $\boldsymbol{R}$ fixed. Once the gate has let an update happen, the amount by which the reported uncertainty falls does not depend on what the measurement said or where it came from. A fabricated observation with a small $\boldsymbol{R}$ shrinks the covariance by exactly as much as a real one would.

The position error need not get worse, and this is the trap. A forecast built from the filter’s own posterior, called *self-conditioned* here, imposes smoothness. Smoothness can improve a median while the reported uncertainty becomes indefensible. So the arrangement this section argues against may well print the better-looking accuracy table.

You pay when the fixes return. If the uncertainty has shrunk far enough, the gate rejects them, because they lie outside a region that the filter itself made too small. Section 6.9 describes that failure and shows the healthy case on a real outage, where the covariance grows through the gap and the returning fix is accepted.

A consistency statistic does see the defect. With exact truth, the normalized estimation error squared (NEES) of section 6.6 exposes it directly. Without truth, use the normalized innovation squared (NIS) on the fixes that return: how far each fix lands from where the filter expected it, in units of the stated uncertainty. That is the one a shipped system can compute.

A fused forecast can be correlated in three ways, the same three that section 8.7.2 separated for a learned increment. Table 9.6 gives the remedy for each.

**Table 9.6.** Three correlations a fused forecast can carry, and the remedy for each. They have unrelated magnitudes, and a remedy for one does not reach the others.

| Correlation | Where it arises | Remedy |
| --- | --- | --- |
| Between two epochs the filter holds | a relative measurement spans a window, and the filter’s estimates of the two end states are correlated | stochastic cloning (section 8.7.2), unchanged here |
| Between the forecast’s error and the filter’s error | the forecast was computed from the filter’s own posterior or from samples it already consumed: partial for a learned increment sharing inertial samples, total for a roll-out of the posterior | a predictor conditioned outside the filter, or the gate-centre port; inflating $\boldsymbol{R}$ is a conservative surrogate, not a fix |
| Between successive epochs of one forecast | the points of one roll-out share one extrapolation | fuse one epoch of the horizon; for several, inflate by the bracket of eq. (8.2), with the horizon length as its ceiling |

The second row is this section’s hazard, and cloning does not reach it. The third row has a practical consequence. A model that emits one distribution per time step gives no covariance across steps, so fusing one step of the forecast is the safe default.

## Sizing the covariance the filter consumes

An honest forecast covariance depends on the horizon, as eq. (9.1) shows, and on the kind of motion. So calibrate it per horizon and per kind of motion, with the method of section 8.5. The factor that makes one horizon honest is not the factor another needs.

For a constant-velocity roll-out you can even compute how much is new. The first three terms of eq. (9.1) are the filter’s own uncertainty handed back to it. In the covariance, only $q_a t^3/3$ is new.

## Witness: the covariance falls, and what a deployed system can see

Does the hazard show on real data? Mask the fixes for sixty seconds at 24 places on the three held-out pedestrian recordings. At the start of each gap, roll the tracker’s own posterior forward and feed the result back as pseudo-measurements at the four horizons, with a covariance small enough to be taken seriously. Nothing outside the filter is consulted.



| On the recordings | No prior | Self-conditioned |
| --- | :-: | :-: |
| Reported uncertainty, median | $54.68\,\mathrm{m}$ | $48.93\,\mathrm{m}$ |
| Position error, median | $26.09\,\mathrm{m}$ | $23.88\,\mathrm{m}$ |
| Reported uncertainty over error, end of gap | $1.71$ | $1.57$ |
| NIS of the first returning fix | $0.385$ | $0.481$ |
| Returning fixes gated out, of $720$ | $0$ | $0$ |

The reported uncertainty falls, as eq. (9.6) says it must, and the error does not get worse. The median even improves, so an engineer watching accuracy alone would ship it.

The ratio of claimed uncertainty to actual error and the statistic on the returning fixes both moved in the direction the hazard predicts. Neither raises an alarm, because the inertial coast is conservative enough to absorb a shrink of this size. That margin belongs to the coast and not to the method, and section 9.8 shows a tracker that has none left.

Neither corpus carries exact truth, so the NEES needs a synthetic test, where the truth is generated. There the self-conditioned forecast, with its covariance inflated by a factor measured on validation, raises the averaged NEES to $1.54$ times the value without a prior. The same roll-out with its covariance not inflated reaches $1.83$ times, with a smaller reported uncertainty and a larger actual error. Read only these ratios: this synthetic filter is conservative overall, and every arm sits below the nominal band.

## The road not taken

The alternative to a port is to keep the filter’s recursion and learn its gain from data [260]. This book stays with ports because its deployed system needs a filter whose failure modes are inspectable.

So fuse a forecast only for what it knows that the filter does not. The next section asks when to stop using one altogether.

## References

[31] Alex Bewley, Zongyuan Ge, Lionel Ott, Fabio Ramos, and Ben Upcroft. Simple online and realtime tracking. In *2016 IEEE International Conference on Image Processing (ICIP)*, pages 3464–3468, 2016. doi: [10.1109/ICIP.2016.7533003](https://doi.org/10.1109/ICIP.2016.7533003).

[260] Guy Revach, Nir Shlezinger, Xiaoyong Ni, Adria Lopez Escoriza, Ruud J. G. van Sloun, and Yonina C. Eldar. KalmanNet: Neural network aided kalman filtering for partially known dynamics. *IEEE Transactions on Signal Processing*, 70:1532–1547, 2022. doi: [10.1109/TSP.2022.3158588](https://doi.org/10.1109/TSP.2022.3158588).

[277] Fatemeh Saleh, Sadegh Aliakbarian, Hamid Rezatofighi, Mathieu Salzmann, and Stephen Gould. Probabilistic tracklet scoring and inpainting for multiple object tracking. In *2021 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 14324–14334, 2021. doi: [10.1109/CVPR46437.2021.01410](https://doi.org/10.1109/CVPR46437.2021.01410). Open-access preprint: [arXiv:2012.02337](https://arxiv.org/abs/2012.02337). The method is named ArTIST.

[344] Nicolai Wojke, Alex Bewley, and Dietrich Paulus. Simple online and realtime tracking with a deep association metric. In *2017 IEEE International Conference on Image Processing (ICIP)*, pages 3645–3649, 2017. doi: [10.1109/ICIP.2017.8296962](https://doi.org/10.1109/ICIP.2017.8296962).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Prediction as a Prior Inside the Filter", Section 9.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/prediction-as-a-prior-inside-the-filter/

```bibtex
@incollection{mohamed2026nvmt-9-5-prediction-as-a-prior-inside-the-filter,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Prediction as a Prior Inside the Filter}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {376--379},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/prediction-as-a-prior-inside-the-filter/}
}
```

## For AI agents

- What this is: Section 9.5 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/prediction-as-a-prior-inside-the-filter/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/prediction-as-a-prior-inside-the-filter/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
