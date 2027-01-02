# 13.11 Case Study: Reading a Fleet That Was Never Instrumented

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 579 to 583.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/case-study/>

> **Key Idea**
>
> A public corpus of thirty-nine sessions is treated as a fleet: only truth-free statistics make the call, and the hidden truth is revealed afterwards to grade it. It demonstrates a method; it measures no product.

This book has no fleet. That sentence belongs in the section’s first line rather than in a footnote, because everything below depends on it. What follows takes a public corpus of thirty-nine recorded sessions and treats it *as if* it were a deployed population, computing only statistics a real deployment could have collected. It is a demonstration of a method, not a measurement of any product.

The setup is worth stating precisely, because the exercise is only worth anything if the restriction is real. Thirty-nine sessions were recorded on one device. Twenty-three are ordinary handheld motion. Sixteen were recorded with a deliberate physical disturbance, and five of those have a magnet fixed to the device at a stated distance between one and five centimetres, which is the measured stand-in for the customer who kept the product in a metal case. Every session carries optical truth. **That truth was held by the grader and never touched by anything computing a telemetry field**, which was tested rather than promised: corrupting the optical reference to nothing at all leaves every truth-free statistic bit-identical.

**The exercise, stated so it can be checked.** *Corpus:* BROAD [172], all 39 trials: 23 undisturbed and 16 disturbed, classified mechanically from the trial names with none unaccounted for. One device, one recording per trial, optical reference attitude throughout. CC-BY-4.0.

*Span:* the two halves of the exercise do not share a span, and saying so is part of stating it checkably. The hidden truth, which is the per-session attitude error, is scored over the dataset’s own movement mask, the portion the dataset says to score, after the constant per-trial heading offset that section 4.5 removes. The twenty-six truth-free candidates are computed over the *whole* recording, mask and all, because that is what a shipped device would have: a device does not know which part of a session somebody later decided was worth scoring. So the grader’s half is narrower than the fleet’s half, deliberately, and every rank correlation here pairs a whole-session statistic with a movement-window error.

*What was allowed across the simulated boundary:* twenty-six candidate statistics, computed from the inertial and magnetic streams and the estimator’s own output. No reference trajectory. No raw upload. No position, except for one deliberate pair of variants where a coarse position was allowed so that the value of having one could be measured rather than assumed (section 13.3.1).

*What was held back:* the per-session attitude error against optical truth: the quantity a real deployment never has, used here only to score the exercise afterwards.

*Artifacts:* `book/figures/data/11_notruth_metrics.npz` (the truth-free half with its grading) and `book/figures/data/11_lab_vs_field.npz` (the hidden truth). Emitters `book/code/ch11/11_notruth_metrics.py` and `11_lab_vs_field.py`. Every number below is a named key in one of those two files.

*Honest limit, recorded in the caches themselves:* this is a laboratory corpus with staged disturbances, not field telemetry. The gap it measures is a *lower bound* on a real corpus-to-field gap and is never an estimate of one.

## 13.11.1 The Call, Made Without Truth

Play it forward the way a deployment would. The fleet reports its records, you segment them, and one segment stands out. Its field-magnitude gate rate, the fraction of a session the measured magnetic field magnitude sat outside a band around that session’s own median, is mostly far above the rest. Across the ordinary sessions that statistic sits between $0.000$ and $0.001$. Across the flagged group its median is $0.07$, more than sixty times the top of that range, though the lowest flagged session falls inside it.

Set the threshold the way a deployment has to, from the sessions you believe are fine, and accept the false-alarm rate that follows. The ninetieth percentile over the twenty-three ordinary sessions puts the realized false-alarm rate at three sessions in twenty-three, $0.13$. At that operating point the gate flags twelve of the sixteen disturbed sessions, a detection rate of $0.75$.

That is the deliverable, and it is a decision rather than a number. A segment of the fleet is operating in a magnetic environment that does not match the rest. Nothing so far says how much it hurts, or even that it hurts at all. What it justifies is step one of the collection loop: the hypothesis that some users are operating the device near a strong local field, and a plan to sample that condition with a reference, at a stated size, against a stated comparison (section 13.7.1).

## 13.11.2 Now Reveal the Truth

Here is what the grader was holding. It is reported whatever it says, and fig. 13.8 puts the two halves side by side so a reader can trace one session from the call to the answer.

![A fleet of real recorded sessions read by two truth-free statistics and then checked against optical truth, ranking and detection compared for a field-magnitude flag and the estimator’s own innovation statistic](../img/11_case_study.svg)

**Figure 13.8.** A fleet read without truth, then checked against it. Thirty-nine real recorded sessions from a magnetic-disturbance corpus [172], twenty-three ordinary and sixteen with a deliberate physical disturbance, treated as a deployed population. The top two rows hold only what a shipped device could have computed and sent; the bottom row holds the optical truth the grader kept back, and no shipped fleet has it. **The verdict.** The truth-free call was right and partial. A one-byte field-magnitude statistic flagged twelve of the sixteen disturbed sessions at a realized false-alarm rate of three in twenty-three ($0.13$), and it barely ranks the hidden error at all ($0.20$, interval $-0.13$ to $0.50$, $n=39$), eighteenth of the twenty-six as a ranker and first as a detector. The estimator’s own normalized innovation statistic ranks second ($0.68$, interval $0.43$ to $0.84$) and flags only a quarter of the same sessions. The two rank intervals overlap, so the ranking comparison between *those two* decides nothing at this size; what the population separates is detection, and the ladder as a whole is where the dissociation is visible. Both rank correlations are against the hidden error drawn in the bottom row, which is this book’s own filter’s; a different filter’s error gives different rankings. Detecting that something is wrong and measuring how wrong it is are different jobs, and neither number drawn here does both. The innovation statistic’s ninetieth percentile, which is not drawn, comes close: it flags ten of the sixteen and ranks at $0.63$ (section 13.3.1). Source: `book/figures/11_case_study.py`.

