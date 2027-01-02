# 11.7 How Much History Can the System Afford?

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed page 464.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/how-much-history-can-the-system-afford/>

> **Key Idea**
>
> Keep as much history as the oldest measurement you intend to accept, measured from the real delay tail, not the slowest sensor’s rate. Budget the catch-up work as well as memory, and record why each rejected event was refused.

The appropriate history length follows the age of observations the system intends to accept. It does not follow the slowest sensor’s sampling period. Measure age at the point where the estimator actually handles the event, since queueing and computation can add delay after receipt. Keep arrival latency separately so that a slow receiver and an overloaded fusion process can be diagnosed separately.

Let $T_{\mathrm{history}}$ be the retained time span and $q_{1-\alpha}$ a measured high quantile of the relevant age distribution, with target exceedance fraction $\alpha$. A practical starting budget is

$$
T_{\mathrm{history}}\ge q_{1-\alpha}+T_{\mathrm{margin}},
$$

where $T_{\mathrm{margin}}$ covers the deliberately budgeted scheduling variation and measurement uncertainty in that quantile. This is an engineering choice conditioned on the observed operating distribution. It is not a hard guarantee against a new workload or a tail that the characterization run never sampled.

The familiar $\mu+3\sigma$ rule is useful only when the distribution and stationarity assumptions justify its tail interpretation. Latency can include a separate queueing or retry mechanism; fitting its entire distribution with one mean and standard deviation can hide the distinction that matters to the history budget.

> **Example: A tail is a separate budget**
>
> A hypothetical link delivers $99$ of every $100$ packets in $20$ ms and one in $1$ s. Mean $29.8$ ms, standard deviation about $97.5$ ms, so $\mu+3\sigma\approx322$ ms: that history misses every one-second packet. (A two-point distribution, not a measured receiver.) The one-percent tail must be accepted, explicitly dropped, or sent through an older-data path, as the application’s contract says.

Memory is only one half of the budget. Replay retains raw events and checkpoints; cloning retains a joint covariance; a smoother retains states, factors and a marginal prior. Dense covariance storage for $d$ scalar states is proportional to $d^2$, while the cost of replay depends on how many events have to be executed again. Two histories with equal duration can have very different cost if one contains a correction burst or many expensive observations. Measure stored event counts and replayed update counts as well as seconds.

There is also a deadline hazard: rebuilding history takes time while new events continue to arrive. If the work arrives faster than it can be processed, expanding the buffer delays failure rather than solving it. Bound catch-up work, batch compatible late insertions when possible, and make the response to sustained overload explicit. Average execution time alone cannot establish that the control loop will meet its deadline during the longest burst.

> **Field Note: Define the rejection reasons before the queue fills**
>
> Too old for history: an age-policy decision. Duplicate: an identity-policy decision. Future timestamp: clock validation or deferred processing. Clock reset: a new epoch mapping or a controlled reset of temporal history. Queue overflow: a recorded loss decision. Do not collapse these into one counter called bad data; they need different repairs.

The monitoring discipline of chapter 13 applies directly. Give the age tail, dropped-by-age fraction, replay burst work and output age an owner and a response. An estimator that silently discards useful late information can look stable precisely because it has stopped trying to incorporate it. A stable trace is not evidence that the timing contract was satisfied.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "How Much History Can the System Afford?", Section 11.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/how-much-history-can-the-system-afford/

```bibtex
@incollection{mohamed2026nvmt-11-7-how-much-history-can-the-system-afford,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{How Much History Can the System Afford?}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {464},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/how-much-history-can-the-system-afford/}
}
```

## For AI agents

- What this is: Section 11.7 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/how-much-history-can-the-system-afford/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/how-much-history-can-the-system-afford/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
