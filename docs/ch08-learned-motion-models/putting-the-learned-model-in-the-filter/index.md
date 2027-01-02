# 8.7 Putting the Learned Model in the Filter

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 8, Learned Motion Models. Printed pages 330 to 340.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/putting-the-learned-model-in-the-filter/>

> **Key Idea**
>
> The learned increment enters the filter as one more gated measurement with its calibrated covariance. What is new: it spans a window, so the filter keeps a copy of the state at the window start, and it needs a fallback ladder for when the model fails.

This section wires the model into the filter of chapter 6 and states what changes. One piece of bookkeeping is genuinely new, and getting it wrong is the most common way a working implementation fails without warning.

## 8.7.1 The Wiring

The learned model’s increment enters as an additional *measurement*, following the pattern of eq. (6.4) exactly as a satellite fix does. Its calibrated covariance becomes that measurement’s $\boldsymbol{R}$ (section 8.5). The Mahalanobis gate of section 6.7, the test that rejects outliers, is applied to it without modification, because a model output can be an outlier just as a fix can.

Reusing that gate unchanged has one consequence that surprises people. The threshold is a chi-square value and therefore dimensionless, but the innovation covariance it is compared against is much smaller for a relative measurement than for an absolute one. A satellite fix is tested against the filter’s absolute position uncertainty. An increment is tested against only what the window added plus what the model does not know (eq. (8.5)). The same threshold therefore corresponds to a far smaller discrepancy in metres, and it gates the model much more aggressively than the receiver. That is correct behaviour and not a misconfiguration. It also makes the gate’s rejection rate a sensitive test of whether the model’s reported covariance is honestly sized or merely small.

The inertial process model of eq. (6.3) stays exactly where it was. The model supplements the inertial stream; it does not replace it. This is section 7.1 in practice: the same inertial data now reaches the filter both through the propagation and through a measurement, and the filter’s job is to weigh them. Figure 8.8 draws that arrangement as an extension of the block diagram of chapter 6. It has one gate, not two, and the state clone of section 8.7.2 on its own feed. Its second panel is the fallback ladder of section 8.7.3.

The attached covariance determines how much the filter trusts the increment relative to its own propagated estimate. If a learned increment is wrong and its covariance too small for no good reason, the update can pull the track away from the truth. The raw model in this chapter does understate its held-out window errors (section 8.5), but that observation alone does not establish the size or direction of the resulting track error.

The synthetic sweep in section 8.5 is a useful implementation check under different conditions: exact displacement increments, no added observation noise, and a fixed supplied frame. Every tested covariance improves the pooled median over omitting those increments, with the smallest tested covariance giving the largest improvement. None of its innovation means enters the recorded nominal band, and none of its increments exceeds the recorded gate threshold. The gate is disabled in this run, so these are diagnostics of its existing innovations, not a rerun with gating enabled. A nominal band cannot certify an observation model that is deliberately mismatched. Use a perfect-input check to debug the fusion path, and a noisy learned-output evaluation to assess its deployed behavior. Keep the two apart.

The alternative is to wire the model as the *process* model itself, propagating the state on the learned increment instead of on the inertial integration. It is a legitimate design, but this book does not recommend it by default. In the measurement form, gating the model out returns you to the tracker of chapter 6, a known-good system with measured behaviour. In the process form, gating the model out leaves nothing driving the propagation, so the fallback has to be built before the system works at all. Prefer the arrangement that fails back to a system you already trust.

## 8.7.2 The Increment Covers a Window, Not an Instant

> **Key Idea**
>
> A learned displacement says how far the platform moved between two instants, so the filter keeps a frozen copy of the state from the window start and treats the increment as a measurement between the two. Overlapping windows must not be double-counted.

The model emits its output at its own rate, far below the inertial rate. That by itself is ordinary multi-rate fusion of the kind section 4.8 and section 6.9 already handle. The new problem is what the output refers to. A satellite fix says where the platform was at one instant. A learned displacement says how far the platform moved *between two instants*, and the filter has already propagated across that interval using the same inertial samples the model just consumed.

