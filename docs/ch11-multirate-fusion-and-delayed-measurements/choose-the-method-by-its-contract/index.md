# 11.8 Choose the Method by Its Contract

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 465 to 466.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/choose-the-method-by-its-contract/>

> **Key Idea**
>
> Pick the cheapest way of keeping history that still accepts the measurements you need and publishes answers as fresh as the user requires. Decide what to publish first, how old a measurement may be second, and the machinery last.

The methods can now be compared by what they retain and what they promise. The useful choice is the cheapest representation that can incorporate the required observations at the required output age. Table 11.1 makes the contracts explicit; it is not an accuracy ranking.

**Table 11.1.** Temporal contracts for delayed measurements. Every bounded method needs an explicit policy beyond its retained horizon. A current provisional output and a finalized historical output are distinct interfaces; a smoothing window alone does not fix their publication ages.

| Method | Retains | Output and horizon | Main work and limit |
| --- | --- | --- | --- |
| Reorder buffer | Pending events | Ordered estimate behind now; optional forward prediction | Sort and wait; excess-age arrivals still need a policy |
| Rewind and replay | Checkpoints and complete event history | Reconstructed current estimate within history | Re-execute the affected interval; bound burst work |
| Historical clones | Selected past states and joint covariance | Current estimate; observations must match retained states | Joint updates; dense covariance grows with retained dimension |
| Fixed-lag smoother | Recent states, factors, marginal prior | Current provisional and/or older finalized state | Re-solve affected window; removed epochs need an older-data policy |
| Full smoothing | Full trajectory information | Retrospective trajectory; online interface depends on solver | Growing retained problem; cannot revise past physical actions |
| Retrodiction methods | Required conditional cross-time information | Direct current update within retained capability | Specialized algebra; exactness depends on the formulation |

Sparse late observations and short histories often favor replay. Repeated observations of a few historical endpoints often favor selective clones. A system that needs a continually revised recent trajectory has a natural reason to retain a smoothing window. These are engineering heuristics, not mathematical boundaries. Burst arrivals can make a single combined replay cheaper than many separate ones, and a few large clones can cost more than a longer history of small checkpoints.

Specialized out-of-sequence measurement methods can fold an old observation directly into the current estimate using retained conditional information [25]. The exact one-step-lag result cited here is not a claim that every arbitrary-lag approximation is exact. In particular, retrodiction is not simply integrating the deterministic model with a negative time step. Process noise and the intervening observations affect the past-current relationship; the sufficient statistics needed by the chosen method must survive.

Not every late arrival is wholly in scope here. A forecast received over a link is out of sequence only for the part of its horizon that has already elapsed when it arrives; the remainder is still ahead of the receiver and has to be propagated to rather than rewound to, which is the condition section 9.7 states before handing the elapsed part to this chapter.

Two decisions sit outside the table. A measurement can be too old to be worth processing under the application’s deadline and information budget, in which case an explicit drop is a valid policy. A sufficiently small delay may permit an approximation under the model and budget of section 11.2. Neither decision follows from age alone, and neither should be hidden inside an otherwise exact method’s performance claim.

> **Rule of thumb**
>
> Choose the output contract first, the accepted-age horizon second, and the representation of history third. Then compare implementations on identical observations and identical availability. A solver cannot be credited for evidence its competitor was not yet allowed to receive.

## References

[25] Yaakov Bar-Shalom. Update with out-of-sequence measurements in tracking: Exact solution. *IEEE Transactions on Aerospace and Electronic Systems*, 38(3):769–777, 2002. doi: [10.1109/TAES.2002.1039398](https://doi.org/10.1109/TAES.2002.1039398).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Choose the Method by Its Contract", Section 11.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/choose-the-method-by-its-contract/

```bibtex
@incollection{mohamed2026nvmt-11-8-choose-the-method-by-its-contract,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Choose the Method by Its Contract}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {465--466},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/choose-the-method-by-its-contract/}
}
```

## For AI agents

- What this is: Section 11.8 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/choose-the-method-by-its-contract/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/choose-the-method-by-its-contract/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
