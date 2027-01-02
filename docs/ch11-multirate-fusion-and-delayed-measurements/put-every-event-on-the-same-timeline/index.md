# 11.3 Put Every Event on the Same Timeline

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 454 to 455.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/put-every-event-on-the-same-timeline/>

> **Key Idea**
>
> Sensors at different rates need no shared tick. Order every event by when it was measured, predict forward to that moment, correct there, and use each observation exactly once.

The asynchronous loop in section 4.8 already provides the basic structure: propagate while no new observation is available, then correct when one is available. The production version needs a rule for ordering the events and for reaching their epochs. It does not need a fictitious common sensor frequency.

For a propagation interval from epochs $t_i$ to $t_j$, reuse the process model with the actual elapsed time and inputs over that interval:

$$
\hat{\boldsymbol{x}}^{-}_j =f\big(\hat{\boldsymbol{x}}^{+}_i,\boldsymbol{u}_{[i,j]},t_j-t_i\big), \qquad \boldsymbol{P}^{-}_j=\boldsymbol{F}_{ji}\boldsymbol{P}^{+}_i\boldsymbol{F}_{ji}^{\!\top}+\boldsymbol{Q}_{ji}.
$$

Here $\boldsymbol{u}_{[i,j]}$ denotes the inputs that cover the interval, $\boldsymbol{F}_{ji}$ its transition Jacobian, and $\boldsymbol{Q}_{ji}$ its accumulated process-noise covariance. The correction follows at $t_j$ if an observation describes that epoch. No new position measurement is manufactured between the position sensor’s actual observations.

**An event between inertial ticks.** A position fix need not fall exactly on an inertial timestamp. Propagate to the fix epoch, correct there, and propagate through the remaining part of the interval. The input convention must say what is held constant or interpolated over each part. The process covariance must split consistently with that same model. With a linear Markov transition split at an intermediate epoch $c$, the consistency check is

$$
\boldsymbol{F}_{ji}=\boldsymbol{F}_{jc}\boldsymbol{F}_{ci},\qquad \boldsymbol{Q}_{ji}=\boldsymbol{F}_{jc}\boldsymbol{Q}_{ci}\boldsymbol{F}_{jc}^{\!\top}+\boldsymbol{Q}_{jc}.
$$

These identities are a useful implementation check before a single late packet is introduced. Snapping a fix to the nearest tick instead changes its epoch. That may be an acceptable approximation under a declared budget; it must not happen silently.

**Ordering is part of the model.** Each observation record needs its acquisition epoch, arrival time, source identifier, unique event identifier, value, covariance, and any quality flag used for admission. Process inputs additionally need their covered intervals. Ties have a deterministic rule: propagate to the epoch first, then process independent observations in the declared order. For a linear Gaussian model with independent measurement errors, equivalent sequential and joint updates give the same posterior. For a nonlinear model, relinearizing after each row can make order matter, the distinction already established in section 10.2. If observation errors are correlated, preserve their joint covariance rather than pretending that an arbitrary sequential order makes them independent.

> **Warning: A held value is not a new observation**
>
> Repeating the latest satellite fix at inertial rate does not make a slow sensor fast. Each reused copy spends the same evidence again and shrinks the covariance with no new information. Interpolation can serve a display or a declared measurement model; it does not create independent fixes. Deduplicate by event identity, not by matching floating-point values.

**Buffering buys order by spending output age.** A reorder buffer holds recent arrivals until a chosen age limit, then releases them in measurement-time order. This can make the estimator loop simple when the delay distribution is well behaved. It also makes the latest fully processed epoch older than the wall-clock present. A separate prediction can provide a more current output if its input coverage and uncertainty justify it. Samples that exceed the buffer’s age limit still require an explicit late-data policy. Sorting a finite batch guarantees order only within the events that batch actually contains.

This distinguishes an ordinary multirate event loop from an out-of-sequence measurement handler. The former chooses the next known epoch to process. The latter must incorporate an epoch it has already passed.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Put Every Event on the Same Timeline", Section 11.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/put-every-event-on-the-same-timeline/

```bibtex
@incollection{mohamed2026nvmt-11-3-put-every-event-on-the-same-timeline,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Put Every Event on the Same Timeline}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {454--455},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/put-every-event-on-the-same-timeline/}
}
```

## For AI agents

- What this is: Section 11.3 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/put-every-event-on-the-same-timeline/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/put-every-event-on-the-same-timeline/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
