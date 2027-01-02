# 8.4 What the Model Outputs: Deterministic, Gaussian, Mixture, Generative

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 8, Learned Motion Models. Printed pages 301 to 303.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/what-the-model-outputs/>

> **Key Idea**
>
> What the model outputs decides what the filter can do with it. A mean with a predicted covariance drops straight into the Kalman update, so this book builds on it; mixtures and sample clouds say more but must be reduced before a Kalman filter can use them.

The output form of a motion model decides what the filter is allowed to know, and therefore how, and whether, the model can be fused at all. Four forms follow. Each one can express more than the last and is harder for a filter to use. Figure 8.3 shows the same ambiguous instant under each of them, alongside what a filter can do with it.

![The same ambiguous motion instant under four output forms, and what each one lets the filter do. A point forces the fusion to assume a covariance. A mean with a predicted covariance lets the filter weight the update, which is why this book builds on it.](../img/07_output_forms.svg)

**Figure 8.3.** The same ambiguous motion instant under four output forms, and what each one lets the filter do. A point forces the fusion to assume a covariance. A mean with a predicted covariance lets the filter weight the update, which is why this book builds on it. A mixture must be collapsed or branched before a unimodal filter can use it. A sample cloud reaches a Kalman-family filter only after it has been reduced to a mean and a covariance, which is the second form again with extra steps. The panels are an illustration, not measured data. Source: `book/figures/07_output_forms.py`.

**A deterministic increment.** The model emits a displacement and nothing else. It trains with a plain regression loss and is the easiest form to implement, but it gives the filter no indication of how much to trust the measurement. The fusion then has to assume a fixed covariance. That amounts to saying that the model is equally reliable while the platform stands still, while it walks a straight corridor, and while it descends a staircase with the device swinging in one hand. It is not, by a wide margin. A fixed covariance has to be pessimistic enough for the worst case, which throws away most of the model’s value in the easy case. Use this form to get a training pipeline running, not to ship.

**A Gaussian with a predicted covariance.** The model emits a mean and a covariance per window, $(\hat{\boldsymbol{d}}_k, \boldsymbol{R}_k)$ as in eq. (8.1), with the covariance a function of the input and not a constant. This book builds on this form for a practical reason. It drops straight into the measurement update of section 6.2, with $\boldsymbol{R}_k$ in the place the filter already has for it, and needs no new estimator machinery.

A diagonal covariance, three predicted variances, is what the anchor model uses [192]. It is usually enough, because the frame handling of section 8.1 was chosen so the three axes mean genuinely different things. If you want a full covariance, predict a Cholesky factor (a triangular matrix square root) with a positive diagonal and not the matrix itself, so that positive definiteness holds by construction. In either case predict the logarithm of each variance, never the variance. The parameterization is then unconstrained, and the early-training gradient cannot drive a variance negative.

Training this form has one subtle problem, and it appears in the tail. Fitting a Gaussian by maximizing its likelihood means minimizing a negative log-likelihood (NLL) loss. The gradient of that loss with respect to the mean is scaled by the inverse of the predicted variance. On a hard window the model has two ways to reduce its loss. It can improve the mean, which is difficult, or it can inflate the variance, which is easy. Inflating the variance then suppresses the very gradient that would have improved the mean. So the model quietly stops learning the hard examples and reports large uncertainty on them instead. It under-fits the tail while looking well calibrated there, and the tail is the whole reason for the model’s existence.

Two fixes are worth knowing. The anchor model’s schedule trains with plain squared error first and switches to the likelihood loss only after the mean has been learned [192]. That avoids the problem during the phase that matters most. A more direct fix rescales each sample’s loss by a power $\beta$ of its own predicted variance, restoring the suppressed gradient while keeping the likelihood interpretation. It is known as the $\beta$-NLL loss, and the paper that introduced it also gives the clearest account of the problem itself [290]. This book’s advice is to use the staged schedule by default, check the top decile of per-window error, and switch to $\beta$-NLL when that decile looks under-fit.

The model behind this chapter’s measurements uses the staged schedule, and that check supports the choice. Sort its held-out windows by error and take the top decile. Their median error is about twice the bulk’s, while the median uncertainty the model predicts for them is almost the same as the bulk’s. The uncertainty did not grow to meet the error.

