# 10.5 One State for Everything: The Self-Calibrating Filter

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 409 to 416.  
Web page: <https://abduallahmohamed.com/nvmt/read/ch10-tightly-coupled-fusion/one-state-for-everything/>

> **Key Idea**
>
> The self-calibrating filter moves the calibration, mounting geometry, time offsets, clock, and motion-model parameters into the one state, corrected by the same update as position. The recursion is unchanged; only the state is longer.

The tracker of chapter 6 estimates position, velocity, attitude, and both inertial biases together in a single state, and it has done so since section 6.2. What it does not estimate is everything handed to it already finished. The magnetometer’s hard-iron and soft-iron parameters arrive from a calibration stage (chapter 2). The offset from the inertial sensor to the antenna arrives from a tape measure. The delay between the inertial timestamps and the satellite timestamps arrives from whatever the driver reports. The motion model’s scale is at best a factor measured once on a corpus (section 8.6) and held fixed. Every one of those numbers is an estimate produced somewhere else. It is carried into the filter without an uncertainty, and never corrected again no matter what the filter later learns.

The fully-augmented filter stops doing that. Each parameter becomes a state, with its own row and column in the covariance, and the update that corrects position corrects it too. Nothing about the recursion changes; eqs. (4.10) to (4.11) run exactly as section 4.2.4 wrote them. The state is simply longer, and the measurement model has more columns. That is the whole mechanism, and its simplicity is why the architecture is tempting. Figure 10.5 shows the state growing across the book to arrive here.

![The state, growing across the book. Each stage adds a block, and each block is annotated with the evidence that makes it observable. The inertial navigation state of eq. (6.2) carries fifteen error states. The receiver clock adds two more (eq. (10.2)).](../img/09_unified_state.svg)

**Figure 10.5.** The state, growing across the book. Each stage adds a block, and each block is annotated with the evidence that makes it observable. The inertial navigation state of eq. (6.2) carries fifteen error states. The receiver clock adds two more (eq. (10.2)). The augmentation of this section adds the parameters of the measurement chain itself. Read the annotations as the constraint: a block whose observing evidence your platform never produces does not belong in your state. The same blocks and the same evidence appear as a scheduling table in table 10.2. Source: `book/figures/09_unified_state.py`.

> **Definition: Self-calibrating (fully-augmented) filter**
>
> A filter whose state carries not only the platform’s motion but the parameters of its own measurement chain: sensor calibration, mounting geometry, inter-sensor time offsets, receiver clock states, and the motion model’s parameters. All are estimated continuously from the same measurements as position rather than fixed by an upstream stage. It is the far end of the state-scope axis of section 10.1, and independent of the interface: a filter fusing finished fixes can be fully augmented, and one fusing raw pseudoranges can carry only the fifteen inertial states.

## 10.5.1 What governs what may be added

> **Key Idea**
>
> Add a state only when the motion excites it. Under a constant turn the filter cannot separate the lever arm from heading, yet its uncertainty band still shrinks: a collapsing band is not a converged state.

It is tempting to conclude that more states are better, since a parameter you estimate cannot be a parameter you got wrong. That is false, and the reason is observability. A state the measurements cannot distinguish from another state is not merely useless. It is harmful, because the filter will still move it, and every correction it takes wrongly is a correction some other state does not receive.

The lever arm makes this concrete, and the argument generalizes to every parameter in the definition box. Equation (6.4) already carried the offset from the inertial sensor to the antenna, $\boldsymbol{l}^{\mathrm{b}}$, as a known constant. Promote it to a state and the measurement model gains three columns. Write $\mathring{\boldsymbol{u}}^{\mathrm{n}}_k$ for the line-of-sight direction to satellite $k$ resolved in the navigation frame, which section 10.2 builds from the satellite’s own position. A pseudorange shortens when the antenna moves toward the satellite, so the position and lever-arm columns are

$$
\frac{\partial \rho_k}{\partial \delta\boldsymbol{p}} = -\bigl(\mathring{\boldsymbol{u}}^{\mathrm{n}}_k\bigr)^{\!\top} , \qquad \frac{\partial \rho_k}{\partial \delta\boldsymbol{l}} = -\bigl(\mathring{\boldsymbol{u}}^{\mathrm{n}}_k\bigr)^{\!\top}\, \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}(\hat{\boldsymbol{q}}) . \tag{10.5}
$$

