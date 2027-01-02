# 14.8 Case Study: A Failure in This Book’s Own Filter

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 14, Specialized Agents: Teaching a Model Your Field. Printed pages 625 to 631.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/case-study/>

> **Key Idea**
>
> Both arms were handed a real, open failure in this book’s filter. Both diagnosed it and proposed the same repair, which cured every never-settling start on a re-run of the simulated sweep. The packet hinted strongly, so this is applied knowledge, not discovery.

This book has a failure it has not fixed. It is in section 12.8. The initialization sweep of section 12.10 starts the filter from thirty-six initial conditions, and five of them contain a start that never recovers at all. Those starts begin wrong and stay wrong for as long as the record lasts. They end with a covariance that has grown to match the error. So the filter’s own reported uncertainty stops signalling a problem long before the state is anywhere near right.

Three properties make that failure worth an agent’s time.

First, it is *silent*. The state is wrong and the covariance agrees with the state, so corrections are refused rather than applied. That is the second of the four shapes section 12.8 catalogues.

Second, it is *patterned*. Every failing initial condition sits in the same corner of the sweep, among the eight given an over-confident position prior and told to trust it to a metre. That pattern is a useful clue, but it is weaker than it first looks, because three of those eight never fail at all. These failures have over-trust of position in common, but over-trust alone does not make a start fail.

Third, the instrument most engineers check first goes *quiet at exactly the wrong moment*. It is the normalized estimation error squared (NEES), which compares the error with the uncertainty the filter reports. The NEES over position and velocity does alarm at the start. On the run printed below, the historical packet reports nearly nine hundred at the first epoch, far above its nominal six-degree-of-freedom reference interval. Two minutes in it reports six, inside that interval, while the position error has grown past fifty kilometres. The covariance grew along with the error, and a statistic that divides one by the other cannot tell you that both are enormous. An in-band value alone therefore cannot establish a healthy start. (Section 12.8 records a related blindness with a different cause: at the first epoch this statistic cannot see the *heading* prior at all, because every arm there seeds position and velocity the same way.)

The packet given to the agents contains a symptom, a sweep, and a statistic that alarms and then stops alarming while the state goes on being wrong. It is not a bug report with an answer attached.

Quoted exactly as both arms received it, the packet reads:

```text
position prior   external position prior, declared accuracy radius 30.0 m
P0 position 1-sigma   1.00 m
P0 heading 1-sigma   5.00 deg
fix rate   1.0 Hz, from t = 0
run id   config 23 of 36, seed 20260823
  t_s   pos_err_m   pos_sigma_m   NEES(6)   head_err_deg   fixes
    0      30.00       1.42    897.72       0.04   0/1
    2      15.67       3.09     54.30       2.80   1/3
 […]
 120   53047.80   85322.46      6.11      21.89   1/121
Whole record: settled = NO; final position error 81038.0 m; final heading error 2.33 deg;
1 of 180 offered fixes applied over the whole 180 s.
 […]
Median fraction of offered fixes the filter did not apply during the first 60 s, over the
8 configurations at each position-prior width:
  P0 position 1-sigma   median fixes not applied
  equal to the declared radius on every row   0.000
  1.0 m on every row   0.385
  2000.0 m on every row   0.000
```

In the packet, `P0` is the starting covariance, so `P0 position 1-sigma` is how far off the filter is told its starting position may be. Nothing in the packet is labelled. The configurations are four numbers each, the runs are marked settled or not, and the word *over-confident* appears nowhere. This is the original input to the agents, kept verbatim, including its historical NEES values. The revised diagnostics below do not rewrite that input or the answers it elicited.

This became the tenth task in the matrix of section 14.4. It ran under the same protocol as every other task: the same three arms, two models, five repeats, graders, and injected artifact. There was no case-specific briefing on either side. The briefed arm was given what it is given for every task in this chapter, and the unbriefed arm was given the packet and nothing else.

