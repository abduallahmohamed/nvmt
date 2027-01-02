# 9.6 When Prediction Is Useless, and When It Is Harmful

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 380 to 381.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/when-prediction-is-useless-and-when-it-is-harmful/>

> **Key Idea**
>
> The hard cases mostly stay hard from short to long horizons. A useless forecast is gated out. A harmful one is confidently wrong or too tight, and it disables the gate. Decide in advance how to switch the predictor off, without truth.

When should the system stop listening to its predictor? First see where forecasts fail, then which failures do harm.

**Table 9.7.** The forecast tail on the pedestrian corpus (ULISS, one thousand scored forecasts). Tail is the tenth of windows with the largest reference heading change over the horizon, bulk the other nine tenths; entries are median displacement error in metres, their ratio, and the same ratio per metre actually travelled. Below the rule, the share of the two-second tail that is still in the five-second tail, beside the tenth that independence predicts; the car figure is comma2k19.

| Arm | Horizon | Bulk | Tail | Tail over bulk | Per metre |
| --- | :-: | --: | --: | --: | --: |
| Constant velocity | $2\,\mathrm{s}$ | 0.62 | 0.98 | 1.57 | 1.54 |
| Constant velocity | $5\,\mathrm{s}$ | 1.58 | 3.08 | 1.95 | 2.24 |
| Learned head | $2\,\mathrm{s}$ | 0.93 | 1.11 | 1.19 | 1.14 |
| Learned head | $5\,\mathrm{s}$ | 2.85 | 2.95 | 1.03 | 1.10 |
| Two-second tail still in the five-second tail, pedestrian |  |  |  | 0.53 |  |
| The same, car |  |  |  | 0.76 |  |
| Expected by chance |  |  |  | 0.10 |  |

**Where forecasts fail.** An average over all windows hides the few that matter, so the hardest are reported separately [205]. Here they are the tenth of windows in which the walker’s reference heading changes most over the horizon, called the *tail* (table 9.7). The cut uses the reference only, so no arm is handicapped by its own errors. In the tail the constant-velocity roll-out pays about one and a half times its ordinary error at two seconds and about twice at five. The learned head’s error changes little between the two groups, which makes a covariance easier to size for it. It is also plainly worse on the ordinary windows. At five seconds the two arms’ tail medians are within a few per cent of each other on a hundred windows, too few to separate them.

At five seconds the walker’s net displacement in these windows is also shorter, so the constant-velocity ratio of $1.95$ understates the cost per metre travelled, $2.24$.

The hard cases mostly persist. A little over half of the two-second tail is still in the five-second tail on foot, and about three quarters in the car, where chance would put a tenth.

**Useless and harmful are different failures.** A forecast is *useless* when the gate rejects it. Nothing enters the state, and the cost is the compute.

It is *harmful* by two routes. In the first, a wrong forecast with a covariance tight enough to pass the gate pulls the state toward a future that never happens. The second needs no wrong forecast, only a covariance that is too tight. The filter’s own uncertainty shrinks, its gate narrows, and the real fixes are rejected when they return. Section 9.8 counts those rejections on this chapter’s own outages.

> **Warning: A confident wrong future is worse than no future**
>
> A tracker with no predictor coasts and grows its covariance honestly, so it degrades visibly. A tracker fed a confident wrong future moves toward it and shrinks its covariance, so it degrades invisibly, with the reported uncertainty moving the wrong way.

**The switch-off policy.** Section 8.7.3 gave the tracker a fallback ladder, an ordered list of operating modes to step down when an input degrades. Prediction adds modes above it, ordered by how much of the state the predictor may move: (i) the forecast fused as a pseudo-measurement with its calibrated covariance, the default of section 9.5; (ii) the forecast used only to place the gate; (iii) the forecast used only outside the estimator, to schedule compute, where a wrong answer costs power and not position; (iv) the learned forecast off and the classical roll-out in its place; (v) the predictor off, leaving the tracker of section 8.7 with its own ladder beneath.

A longer forecast is not on the list. When observations resume, the best account of the gap is rebuilt from both of its ends [46]. That is smoothing, and section 11.4 builds it.

**Deciding to step down, without truth.** Four signals need no reference trajectory:

