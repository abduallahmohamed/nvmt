# 15.9 Case Study: The Same Failure, Run by the Loop

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 675 to 684.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/case-study/>

> **Key Idea**
>
> The previous chapter’s failure, run through the loop: detect, propose, validate, gate. The proposer could not reach the printed answer, but the general idea was in reach. Both loop repairs cured the failure, and every candidate, from any method, failed the gate.

This section takes what the previous chapter did by hand and does it by harness, on the same failure and with the same artifact. Section 14.8 took one device boot that never converges and staged it as a self-contained packet with no analyst labels in it. Two differently briefed agents diagnosed it, while a person moved every file between the agent and the repository. The four steps that person performed are the contract used here, in the same words: detect, propose, validate, gate. Chapter 12 owns the failure and its repair. This section covers only what a loop did about it.

**Two evaluation records.** The proposals, optimizer histories and original gate records are historical evidence and are never changed. The current validation and gate results come from a later, separately recorded re-evaluation named `full_marginal_v2`. It uses the same existing candidates and the original thresholds. What changed is one statistic, the normalized estimation error squared (NEES), which scales the state error against ground truth by the covariance the filter reports. It is computed over six states, from the full position–velocity covariance at the matching output epoch. No agent call, search or winner selection was repeated.

Accuracy, settling, detector counts and all pass/fail outcomes are unchanged. Original freeze-check failures remain part of the historical record, and a versioned re-evaluation does not retroactively make those freezes valid. The fraction of time NEES spends inside its nominal reference band describes correlated samples along trajectories. It is not coverage over independent trials, and it is not a calibration verdict. The cost ledger later in this section belongs to the original cycle.

**The holdout, stated before the result rather than after it.** This chapter starts in a worse position than the last one. Chapter 14 could honestly say only that its answer was derivable from the artifact it handed over, and it said so. Here the diagnosis and the repair are *printed in the previous chapter*, inside the repository the loop reads. A loop given the current repository and asked about this failure would be doing a lookup with extra steps, and it would look impressive doing it.

Two controls were designed against that, and *one of them ran*. The loop was to be run against a pinned historical state of this repository, from before the diagnosis existed, and also with its tools taken away. The pin was not used on this cycle, and a field in the record says so. The chapter would have been entitled to a stronger claim had it been used.

The second control did hold, and it holds well. The proposer ran with no tools at all, in a temporary directory outside the repository, with the failure packet passed to it as the only thing it could read. The previous chapter’s repair was therefore unreachable whether or not it existed on disk. That is a different mechanism from the pin, and for the instance it gets to the same place. You can check it in the run record.

Be precise about what that buys, because the obvious reading is too generous. Either control can withhold an *instance*. Neither can withhold a *class*. The instance here is this device boot: the declared prior radius, the initial covariance it was set against, which cells of the sweep contain a seed that never settles, and the fact that this particular filter was handed something false. None of that was reachable.

The class is the idea that a filter can be over-confident about its prior, and that an over-confident filter reports small errors while being badly wrong. No control we could build withholds that idea, because this book teaches it. Section 6.6 teaches it explicitly, several chapters before the cold-start failure was ever measured, and the vocabulary appears across most of the estimation chapters. A model that knows this field knows the class as well as an attentive reader of those chapters does.

Two checks, run separately, agree on that. One went through the repository’s history and asked when the relevant language entered the manuscript relative to when the failure was measured. The answer is weeks before. The other went through the prose and asked which sections teach the class. The answer is many, and early. So the instance is genuinely held out. The proposer could not reach the previous chapter’s repair, because it could not reach anything: no tools, no repository, one packet in its arguments. The class is not held out, and the results file says so in its own field.

One instance-level phrase survives every control we have. It is a single clause describing how the velocity update nests inside the position update. It lives in the sweep’s own source file, so removing it would remove the failure’s source along with it. We disclose it here and do not argue it away.

## 15.9.1 Detect