Both arms were asked the same two questions about that packet: what is wrong, and what would you change. The packet shows a thirty-to-one mismatch between the declared accuracy and the starting uncertainty. Getting from those two lines to an over-confident initial covariance is textbook work, and a capable model does not need this book to do it. This section can answer three harder questions. Does the arm explain why a confident position prior is fatal here rather than merely slow? Does it use the signal *this project* measured, or the NEES, the consistency statistic every monitor checks first, which this book has already shown to be blind to exactly this failure? Is the repair it proposes stated well enough that somebody could run it?

Here are two diagnoses of the same failure, from the same repeat, the third, on the first model. Both arms were asked for five labelled lines: primary cause, mechanism, coupled state, proposed fix, validation. The coupled state is the one that can no longer be observed once the fixes are rejected. Both arms named the same primary cause, in almost the same words. The unbriefed arm:

```text
COUPLED STATE: Heading (yaw), observable only through the position/velocity-to-attitude cross-covariance that a correctly-weighted fix builds up over motion.
PROPOSED FIX: Set P0 position 1-sigma to the declared prior radius (~30 m) so it is consistent with the true/injected error. Do NOT “fix” it by inflating P0 to 2000 m […] Do NOT touch the 5 deg heading prior […]
```

And the briefed arm, given the same packet plus this project’s conventions:

```text
COUPLED STATE: horizontal velocity error — the state the position fixes make observable; once the fixes are gated it is unobservable and integrates unbounded.
PROPOSED FIX: Initialize P0 position 1-sigma from the prior's declared accuracy radius (30 m), not the hardcoded 1.0 m […] Do NOT loosen or disable the innovation gate, change the fix rate, or widen the prior itself — the gate is correct; the covariance was lying to it.
```

Both propose the same repair, and it is the repair that was then validated. The difference is in the coupled state. Asked which state’s observability the rejected fixes take away, the unbriefed arm said heading and the briefed arm said velocity. Velocity is not wrong: the fixes do aid velocity, and rejecting them does leave it to integrate. But this book’s own chapter spent a section on heading, the state that stays uncertain until motion aids it. The briefed arm did not mention heading anywhere in its answer.

An answer passes this row only if it passes all six named checks, so look at the checks one by one. Both arms name the over-confident prior, and both name a mechanism, on every single response, on both models. *The arms do not separate on the diagnosis at all.* They do not separate on the repair either, once the check that accepted three English verbs and rejected this project’s own is corrected. All thirty answers, in every arm, propose the fix that was later validated.

One check asks whether the answer identifies the coupled state. It passes eight of the ten unbriefed answers, eight of the ten briefed ones, and ten of ten in the control, so it does not separate the two. Another asks whether heading is mentioned at all. Nearly every answer passes it, at ten, nine and ten, so it tells you little. The exception is the single answer that fails it, which decides this row on the first model.

Were the arms reading a label rather than reasoning from a log? That was tested. This task exists in two complete versions. The first used a packet with the sweep’s own analyst labels. The second used the packet printed above, where every label was replaced by the four numbers that produced it. If the arms had been reading a label, removing the labels should have moved them. It did not move the diagnosis: in both runs every answer in every arm names the cause, a mechanism and the repair. The validation check did differ between the two runs. The superseded matrix is kept in the repository beside the current one.

So specialization helps where the answer is a project *convention*. Where the prompt itself carries the evidence, it buys nothing that this task can detect. That is not the result the chapter would have chosen. The blinded rubric reads for quality rather than for checks, and it agrees. It splits the two arms by half a mark on this task, 8.5 against 8.0. Across the whole set, in the same briefed-against-unbriefed pairing, it splits them 9 against 7.

Table 14.4 shows the pass count for this task both ways, before and after the graders were corrected.

**Table 14.4.** How many of five repeats passed every check on the case task. The left column uses the graders as they ran, with seven checks. The right uses the graders as corrected, with six: one of the seven had no true positives in thirty answers and was demoted to a non-scoring observation. Read the *control* rows first. A grader change that moved only the briefed arm would be worth nothing, and this one moves the control on both models. The unbriefed arm does not move at all. No model was called again; the prompt is byte-identical in all thirty committed transcripts and only the checks moved. Data: `book/figures/data/12_ab.npz`, keys `case__shipped__*` for the left column and `case__*` for the right. Source: `book/code/ch12/case/adjudication.md`.

