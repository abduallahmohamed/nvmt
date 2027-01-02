# 9.4 What the Device Can Feed, and What It Can Afford

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 373 to 375.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-the-device-can-feed-and-what-it-can-afford/>

> **Key Idea**
>
> Before cost comes availability: a family runs only while every input it needs exists, and LiDAR, maps and neighbours come and go. A forecast also has a deadline, so latency is part of correctness. The two measured arms need only what is always there.

Which of the families can a device actually run? Ask first what it can supply, then what it can afford.

**Which inputs exist at all.** Figure 9.7 lays the families against their inputs. Availability comes in four kinds. The device’s own inertial stream and filter state are always there. Satellite fixes, a map and a declared route are there in some sessions and gone in others. A camera or a LiDAR is there on some hardware and never on the rest. A neighbour’s message is there when the neighbour is equipped.

A device can run a family only while every input it needs is present. The classical roll-out, the maneuver family and a sequence model on the device’s own history need nothing beyond the first kind. The two arms this book measures come from that set.

LiDAR is the clearest case. With it, neighbours and free space are observed directly, and the interaction and map-conditioned rows become possible. Without it they are not weaker, they are unavailable. Even where it is fitted, a phone’s depth sensor sees nothing from a pocket, and rain degrades a vehicle’s scanner. A model trained with a sensor always present has no stated behaviour when that sensor disappears. One perception model built for that failure reports a large detection gain over a standard fusion model once the LiDAR stream is missing [98].

So design first for the case where the input is missing.

![A matrix of prediction families against the inputs each needs, grouped into inputs that are always present, present in some sessions, present on some hardware, and present when a neighbour sends them, with three columns at the right marking which platforms can feed each family](../img/09p_feedability.svg)

**Figure 9.7.** Which families a device can feed. Rows are the families of table 9.3; columns are the inputs they need, grouped by when those inputs exist. The right-hand columns mark the platforms of table 9.1. The two shaded rows are the arms this book measures; both need nothing beyond what is always there. An illustration: nothing in it is measured.

**The deadline.** A family with all its inputs still has to finish in time. A forecast covering a horizon of duration $T$, produced with latency $\ell$, is usable over $T - \ell$ at best. A late displacement increment is still true, because its interval is already closed. A late forecast is partly false, and the false part grows with the lateness. So measure latency end to end, over input assembly, the network and post-processing together [155].

**Refresh rate and battery.** Pick the refresh interval from the horizon and the deadline. A predictor refreshed every filter epoch is paying for freshness nobody can use. The interval also controls the battery cost. This chapter prints no energy figure, because a credible one is measured on the target part (section 8.3).

**What the two measured arms cost.** Table 9.5 gives the costs. Rank the two by the counted columns only. At the two-second setting the network performs about four hundred and eighty times the multiply-accumulates of the constant-velocity roll-out. At five seconds the gap narrows to roughly two hundred times, because the roll-out works step by step and pays for every extra second.

The latency column ranks nothing, because it compares two pieces of software on one run. The network’s median stays under a millisecond. The roll-out’s is one to five milliseconds and grows with the horizon. Choose between them on accuracy and failure behaviour (section 9.3.9).

**Table 9.5.** What the two measured predictors cost, at the two-second and five-second settings. MMAC is millions of multiply-accumulates per forecast; “Peak act.” is the peak activation working set, at double precision for the roll-out and single for the network. “Params” counts the weights of the backbone and head together for the network, and stated process-noise constants for the roll-out. Latency is the median and ninetieth percentile from one run on a shared laptop-class processor: read it per arm against the horizon in its own row, never down the column. Energy is blank because this book prints no estimated joules.

| Arm | Params | Peak act. (B) | MMAC | Latency P50 / P90 (ms) | Energy |
| --- | --: | --: | --: | --: | :-: |
| Classical roll-out, $2.0\,\mathrm{s}$ | $1$ | $416$ | $0.0044$ | $1.3 / 2.3$ |  |
| Classical roll-out, $5.0\,\mathrm{s}$ | $1$ | $416$ | $0.0106$ | $4.7 / 7.4$ |  |
| Learned network, $2.0\,\mathrm{s}$ | $46{,}004$ | $13{,}248$ | $2.099$ | $0.89 / 1.7$ |  |
| Learned network, $5.0\,\mathrm{s}$ | $46{,}004$ | $13{,}248$ | $2.099$ | $0.76 / 0.81$ |  |

> **Rule of thumb**
>
> Quote the parameter count, ship on the deadline. Ask for end-to-end latency at the horizon you need on the part you have. Use it to admit one candidate, never to rank two measured on different hosts.

If a candidate misses its deadline, shorten the horizon, share one encoding across futures and agents [370], or cut a sampler’s steps before its sample count.

Nothing here was timed on phone-class hardware, so time it on yours. Once a forecast is affordable, the question is whether the filter should believe it.

## References

[98] Chongjian Ge, Junsong Chen, Enze Xie, Zhongdao Wang, Lanqing Hong, Huchuan Lu, Zhenguo Li, and Ping Luo. MetaBEV: Solving sensor failures for 3D detection and map segmentation. In *2023 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 8687–8697, 2023. doi: [10.1109/ICCV51070.2023.00801](https://doi.org/10.1109/ICCV51070.2023.00801). Open-access preprint: [arXiv:2304.09801](https://arxiv.org/abs/2304.09801).

[155] Seungjin Kim, Reza Jafarpourmarzouni, Christopher Neff, Hamed Tabkhi, and Vinit Amrutlal Katariya. EdgeVTP: Exploration of latency-efficient trajectory prediction for edge-based embedded vision applications. In *2026 IEEE/CVF Conference on Computer Vision and Pattern Recognition Workshops (CVPRW): Embedded Vision Workshop*, 2026. Open-access preprint: [arXiv:2604.16783](https://arxiv.org/abs/2604.16783), v1 18 April 2026. Page numbers and a proceedings DOI are not yet resolved.

[370] Zhejun Zhang, Alexander Liniger, Christos Sakaridis, Fisher Yu, and Luc Van Gool. Real-time motion prediction via heterogeneous polyline transformer with relative pose encoding. In *Advances in Neural Information Processing Systems 36 (NeurIPS 2023)*, pages 57481–57499, 2023. doi: [10.52202/075280-2507](https://doi.org/10.52202/075280-2507). Open-access preprint: [arXiv:2310.12970](https://arxiv.org/abs/2310.12970). The method is named HPTR.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What the Device Can Feed, and What It Can Afford", Section 9.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-the-device-can-feed-and-what-it-can-afford/

```bibtex
@incollection{mohamed2026nvmt-9-4-what-the-device-can-feed-and-what-it-can-afford,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What the Device Can Feed, and What It Can Afford}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {373--375},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-the-device-can-feed-and-what-it-can-afford/}
}
```

## For AI agents

- What this is: Section 9.4 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-the-device-can-feed-and-what-it-can-afford/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/what-the-device-can-feed-and-what-it-can-afford/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
