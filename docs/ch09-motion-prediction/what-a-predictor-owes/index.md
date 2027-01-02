# 9.2 What a Predictor Owes: Horizon, Form, and Score

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 353 to 357.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-a-predictor-owes/>

> **Key Idea**
>
> A forecast means nothing until its horizon and deadline are stated. Its uncertainty grows faster than in proportion to time. Only coverage and consistency scores read that uncertainty. The average of two possible futures is a place nobody goes.

What must a forecast state before anyone can use it, or compare it with another? Three things: how far ahead it reaches, how uncertain it is, and how it is scored.

## The horizon, and the deadline

A horizon also sets a *deadline*. Suppose a prediction of where the platform will be one second from now is delivered one and a half seconds from now. It describes the past. So compute time is part of what a predictor must promise, and section 9.4 measures its cost.

## Why the uncertainty is a different animal

Behind the present, a track is one line, and the filter’s uncertainty about it is a thin band (fig. 9.2). Ahead of the present there is a cone. From this position and this velocity the platform can keep going, slow down or turn, and nothing has yet measured which. The uncertainty of a forecast depends on how far ahead it reaches, and it grows faster than linearly.

![Top, a single observed track that opens into a cone of possible futures, with a route, a map, place history, neighbours and a message each cutting into the cone. Bottom, the width of the cone against horizon for two noise levels, with three shaded regimes](../img/09p_uncertainty.svg)

**Figure 9.2.** The past is a line and the future is a cone. (a) Each labelled input removes part of the cone. (b) The width that eq. (9.1) gives for two illustrative noise levels. The dashed curve starts from a perfect state. The solid curve starts from the posterior printed in the panel, and the three shaded regimes belong to it. Chosen values, not measured data. Source: `book/figures/09p_uncertainty.py`.

The simplest model gives the cone an exact formula. Take the constant-velocity model of eq. (7.1) and roll it forward by a time $t$ from the filter’s posterior, one axis at a time. Let $\sigma^2_{pp}$, $\sigma_{pv}$ and $\sigma^2_{vv}$ be that axis’s entries of the posterior covariance $\boldsymbol{P}$, and $q_a$ the acceleration noise density:

$$
\hat{p}(t) = \hat{p} + \hat{v}\,t, \qquad \operatorname{Var}[\,p(t)\,] = \sigma^2_{pp} + 2t\,\sigma_{pv} + t^{2} \sigma^2_{vv} + \tfrac{1}{3} q_a t^{3}. \tag{9.1}
$$

The first term is the uncertainty about where the platform is now. The second is its correlation with the velocity error, and the third is the velocity error carried forward. The fourth is new: the model does not know what the acceleration will do. It gives the cone its curved edge. The cubic growth belongs to this model and is not a law of forecasting.

Two times split the horizon into three parts. The position term stops being the largest at $t_1 = \sigma_{pp}/\sigma_{vv}$. The velocity term and the acceleration-noise term cross at

$$
t^{\star} = \frac{3 \sigma^2_{vv}}{q_a}. \tag{9.2}
$$

Below $t_1$ only a better position estimate helps. Between $t_1$ and $t^{\star}$ a better velocity estimate helps, so improve the filter and its sensors. Beyond $t^{\star}$ only a better motion model helps. A larger network is the wrong purchase for an error that lives below $t^{\star}$.

Beyond $t^{\star}$ the cone is ignorance about what the platform will do next, and outside information can remove part of it. Panel (a) shows five sources: a route, a map, how people usually move through a place, the neighbours, and a message from another agent.

## What short and long mean

“Short” and “long” are not fixed numbers of seconds. The standard pedestrian benchmark predicts up to $4.8$ seconds ahead [114]. A model built to reach a minute calls that the short setting [207].

What the labels share is a mechanism. A horizon is short while the platform’s present motion still decides most of its future, and long once intent, the road or other agents decide the outcome. In this book’s terms the boundary is $t^{\star}$, and it moves with the platform. On foot, a constant-velocity model stays competitive with learned predictors through the whole $4.8$-second horizon [285]. On a driving benchmark it is already well behind a plain recurrent network at three seconds [53].

This book measures on its own recordings at four fixed horizons, $0.5$, $1$, $2$ and $5$ seconds. One second is the horizon the filter is wired for, because the measurement path of section 8.7 is built around a one-second increment.

## The output form

This book’s filter carries a single Gaussian, so it wants a mean and a covariance (section 8.4). A forecast supplies a sequence of them, one per step, and their errors are not independent of each other.