Three distinct things go wrong if this is ignored, and they have different fixes. The first is that the model’s own covariance is mis-calibrated for the window. That is a property of the model and belongs to section 8.5.

The second is the *formulation* problem. A statement about two epochs cannot be written down as a measurement in a filter that carries one, because the earlier endpoint is not in the state to be compared against. This section starts there.

The third is correlation: between the measurement and the propagated estimate it is being used to correct, and between successive measurements. A Kalman update assumes independence in both cases. Without it, the filter double-counts the same evidence and grows over-confident. Everything then seems to work until a gate starts rejecting good measurements. That correlation has three separate mechanisms with three separate remedies, covered below once the formulation is settled.

Take the formulation problem first. Its standard fix, *stochastic cloning* [268], is older than any of the learned models that need it. At the start of the window, copy the state into the filter as a second, frozen instance, the clone, and carry the cross-covariance between the live state and the clone. The learned displacement is then a *relative* measurement between the two. Write $i$ for the window’s first sample, where the clone is taken, and $j$ for its last, where the live state now sits. The augmented state, the covariance the clone is born with, and the quantity the model measures are

$$
\begin{gathered} \boldsymbol{x}^{\mathrm{aug}} = \begin{bmatrix} \boldsymbol{x}_j \\ \boldsymbol{x}_i \end{bmatrix}, \qquad \boldsymbol{P}^{\mathrm{aug}}_{i} = \begin{bmatrix} \boldsymbol{P} & \boldsymbol{P} \\ \boldsymbol{P} & \boldsymbol{P} \end{bmatrix}, \\ \boldsymbol{h}(\boldsymbol{x}^{\mathrm{aug}}) = {\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}}^{\!\top}\left(\boldsymbol{p}^{\mathrm{n}}_j - \boldsymbol{p}^{\mathrm{n}}_i\right), \end{gathered} \tag{8.3}
$$

where the subscript on $\boldsymbol{P}^{\mathrm{aug}}_{i}$ marks the instant of cloning. The clone is born perfectly correlated with the live state, so all four blocks start equal and the augmented covariance starts rank-deficient. That is correct and not a numerical accident.

What happens afterwards has to be coded deliberately. Only the live state propagates. Its own block evolves as usual. The clone’s block stays unchanged during propagation because its physical epoch is fixed. The current-to-clone cross block is transformed on one side only, $\boldsymbol{P}_{ji} \leftarrow \boldsymbol{F}\,\boldsymbol{P}_{ji}$. A later measurement update can still revise the clone’s estimate and covariance through their correlations. If you hand the whole augmented matrix to an unmodified propagation routine, it applies the transition on both sides. That ages the clone along with the live state and silently destroys the correlation the clone exists to preserve.

One sizing decision determines whether the technique is affordable on a small platform: clone only the states the measurement refers to. The displacement refers to position and, through the frame it is expressed in, to the anchor attitude, the attitude at the window start. Those are what have to be duplicated, and the published filter this section follows clones exactly that much [192]. Cloning the whole fifteen-element error state of eq. (6.2) instead produces a thirty-element augmented state. That quadruples the number of covariance entries carried and propagated and adds nothing the measurement can use. On the compute budgets of section 8.3 that factor is often what decides whether the technique ships at all.

The rotation in $\boldsymbol{h}$ is easy to leave out, and leaving it out is a frame error, not a simplification. The model does not emit a navigation-frame displacement. It emits a displacement in the gravity-aligned, window-anchored frame of section 8.1. So the measurement function has to bring the filter’s own position difference into that frame before comparing. It does that through $\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}$, the rotation from the window frame to the navigation frame. That rotation is built from the clone’s attitude: gravity fixes two of its axes and the device’s yaw at the window start fixes the third. Because the anchor attitude appears in the measurement function, the Jacobian has *three* blocks and not two. In the error-state variables of eq. (6.2), evaluated at the current estimates as usual,