**The gate detected well and ranked badly.** Scored by rank correlation against the hidden per-session error of this book’s own filter, over all thirty-nine sessions, the field-magnitude gate rate reaches only $0.20$, with a bootstrap interval from $-0.13$ to $0.50$ that includes zero. It is the best detector of the twenty-six and the eighteenth-best ranker: it found the bad segment, and on this population it is not established as saying anything at all about which session inside that segment was worst. The estimator’s own normalized innovation statistic trades the two the other way. It ranks the hidden error at $0.68$ (interval $0.43$ to $0.84$), second of the twenty-six and indistinguishable from the one above it, while seven candidates detect more than the $0.25$ it flags at the same false-alarm rate. Note what is *not* claimed: those two rank intervals overlap, so this population does not establish that one ranks better than the other. Detection separates them by a factor of three and ranking does not separate them at all, which is the finding. A schema carrying only one of the two answers only one of the two questions a team actually asks. The same innovation statistic at its ninetieth percentile comes close on both, with the cautions given in section 13.3.1.

**The control did its job.** The statistic measuring how vigorously the device was moved, shipped deliberately as a non-signal, ranks the hidden error at $0.60$, above seventeen of the other twenty-five candidates, and detects $0.00$ of the disturbed sessions. Without it in the ladder a team could have adopted a candidate of similar rank correlation and believed it had a health signal. The pair of numbers separates them and neither number alone does.

**Here, the insult that rides along was the easier one.** Reading the hidden error by kind of disturbance reverses the intuition the chapter opened on. The median per-session error of this book’s own filter is $1.67^\circ$ over the twenty-three ordinary sessions, $3.13^\circ$ over the five with a magnet attached to the device, and $5.89^\circ$ over the four recorded with a magnet sitting in the room. The ordering holds for three of the four filters in the comparison: the reference implementation reads $0.85$, $1.32$ and $1.55$ degrees, and the classical complementary filter reads $6.10$, $19.54$ and $70.89$. The gradient-descent filter reverses it, reading $2.57$, $5.06$ and $4.33$, so on that one arm the attached magnet is the more expensive insult. Three arms out of four is a pattern and not a law, and on four and five sessions per kind it is worth exactly that much. A disturbance attached to the device is close to a constant offset in the device’s own frame, and an estimator absorbs part of a constant. A disturbance sitting in the world is a field the device travels through, with nothing to absorb. **The insult you would have thought to test for may be the one your system already half handles.**

**The metric hid part of the damage, by design.** The error metric this comparison uses removes a constant per-session heading offset before scoring, which is correct for comparing filters, because it removes magnetic declination and the reference system’s arbitrary yaw origin. A static magnetic disturbance produces exactly a constant heading offset. So the metric subtracts, by construction, the precise shape of the error the disturbance causes. Measuring the removed rotation and referencing it to the ordinary sessions puts a number on what was subtracted: at the ninetieth percentile it grows from $2.28^\circ$ to $3.53^\circ$ for the reference implementation, from $6.41^\circ$ to $8.85^\circ$ for this book’s filter, and from $18.62^\circ$ to $46.43^\circ$ for the complementary filter. Any sentence of the form *the filter barely degraded* has to be read against those. The general lesson outlives the instance: whenever a metric normalizes something out, ask what physical error has exactly that shape, and publish the normalization as data instead of leaving it buried inside the metric.

**The dose ladder is a ladder of stimulus, not a response curve.** It would be convenient to report that the error rises as the magnet gets closer. The data does not support that claim, and reporting it is the kind of thing this chapter exists to prevent. There is exactly *one* session per distance, and the five sessions also differ in how the device was moved, so distance is confounded with motion. Measured across the five points, the rank correlation between distance and error runs from $-1.00$ for one filter, which is perfectly monotone and in the physically expected direction, to $+0.60$ for another, which is the opposite. Four filters, four different answers, five points each. What the ladder demonstrates is that a graded physical insult produces a measurable effect, which is what it was used for. It does not demonstrate a response curve, and the emitter publishes the monotonicity and sign-change statistics precisely so that nobody later reads five points as a trend.

## 13.11.3 What the Exercise Is Worth

The summary is a mixed one, and a mixed result was always the likely outcome, which is why the exercise was designed to be reportable either way.

A telemetry field costing one byte per session, computed from no reference and no position, correctly identified three quarters of the sessions with a real physical problem at a false-alarm rate of thirteen percent. That is genuinely useful and it is nothing like a substitute for truth. It did not say how much error the problem caused. The two statistics that came closest to saying that reached rank correlations of $0.70$ and $0.68$, and the second’s interval still spans $0.43$ to $0.84$ on thirty-nine sessions, which is a real result on a small population and far too loose to act on without a fleet behind it.

What the exercise establishes is the division of labour this chapter has been arguing for throughout. The fleet *detects* that a condition exists and roughly how common it is. A consented capture from a smaller population *diagnoses* what the condition is. The corpus, collected against that diagnosis and versioned when it changes, is what lets you measure whether the fix worked. None of the three replaces the other two, and a team that runs all three has the loop.

## References

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: Reading a Fleet That Was Never Instrumented", Section 13.11 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/case-study/

```bibtex
@incollection{mohamed2026nvmt-13-11-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: Reading a Fleet That Was Never Instrumented}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {579--583},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/case-study/}
}
```

## For AI agents

- What this is: Section 13.11 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