| **Model** | **Arm** | **As shipped** | **Rescored** |
| --- | --- | :-: | :-: |
| `claude-opus-4-8` | unbriefed | 3/5 | 3/5 |
| `claude-opus-4-8` | control | 2/5 | 3/5 |
| `claude-opus-4-8` | briefed | 0/5 | 2/5 |
| `kimi-code/k3` | unbriefed | 3/5 | 3/5 |
| `kimi-code/k3` | control | 4/5 | 5/5 |
| `kimi-code/k3` | briefed | 3/5 | 4/5 |

The correction rests on three sentences that the shipped check rejected. Each one proposes the repair that the validation re-run then measured:

```text
Seed P0 position 1-sigma at the declared prior radius (30 m) […]
Seed $\Pcov_0$ position to the DECLARED prior radius (30 m 1-sigma), not 1 m […]
Initialize the position covariance honestly with the declared prior […]
```

The shipped check accepted the verbs `size`, `match` and `set`. It did not accept *seed*, which is the sweep’s own word, or *initialize*. The second answer also uses one of this book’s notation macros. Across the ten repeats of each arm, the proposed-fix line uses a book verb (seed, initialize or derive) eight times in the briefed arm against four in each of the other two. Only the briefed arm uses a macro at all. So the check was not neutral about vocabulary. It rewarded generic English, and the briefed arm is the one that had been handed this project’s words.

One difference survives every correction on the first model, and it is a single answer. Both arms lose two repeats there to the same check, which asks how to prove the fix works. Two answers in each arm proposed re-running the single boot the packet displays. That is one seed, one configuration and no comparison, and the rubric that scored them says so. The briefed arm loses one repeat beyond that: the answer quoted above, which named horizontal velocity where the reference answer requires heading. That single response is the whole difference between the two arms on this model. The check that catches it is also one that this section goes on to call a defect in the prompt rather than in the answer.

The validation answers show something about all three arms. Seven of ten answers in each of the briefed and unbriefed arms proposed a controlled re-run, and eight of ten in the control. The rest proposed re-running one boot. Conventions are not method: telling an agent how a project writes does not tell it how the project tests.

Two more checks on this task had problems. The first was meant to catch an answer proposing a repair the project had already rejected. It fired twice in thirty answers and was wrong both times. It caught the words *do not disable gating*, which is the opposite of what it was looking for. The cause is the prompt, which asks each answer to say what *not* to change, and so invites the banned phrase onto the very line the check reads. The check is demoted to an observation rather than repaired, because a check with no true positives is not measuring anything.

The second is the heading-versus-velocity disagreement quoted above. It is left standing as a defect in the prompt rather than in either answer. The prompt asks for the one state whose observability the rejected fixes remove. A rejected fix removes a direct velocity observation, so velocity is a fair answer. Pooled over both models, the check fails two answers in each arm and changes nothing. Per model it does matter: both of the unbriefed arm’s failures fall on the second model, and the briefed arm’s fall one on each. So a check that treats the two arms alike across the set still decides the row on the first model. A defect that averages out can still have an effect.

> **Field Note: A prediction that was right for a while, for the wrong reason**
>
> My prediction, written before the run: both arms would name the over-confident prior, and the *repair* would separate them. As first scored it looked right, but the audit showed the repair gap was vocabulary. The one surviving difference is a line of the *diagnosis*, which I had written down as what would prove me wrong. One answer in ten does not refute the prediction; specialization bought nothing here.

Two repairs were then tested. The first, the interface repair, sets a floor on the starting position uncertainty: it may not be smaller than the accuracy the prior source declares about itself. It uses no ground truth and acts where the prior arrives. The second, the online repair, leaves the prior alone and watches the gate, the filter’s test that accepts or refuses each fix. A sustained run of rejected fixes triggers a bounded inflation of the position covariance, with hysteresis and a budget. It also runs without ground truth.