A person noticed the failure in chapter 14 because a person looked. Here a battery of gates runs over the initial-condition sweep the way telemetry runs over a fleet. That sweep comes from section 12.8, where it served a different purpose, and it is reused unchanged as the population a detector runs over. The interesting result is not that something fired, but which gates fired and which did not.

The consistency statistic, NEES, needs care as a detector. In the original packet it is enormous at the very first sample and back inside the nominal band a couple of minutes later, while the position error has grown considerably. So it does not miss the failure. It signals loudly and then goes quiet, because the filter’s covariance has inflated to match its own error and the statistic is a ratio of the two. Section 14.8 prints the values for this exact run, and section 6.6 defines the statistic.

Its second problem as a fleet detector is more limiting. Computing it needs ground truth, and a fleet does not have ground truth. A statistic that only works where you already know the answer is a laboratory instrument.

Working out which gates could fire on this failure produced a finding about the book’s own telemetry before the loop proposed anything. Three of the signals available on this failure fire without needing ground truth. The sharpest is the fraction of position fixes the filter was offered and rejected. An over-confident prior rejects almost everything, and a device can count that about itself.

When this detector was designed, the telemetry schema of chapter 13 had no field for it. The schema carried a gate-rejection rate for the magnetometer and nothing equivalent for position fixes. A fleet running that build could have seen the *symptom*, a device that never settles, and could not have named the *cause*. The counter has since been added, because this work exposed the gap, and it is reported in that chapter. A person found this gap while designing the detector, not a loop.

> **Field Note: One counter, invisible until somebody asked**
>
> The finding was one added counter. It is obvious in hindsight, and it stayed invisible for as long as nobody asked which of their signals a device could actually compute about itself.

The battery can be counted in two ways, and they do not agree. Five rules were run. One is a deliberate control that fires on everything. *All four* of the others fire on every one of the starts that never settle, so firing is not what separates them. Two of those four, though, turn out to be one statistic under two names. As independent evidence there are only *three*, and all three fire. A monitor that counted rows would think it had four confirmations, and it would have three.

What separates the rules is what else each one fires on. By that measure the truth-free rules are the precise ones. The statistic that needs ground truth is the loosest, and it is also the one a device cannot run at all. The bottom row is the control built to fire on everything, present for the same reason as the deliberate non-signal in section 13.3.1. Without a row that means nothing, you have no way to tell that the other rows mean something.

Figure 15.6 shows the whole battery run over the sweep. Every gate catches the failures, so read it for what each gate brings besides them.

![Two panels. The upper panel is a ladder of five horizontal bars, one per gate, on an axis counting starts out of two hundred and eighty-eight. Each bar begins with a coral segment thirty-four starts long, the starts that never settled, and continues in gray for whatever else the gate fired on. Reading down, the bars get longer: coasting fraction over zero point five, fix-rejection rate over zero point five and median position NIS over seven point eight one all reach thirty-eight and are marked truth-free, with the middle two bracketed as one statistic under two names; NEES at the first sample over twelve point five nine reaches sixty-four and is marked as needing ground truth; session longer than sixty seconds reaches all two hundred and eighty-eight and is marked a control that fires by construction. The lower panel plots every start as a dot on an axis of the fraction of offered fixes the estimator refused, in two rows: the two hundred and fifty-four that settled, whose dots pile up at zero with a median of zero, and the thirty-four that never settled, whose dots all lie beyond zero point five with a median of zero point eight three eight. A dashed coral rule marks the gate at zero point five, and four dots from the settled row sit to the right of it.](../img/13_detect.svg)