Those are the same row, written in two frames. While the attitude holds still, so does $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$. A constant error in the lever arm then produces exactly the measurement signature of a constant error in position. No amount of data separates them, because there is nothing in the data to separate.

Notice what that argument does and does not establish. It rules constant attitude *out*. It does not rule any particular motion *in*. A proof of this kind is one-sided: it tells you where the information certainly is not, and says nothing about where it is sufficient. It is tempting to conclude that turning the platform therefore fixes the problem. That does not follow, and it happens to be false.

Running the filter on three trajectories that differ in nothing but their yaw program settles it. A straight run learns nothing, as expected, and its uncertainty says so. A constant turn rate also learns nothing: after a full five revolutions the lever-arm error is exactly what it was injected as. Only a turn whose *rate* changes removes any of the error, cutting it by a fifth along one horizontal axis and a third along the other. That is precisely the published result for GNSS/INS integration, where translation and constant angular rate are both listed as contributing nothing [131].

A fourth run explains why, and the explanation is more useful than the rule. Run the constant-turn case again with the heading held at its true value instead of estimated, and the lever arm converges. The error falls by about a fifth and a third, which is what the changing-turn run achieved with the heading free. So a constant turn rate does carry lever-arm information. What it does not carry is *enough to identify the lever arm and the heading at the same time*.

The algebra says why those two compete. Perturb the heading and the antenna moves by $\delta\psi\,(\boldsymbol{e}_3 \times \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\boldsymbol{l}^{\mathrm{b}})$. Perturb the lever arm and it moves by $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\delta\boldsymbol{l}$. The first of those is a direction the second can also produce, so a heading error is indistinguishable from one particular lever-arm error. The two states push the measurement the same way, and something in the motion has to tell them apart. A changing turn rate does that; a constant one does not.

So the published result reads more precisely as follows: a constant turn rate contributes nothing *when the heading is being estimated alongside*, which is every deployed filter. The practical guidance does not change, but the understanding does, and it generalizes. When an augmented state refuses to converge, ask which other state it is competing with before concluding the motion was uninformative.

This failure does not look the way you would guess. The constant-turn filter does not appear confused. Its uncertainty collapses to about four tenths of where it started, which is very nearly what the genuinely-learning run achieves. A plot of the covariance therefore shows two confident-looking curves and one flat one, and it tells you the wrong story. The error tells the right one. Measured as squared error over the filter’s own variance, the constant-turn ensemble mean lands near seven against an ideal-model expectation of one. That expectation does not fix a finite ensemble’s realized value.

The rotation did inform the filter, but about a *combination* of the heading and the lever arm. The covariance credited all of that knowledge to the lever arm alone. A band that shrinks on information belonging to some other state is the most convincing kind of wrong. Figure 10.6 shows the claimed uncertainty beside the actual error while a filter is running, on a motion that excites the state and one that does not.

> **Rule of thumb**
>
> A collapsing uncertainty band is not a converged state. Those are two different claims, and only the second one needs truth to check. When you have truth, in simulation or on a bench, check the error against the covariance rather than watching the covariance alone.

The same principle applies a second time, to the vertical axis. All three of those trajectories turn about the vertical axis only, and in all three the vertical component of the lever arm stays exactly as uncertain as it began. Every claim above is about the two horizontal components. An odometer calibration study has the same shape of result: ordinary driving leaves a vertical mounting offset unobservable [302]. A platform that only ever yaws cannot calibrate how high its antenna is mounted, and no amount of driving will change that.

![A closing uncertainty band is not a converged state. All three panels run the same filter on the same synthetic scenario with the same injected truth.](../img/09_observability.svg)