- the rate at which the gate rejects the forecast;
- the disagreement between the learned forecast and the classical roll-out, nearly free because the classical arm runs anyway;
- the predictor’s reported uncertainty leaving the range its calibration assigns to that horizon;
- where the model has one, an uncertainty that rises on inputs unlike its training data [139].

Log the same four in telemetry (section 13.3), and weigh an error by whether it moved the state [79, 140, 227]. Do not assume the tail will be trained away. Training methods aimed at it exist [336], but they need a corpus with enough hard cases.

This policy protects the filter from a bad forecast but does not make a forecast more informative. The next section looks at a source outside the device that could.

## References

[46] Jinkun Cao, Jiangmiao Pang, Xinshuo Weng, Rawal Khirodkar, and Kris Kitani. Observation-centric SORT: Rethinking SORT for robust multi-object tracking. In *2023 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 9686–9696, 2023. doi: [10.1109/CVPR52729.2023.00934](https://doi.org/10.1109/CVPR52729.2023.00934). Open-access preprint: [arXiv:2203.14360](https://arxiv.org/abs/2203.14360).

[79] Alec Farid, Sushant Veer, Boris Ivanovic, Karen Leung, and Marco Pavone. Task-relevant failure detection for trajectory predictors in autonomous vehicles. In *Proceedings of the 6th Conference on Robot Learning (CoRL 2022)*, volume 205 of *Proceedings of Machine Learning Research*, pages 1959–1969. PMLR, 2023. URL <https://proceedings.mlr.press/v205/farid23a.html>. Open-access preprint: [arXiv:2207.12380](https://arxiv.org/abs/2207.12380).

[139] Masha Itkina and Mykel J. Kochenderfer. Interpretable self-aware neural networks for robust trajectory prediction. In *Proceedings of the 6th Conference on Robot Learning (CoRL 2022)*, volume 205 of *Proceedings of Machine Learning Research*, pages 606–617. PMLR, 2023. URL <https://proceedings.mlr.press/v205/itkina23a.html>. Open-access preprint: [arXiv:2211.08701](https://arxiv.org/abs/2211.08701).

[140] Boris Ivanovic and Marco Pavone. Rethinking trajectory forecasting evaluation. arXiv preprint [arXiv:2107.10297](https://arxiv.org/abs/2107.10297), 2021. v1, 21 July 2021; 4 pages; no venue and no journal reference on the record.

[205] Osama Makansi, Özgün Çiçek, Yassine Marrakchi, and Thomas Brox. On exposing the challenging long tail in future prediction of traffic actors. In *2021 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 13127–13137, 2021. doi: [10.1109/ICCV48922.2021.01290](https://doi.org/10.1109/ICCV48922.2021.01290).

[227] Kensuke Nakamura, Thomas Tian, and Andrea Bajcsy. Not all errors are made equal: A regret metric for detecting system-level trajectory prediction failures. In *Proceedings of the 8th Conference on Robot Learning (CoRL 2024)*, volume 270 of *Proceedings of Machine Learning Research*, pages 4051–4065. PMLR, 2025. URL <https://proceedings.mlr.press/v270/nakamura25a.html>. Open-access preprint: [arXiv:2403.04745](https://arxiv.org/abs/2403.04745). The preprint’s byline renders the second author’s given name differently; see trailer.

[336] Yuning Wang, Pu Zhang, Lei Bai, and Jianru Xue. FEND: A future enhanced distribution-aware contrastive learning framework for long-tail trajectory prediction. In *2023 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 1400–1409, 2023. doi: [10.1109/CVPR52729.2023.00141](https://doi.org/10.1109/CVPR52729.2023.00141). Open-access preprint: [arXiv:2303.16574](https://arxiv.org/abs/2303.16574).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "When Prediction Is Useless, and When It Is Harmful", Section 9.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/when-prediction-is-useless-and-when-it-is-harmful/

```bibtex
@incollection{mohamed2026nvmt-9-6-when-prediction-is-useless-and-when-it-is-harmful,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{When Prediction Is Useless, and When It Is Harmful}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {380--381},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/when-prediction-is-useless-and-when-it-is-harmful/}
}
```

## For AI agents

- What this is: Section 9.6 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/when-prediction-is-useless-and-when-it-is-harmful/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/when-prediction-is-useless-and-when-it-is-harmful/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
