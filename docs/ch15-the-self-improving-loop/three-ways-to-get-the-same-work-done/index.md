# 15.7 Three Ways to Get the Same Work Done

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 668 to 672.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/three-ways-to-get-the-same-work-done/>

> **Key Idea**
>
> Compare the loop and a single agent on one fixed unit of work, charge the person’s review time to the loop, and report cost beside quality. The loop cost more, about four times per unit, and neither arm produced a passing repair.

The design comes first and the result second. If you settle the design after the numbers arrive, you are not comparing. You are searching for a framing that flatters whichever arm won.

**The unit of work.** A completed unit has to mean the same thing for every arm, or there is nothing to compare. This chapter’s unit is one admitted candidate carried from a failure packet to a validated verdict, on the same thirty-six initial-condition cells and the same seeds the rest of this book uses. It starts when a packet exists and ends when the sweep has returned a verdict. A script decides whether it succeeded, not anybody’s judgement. The unit was written down before any arm ran, and it does not move when an arm struggles. That last part is easy to promise and hard to keep. It is the same-diet rule applied to the task instead of to the input.

**What each arm may consume.** Both measured arms read the same packet, the same repository state and the same conventions, and neither reads the answer. If the arms read different things, you have measured the difference in what they read and not the difference between the arms. Section 14.4 owns the protocol that enforces this, and this chapter runs it without restating it.

**What the clock counts.** This is the most likely way for a comparison like this one to mislead, and it misleads in the loop’s favour. So the person’s review time inside the loop is charged to the loop: the minutes spent deciding whether a finding is worth a cycle, whether a candidate is admissible, whether to override a gate. A loop that appears to win because some of its work moved off the clock and onto a person has only relabelled the work. The clock convention is therefore stated in one sentence beside the headline and on the figure, every time the headline is printed.

**Cost is a result.** A practitioner never asks only "is it better". The question is whether it is better enough to be worth several times the spend. So tokens, wall-clock time and the review burden are reported beside the quality outcome and not in a footnote. The figure carries cost and quality on one pair of axes so that neither can be read without the other.

Two of the three arms were measured and the third was declined. Here is what the two cost and what they bought in the original cycles. These counts, clocks and unit-completion decisions are historical. The later full-covariance re-evaluation did not replay model calls, search or review, and its cost is excluded from this comparison.

The loop spent 80 calls and reached two distinct candidates, and carried both to a verdict on the frozen gate. The single agent spent 10 calls, reached one candidate, and carried it to a verdict too. Neither arm has a passing unit: they completed three units of work between them, and all three were rejected.

How much more the loop cost depends entirely on the denominator. Getting the denominator wrong would change the answer by a factor of two. Figure 15.5 draws both. Against *cycle totals* the loop cost about eight times the single agent, on calls, on money and on wall clock, and about nine times on input tokens. *Per unit of work* it cost about four times: five dollars and seven cents against a dollar twenty-six, 40 calls against 10, 768 seconds against 189.

The two differ by a factor of two for one reason: the loop completed twice the units. The per-unit number answers what a unit cost. The cycle total answers what the whole sitting cost. A sentence that quotes one while meaning the other is off by 2 and reads as though it were exact.

![Two panels and a summary band. The upper panel is a funnel of four stages on a logarithmic count axis, with a dot for each of the two measured arms at every stage and the count printed beside each mark: eighty CLI calls for the loop against ten for the single agent, two distinct candidates against one, two candidates carried to a gate verdict against one, and zero passing the gate in both arms. Each zero is drawn as a coral tick at the floor of the axis with its count beside it, an absence drawn as an absence rather than a missing mark. A key above the rows names the two arm colours, and a note reads that eight times the calls bought one extra distinct candidate, and neither arm passed. The lower panel gives the same three measures twice as horizontal bars, once as a ratio of cycle totals and once per unit of work, with a dashed rule at one times: CLI calls eight times against four, cost eight point one against four, and wall clock eight point one against four point one. Each per-unit bar is about half its totals bar, because the loop completed twice the units. The band beneath gives the unit costs directly, five dollars and seven cents against one dollar twenty-six, forty calls against ten, seven hundred and sixty-eight seconds against a hundred and eighty-nine, and records that three arms were declared and two measured, that the human reference was not run, and that cost is Claude-only for both arms because the other vendor publishes no price.](../img/13_productivity.svg)

