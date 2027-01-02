# 13.10 Running the Loop: Triage, Ownership, and Release Gates

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 576 to 578.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/running-the-loop/>

> **Key Idea**
>
> When a fleet number moves, rule out the cheap explanations first: the metric, the population, the hardware, the data, and only then the system. Every metric needs an owner, and every release passes a gate read per segment.

Everything up to here is instrumentation. This section is what a team does with it on an ordinary Tuesday, which is a different skill and is where most of the value is either captured or lost.

## 13.10.1 Triage in Cost Order

“The metric moved” is not a diagnosis. It is the start of an investigation with five possible endings, and the single most useful discipline in production monitoring is to check them in order of how cheap they are to rule out. Teams that check them in order of how interesting they are lose weeks, because the interesting explanation is the last one on the list and the boring ones are far more likely.

*Did the metric change?* A schema version, an aggregation window, a bin edge, a new field silently included in an average, a dashboard query someone improved. This costs minutes to check and it is the answer more often than anybody admits, which is why it is first.

*Did the population change?* A feature launched, a region rolled out, a promotion brought in a different kind of user, a hardware revision reached volume. The estimator is unchanged and every number moved (section 13.6). Check by segmenting: if every segment is flat and only the weights moved, you are done.

*Did the hardware change?* Read the metric per hardware revision and per firmware build before you read it in aggregate (section 13.8). A fleet is a mixture, and a mixture’s average belongs to whichever revision shipped most units that month.

*Did the data change?* A new dataset version, a re-labelled subset, a retired corpus, a model retrained on a different snapshot (section 13.7). This is cheap to check if you recorded the dataset version in every report and impossible if you did not.

*Did the system change?* Only now is a regression the leading hypothesis, and only now is it worth opening the estimator. Four cheaper explanations have been eliminated, which means that if you get here, the investigation is worth its cost.

> **Practice note**
>
> **The triage ladder, for the wall.** Check in order, stop at the first answer: (1) metric (schema, window, bin edges, query); (2) population (segment; flat segments mean the mix moved); (3) hardware (per revision and build); (4) data (dataset, model, labels); (5) system, where you open the estimator. Record which rung answered: a year of answers tells you which rung to automate.

## 13.10.2 When You Have a Capture, Use It Properly

Sometimes you do get a raw log: from a device you own, from an employee, from a user who consented, from the alpha and beta stages that exist partly for this. A capture is expensive and most teams get less out of one than they could, so the discipline is worth stating.

*Replay through the same build.* A capture is only evidence if it reproduces, which means the build identity, the configuration and the calibration state travel with the recording. A capture replayed through today’s build with today’s parameters is a different experiment from the one that failed, and it is the most common way an investigation quietly loses its subject.

*Compare internals against a known-good session, not against your expectations.* Keep a small set of sessions that are known to behave, and diff the failing session’s innovations, gate decisions, consistency statistic and mode switches against them. The estimator-side mechanics of all four are section 4.8’s and section 6.9’s and are not re-derived here. What matters at triage is that a difference is only informative against a reference session, because every one of these series looks alarming in isolation.

*Bisect the pipeline, not the code.* Feed the capture in at each stage boundary in turn: raw samples, conditioned samples, per-sensor estimates, fused state. The first stage whose output is already wrong is the stage to open. This is faster than reading code and it works even when nobody on the team wrote the stage in question.

*Keep the capture forever.* A reproduced field failure is a regression test, and it is the most valuable kind because nobody invented it. Add it to the regression suite the moment it reproduces, and note which corpus version it belongs to (section 13.7). Teams that do this accumulate a suite that encodes real user behaviour; teams that do not re-debug the same failure every eighteen months.

## 13.10.3 Ownership, Alerts, and Cadence

A metric with no owner is not monitored. It is displayed, which is a different thing, and the difference shows up the week it moves and nobody is sure whether that is bad. Every telemetry field in table 13.2 has a named owner, and the owner’s job is not to watch it. It is to say, in advance, what value would be a problem and what would be done about it.

That question separates two kinds of monitoring that are routinely confused. A *page* is a threshold crossing with a known response, and if there is no known response it must not page, because an alert nobody can act on trains a team to ignore alerts, including the actionable ones. A *review* is a trend somebody looks at on a cadence, where the response is an investigation rather than an action. Aggregates are noisy and lagged, so most fleet statistics belong in the second category, and a team that pages on them will spend its first month tuning thresholds and its second month ignoring them.

## 13.10.4 The Release Gate

A release gate expressed as a quality bar is not a gate. Express it in the book’s own statistics, with numbers, and read it *per segment* rather than in aggregate, for the reason section 8.6.4 gives: an aggregate that holds can hide a segment that collapsed, and the segment is somebody’s whole experience of the product.

A workable gate has four parts. A set of *regression corpora*, including every retired version (section 13.7), scored on the same metrics as the previous build. A set of *segments* the gate is read over, named in advance rather than chosen after the results arrive. A *shadow comparison* on the real population where the platform supports one (section 13.2), read as agreement rather than as correctness. And a *staged rollout* with a rollback criterion written down before the rollout starts, which is the only moment anyone will write an honest one.

Two properties matter more than the specific thresholds. The gate is read per segment, and the comparison is against the *previous build on the same corpus version*, never against a number from a report whose conditioning you would have to reconstruct.

## 13.10.5 Four Things Not to Do

*Do not chase one session as though it were a distribution.* One user’s session is an anecdote with a timestamp. It is excellent for debugging once you know the class it belongs to, and it is worthless for deciding whether anything changed. The demonstration in section 13.3 makes this point against itself: two sessions differed about thirty-fold on one field and the script still refuses to call it a measurement.

*Do not compare across a launch or a version boundary without saying so.* A feature launch, a firmware rollout, a dataset version and a schema change are all population boundaries. Comparisons across them are legitimate when they are labelled and misleading when they are not, and the labelling is the entire difference.

*Do not tune the system against a metric that moved for an unestablished reason.* Tuning against a mix change bakes this quarter’s population into your parameters, and it will be the wrong population by the time the tuning ships. Establish the rung of the triage ladder first, then tune.

*Do not let a metric’s definition drift silently.* If a definition must change, change its name at the same moment. A field whose meaning changed under a constant name produces a series that looks continuous and is not, and nothing downstream can detect that. This is the same discipline the book applies to its own cached quantities, and it is the cheapest defect prevention in the chapter.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Running the Loop: Triage, Ownership, and Release Gates", Section 13.10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/running-the-loop/

```bibtex
@incollection{mohamed2026nvmt-13-10-running-the-loop,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Running the Loop: Triage, Ownership, and Release Gates}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {576--578},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/running-the-loop/}
}
```

## For AI agents

- What this is: Section 13.10 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/running-the-loop/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/running-the-loop/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