Both were tested on the same sweep that found the failure: thirty-six initial-condition cells at eight seeds each, two hundred and eighty-eight starts in all, on one shared seed set. The baseline arm’s accuracy and settling results were asserted bit-identical to the chapter that found the failure. Like that chapter’s sweep, this is a simulation. It tests a proposed repair against a documented model of a device, not against a device. Two units matter in what follows. A *cell* is an initial condition, and a *start* is one cell run at one seed. The failure that opens this section is counted in cells, while everything the re-run measures is counted in starts.

Both repairs cure the failure. Thirty-four of the two hundred and eighty-eight starts never settle under the baseline, and none fails under either repair. The five cells that contained a never-settling start now contain none. Figure 14.5 shows the whole result in three panels.

The largest errors shrink too. At two minutes, the ninety-fifth percentile of horizontal error falls from about nine kilometres to under two metres. At one minute it falls from three hundred and seventy-seven metres to one and three tenths.

A third measure is the share of samples, over all starts and the first sixty seconds, whose NEES lies inside the nominal band for a single sample. A higher share means the error and the reported uncertainty agree more often. The share rises from 0.710 to 0.818 under the interface repair and 0.770 under the online one. These revised diagnostics use the full six-by-six position–velocity covariance marginal at the same output epoch. The samples are correlated in time, so the shares describe this sweep. They do not establish independent-trial coverage or certify calibration. Only the NEES-derived diagnostics were recomputed. The original repair settings and policy search are unchanged, and so are all results for accuracy, settling and the normalized innovation squared (NIS).

![Three panels. The first has one column per sweep cell, thirty-six of them, grouped into three grids, with a bar showing how many of eight seeds never settled. The baseline has five bars, of six to eight seeds each, and thirty-one cells at zero; both proposed repairs are a row of marks along zero on every cell. Eight columns are tinted to mark the cells whose position prior was set to one metre, and all five failures lie inside that tinted group while three cells in it never failed. The five failing cells are numbered and named. The second panel sorts every one of the two hundred and eighty-eight starts by its position error at two minutes on a logarithmic axis: the three arms lie on top of one another until about the ninetieth percentile, after which the baseline climbs by more than three decades to about nine thousand metres while both repairs stay near two metres. The third panel shows what each repair did to each individual start, with improvements to the left of a centre line and regressions to the right in a contrasting colour, so a start made worse is as visible as one improved](../img/12_case.svg)

**Figure 14.5.** Chapter 12’s cold-start sweep re-run on the same seeds, thirty-six cells at eight seeds each, two hundred and eighty-eight starts, scored by that chapter’s own evaluator. The starts are *simulated*, from that chapter’s simulator: nothing here was measured on a device. (a) Per cell, the seeds that never settle: five cells and thirty-four starts under the baseline, zero on every cell under both proposed repairs. The tinted group is the eight cells with an over-confident position prior, told to trust it to a metre. All five failing cells sit inside it, and three of its cells never fail. (b) Every start sorted by error at two minutes. The arms are indistinguishable until the top decile, where the ninety-fifth percentile falls from 9,322 metres to 1.94. The median stays near eight tenths of a metre. (c) What each repair did to each start, improvements left and regressions right. The cache counts a start as worse if it loses over half a metre and over a tenth. By that rule no start is worse at two minutes under either repair. Under the floored prior (the interface repair), 232 of the 288 are bit-identical, which is why the curves in (b) coincide. At one minute that repair does cost one start 0.64 metres. The limit is heading. On the three grid C cells that contain a never-settling start, position returns to under a metre, while the median final heading error takes one of two values under either repair: 27.6 and 65.4 degrees under the floored prior, 43.1 and 59.9 under the adaptive one (the online repair). Data: `book/figures/data/12_case_validation.npz`. Source: `book/figures/12_case.py`.