$$
\begin{gathered} \boldsymbol{H}_{\delta\boldsymbol{p}_j} = {\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}}^{\!\top}, \qquad \boldsymbol{H}_{\delta\boldsymbol{p}_i} = -{\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}}^{\!\top}, \\ \boldsymbol{H}_{\delta\boldsymbol{\theta}_i} = [{\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}}^{\!\top}\left(\hat{\boldsymbol{p}}_j - \hat{\boldsymbol{p}}_i\right)]_{\times}\,\boldsymbol{\Pi}_{\psi}, \end{gathered} \tag{8.4}
$$

where $\boldsymbol{\Pi}_{\psi}$ projects the clone’s attitude error onto the local vertical, keeping the yaw component alone. It keeps only the yaw because gravity pins the window frame’s other two axes. A roll or pitch error in the anchor attitude does not rotate the frame the displacement is expressed in, whereas a yaw error rotates it directly.

Write the projection out, because a plausible-looking implementation goes wrong here. The error-state attitude $\delta\boldsymbol{\theta}$ of eq. (6.2) is a *body-frame* rotation vector. The clone’s error therefore has to be resolved into local level before its vertical part can be taken: $\boldsymbol{\Pi}_{\psi} = \boldsymbol{e}_3\boldsymbol{e}_3^{\!\top}\,\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}(\hat{\boldsymbol{q}}_i)$, built from the clone’s own attitude estimate. A bare $\boldsymbol{e}_3\boldsymbol{e}_3^{\!\top}$ in body axes is the same thing only for a perfectly level device. Hold a phone at forty-five degrees, and it keeps a fraction of the true yaw error and leaks roll and pitch into the block.

This is the model the field’s anchor filter linearizes [192]. Writing $\boldsymbol{H}$ instead as a bare position difference, $\begin{bmatrix} \boldsymbol{I} & \cdots & -\boldsymbol{I} & \cdots\end{bmatrix}$, is the same measurement written in the navigation frame. That is a silent error for any model whose output is anchored to its window.

**The frame contract determines the Jacobian.** The attitude block above belongs to a measurement model in which $\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}$ is an estimated function of the clone’s attitude. Updating that attitude must also update the nominal frame used in the residual, and the Jacobian must be the derivative of that same function. A yaw-only local rotation and an Euler-yaw extraction at arbitrary tilt cannot be substituted without checking their derivatives.

The code you can run in this chapter works differently. Each increment arrives as a packet that supplies a fixed $\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}$, displacement, and covariance. With that transform held fixed, $\boldsymbol{h}={\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}}^{\!\top}(\boldsymbol{p}_j-\boldsymbol{p}_i)$ has the two position blocks but no derivative with respect to the clone’s attitude. The packet experiments are conditional on their supplied frame. They do not demonstrate the uncertain-anchor orientation correction derived above. A satellite update that arrives in between still corrects both current and historical means through their cross-covariance, and any attitude injection must reset the covariance coordinates consistently.

For the uncertain-anchor model, the third block cannot be postponed, and one line of arithmetic shows why. Rotating a displacement $\boldsymbol{d}$ by a yaw error $\delta\psi$ moves its far end by roughly $\lVert\boldsymbol{d}\rVert\,\delta\psi$. Over a one-second window at walking pace $\lVert\boldsymbol{d}\rVert$ is on the order of $1.4$ m. That gives about $2.4$ cm per degree of anchor yaw error, and some twelve centimetres at five degrees. This is the same order as the per-window uncertainty a learned displacement model reports, so the omitted term is not small. A filter that omits the block charges the anchor’s heading error to the position states, and reports a covariance that never accounted for it.

Cloning is routinely credited with more than it does. It does three things. It makes a two-epoch measurement expressible at all. It puts the anchor attitude into the measurement, where the frame choice requires it. And it accounts for the estimation history the anchor and the current state share. Together these give the update its correct innovation covariance [225]. What it leaves unfixed is set out shortly. The general method, with a sliding window of many clones, is taken up for the tightly-coupled problem in section 10.7; one clone is enough here.

The same construction also handles an absolute observation that arrives late. A delayed satellite fix refers to the clone’s epoch alone and not to a displacement between endpoints, and its correction reaches the current state through the cross-covariance. Section 11.5 develops that use, and section 11.6 explains when old states can leave the retained trajectory. A clone’s epoch is fixed, but its estimate can still change.