**Figure 10.6.** A closing uncertainty band is not a converged state. All three panels run the same filter on the same synthetic scenario with the same injected truth. They share sky, clock, speed and seed and differ only in the yaw program, so any difference between them is attributable to angular motion and to nothing else. Panel (a): a straight run learns nothing about the lever arm, and its band stays as wide as it began. Panel (c) genuinely learns, ending at four fifths of the error it was given. Panel (b): a constant turn rate closes the band almost as far as the learning run does, to four tenths of its starting width, while the error it started with is still there at the end. Its confidence is unearned: the ensemble mean of squared normalized final forward-component error is near seven. Under the correctly specified zero-mean error model, this statistic has expectation one; a finite ensemble need not realize that value. Read the error, not the band; only the error needs truth to check, and only truth can tell these two apart. Every claim here is about the forward component: all three runs turn about the vertical axis only, so the down component ends as uncertain as it began in every one of them. Source: `book/figures/09_observability.py`.

**You cannot estimate what the motion does not excite.** Every augmented state needs a motion that makes it visible, and the required motion differs per parameter. Section 2.3.3 built the ladder for the calibration parameters. Section 4.8 showed the attitude filter’s version, where an unexciting trajectory leaves states unobservable and the filter is not at fault. The systematic study for inertial intrinsics identifies six primitive degenerate motions. Each primitive is a single component of the motion holding still: an angular rate about one body axis, or a specific force along one [356].

The motions a platform actually performs are combinations of those primitives. Flying or driving in a plane is three of them at once. Turning about a single axis holds two of the rate components constant. So ordinary motion is degenerate because it combines primitives, not because it is a special case. That analysis is built on a visual-inertial measurement model rather than a satellite one, so what transfers is the structure of the argument and not its particular parameter list. Find out which parameters your platform’s motion can support, and add those. Leave the rest fixed with an honest uncertainty rather than estimated with a dishonest one.

Two further parameters from the definition box behave the same way, and both cause trouble in production. The inter-sensor time offset is estimable online rather than assumed. It remains locally identifiable even alongside the other unknowns, a result worked out for camera-and-inertial systems where the same structure appears [183]. That work sits in a neighbouring domain, so read it for the structure of the argument and not for its numbers. Mounting geometry can be partly estimable and partly not on the same platform. Take a ground vehicle carrying an inertial sensor and an odometer. General driving makes the two horizontal translation offsets and all three rotation offsets observable. It leaves the vertical offset unobservable, because ordinary driving never produces the vertical motion that would reveal it [302]. A filter that augments all three translation components on that platform is estimating one number from nothing.

## 10.5.2 Scale as an estimated parameter

> **Key Idea**
>
> More training data never fixes a learned model’s scale, so it becomes a state, corrected by absolute position evidence while moving. Choose zero, active, or suppressed process noise from the drift model. An outage timer is not an observability test.

Section 8.6 measured the learned motion model’s scale error and left it uncorrected. The obvious next step is a fixed factor fitted on the corpus. In deployment that is not enough, for a reason that has nothing to do with the size of the training set. A deployed model meets platforms, carry modes, and gaits its training distribution under-represents, so it meets a scale it has not seen. More data moves the boundary of that set. It does not remove the boundary. Scale is therefore not a calibration constant waiting for a better fit. It is a quantity that varies across deployments and needs estimating in each one.

The architectural answer is to make it a state, and that is neither exotic nor new. Land-vehicle navigation has done exactly this with an odometer for years. It carries the wheel’s scale factor as an estimated state alongside the sensor misalignment and the lever arm, for the same reason: tyre circumference is not a constant of nature, and a number measured in the workshop stops being true somewhere on the road [235]. A learned motion model’s scale is that quantity’s direct analogue. What follows is a one-line change to the measurement model.

The motion model contributes a displacement over a window, wired into the filter as section 8.7 describes. Write $s_{\mathrm{mm}}$ for the scale the model applies to true motion, matching the ratio section 8.6 reports, so that a model under-predicting distance carries $s_{\mathrm{mm}}$ below one. The filter’s own predicted displacement over the window is then scaled before it is compared with the model’s output. The column that scale adds to the measurement matrix is

$$
\frac{\partial \boldsymbol{h}}{\partial s_{\mathrm{mm}}} = \hat{\boldsymbol{d}} , \tag{10.6}
$$