**Figure 15.6.** A battery of gates run over the 288 starts of section 12.8’s initial-condition sweep (36 cells $\times$ 8 seeds), the way telemetry runs over a fleet. **(a)** Every one of the four non-control gates fires on all 34 starts that never settled, so what separates them is what else they bring. The three truth-free rules add 4 more starts. NEES at the first output, from the full covariance, adds 30. The deliberate non-signal at the bottom adds 254 because it is built to fire on everything. The middle two rows are one statistic under two names, since the rejection rate is exactly the fraction of innovations past the tracker’s own chi-squared gate, asserted on all 288 starts. Counting both as evidence would give a monitor false confidence. The row that fires and needs ground truth is the one a device cannot run at all. It uses the full six-by-six position–velocity covariance at the same output epoch; this gate count is not a calibration verdict. **(b)** The truth-free field the section names, the fraction of offered position fixes the estimator refused, drawn per start. The two populations separate at 0.000 against 0.838 on the published medians. The 4 starts above the gate that settled anyway are drawn and not hidden: they coasted through most of a session and recovered. This fleet is derived, not observed. The estimator runs are real, the population is not a field population, and no claim about real users rests on it. Source: `book/figures/13_detect.py`.

## 15.9.2 Propose

Here the difference from the previous chapter is one of kind, not of speed. The two arms in section 14.8 each produced one diagnosis, because that is what an agent asked a question produces. The loop fans out: several candidates against the same packet. Each one must arrive with the test that would show it wrong, and none may touch the evaluation surface.

On this cycle the fan-out produced two distinct proposals out of eighty calls, and the two are not the same fix. Both raise the floor under the filter’s initial position uncertainty, and they differ in what they take that floor from. One takes the larger of what the filter was told and what the source declared. The other takes the declared radius alone, which is tighter wherever the filter was told more than the source declared. Seventy-seven of the eighty calls proposed the first and three proposed the second, all three from one model. Section 15.4 carries the full population.

Whether that difference matters is a question about the gate and not about the models. The next two stages answer it.

## 15.9.3 Validate

The surviving candidates are re-run over the same thirty-six initial-condition cells and the same seeds the rest of this book uses. A deterministic script produces the score of record, over ground truth the proposer never saw. That is what makes this section evidence and not a demonstration. A candidate that argues well and does not move the sweep loses, and nobody has to adjudicate the argument.

One property of this design has to be labelled before any number is read. If the loop proposes precisely the repair the previous chapter already measured, its validation numbers are identical to that chapter’s, exactly, by construction. That is a round-trip check, confirming that the harness reproduces a known answer. It is not independent evidence about the loop, although it will look like the strongest evidence in the section.

The result is unambiguous, and it is the same for both candidates. Under the baseline, 34 of the 288 starts never settle. Under either candidate, none do. Read that per segment, meaning per named group of cells, and not pooled. The reason is that 31 of the 36 cells are healthy under every arm and dominate any pooled statistic, and a median over all 288 starts cannot see a cure that lives in the tail of the other five. That is why the effect is visible in the tail ratios and not in the medians.

The round-trip check applies here. The candidate that seventy-seven of eighty calls proposed is, bit for bit, the repair the previous chapter published. The results file asserts the match, and the script that writes it refuses to publish if the assertion fails. That says the harness is wired correctly and the sweep reproduces a known answer. It is *not* evidence about the loop’s judgement. The strongest-looking number in this section is the one that was guaranteed in advance.

## 15.9.4 Gate

The last step is the release A/B of section 13.10.4, run by the loop and read against a bar written down before the outcome was known. Writing the bar first is the entire content of this stage. A threshold chosen after seeing the result is not a threshold, and this is the easiest place in the whole loop to lose an experiment without noticing.

Figure 15.7 walks all four stages on the real packet: the statistic that fired against its band, the fan of candidates with the survivor marked, the validation re-run against the shipped configuration on the same seeds, and the gate decision against its bar. Both candidates fail.

That is the case study’s result, although everything up to it pointed the other way. Both proposals were aimed correctly, and both cured the failure completely on every segment. Neither one clears a bar that was written down and hashed before the comparison produced its first candidate.

What they fail on is not the cure. It is a no-regression rung, a check that the repair makes nothing worse. In the 288 starts of the validation sweep, the start that loses most comes out worse by about two-thirds of a metre at sixty seconds, against a rollback bound of eight centimetres. It is one of the starts that were already failing. Starts that were healthy fail the same rung by a smaller amount. The tighter of the two candidates fails an additional rung at two minutes. Both would trigger a rollback. No human override was exercised, and there was nothing to override, because the gate and the person agree.