The innovation covariance the update forms shows why the cross-covariance matters so much. With the augmented state of eq. (8.3), and taking the position blocks alone,

$$
\boldsymbol{S} = \boldsymbol{P}_{jj} + \boldsymbol{P}_{ii} - \boldsymbol{P}_{ij} - \boldsymbol{P}_{ij}^{\!\top} + \boldsymbol{R}_{\mathrm{mm}}, \tag{8.5}
$$

with $\boldsymbol{R}_{\mathrm{mm}}$ the model’s calibrated covariance. This is the same quantity eq. (8.1) calls $\boldsymbol{R}_k$ where the model emits one per window. Inside the filter it needs a name that does not collide with the satellite fix’s $\boldsymbol{R}$, so $\boldsymbol{R}_{\mathrm{mm}}$ is the form used from here on.

Written this way the expression leaves out two details that do not change its shape. One is the common rotation of eq. (8.3), which conjugates the whole bracket without changing its eigenvalues. The other is the anchor-attitude block of eq. (8.4), which contributes a further term through the clone’s attitude covariance and its cross-covariance with the positions. What matters is the two minus signs.

A scalar example shows what those minus signs do. Let the anchor’s position variance be $\boldsymbol{P}_{ii} = 1$ in whatever units, and let the window add $q$ so that $\boldsymbol{P}_{jj} = 1 + q$. Let the two epochs be fully correlated through their shared history, $\boldsymbol{P}_{ij} = 1$, and let the model report variance $r$. The innovation variance is then $q + r$. That is the honest answer. The *difference* between the two epochs is uncertain only by what the window added and what the model does not know, because a relative measurement makes no claim about where the pair sits as a whole. The gain on the live position works out to $q/(q+r)$ and the variance it removes to $q^{2}/(q+r)$, which can never exceed $q$. Cloning will not reduce the absolute-position variance by more than the window’s own growth.

Now set $\boldsymbol{P}_{ij} = 0$. The innovation variance becomes $2 + q + r$, and the update behaves as though an absolute position had been measured. The variance it removes is on the scale of the anchor variance itself instead of on the scale of $q$. That information is invented, not recovered. A measurement that contains nothing about absolute position has been credited with knowing something about it, and the filter comes out over-confident. It is the same failure the warning below describes, reached through the covariance and not through the update rate.

So cloning does not make the update more informative. It *refuses to fabricate absolute-position confidence*. It sends the relative information instead into the states that produced the increment: the velocity, the attitude, and the biases that determined how far the platform actually moved during the window. Those are the states a displacement is genuine evidence about. A naive update gives them too little of that information while it inflates its certainty about position.

Keep three levels of correlation apart here, the same three section 8.5 listed, because they have three different remedies. The first is the shared estimation history between the anchor and the current state. Both estimates descend from the same past, and the cross terms of eq. (8.5) account for exactly that. Cloning handles this level completely.

The second is that the increment and the propagated estimate it corrects were computed from the *same raw inertial samples*, so their errors are dependent at the sensor level. Cloning does not fix that, because the filter’s cross-covariance describes how two of its own epochs relate, not how a network’s error relates to an integration’s. The remedy is to inflate the model’s covariance deliberately.

The third is correlation between *successive* increments, which is a property of the model and not of the filter. It is contained by not overlapping windows and by the same inflation, quantified in eq. (8.2).

Assuming that one remedy covers the others is the most common way this arrangement ends up over-confident. A deployed learned-displacement filter generally needs cloning *and* a deliberately inflated covariance. They address different levels, their magnitudes are unrelated, and section 8.5 measures the inflation instead of guessing it.

There is a single-epoch measurement form that avoids carrying both displacement endpoints. Know exactly what it changes. Using non-overlapping windows with an inflated $\boldsymbol{R}_{\mathrm{mm}}$ is *not* a substitute for cloning. It addresses the second and third of the three correlation levels above and leaves the first untouched, and a measurement of two epochs still cannot be written down in a filter that carries one.