the predicted displacement itself, expressed in the same coordinates as the reported increment. For a fixed supplied window-to-navigation transform $\boldsymbol{C}$, the complete prediction is $\boldsymbol{h}=s_{\mathrm{mm}}\boldsymbol{C}^{\!\top}(\hat{\boldsymbol{p}}_j-\hat{\boldsymbol{p}}_i)$ and $\hat{\boldsymbol{d}}=\boldsymbol{C}^{\!\top}(\hat{\boldsymbol{p}}_j-\hat{\boldsymbol{p}}_i)$. The experiment below supplies a known navigation frame, $\boldsymbol{C}=\boldsymbol{I}$. The transform is held fixed, and the measurement has no clone-attitude derivative, that is, no sensitivity to the saved attitude at the start of the window. The comparison is therefore conditional on the supplied frame. Estimating an uncertain anchor orientation is the separate model of section 8.7.2, where both the predicted rotation and its attitude Jacobian must describe the same state dependence.

Equation (10.6) answers three questions at once. First, the scale column is zero when the platform does not move, so scale is unobservable at rest, as you would expect of a quantity that multiplies motion. Second, a larger displacement increases sensitivity to scale, provided the absolute observations and motion distinguish it from the other unknowns. Third, sensitivity alone is not observability: any other error proportional to displacement competes for the same evidence. Variation in motion can help separate those errors where distance alone cannot.

A skeptic will ask the next question immediately. If scale multiplies motion and the filter coasts through an outage, can its scale state absorb an error belonging elsewhere? The gain $\boldsymbol{K}=\boldsymbol{P}\boldsymbol{H}^{\!\top}(\boldsymbol{H}\boldsymbol{P}\boldsymbol{H}^{\!\top}+\boldsymbol{R})^{-1}$ of eq. (4.11) shows the route: the scale row’s cross-covariances determine how an absolute observation can correct it. Process noise changes the uncertainty entering that calculation, but a larger scale variance alone does not predict a larger correction. The residual and the rest of the joint state matter too.

An outage also does not automatically stop every scale update. The window measurement compares the model with a displacement that the inertial predictor still supplies. How much information that comparison carries depends on the inertial grade, window length and other uncertain states. A short window on a good inertial unit is a different regime from a long consumer-device coast. A policy based on observability must distinguish them.

The synthetic experiment makes that distinction concrete. It uses an industrial-grade inertial model, two-second displacement windows, and a true scale held at 0.9. Three arms share the same observations and differ only in their scale process-noise policy. No-Q sets that term to zero throughout. Hungry keeps it active. Frozen switches it off after a second without any satellite. Here “frozen” means suppressing process-noise growth, not fixing the scale mean: window observations can still correct that mean and its covariance. The switch operates in the full outage from 360 to 420 s, not in the adjoining partial-visibility intervals.

**Table 10.1.** Scale-state results on the shared synthetic constant-scale scenario. The first column of measurements is the standard deviation at the last outage instant divided by that at the first. The signed excursion is the largest departure within two seconds of the first four-satellite epoch after the outage, at 480 s, relative to the estimate just before that epoch. Final error is absolute scale error. All entries are dimensionless. The supplied displacement frame is known. This is one scenario, not a test of all deployment scale-drift models.

| Scale-noise policy | Outage sigma ratio | Reopening excursion | Final error |
| --- | --: | --: | --: |
| No-Q | 0.999 | $+1.54\times10^{-5}$ | $3.10\times10^{-4}$ |
| Hungry | 5.794 | $+5.60\times10^{-3}$ | $5.44\times10^{-3}$ |
| Frozen | 0.745 | $+5.84\times10^{-3}$ | $5.49\times10^{-3}$ |

Table 10.1 shows a contrast in uncertainty growth. At the end of the outage, hungry reports a scale standard deviation of 0.0781 against frozen’s 0.0100, a ratio of 7.782. In this run the larger uncertainty does not produce a larger jump when satellites return. Hungry’s excursion is slightly *smaller*, at 0.959 times frozen’s. The two arms enter that epoch with different joint states, so the uncertainty ratio cannot be read as a predicted jump ratio. This run supports a difference in retained uncertainty. It does not support a claim that suppressing process noise guarantees a smaller correction when satellites return.