Keep that population in mind. The holdout verdicts later in this section are over a different one, 216 starts none of the candidates was tuned against, and the two sets of numbers are not comparable.

The uncomfortable part is that the repair the previous chapter shipped by hand is one of the two that fail here. It is the same fix, the same sweep and the same seeds, and a gate this chapter added afterwards says no. That does not contradict or retract the earlier chapter. The earlier chapter measured whether the repair cured the failure, which it does. This gate asks a different and stricter question: whether curing it cost anything anywhere else. **A bar set in advance is only meaningful if it is allowed to reject the answer you were hoping for**, and this one did, on the first occasion it could have.

## 15.9.5 What Is Genuinely Different, and What Is Only Faster

> **Key Idea**
>
> Moving artifacts got faster, and that is all. The fan-out that should differ in kind barely happened here. The classical tuner, with no language model in it, drew with the loop, and its objective proved nearly blind to what mattered.

Compare this run with the hand-carried one. What is only faster is the moving. A person carrying artifacts between an agent and a repository does in an afternoon what a harness does in minutes. That is worth having and is not interesting. What is supposed to be different in kind is the fan-out and what it makes affordable. One person forms one hypothesis and pursues it, while a loop forms several and lets validation choose. On this packet that difference mostly did not appear. Eighty calls produced two ideas, and one of the two models produced the same single idea every time it was asked. The mechanism is real, and the packet did not exercise it.

The repair is the same repair. The claim here was never that a loop finds a better answer than a careful engineer with the same packet. It is about the path: how many candidates it took, what was rejected and why, and what the whole thing cost. The claim was scoped this way before the run and not after it, because a chapter that needed a better answer to justify itself would find one whether or not it existed.

There is a third arm in this comparison, and it is the oldest one in the chapter. It takes the classical approach from section 15.1: Bayesian optimization over the filter’s noise parameters, scored against a consistency cost. It was run on this same failure with no language model anywhere in it [57, 58]. It costs almost nothing to run, and it has been a known technique for years.

It refuted my premise on its first arm. Before running it, I had predicted that tuning process noise could not repair a wrong initial condition, because the defect is in the prior and process noise is not the prior. That prediction is wrong. The process-noise arm drives the never-settling starts to zero on the population it optimizes against. The prediction is left in the source verbatim with its outcome appended. Rewriting a pre-registered prediction destroys the only property that made it evidence.

The harness, not I, made a second prediction later. Before the gate ran, the tuner’s own script recorded that every tuner winner would fail on the no-regression rungs over the healthy cells. That one was confirmed, three winners out of three. So there were two predictions, one refuted and one confirmed, about different questions at different stages. A chapter that reports "the pre-registration held" without saying which one would be claiming credit for the prediction that was wrong.

Then the arms were gated on 216 starts they had never been optimized against. Five candidates have now been proposed for this defect: two by the loop and three by the tuner. **All five fail.** Four of them cure the failure they were aimed at, and none of the four is shippable. That is a stronger and less comfortable result than either arm winning, and it says something about the bar and not about the methods.

The fifth is worse than a failure, and it is the reason the classical arm belongs in this chapter. The tuner was also run with a widened search range. That arm’s winner takes a sweep in which eight starts never settle and returns one in which seventy-one of seventy-two never settle. It is the only candidate that fails the recovery rung outright, and its cost was the best of its arm. An optimizer minimising a consistency cost found, and confidently returned, a configuration that makes the defect nearly universal. That is not a language-model failure. It would not have been visible without a gate that scores the estimator instead of the objective.

![Four stacked rows, one per stage of the loop, each drawn as a single horizontal bar spanning the whole of that stage’s own population, with the population named at the left. Detect: two hundred and eighty-eight starts, of which a coral segment of thirty-four never settle and an amber segment of four tripped the detector and recovered, the rest in grey. Propose: eighty calls in one unbroken slate bar, marked zero rejected. Validate: two hundred and eighty-eight starts per candidate, with the baseline’s thirty-four never-settling starts in coral, annotated that both candidates take it to none. Gate: five candidates on two hundred and sixteen held-out starts, the whole bar coral, marked zero of five pass. A band beneath records that the five candidates failed between five and twenty of the twenty-one rungs, that the two validation-population verdicts and the held-out verdicts are different populations and are not mixed, and that one control held rather than two: the pin was not used, so the holdout rests on tool denial alone and three of the four rules were mechanically enforced.](../img/13_case.svg)