**Figure 15.5.** One cycle of each measured arm, timed as it ran. **(a)** The three denominators it is easy to confuse. The loop spent 80 CLI calls to reach 2 distinct candidates and carried two to a verdict on the frozen gate. The single agent spent 10 calls to reach 1 and carried one to a verdict too. *Neither arm passed.* A unit is a candidate carried to a verdict and not to a pass, because scoring only the passes would make a loop look more productive the more permissive its gate was. **(b)** The same comparison under two denominators. Against cycle totals the loop cost about 8.1 times the single agent. Per unit of work it cost about 4.0 times, because it completed two units against one. Only the second answers what a unit cost. **(c)** Those unit costs: \$5.07 against \$1.26, 40 calls against 10, 768 s against 189 s. Cost is Claude-only for both arms, because the other vendor publishes no price and half of each arm’s calls are therefore unpriced. There is no cross-vendor dollar figure anywhere in this chapter. Of the three arms this chapter declares, 2 were measured and the human reference was not run. One machine, one operator, one sitting: a cost record, not a benchmark. These are historical original-cycle outcomes and unit-completion decisions. The later full-covariance re-evaluation did not replay calls, search or review clocks, and its cost is not included here. Source: `book/figures/13_productivity.py`.

The natural next question is what the loop’s extra unit was worth. Both arms found the same repair. The loop found one more, and the extra one is *worse*. The gate has twenty-one rungs, meaning separate pass-or-fail checks. The extra candidate fails nine of them, where the shared candidate fails five. So on this defect the loop’s additional spend bought one additional idea, and the gate ranked that idea below the one the cheaper arm had already produced. That is a measurement on one packet and not a law about fan-out. It points the same way the fan-out counts of fig. 15.2 did.

Two details matter for reading these numbers. The costs are one vendor’s on both arms, because the other publishes no price and half of each arm’s calls are therefore unpriced. So there is no cross-vendor dollar figure anywhere in this chapter. And the arms agree where they overlap. The candidate they share was scored independently in each cycle, and the two evaluations return the same verdict. That cross-check is recorded in the results file and not just asserted. Without it, a comparison between two cycles would be worth nothing.

One ratio is deliberately absent. Over cycle totals the loop reached twice the distinct candidates, two against one. Per unit of work it reached exactly the same number, because on this run each arm’s units simply are its distinct candidates. That ratio is one by construction. It is an identity and not a measurement, so it is not drawn, and it is not printed as a per-unit fact anywhere.

That answers this section’s question, on a smaller scale than the title promises. It cannot become a claim about anyone’s working day: one machine, one operator, one sitting, one packet, no repeats. It is a cost record, not a benchmark.

The record also supports a comparison with the oldest method in the chapter. The classical auto-tuner of section 15.9 makes no model calls at all, so its per-call spend is zero and its cost is compute. It produced three candidates to the loop’s two, and all five failed the same bar. On this defect the expensive method and the cheap one arrived at the same place. The rule set for this chapter said that if the older idea matched the newer one for a fraction of the spend, that would be the headline. It did match it: the tuner did not beat the loop, it drew with it.

**The arm this chapter does not measure, and why.** The question that prompted this chapter asked for three arms: the loop, a single agent, and a person working without either. Two of those are measured here. The third is not, and the reason is worth more to you than the number would have been.

The person available to be measured is the author, who is a bad instrument for this question in three separate ways that do not cancel. First, there is one of him, so there is no population and no randomization. Second, he is not blind. By the time an arm can be run he has already read what the loop proposed, and he cannot un-know a task. A study with many subjects randomizes such ordering effects away, and with one subject that is impossible. Third, he wrote the reference answers the arms are scored against.

Any one of those would make the arm weak. Together they make it uninterpretable, because even the direction of the bias is not fixed. Knowing the answer makes him faster. Having designed the task makes him likelier to have designed one his own habits suit.

The literature helps here, because it disagrees with itself in a way that explains the disagreement. In one randomized experiment, ninety-five recruited developers were asked to build a Hypertext Transfer Protocol (HTTP) server from nothing. Of the seventy who finished, those with an assistant finished 55.8% faster, with a ninety-five per cent confidence interval running from 21% to 89%. Three things matter more than the point estimate: the interval is enormous, the task starts from an empty project, and the study was written by researchers at the company whose product it evaluates [244].

A later randomized trial pointed the other way on different work. Sixteen developers with several years of history on the repositories they were working in completed two hundred and forty-six tasks. Allowing the assistant increased completion time by 19%, while the developers themselves believed they had been sped up [27]. That result is about early 2025, with the tools of early 2025, and it should never be quoted without what its own authors published next. In February 2026 most of the same team reported that their follow-up study was compromised in three ways. One was who agreed to participate. Another was which tasks developers were willing to submit once they knew some would have to be done unassisted. The last was time tracking that concurrent agent use had quietly broken. Their late-2025 estimates were a speedup of $-18\%$ with an interval from $-38\%$ to $+9\%$ for the original developers, and $-4\%$ with an interval from $-15\%$ to $+9\%$ for newly recruited ones. Both intervals cross zero, and both, in the team’s own reading, are likely to understate the benefit. They also said plainly that they believe developers are more sped up now than their early-2025 estimate found [28].