What can be written down is a quantity belonging to a single epoch. Divide the increment by the window length and fuse it as an *average velocity* over the window, timestamped at the window’s midpoint, against the velocity the filter already carries. Under constant acceleration the average velocity over an interval is exactly the instantaneous velocity at its midpoint. Away from that ideal case, the discrepancy depends on the changing acceleration and the window length, so check the approximation against a stated motion and error budget.

This form avoids a two-endpoint displacement clone, but any delay in delivering the midpoint observation still needs timing machinery. The position difference disappears from the measurement function, but the frame does not. The model still emits in its window-anchored frame, so the rotation ${\boldsymbol{C}_{\mathrm{w}}^{\mathrm{n}}}^{\!\top}$ of eq. (8.3) is still there, applied now to a velocity and not to a difference of positions.

The uncertainty model still has to account for the sensor-level dependence on the propagation described above, and for the anchor attitude. The anchor attitude enters this form as a fixed rotation and not as a state, so its uncertainty no longer appears in the Jacobian block of eq. (8.4). Those correlation and frame issues remain after the change to average velocity. Departure from the midpoint motion model is a separate approximation error. Increasing $\boldsymbol{R}_{\mathrm{mm}}$ can reduce its influence, but cannot remove a deterministic mismatch in the mean.

You must also choose which instantaneous velocity the average represents. The midpoint interpretation is exact under constant acceleration, but the filter may already have passed that epoch by the time the window closes. Interpreting the average as the velocity at the window’s end is a different measurement model. Even under constant acceleration, the endpoint velocity differs from the average by the acceleration times half the window duration. Use an explicit motion correction, or establish that this discrepancy fits the application’s error budget. Changing the timestamp and inflating $\boldsymbol{R}_{\mathrm{mm}}$ alone does not establish validity.

Endpoint interpretation also leaves inference and transport latency untouched. If the result arrives after the filter has passed the endpoint, it is still an out-of-sequence measurement. Sections 11.2 and 11.4 develops those distinct timing and model checks. Measure consistency (section 6.6), and adopt the two-endpoint formulation when preserving the displacement information justifies its bookkeeping.

One thing people often do is not an alternative: handing the position difference to the filter as though it were an absolute position fix. That is precisely the second update in the scalar example above. It invents absolute-position confidence the increment never contained. No amount of inflating $\boldsymbol{R}_{\mathrm{mm}}$ repairs it, because the information is credited to the wrong state, whatever its amount.

One detail that follows is easy to get wrong in code. An increment carries *two* timestamps, and both have to be honoured: the clone is anchored at the window’s first sample and the update is applied at its last. Inference latency may mean the increment reaches the filter after it has already propagated past that last sample. The increment is then an out-of-sequence measurement in the precise sense of section 6.9.

The operational choices belong to sections 11.4 to 11.6: replay the intervening estimator events, retain the relevant historical states and their correlations, or keep a recent trajectory editable. A reorder buffer can absorb arrivals within its waiting budget. Observations older than the retained history need an explicit rejection policy. A system must fix that timing policy before fusing late model outputs. None of these choices removes the learned measurement’s shared-sample or successive-window correlation, which still requires the separate treatment described above.

> **Warning: Overlapping windows are the quiet failure**
>
> Feeding every output of a window that slides by less than its length to the filter as an independent measurement is this chapter’s most common implementation error. Nothing crashes; the track often looks better at first. The covariance shrinks faster than the error, and the symptom appears elsewhere: a gate rejecting good satellite fixes. If consistency degrades as the model’s update rate rises, this is why.

## 8.7.3 The Fallback Ladder

> **Key Idea**
>
> Decide before deployment what drives the state when inputs go missing: the learned model, then the model with inflated covariance, a platform model on a surviving control input, constant velocity, and finally hold and inflate. Each rung down costs accuracy.

The motivation for all of this was the dropout section 6.10 described: a tunnel, a canopy, an urban canyon, or a receiver duty-cycled off to save power. But a second thing can go missing. The learned model’s own input can degrade or disappear, and something must still drive the state.