## How a forecast is scored

Figure 9.3 marks what each score reads.

![Three panels: one forecast with its displacement errors, covariance ellipse and best sample marked; an error distribution with median, ninetieth percentile, miss threshold and tail; and two successive forecasts of the same target time with the revision between them](../img/09p_scoring.svg)

**Figure 9.3.** What each score reads. (a) One forecast and its displacement errors. (b) Many forecasts at one horizon: the percentiles, the miss rate and the tail are one distribution read at different places. (c) Two forecasts of the same target time and the revision between them. Of the scores drawn here, only coverage reads the covariance. Schematic, not measured data. Source: `book/figures/09p_scoring.py`.

The epoch $k$ at which a forecast is issued is called its *anchor*. Read the subscript $k+h \mid k$ as *the quantity at epoch $k+h$, computed from what was known at epoch $k$*. The score compares the displacement the forecast claims with the displacement that happened, both measured from the anchor:

$$
\begin{gathered} e_k(h) = \bigl\lVert\, \hat{\boldsymbol{d}}_k(h) - \boldsymbol{d}_k(h) \,\bigr\rVert, \\ \hat{\boldsymbol{d}}_k(h) = \hat{\boldsymbol{p}}_{k+h \mid k} - \hat{\boldsymbol{p}}_{k}, \qquad \boldsymbol{d}_k(h) = \boldsymbol{p}_{k+h} - \boldsymbol{p}_{k}. \end{gathered} \tag{9.3}
$$

This is the *horizon-indexed displacement error*, a horizontal distance. Scoring absolute position instead would charge the forecaster for the tracker’s position error at the anchor. The uncertainty a forecaster is judged against is measured from the anchor too, so the first two terms of eq. (9.1) drop out of it.

Most scores used below come from earlier chapters. Errors are reported as a median, an upper percentile and a maximum (section 6.6). *Coverage* is the share of true positions that fall inside the stated region, and it should match the stated level (section 8.5). *Consistency* compares the size of an error with the uncertainty reported for it (section 6.6).

Two scores are new. The *jump at reacquisition* is how far the estimate moves when the first fix after an outage is fused. *Forecast jitter* applies to a forecaster that is re-issued and so revises itself. It is the size of the revision for one target time divided by the time between the two issues, in metres per second. The driving literature measures the same thing [237].

The forecasting literature uses the *final displacement error* (FDE), which is eq. (9.3) at the last horizon, and the *average displacement error* (ADE), its average over the steps of one forecast. The *miss rate* is the fraction of forecasts whose final error exceeds a threshold. A model that emits several sampled futures is usually scored on the best of $N$ of them. That score improves with $N$ and with spread, so it measures whether the truth was *covered*, not accuracy [221]. The same paper scores the whole predicted set instead, with an average Mahalanobis distance (AMD) from the truth to the set and an average maximum eigenvalue (AMV) for the set’s spread.

A filter does not consume the best of $N$ futures. It consumes a mean and a covariance, and it decides how much of the mean to believe from the covariance alone. Only coverage and consistency read the covariance. So only they can say whether a predictor is safe to fuse.

## Why the average of two futures is not a future

A pedestrian is walking straight along a side street. A few steps ahead there is a shop door on one side and the curb on the other. Is this person going into the shop, or about to cross the road? The motion so far is the same either way: same speed, same heading. An honest forecast therefore has two futures in it. The tempting shortcut is to report their average, and that puts the person in neither (fig. 9.4).

![The mean of two futures is not a future. The honest forecast is two equally weighted modes a distance d apart.](../img/09p_multimodal.svg)

**Figure 9.4.** The mean of two futures is not a future. The honest forecast is two equally weighted modes a distance $d$ apart. Replacing them by a single Gaussian puts its mean where the pedestrian does not go, with standard deviation $\sigma_{\mathrm{c}}=\sqrt{\sigma^{2}+d^{2}/4}$ along the separation. The calipers are to scale: $\sigma_{\mathrm{c}}$ is longer than $d/2$ for every $d$, so a gate built on that covariance never objects. Inset: with a known route there is one future and nothing to average. Geometric illustration of eq. (9.4), not measured data. Source: `book/figures/09p_multimodal.py`.

Model the two futures as equally weighted, a distance $d$ apart, each with per-axis variance $\sigma^2$. The usual shortcut, called moment matching, replaces them with the one Gaussian that has the same mean and variance:

