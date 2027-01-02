# 5.9 Case Study: Conditioning Across Environments

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed page 206.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/case-study/>

> **Key Idea**
>
> In simulation, from open sky to deep canyon, the raw median error grows from about two meters to over a hundred. The fixes conditioning keeps have a lower median and P90 than the full raw set, but in the canyon it flags most.

The chapter’s ideas meet the environments end to end. We run the conditioning module of section 5.8 across the environments of section 5.6, from open sky to a deep urban canyon, and ask two questions: how does the error distribution change from one to the next, and how much does conditioning help.

To answer with an exact yardstick, the demonstration runs on the book’s per-satellite simulator rather than on field data. The simulator places satellites and then injects the chapter’s error physics, including the one-signed NLOS-style bias of section 5.6, against a ground truth we know exactly, so every reported error is measured against a reference we control. The fixes it produces are ordinary single-point solutions from the code pseudoranges, the meters-level autonomous regime this chapter conditions, which is why they sit well above the sub-meter, carrier-phase PPP figures cited in section 5.6. One more caveat keeps the table honest: the simulator’s canyon is a deliberately deep, worst-case street, so its raw errors run several times higher than the tens of meters a consumer receiver logged in the real Hong Kong canyon of section 5.6.4. The two describe different severities of the same kind of place, not a contradiction, and the simulator leans hard on purpose so the conditioning has something to bite on. A public smartphone field dataset is available through the book’s loader, but this experiment remains a controlled synthetic demonstration. A separate field evaluation is needed before claiming these gains on a device.

> **Field Note: The target dataset, and the synthetic stand-in used here**
>
> The module targets the Google Smartphone Decimeter Challenge 2021 dataset: 29 Bay Area collections (73 traces) on consumer phones, including two Pixel 4 models and the Mi 8, raw five-constellation L1 and L5 measurements, NovAtel SPAN survey-grade ground truth, CC-BY-4.0.[91, 92] The book includes a loader; this case study does not evaluate these streams. Table 5.4 comes from the per-satellite simulator: it shows the mechanism, not a field measurement of any device.

Table 5.4 reads the physics straight off. As the environment closes in, from open sky to suburb to canyon, the raw error explodes at every percentile: the median climbs from a couple of meters to well over a hundred, the P90 grows by about the same factor, and the worst case grows faster still. The conditioned P50 and P90 are lower in every environment, but the columns describe different populations. Each raw column covers all $500$ simulated epochs; each conditioned column covers only finite fixes with positive trust. That leaves $499$ open-sky epochs, $437$ suburban epochs, and just $45$ canyon epochs. In the suburbs the retained fixes have less than half the raw population’s median and P90. In the canyon the retained fixes have a P90 below two hundred meters, while the module flags $91\%$ of the input epochs as low-confidence. A downstream tracker must bridge that missing evidence with its motion model.

The module both re-solves measurements and selects which fixes to retain. These summaries do not separate the contributions of those two operations, even where few epochs are flagged. Nor do lower P50 and P90 imply that every part of the distribution improves: the open-sky maximum rises from about $13.8$ to $27.0$ m, visible in fig. 5.7. Read accuracy together with the fraction retained, rather than treating a selected output distribution as a paired improvement of every input fix.

**Table 5.4.** The conditioning module across environments: horizontal error in meters, raw versus conditioned, as P50 and P90 (never a bare mean, per section 5.7). The last column is the fraction of epochs the module flagged low-confidence. Raw statistics cover all $500$ epochs per environment; conditioned statistics cover only finite fixes with positive trust ($499$, $437$, and $45$ epochs respectively). The lower conditioned P50 and P90 therefore combine re-solving and selection; they do not measure a paired per-epoch gain. Numbers are disclosed-synthetic, from the per-satellite simulator with injected truth (section 5.8); this is not a GSDC-2021 field result.

| Environment | Raw (m): P50 | Raw (m): P90 | Conditioned (m): P50 | Conditioned (m): P90 | Low-conf.: flagged |
| --- | :-: | :-: | :-: | :-: | :-: |
| Open sky | 2.0 | 5.4 | 1.7 | 3.3 | $<$1% |
| Suburban | 11.0 | 26.6 | 4.5 | 12.4 | 13% |
| Urban canyon | 140 | 348 | 35 | 189 | 91% |

Figure 5.7 shows the raw error distributions and compares P50, P90, and maximum error for the raw and retained conditioned fixes.

![Synthetic raw horizontal-error distributions worsen from open sky to canyon. Raw-versus-conditioned markers show lower conditioned P50 and P90, but conditioned statistics use only trusted retained fixes, about one tenth in the canyon. The open-sky conditioned maximum is higher than raw.](../img/05_case_study.svg)

**Figure 5.7.** The conditioning module across environments (disclosed-synthetic, from the per-satellite simulator with injected truth). Left, the horizontal-error distribution by environment, worst in the obstructed cases. Right, P50 (dot), P90 (bar endpoint), and maximum (tick) compare all raw epochs with the trusted fixes retained by the conditioning of section 5.8. Conditioned P50 and P90 are lower, but the populations differ: only $9\%$ of canyon epochs are retained. The open-sky maximum increases. These summaries do not isolate re-solving from selection or establish improvement across the whole distribution. Source: `book/figures/05_case_study.py`.

The honest closing note is the one section 5.8 already made. The module improves the fixes it can, and flags the ones it cannot, but it does not invent a good fix where the geometry never allowed one. In the worst obstructed stretches the right result is a low-confidence flag, and recovering a usable position there is not a signal-conditioning problem at all. It needs the second sensor, and the fusion that chapter 6 builds.

## References

[91] Guoyu Michael Fu, Mohammed Khider, and Frank van Diggelen. Android raw GNSS measurement datasets for precise positioning. In *Proceedings of the 33rd International Technical Meeting of the Satellite Division of the Institute of Navigation (ION GNSS+ 2020)*, pages 1925–1937, 2020. doi: [10.33012/2020.17628](https://doi.org/10.33012/2020.17628).

[92] Guoyu Michael Fu, Mohammed Khider, and Frank van Diggelen. Android smartphones high accuracy GNSS datasets (GSDC 2021). Kaggle dataset, google/android-smartphones-high-accuracy-datasets, CC-BY-4.0, 2021. URL <https://www.kaggle.com/datasets/google/android-smartphones-high-accuracy-datasets>.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: Conditioning Across Environments", Section 5.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/case-study/

```bibtex
@incollection{mohamed2026nvmt-5-9-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: Conditioning Across Environments}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {206},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/case-study/}
}
```

## For AI agents

- What this is: Section 5.9 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