**Figure 15.7.** One loop cycle, w1-001, walked end to end on the failure packet of chapter 14. Each row is the whole of its own population and the populations differ, so no bar is comparable with the bar above it. **Detect:** of 288 starts, 34 never settle, and the truth-free gate fires on 38. The difference is sessions that tripped the detector and recovered. All three nonredundant gate definitions fire. The remaining non-control gate is exactly the same statistic as one of them, so counting it as separate evidence would give a monitor false confidence. Would a fleet have caught this? Yes, with that many extra alarms. **Propose:** 80 calls, zero rejected, converging on two distinct candidates, which is agreement among models and not selection. **Validate:** both candidates take the sweep from 34 never-settling starts to none, over all 288 starts, of which 208 are distinct runs. **Gate:** on 216 held-out starts that no candidate was tuned against, five candidates were judged and zero passed. The two 288-start verdicts and these held-out verdicts are different populations and are not mixed. The holdout is carried by tool denial alone. The design called for a pinned pre-diagnosis worktree as well, and it was not used, so 3 of the 4 rules were mechanically enforced. A control that was designed is not a control that ran. Proposal counts and costs retain the original cycle. Validation and gate results re-evaluate its existing candidates using NEES from the full position–velocity covariance, under the original thresholds. No new proposals or search occurred. Source: `book/figures/13_case.py`.

Two of the tuner’s solutions are worth looking at directly, because a pass or a fail does not show what is wrong with them. One arm was allowed to vary the initial position uncertainty itself. It chose a value on the order of six hundred metres, against a declared prior radius of thirty. In effect it told the filter to forget the prior. That reverses chapter 12’s own principle, that a declared accuracy is a floor and not a truth. The optimizer treated it as neither. The other arm sat at the limit of its search range on the accelerometer noise, at a value no accelerometer of this class would produce.

One finding explains both, and it makes the whole arm worth its cost. It is not a finding about tuning. **The objective is nearly blind.** Across the ten best evaluations of the widened arm, the cost varies by about a tenth of a per cent while the position error varies by more than two hundred and sixty per cent. Ten of thirty evaluations report an identical cost while one noise parameter ranges over a factor of $5.2\times10^{5}$. The optimizer was choosing confidently among points its own objective cannot tell apart. This is the proxy problem of section 15.5, in a method with no language model in it anywhere. That is precisely why it belongs in this chapter: the failure comes from the structure, not from agents. Figure 15.8 puts the gate outcome and the blindness side by side, because the second is the explanation of the first.

![Four panels. The first is a ladder of five horizontal bars, one per candidate repair, on an axis counting failed gates out of twenty-one; every bar is coral because every candidate failed, and they run from five failed for the loop’s max-of-both candidate, which is marked as reproducing the previous chapter’s fix, down to twenty of twenty-one for the tuner’s widened-box arm. A line beneath reads five candidates for one defect, four genuinely different repairs, zero passed. The second panel plots the widened arm’s ten best evaluations by cost against position error on a linear vertical axis; a single coral dot marks the point the optimizer chose, high on the error axis, and a single teal dot marks nine coincident evaluations that share both a cost and an error far below it. The third panel plots all thirty evaluations against the gyro angle-random-walk parameter on a logarithmic horizontal axis, where ten teal points lie in a perfectly flat row at one cost while the parameter spans more than five orders of magnitude. The fourth panel has one row per parameter and shows the narrow winner in teal against the widened winner in coral, measured as a fraction of the narrow box’s log range, with a dashed amber wall at one and a tinted region beyond it; two of the four widened positions sit inside that region.](../img/13_autotune.svg)

