# 11.2 The Residual Belongs to a Time

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed page 453.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/the-residual-belongs-to-a-time/>

> **Key Idea**
>
> A measurement must be compared with the state at the moment it describes. Comparing an old measurement with today’s state builds in an error that no noise setting can remove; only a small delay on slow motion makes the shortcut tolerable.

The innovation in section 4.2.4 compares an observation with its prediction. Write its time argument explicitly and the delayed-measurement mistake becomes visible. If the sensor model is $\boldsymbol{z}_m=h(\boldsymbol{x}(t_m))+\boldsymbol{v}_m$, where $\boldsymbol{v}_m$ is measurement noise with covariance $\boldsymbol{R}_m$, then the residual uses an estimate of the state at $t_m$:

$$
\boldsymbol{\nu}_m=\boldsymbol{z}_m-h\big(\hat{\boldsymbol{x}}(t_m)\big). \tag{11.1}
$$

The estimate in this expression must carry the information already assimilated by the chosen method. In a replay it is the chronological estimate immediately before that correction. In an augmented filter it is the retained historical estimate, already corrected by other available observations. Both refer to the same physical epoch as the measurement.

The tempting expression $\boldsymbol{z}_m-h(\hat{\boldsymbol{x}}(t_f))$ changes the model by pretending that the old observation describes the current state. A Kalman gain cannot detect that the engineer changed the meaning of the input. It weights the residual it was given.

> **Example: The error exists before sensor noise is added**
>
> In straight-line motion a platform at $1.5$ m/s moves $0.45$ m in $0.3$ s; at $15$ m/s, $4.5$ m. Comparing an exact old position with an exact current one yields these discrepancies, $v\Delta t$, even when both estimates are otherwise perfect. They are timing errors, not a reason to raise the sensor noise; a turn also changes their direction.

How small must a delay be before an approximate current-time update is acceptable? Small relative to the motion and the tolerated error. Let $\tau=t_f-t_m$, and suppose the trajectory and measurement function are differentiable over that short interval. To first order,

$$
h(\boldsymbol{x}(t_m))-h(\boldsymbol{x}(t_f)) \approx -\boldsymbol{H}_f\dot{\boldsymbol{x}}(t_f)\,\tau,
$$

where $\boldsymbol{H}_f$ is the measurement Jacobian at the current state. This approximation gives a quantity to budget. Its size must be acceptable in the measured coordinates and relative to the innovation uncertainty, not merely small in milliseconds. A slowly moving platform and a rapidly turning one can make opposite decisions for the same delay.

Known age and uncertain acquisition time also need separate treatment. If the timestamp has a small zero-mean error $\delta t$, independent of the state and sensor noise, define $\boldsymbol{J}_t=\mathrm{d}h(\boldsymbol{x}(t))/\mathrm{d}t$ at the nominal epoch and let $\sigma_t^2=\operatorname{Var}(\delta t)$. Local linearization gives an additional covariance

$$
\boldsymbol{R}_{\mathrm{eff}} \approx \boldsymbol{R}+\boldsymbol{J}_t\sigma_t^2\boldsymbol{J}_t^{\!\top}.
$$

This is the covariance of a small random timing perturbation under the stated independence assumptions. It is not a correction for a deterministic clock offset. A common uncertain clock offset also correlates different measurements; adding an independent variance to every fix would omit that shared error. The time-offset state of section 10.5 addresses the systematic alignment problem when the motion makes it observable.

> **Warning: Noise inflation cannot move a measurement through time**
>
> Increasing $\boldsymbol{R}$ reduces the strength of a correction. It does not remove the mean error caused by comparing different epochs. An approximate current-time update needs a stated motion approximation and an error budget. A timestamped historical update needs the state and uncertainty at the timestamp. Calling a delay tiny supplies neither.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Residual Belongs to a Time", Section 11.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/the-residual-belongs-to-a-time/

```bibtex
@incollection{mohamed2026nvmt-11-2-the-residual-belongs-to-a-time,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Residual Belongs to a Time}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {453},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/the-residual-belongs-to-a-time/}
}
```

## For AI agents

- What this is: Section 11.2 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/the-residual-belongs-to-a-time/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/the-residual-belongs-to-a-time/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