> **Result: The tail under-fit check**
>
> Held-out top decile, the $102$ windows above $0.754\,\mathrm{m}$: median error $0.867\,\mathrm{m}$ against $0.409$ in the bulk (factor $2.1$); median predicted uncertainty $0.152$ against $0.148$ (factor $1.03$); normalized squared error $32.2$ against $7.7$.

So the problem is absent here, and the reason is easy to get backwards. A large tail error is not the sign of it. The sign is the tail being *over*-covered: variance inflated far enough to cover the error, which would appear as a normalized squared error well *below* the bulk’s. Here it runs the other way, and the tail is about four times worse covered, not better. This model never reduced its loss by inflating variance, so $\beta$-NLL has nothing to repair on it. You can get this decision wrong in two ways: adopting the fix because a paper described the problem, or assuming safety because the training loss fell. Sorting the held-out errors once settles both.

**A mixture of Gaussians.** The model emits $M$ components, each with a weight $\pi_m$, a mean $\boldsymbol{\mu}_m$, and a covariance $\boldsymbol{\Sigma}_m$. It can therefore represent an answer with two or more separate peaks. This is the standard tool where motion is genuinely ambiguous, and the usual example is forecasting (chapter 9). A pedestrian approaching a corner will turn left or right, and the average of those two futures is a prediction of walking into the wall.

This chapter’s problem mostly does not have that structure. A learned motion model reports a displacement that has *already happened*, over a window of data that observed it. The ambiguity is in the measurement, which usually gives one peak, and not in the walker’s intent, which does not. Several peaks do arise here in one specific way: when the same input window is consistent with two different carry modes or gaits that imply different displacements. That is the motion-mode limit section 8.6 measures.

A unimodal filter cannot use a mixture directly. It has three options, and all of them cost something. Collapse the mixture by moment matching, replacing it with one Gaussian of the same mean and covariance, which discards exactly the structure that was paid for. Run a bank of filters, one per mode (section 7.3). Or change estimators. The first is the usual choice, and it is a compromise, not a solution.

**A generative or sampling model.** The fourth form represents the output distribution implicitly, and you query it by drawing samples. It can express the most, is the hardest for a filter to use, and is the most expensive to run. A useful sample set means many forward passes per increment, on a budget section 8.3 says is already tight. These models are worth their cost in long-horizon prediction and plausible-trajectory generation (section 9.3.6), where the shape of the distribution is the product. They are not the default for a real-time tracker that needs one increment and one covariance every fraction of a second.

**The verdict.** Model the output as a Gaussian with a predicted, input-dependent covariance, unless the application genuinely needs several peaks and has an estimator that can use them. The reason is not that the Gaussian is the truest description of the error. It is that everything downstream in this book takes a mean and a covariance: the update of section 6.2, the noise model of section 6.7, and the gate that protects the track. A model that outputs them integrates in an afternoon. Any extra detail the estimator cannot use is averaged away at the interface.

Choosing to emit a covariance settles the output’s *form*. It says nothing about whether the number is honest, and by default it is not. That is the subject of the next section.

## References

[192] Wenxin Liu, David Caruso, Eddy Ilg, Jing Dong, Anastasios I. Mourikis, Kostas Daniilidis, Vijay Kumar, and Jakob Engel. TLIO: Tight learned inertial odometry. *IEEE Robotics and Automation Letters*, 5(4):5653–5660, 2020. doi: [10.1109/LRA.2020.3007421](https://doi.org/10.1109/LRA.2020.3007421). Preprint [arXiv:2007.01867](https://arxiv.org/abs/2007.01867).

[290] Maximilian Seitzer, Arash Tavakoli, Dimitrije Antic, and Georg Martius. On the pitfalls of heteroscedastic uncertainty estimation with probabilistic neural networks. In *International Conference on Learning Representations (ICLR)*, 2022. Preprint [arXiv:2203.09168](https://arxiv.org/abs/2203.09168); introduces the beta-NLL loss.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What the Model Outputs: Deterministic, Gaussian, Mixture, Generative", Section 8.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/what-the-model-outputs/

```bibtex
@incollection{mohamed2026nvmt-8-4-what-the-model-outputs,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What the Model Outputs: Deterministic, Gaussian, Mixture, Generative}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {301--303},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/what-the-model-outputs/}
}
```

## For AI agents

- What this is: Section 8.4 of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/what-the-model-outputs/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/what-the-model-outputs/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