No-Q has the smallest final scale error here. It ends at 0.900310 with a reported standard deviation of 0.000560, and its absolute error is 0.553 of that standard deviation. This endpoint is not evidence of overconfidence, but one error-to-sigma ratio does not establish global consistency either. A constant true scale is favorable to zero process noise, which models that constancy directly. The result says little about a deployment in which scale really changes.

This run incorporates joint conditioning of historical means, a Jacobian matched to the fixed measurement frame, and attitude-covariance resets. Their separate numerical effects were not isolated, so no number in this table can be credited to any one of them.

The policy choices remain useful. Zero process noise models a parameter believed constant. Selective noise suppression limits added uncertainty while evidence is weak. A partial or consider update, which section 10.6 develops, can control how available information changes selected states [42]. Choose among them from the parameter’s drift model and the available evidence. An outage timer can implement a simple trigger, as it does here, but it is not itself an observability test.

> **Warning: The monolith is harder to debug, and that is a real cost**
>
> In a modular pipeline a fault is localized by construction. In a fully-augmented filter every state couples to every other through the covariance, so a fault anywhere can surface anywhere. An under-sized clock process noise can present as a slow attitude bias, a wrong lever arm as an antenna-like position offset. Build the defence first (section 10.6). Do not augment a state you cannot observe, or one you cannot debug.

## References

[42] Kevin M. Brink. Partial-update Schmidt–Kalman filter. *Journal of Guidance, Control, and Dynamics*, 40(9):2214–2228, 2017. doi: [10.2514/1.G002808](https://doi.org/10.2514/1.G002808). See also the published correction, doi:10.2514/1.G002808.c1, J. Guid. Control Dyn. 43(11):2191, 2020.

[131] S. Hong, M. H. Lee, H.-H. Chun, S.-H. Kwon, and J. L. Speyer. Observability of error states in GPS/INS integration. *IEEE Transactions on Vehicular Technology*, 54(2):731–743, 2005. doi: [10.1109/TVT.2004.841540](https://doi.org/10.1109/TVT.2004.841540).

[183] Mingyang Li and Anastasios I. Mourikis. Online temporal calibration for camera–IMU systems: Theory and algorithms. *The International Journal of Robotics Research*, 33(7):947–964, 2014. doi: [10.1177/0278364913515286](https://doi.org/10.1177/0278364913515286).

[235] Wei Ouyang, Yuanxin Wu, and Hongyue Chen. INS/odometer land navigation by accurate measurement modeling and multiple-model adaptive estimation. *IEEE Transactions on Aerospace and Electronic Systems*, 57(1):245–262, 2021. doi: [10.1109/TAES.2020.3011998](https://doi.org/10.1109/TAES.2020.3011998). Preprint [arXiv:2007.10543](https://arxiv.org/abs/2007.10543).

[302] Baoshan Song, Xiao Xia, Penggao Yan, Yihan Zhong, Weisong Wen, and Li-Ta Hsu. Online IMU-odometer calibration using GNSS measurements for autonomous ground vehicle localization. arXiv preprint [arXiv:2510.08880](https://arxiv.org/abs/2510.08880), 2025. Preprint; submitted to IEEE Trans. Intelligent Transportation Systems, not yet peer reviewed.

[356] Yulin Yang, Patrick Geneva, Xingxing Zuo, and Guoquan Huang. Online IMU intrinsic calibration: Is it necessary? In *Robotics: Science and Systems XVI*, 2020. doi: [10.15607/RSS.2020.XVI.026](https://doi.org/10.15607/RSS.2020.XVI.026).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "One State for Everything: The Self-Calibrating Filter", Section 10.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/read/ch10-tightly-coupled-fusion/one-state-for-everything/

```bibtex
@incollection{mohamed2026nvmt-10-5-one-state-for-everything,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{One State for Everything: The Self-Calibrating Filter}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {409--416},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  url       = {https://abduallahmohamed.com/nvmt/read/ch10-tightly-coupled-fusion/one-state-for-everything/}
}
```

## For AI agents

- What this is: Section 10.5 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/read/ch10-tightly-coupled-fusion/one-state-for-everything/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/read/ch10-tightly-coupled-fusion/one-state-for-everything/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