$$
\begin{gathered} \mu_{\mathrm{c}} = \tfrac{1}{2}(\mu_1 + \mu_2), \qquad \sigma^2_{\mathrm{c}} = \sigma^2 + \frac{d^2}{4}, \\ \frac{\lvert \mu_{\mathrm{c}} - \mu_i \rvert}{\sigma_{\mathrm{c}}} = \frac{d/2}{\sqrt{\sigma^2 + d^2/4}} < 1 . \end{gathered} \tag{9.4}
$$

The last expression is the argument. Measured in its own standard deviations, the collapsed mean is less than one away from either future for every $d$. So the gate of section 6.7 never complains. No check that reads only a mean and a variance can see the mistake, and that is all a Gaussian filter reads.

The way out is more information. If the device knows the intent, from a navigation session or a planned route, the two futures were never both possible, and a single Gaussian is the right form (section 9.3.5). Without it, the consumer has to keep the two futures apart, with the filter bank of section 7.3.2 or a predictor that emits several weighted futures (section 9.3.6).

So judge every method in the next section by what it must be fed and by whether a filter can use what comes out.

## References

[53] Ming-Fang Chang, John Lambert, Patsorn Sangkloy, Jagjeet Singh, Slawomir Bak, Andrew Hartnett, De Wang, Peter Carr, Simon Lucey, Deva Ramanan, and James Hays. Argoverse: 3D tracking and forecasting with rich maps. In *2019 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 8740–8749, 2019. doi: [10.1109/CVPR.2019.00895](https://doi.org/10.1109/CVPR.2019.00895). Open-access preprint: [arXiv:1911.02620](https://arxiv.org/abs/1911.02620).

[114] Agrim Gupta, Justin Johnson, Li Fei-Fei, Silvio Savarese, and Alexandre Alahi. Social GAN: Socially acceptable trajectories with generative adversarial networks. In *2018 IEEE/CVF Conference on Computer Vision and Pattern Recognition*, pages 2255–2264, 2018. doi: [10.1109/CVPR.2018.00240](https://doi.org/10.1109/CVPR.2018.00240).

[207] Karttikeya Mangalam, Yang An, Harshayu Girase, and Jitendra Malik. From goals, waypoints & paths to long term human trajectory forecasting. In *2021 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 15213–15222, 2021. doi: [10.1109/ICCV48922.2021.01495](https://doi.org/10.1109/ICCV48922.2021.01495). Open-access preprint: [arXiv:2012.01526](https://arxiv.org/abs/2012.01526). The method is named Y-net.

[221] Abduallah Mohamed, Deyao Zhu, Warren Vu, Mohamed Elhoseiny, and Christian Claudel. Social-implicit: Rethinking trajectory prediction evaluation and the effectiveness of implicit maximum likelihood estimation. In *Computer Vision – ECCV 2022*, Lecture Notes in Computer Science, pages 463–479. Springer Nature Switzerland, 2022. doi: [10.1007/978-3-031-20047-2_27](https://doi.org/10.1007/978-3-031-20047-2_27). Open-access preprint: [arXiv:2203.03057](https://arxiv.org/abs/2203.03057).

[237] Ziqi Pang, Deva Ramanan, Mengtian Li, and Yu-Xiong Wang. Streaming motion forecasting for autonomous driving. In *2023 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, pages 7407–7414, 2023. doi: [10.1109/IROS55552.2023.10341894](https://doi.org/10.1109/IROS55552.2023.10341894). Open-access preprint: [arXiv:2310.01351](https://arxiv.org/abs/2310.01351).

[285] Christoph Schöller, Vincent Aravantinos, Florian Lay, and Alois Knoll. What the constant velocity model can teach us about pedestrian motion prediction. *IEEE Robotics and Automation Letters*, 5(2):1696–1703, 2020. doi: [10.1109/LRA.2020.2969925](https://doi.org/10.1109/LRA.2020.2969925). Preprint [arXiv:1903.07933](https://arxiv.org/abs/1903.07933).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What a Predictor Owes: Horizon, Form, and Score", Section 9.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-a-predictor-owes/

```bibtex
@incollection{mohamed2026nvmt-9-2-what-a-predictor-owes,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What a Predictor Owes: Horizon, Form, and Score}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {353--357},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-a-predictor-owes/}
}
```

## For AI agents

- What this is: Section 9.2 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-a-predictor-owes/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-a-predictor-owes/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
