# 16.1 What the Book Built

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 16, Conclusion: From Sensors to Specifications. Printed pages 688 to 690.  
Web page: <https://abduallahmohamed.com/nvmt/ch16-conclusion/what-the-book-built/>

> **Key Idea**
>
> Each part settled one thing. First: the measurement model is the product. Second: architecture is a set of trades with no global winner, and a fair comparison is hard to build. Third: an improvement loop’s real product is its gate, the test for changes.

The first part of this book settled that **the measurement model is the product**. That model describes what a sensor reports and how it errs. Almost every later decision depends on how honestly the sensor was characterized. If that description is wishful, a better estimator cannot rescue the system.

The cost was extra work, because each of those chapters refuses a shortcut:

- Do not assume that the datasheet’s number is the number you will get (chapter 1).
- Do not treat calibration as something done once on a bench. The parameters move while the device is in somebody’s pocket (chapter 2).
- Do not hide destroyed information. A conditioning stage that does not admit what it cannot undo passes on a confident wrong number, and the filter has no way to know (chapter 3).
- Do not assume that satellite errors follow a neat bell curve. The rare large errors matter most to your product (section 5.7).
- Do not report a bare mean (section 6.6).

None of these is difficult. All of them are slower than the shortcut, which is why they get skipped.

The attitude filter (chapter 4) is where this care first pays off. Every later filter in this book extends it. It also sets the principle behind all the estimation that follows: an estimate without a stated uncertainty is only a number.

The second part settled that **architecture is a set of trades with no global winner, and an honest comparison is harder to build than either of the systems it compares**.

The motion-model chapters show that cost most clearly. With the same inputs and the same framing, a well-tuned classical baseline beat the learned model overall on this book’s own corpus (section 8.2). The chapter did not set out to find that result. Its work went into making the comparison fair, not into making either side win.

Those models describe motion over a window they have observed. Predicting motion that has not happened yet is a different question. The uncertainty over an observed window is earned from data. The uncertainty of a forecast grows with how far ahead it reaches, and it cannot be borrowed from the first (chapter 9).

That chapter tests a trained forecast on foot, through satellite outages. The forecast is fused on top of the complete tracker, at the weight an honest rule allows: one that does not count shared evidence twice. It added almost nothing at any outage length. The test also looked at cross-track error, the sideways distance from the true path. At only one of the outage lengths tried did the forecast lower the median of that error on every recording, whichever travel direction was used to express the tracker’s steps. This shows the direction of an effect for one walker. It is not a ranking (section 9.8). Nor was the complete tracker the best way through those outages. A simple rule, which holds the last speed and turns it with the gyro, was at least as good. Coupling, the way satellite and inertial data are combined, gets the same treatment. It is two independent choices: how much one filter estimates, and how raw the satellite data is when it enters. The book takes a position on each decision and does not claim that one architecture beats another (chapter 10). The same chapter walks through the finished system end to end.

Timing shows that a correct implementation does not always give a better trajectory. The first test used one recorded walk with injected delivery delays. Full replay goes back to the time of each late fix and recomputes from there. It agrees with processing the information actually available in time order. Yet its mean and tail errors are worse than those of the wrong-time update, which compares a late fix with the current state (section 11.9). Its median error is better. Speed changes the answer. On 22 car drives with the same injected delays, replay was better on every one: on the median drive, 90% of its errors stay below 1.6 meters, against 8.4 for the wrong-time update. On six walks it was better by that measure on four. Correct timing matters more the faster the platform moves.

> **Result: What the measurements showed**
>
> Given the same inputs, a well-tuned classical baseline beat the learned model overall. On foot, a forecast fused on top of the complete tracker added almost nothing, and a simple rule with the gyro did at least as well as that tracker. On one walk with injected delays, full replay was correct yet worse in mean and tail, better in median; on 22 car drives it was better on every one. The best detector was not established as a ranker. No candidate repair passed the bar written down in advance.

Two other results in this part did not favour the book. The first is about the initial condition. A confidently wrong start is worse than one that honestly admits ignorance. It disables the correction path instead of slowing it. The book therefore tests a floor: never accept a prior, the starting estimate, as tighter than its source declares (section 14.8).

That rule moves the threshold but does not remove it. A source’s declared accuracy is a floor, not a truth, and it is optimistic in exactly the conditions that hurt. So inflate the declared uncertainty by a factor you can defend, and gate the prior like any other measurement (chapter 12).

A separate diagnostic in that chapter holds the heading error fixed and varies the declared trust in that heading. It does not grade the whole sweep of position priors. It plots consistency over time: whether the position and velocity errors match the uncertainty the filter reports. The medians over time differ between the arms, the settings compared. But successive moments are correlated, so a median cannot certify an arm as consistent. Every arm crosses the upper reference limit, and the over-confident arm ends below the lower one. A single summary hides that history.

The second result is that assessing a system in the field is two jobs, not one. A *detector* flags the disturbed sessions. A *ranker* orders sessions by how large their error is. The best detector among the candidate statistics was not established as a ranker at all: its ranking interval included zero on the population measured (chapter 13). Detection separates these statistics and ranking does not. That is weaker than calling the two jobs opposites, and it is all the data supports. One statistic came close on both jobs. It flagged ten of the sixteen disturbed sessions, against twelve for the best detector, and ranked at $0.63$. But it was picked out after all twenty-six had been scored, so it still has to be tested on new sessions. It limits the whole practice of measuring in production. It is also why this book treats telemetry as an instrument with its own error model, not as ground truth.

The third part turned the tools on the book itself, and it settled less than its subject usually promises. Specialization means giving an agent files that carry the project’s own knowledge. It helps where the answer is a project *convention*. Where the prompt already carries the evidence, it brings no gain that the measurement can detect. A control file of the same length separates the effect of the conventions from the effect of a longer prompt (section 14.4). The next step puts an actor (an agent, a script or a person) on every stage of the pipeline. The real product is then the gate, not whatever proposes the changes (section 15.5).

Chapter 15 gives the evidence. It tested five candidate repairs for one real defect. They came from two very different methods: a loop of agents and a numerical tuner older than most of the field. A single agent, run beside them, reached one of the loop’s candidates again. Four of the five cured the defect they were aimed at. None passed the bar. It had been written down and hashed, so that any later change would show, before the comparison produced its first candidate. One of the five repeats a repair that a previous chapter had already shipped by hand, and it failed too. Nothing in that chapter shipped. A bar is worth setting only if it can reject the answer you hoped for, and this one did so the first time it could.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What the Book Built", Section 16.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch16-conclusion/what-the-book-built/

```bibtex
@incollection{mohamed2026nvmt-16-1-what-the-book-built,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What the Book Built}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {16},
  pages     = {688--690},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch16-conclusion/what-the-book-built/}
}
```

## For AI agents

- What this is: Section 16.1 of Chapter 16, Conclusion: From Sensors to Specifications, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch16-conclusion/what-the-book-built/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch16-conclusion/what-the-book-built/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