Define the degradation order explicitly, before deployment and not during an incident. The result is a ladder of fallbacks. Each rung costs more accuracy than the one above it, and each is preferable to the rung below.

1. **Learned model, healthy input.** The nominal path.
2. **Learned model, flagged input.** The conditioning chain reports degradation (section 3.7) or the gate rejects the output. Keep the model but inflate its covariance, or drop individual outputs while continuing to run.
3. **Platform model on a surviving control input.** If wheel speed or a rotor command is still arriving, section 7.4’s inputs outlive the inertial stream, and a hand-written platform model is better than an assumption.
4. **Constant velocity with inflated process noise.** Nothing is arriving. Propagate on eq. (7.1) and let the covariance grow honestly.
5. **Hold and inflate.** Even velocity is untrustworthy. Hold position, grow the covariance, and make the uncertainty visible to whatever consumes the track.

Figure 8.8 draws this ladder beside the filter it protects, with the trigger on each transition marked.

There is a third way an input degrades, and systems often miss it, because the input does not stop arriving. Fixes keep coming, on time, but they are no longer worth as much. The real indoor-to-outdoor sequence this chapter uses for its dropout demonstration [305] shows it. Read it channel by channel, as fig. 8.7 does.

Two channels a health check would normally consult look fine in aggregate. The first is the cadence. Fixes arrive at $0.94\,\mathrm{Hz}$ against a nominal one hertz, with a median gap of exactly one second, and the receiver’s status field never once reports a loss of fix. The second is the track. Laid over the reference on one axis, it follows it for the whole $518\,\mathrm{s}$ of the log. That overlay is a projection onto a single axis, so take it as one view and not as a verdict. The whole path agrees that the position did not freeze: the reported track covers about a third more ground than the reference walked across the same timestamps. Unbiased jitter can only add path length, never remove it. So that ratio rules out a frozen position, and it measures nothing at all about how far the receiver wandered.

Exactly one channel degrades, and it degrades by more than a factor of ten: the receiver’s own reported horizontal uncertainty runs from $8$ to $109\,\mathrm{m}$ across the sequence.

The cadence does show something. Two gap excursions are visible in the figure, the longest $15.5\,\mathrm{s}$, and they fall where the uncertainty is worst, so a threshold on gap length would fire twice. But those are two moments out of $518\,\mathrm{s}$. In the rest of that stretch fixes keep arriving on time, are worth no more than the ones inside the gaps, and produce no cadence event at all. A system watching the track for something obviously wrong sees nothing anywhere.

That is why section 6.7 teaches you to inflate the measurement covariance from the receiver’s reported accuracy and not to gate on a status flag. A gate conditioned on the flag would have passed every one of these fixes. Inflation reads the one channel that degraded and de-weights the fixes automatically. This is also *not* the crude stale-fix artifact, the literal repetition of an identical position. That accounts for well under one per cent of consecutive pairs here and never persists beyond three seconds, so waiting for a receiver to repeat itself would have caught almost none of this. The quiet failures of chapter 5 and chapter 6 are the same class, and the practical defence is the same: test the content of a measurement, and do not take its arrival as evidence that it is fresh.

![Three-panel indoor-outdoor dropout: the reported fix track following the reference for the whole 518 s, the reported horizontal uncertainty rising from 8 to 109 m on a log axis, and the inter-fix gaps holding a near-nominal 1 Hz cadence apart from two brief excursions, the longest 15.5 s](../img/07_gvio_dropout.svg)

**Figure 8.7.** An input that keeps arriving while its value collapses. Top: the receiver’s own reported positions against the reference path over a real indoor-to-outdoor sequence, which they follow for the whole log. Middle: the reported horizontal uncertainty, the one channel that degrades, running from $8$ to $109\,\mathrm{m}$ on a log axis. Bottom: the inter-fix gaps against the nominal one-hertz cadence. Two excursions are visible there, the longest $15.5\,\mathrm{s}$, so a monitor watching gap length would fire twice. It would not report anything sustained, because the overall rate holds $0.94\,\mathrm{Hz}$, the median gap stays at exactly one second, and the status field never once reports a loss of fix. The top and bottom panels are controls, and their looking healthy in aggregate is the point. Position says nothing at all, cadence says something twice, and only the reported uncertainty tracks how little the fixes are worth. This is why section 6.7 inflates the measurement covariance from the reported accuracy and does not gate on a status flag. The reference here is a LiDAR-inertial solution, not a survey-grade one [305]. Source: `book/figures/07_gvio_dropout.py`.