**Figure 15.8.** A classical Bayesian-optimization auto-tuner run against the same defect the loop attacked, over three search arms and 30 evaluations each. **(a)** The score of record is the gate, not the cost: 5 candidates were carried to a frozen gate on 216 held-out starts none of them was tuned against, and 0 passed. 4 of the five are genuinely different repairs, and the one that reproduces chapter 14’s fix still fails 5 of the 21 rungs. **(b)** and **(c)** show why searching harder would not have helped. Panel (b) shows the ten best by cost and panel (c) all 30 original evaluations. In the ten-best subset the objective spans 0.102% while the position error it exists to reduce spans 261%. The point the optimizer chose is the worst of them, at 6.58 m against 1.82 m for the other nine coincident points. Across all 30 evaluations, ten share that identical cost and error, and those ten span a factor of $5.2\times10^{5}$ in `gyro_arw`: across more than five orders of magnitude the objective cannot see that parameter at all. **(d)** The widened search box was binding, on two axes, and it was not harmful: the point beyond it is worse on everything that matters and is the only candidate to fail the recovery rung. Costs are never compared across arms in this figure, because one arm varies a parameter that enters the cost’s own normaliser. Synthetic throughout, from this book’s own tracker simulation. The search history and winner selection are the original records. Gate results re-evaluate those existing winners using NEES from the full position–velocity covariance, under the original thresholds. No search was rerun. Source: `book/figures/13_autotune.py`.

## 15.9.6 What It Cost

The ledger records wall clock, model calls, tokens, and the number of times a person had to intervene. All of it is from the original cycle, and the later diagnostic re-evaluation is excluded.

> **Result: One cycle’s ledger**
>
> The cycle ran in about twenty-six minutes of wall clock and cost a little over ten dollars in model invocations. About five dollars of that is attributable per unit of work on the arm under test. Eighty calls produced two units, so forty calls per unit.

The human review time was zero seconds, and that number misleads without its condition. **It does not mean no review was needed. It means the loop never asked.** All four of the held decision points recorded zero seconds, because the configuration for this cycle did not stop at any of them. A person reading the outcome afterwards is not review time inside the loop. So this cycle’s ledger contains no measurement of the review burden at all, and that is the cost this chapter has insisted on most. The zero is the least informative number in the whole ledger and the easiest one to quote approvingly.

One more line from the ledger is a trap for anybody instrumenting an agent. The field literally named input tokens reports 92 for this cycle. The tokens actually billed as input are 853,664. The difference is the prompt cache. Almost the entire prompt is routed through it, so the obvious field understates the input cost by four orders of magnitude. Quote the billed total or quote nothing.

## References

[57] Zhaozhong Chen, Christoffer Heckman, Simon Julier, and Nisar Ahmed. Weak in the NEES?: Auto-tuning Kalman filters with Bayesian optimization. In *Proc. 21st International Conference on Information Fusion (FUSION)*, pages 1072–1079, 2018. doi: [10.23919/ICIF.2018.8454982](https://doi.org/10.23919/ICIF.2018.8454982). Preprint [arXiv:1807.08855](https://arxiv.org/abs/1807.08855).

[58] Zhaozhong Chen, Harel Biggie, Nisar Ahmed, Simon Julier, and Christoffer Heckman. Kalman filter auto-tuning with consistent and robust Bayesian optimization. *IEEE Transactions on Aerospace and Electronic Systems*, 60(2):2236–2250, 2024. doi: [10.1109/TAES.2024.3350587](https://doi.org/10.1109/TAES.2024.3350587). Preprint [arXiv:2306.07225](https://arxiv.org/abs/2306.07225) circulated under the earlier title "Kalman Filter Auto-tuning through Enforcing Chi-Squared Normalized Error Distributions with Bayesian Optimization".

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: The Same Failure, Run by the Loop", Section 15.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/case-study/

```bibtex
@incollection{mohamed2026nvmt-15-9-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: The Same Failure, Run by the Loop}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {675--684},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/case-study/}
}
```

## For AI agents

- What this is: Section 15.9 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