Together these studies do not show that assistants help or do not help. They show that the answer depends on whether the work is new or old, on who is doing it, and on the year. They also show that measuring it well is hard enough that a well-funded randomized trial had to be redesigned after publishing. A book with one author does not get to publish a rate, so this chapter does not.

One published result speaks more directly to the division of labour this chapter argues for, and it reverses with the time budget. It used seven open-ended machine-learning research engineering environments, and measured agents against seventy-one eight-hour attempts by sixty-one human experts. The best agents scored four times higher than the experts when both were held to two hours *per environment*, narrowly lost at an eight-hour budget, and were beaten two to one when both were given thirty-two hours in total [342].

All three of those numbers belong to one finding, and none of them should be quoted alone. Loops win on short, well-scored, parallelizable increments and lose on long-horizon judgement, with a crossover in the middle. That is not a criticism of either party. It is a fairly precise description of which stages in table 15.1 should have an actor on them and which should have a person.

This chapter instead measures the two arms that can be measured honestly. Both are repeatable, seedable and capable of carrying repeats. It presents the third as context and not as data. That context is observational: this repository’s own development record, its commits and their timestamps, describing how the equivalent work went before. It is disclosed as observational and non-causal, it is never plotted like a measurement, and it is not the basis of any claim. The same research group named this use of an observational record as one of the fallbacks when their own trial design failed them.

**What this cannot show, stated here rather than conceded later.** It is one project, one field, one operator and a short stretch of calendar time. It does not generalize without being re-run somewhere else by somebody else. It says nothing whatever about anybody’s working day except the ones that were measured. A comparison at this scale answers a narrow question well and a broad question not at all.

**And nobody won.** The design of this comparison assumed that some units would be completed by one arm and not the other, and that those rows would be the informative ones. No such row exists. Every unit either arm attempted reached a verdict, and every verdict was a rejection. On the criterion that was supposed to separate the arms they are identical: nought for two against nought for one.

That is a fact about the instrument. **A unit of work that no arm ever completes successfully cannot separate arms**, and this one did not, because the frozen gate rejected everything anybody proposed. What remains is the cost comparison above. It is real, but it measures the price of reaching a verdict and not the value of reaching one. The repair needed is not a better arm. It is a unit of work whose success rate on a packet like this is neither nought nor one, and this chapter did not look for it.

## References

[27] Joel Becker, Nate Rush, Elizabeth Barnes, and David Rein. Measuring the impact of early-2025 AI on experienced open-source developer productivity. arXiv preprint [arXiv:2507.09089](https://arxiv.org/abs/2507.09089), 2025. v1 12 July 2025, v2 25 July 2025; no venue on the record. MUST be cited alongside metr2026uplift – see trailer.

[28] Joel Becker, Nate Rush, Tom Cunningham, David Rein, and Khalid Mahamud. We are changing our developer productivity experiment design. METR blog, February 2026. URL <https://metr.org/blog/2026-02-24-uplift-update/>. Published 24 February 2026; accessed 2026-08-25.

[244] Sida Peng, Eirini Kalliamvakou, Peter Cihon, and Mert Demirer. The impact of AI on developer productivity: Evidence from GitHub Copilot. arXiv preprint [arXiv:2302.06590](https://arxiv.org/abs/2302.06590), 2023. v1, 13 February 2023; no venue on the record.

[342] Hjalmar Wijk, Tao Roa Lin, Joel Becker, Sami Jawhar, Neev Parikh, Thomas Broadley, Lawrence Chan, Michael Chen, Joshua M. Clymer, Jai Dhyani, Elena Ericheva, Katharyn Garcia, Brian Goodrich, Nikola Jurkovic, Megan Kinniment, Aron Lajko, Seraphina Nix, Lucas Jun Koba Sato, William Saunders, Maksym Taran, Ben West, and Elizabeth Barnes. RE-bench: Evaluating frontier AI R&D capabilities of language model agents against human experts. In *Proc. 42nd International Conference on Machine Learning (ICML)*, volume 267 of *PMLR*, pages 66772–66832, 2025. Preprint [arXiv:2411.15114](https://arxiv.org/abs/2411.15114).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Three Ways to Get the Same Work Done", Section 15.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/three-ways-to-get-the-same-work-done/

```bibtex
@incollection{mohamed2026nvmt-15-7-three-ways-to-get-the-same-work-done,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Three Ways to Get the Same Work Done}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {668--672},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/three-ways-to-get-the-same-work-done/}
}
```

## For AI agents

- What this is: Section 15.7 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/three-ways-to-get-the-same-work-done/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/three-ways-to-get-the-same-work-done/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