Two rules make the ladder work in practice. First, descend fast and climb slowly. Drop a rung immediately on evidence of trouble, and return to a higher rung only after sustained evidence of health, because oscillating between rungs is worse than sitting on a lower one. Second, make the current rung an observable output of the system, not an internal detail. The single most useful thing a field engineer can know about a degraded track is which rung produced it. Chapter 13 uses that output at fleet scale. The rung a session ended on is one of the few things a shipped device can report about how well it tracked without reporting anything about where it was. The sample-level mechanics of coasting through a missing sample belong to section 6.9 and are unchanged; what is new here is the model-level policy above them.

![The same filter with one more correction path. The tracker of chapter 6 is shown with the motion model’s displacement entering through a cloned state and the same gate the satellite fix passes through.](../img/07_integration.svg)

**Figure 8.8.** The same filter with one more correction path. The tracker of chapter 6 is shown with the motion model’s displacement entering through a cloned state and the same gate the satellite fix passes through. Alongside it is the fallback ladder that defines what drives the state when each input disappears. Nothing in the estimator changed. What changed is how many independent things can fail before the track is lost. Source: `book/figures/07_integration.py`.

> **Code Pointer**
>
> The integrated tracker is the evolution of the chapter 6 baseline, not a rewrite: the same filter, with a motion-model correction path, the gate, and the fallback ladder added. It ships with the dropout experiment that produces the numbers in section 8.8, fixed seeds included, so you can re-measure the change this chapter claims.

## References

[192] Wenxin Liu, David Caruso, Eddy Ilg, Jing Dong, Anastasios I. Mourikis, Kostas Daniilidis, Vijay Kumar, and Jakob Engel. TLIO: Tight learned inertial odometry. *IEEE Robotics and Automation Letters*, 5(4):5653–5660, 2020. doi: [10.1109/LRA.2020.3007421](https://doi.org/10.1109/LRA.2020.3007421). Preprint [arXiv:2007.01867](https://arxiv.org/abs/2007.01867).

[225] Anastasios I. Mourikis, Stergios I. Roumeliotis, and Joel W. Burdick. SC-KF mobile robot localization: A stochastic cloning Kalman filter for processing relative-state measurements. *IEEE Transactions on Robotics*, 23(4):717–730, 2007. doi: [10.1109/TRO.2007.900610](https://doi.org/10.1109/TRO.2007.900610).

[268] Stergios I. Roumeliotis and Joel W. Burdick. Stochastic cloning: A generalized framework for processing relative state measurements. In *Proceedings 2002 IEEE International Conference on Robotics and Automation (ICRA)*, volume 2, pages 1788–1795, 2002. doi: [10.1109/ROBOT.2002.1014801](https://doi.org/10.1109/ROBOT.2002.1014801).

[305] Jiangbo Song, Yining Hu, Liang Su, Jiahao Li, Wanqing Li, and Baoding Zhou. Mobile-GVIO: A multi-sensor GNSS-visual-inertial dataset for complex urban environments. Dataset, Zenodo, 2026. <https://doi.org/10.5281/zenodo.20525157>

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Putting the Learned Model in the Filter", Section 8.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/putting-the-learned-model-in-the-filter/

```bibtex
@incollection{mohamed2026nvmt-8-7-putting-the-learned-model-in-the-filter,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Putting the Learned Model in the Filter}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {330--340},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/putting-the-learned-model-in-the-filter/}
}
```

## For AI agents

- What this is: Section 8.7 of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/putting-the-learned-model-in-the-filter/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/putting-the-learned-model-in-the-filter/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