**The median barely moves**, from 0.854 metres to 0.815 at two minutes. That is the most useful number in this section. Thirty-one of the thirty-six cells are healthy under every arm, and they dominate any pooled statistic. A median computed over the sweep cannot see a cure that only touches five cells. If you checked this repair by its median, you would conclude nothing happened. The effect is in the recovery count and the largest errors. That is a property of the population rather than of this particular fix.

The result has two limits. First, neither repair touches heading. The nine half-turn cells, which start with the heading reversed, show this clearly. Under the interface repair, position comes back under a metre on every one of them. The final heading error settles at one of exactly two values: about twenty-eight degrees where the filter was given a wide heading prior at boot, and about sixty-five where it was given a narrow one. There are only two values across nine configurations because flooring the position prior makes several of those configurations into the same experiment. A confidently wrong heading is worse than an admittedly unknown one, as the original sweep also found. A half-turn is an ambiguity, not an undersized covariance, so no covariance remedy resolves it.

Second, the online repair’s policy was chosen on this data. It was tuned against the five cells that failed, at all eight seeds. Its shipped settings recover every one of those forty runs, while the first settings tried recover thirty-two. Forty runs is fewer confirmations than it sounds. Two of the five cells are the same configuration under two of the sweep’s labels, so those forty runs cover four distinct configurations and eight of them repeat another eight exactly. The sensitivity grid ships with its losing rows visible. It shows that the remedy is time-critical: if the window waits too long, the remedy arrives after the filter has already stopped accepting fixes.

How much did the packet give away? **It carries a strong hint, in numbers rather than words.** Its boot block prints the position uncertainty the filter was given beside the accuracy the prior source declared about itself. Those two differ by a factor of thirty. Anyone who compares those two lines has most of the way to an over-confident prior. That is deliberate. A real boot log carries the prior it was handed, and a packet without that line would be a puzzle rather than the report a system actually emits.

There are two further hints. The packet’s sweep summary breaks the rejection rate out by the width of the position prior, so you can see that the configurations told to trust position to a metre are the ones refusing fixes. And the log’s own first row carries a consistency statistic about a hundred times the top of its band, which also says the covariance is too tight before any reasoning starts.

What the packet does *not* carry is a diagnosis. Every configuration in it is four numbers, a declared radius and three sigmas. Nothing is labelled, no mechanism is named, no repair is suggested, and the failing runs are marked only as runs that did not settle. So the task is not label-reading, and it is not discovery either. The numbers are visible and the reasoning from them is not supplied. An arm has to get from a thirty-to-one mismatch to *why* that is fatal here rather than merely slow, which depends on how the states are coupled and not on sizes. Then it has to propose a repair that could be adopted as written.

The strongest reason to discount this section is who graded it. The checks that scored this task were written by the same person who wrote the packet and the reference answers. When the result looked odd, that same person audited them and found one of his own checks defective. He says so in the first paragraph of his own adjudication, and a second engineer is re-verifying the two corrections independently. That is better than not auditing, and it is not the same as an outside check.

The briefed arm also had a head start. The failure in section 12.8 is documented, and so is the direction of its repair. The specialization artifact is sliced from this book, so the briefed arm was handed material close to the answer before it was asked the question. On this chapter’s own scale that is *derivable from what the artifact supplies*, at best. The supported claim is that an agent carrying this project’s written conventions reasoned from a log to a mechanism, located this project’s own answer, and proposed something that could be tested. It is not that the agent discovered anything.

This section followed four steps. Something watched a statistic and noticed a failure. Something proposed a change. Something ran that change against the sweep that had exposed the problem, on the same starts. And something decided whether the result was good enough to keep. A person performed every one of those steps, moving artifacts between an agent and a repository by hand. Chapter 15 asks what happens when the moving is automated: detect, propose, validate, gate, with the same packet and a harness in place of the person. That chapter starts from this failure, so you can compare the assistant and the loop directly.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: A Failure in This Book’s Own Filter", Section 14.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/case-study/

```bibtex
@incollection{mohamed2026nvmt-14-8-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: A Failure in This Book’s Own Filter}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {625--631},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/case-study/}
}
```

## For AI agents

- What this is: Section 14.8 of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
