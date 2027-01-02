# 9.7 Shared Intent: What Connectivity Buys

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 382 to 383.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/shared-intent/>

> **Key Idea**
>
> A message from a neighbour is a non-visual device’s route to other agents. It can remove intent ambiguity but not state uncertainty, it arrives late on two clocks, and it may repeat your own estimate. This section argues the design and measures nothing.

How can a device that sees nothing learn what its neighbours intend? They can tell it. This book has no connected multi-agent recording, so what follows is a design argument.

**What a message removes, and what it leaves.** A message can remove *intent* ambiguity, the choice between futures that made several of them necessary. When the other agent declares its choice, one future is left. A message does not remove *state* uncertainty, because the sender’s position and velocity are estimates too. And it *adds* errors that the receiver cannot inspect.

Declared state is deployed: vehicle-to-everything (V2X) standards broadcast a vehicle’s own state in North America [275] and in Europe [74]. Declared intent is a newer and less universal layer, with a separate standard for sharing and coordinating maneuvers [274].

**Four costs.** 

- *Availability.* The receiver does not control whether its neighbours are equipped. Build the system that works with no messages, then let messages improve it.
- *Bandwidth.* The channel is shared, so what to send and how often is a primary design decision [120, 334].
- *Trust.* A declared intent can be stale, wrong or adversarial. Treat it as a sensor: give it a gate, a timeout and a covariance no tighter than its source declares.
- *Privacy.* Broadcasting a predicted path discloses where a platform is going to be, which is more than where it is (section 13.4).

**A received forecast is late twice.** Two clocks are running (fig. 9.9). The first is transport. A message is produced, queued, sent and decoded, so it describes an interval that began before it arrived. Only the portion of its horizon that has already elapsed at arrival is out of sequence. That portion goes to the methods of chapter 11. The remainder is still ahead of the receiver and is propagated to, not rewound to.

The second clock is the horizon itself. What is still ahead is $T$ minus the transport age minus the receiver’s own processing time. That subtraction means nothing unless the two platforms share a time base.

![A received forecast is late twice. The sender issues a forecast covering a horizon of duration T. The message spends a transport age in flight, and the receiver spends its own time processing it.](../img/09p_connectivity.svg)

**Figure 9.9.** A received forecast is late twice. The sender issues a forecast covering a horizon of duration $T$. The message spends a transport age in flight, and the receiver spends its own time processing it. What remains is the only part of the horizon still ahead of the receiver. The dashed verticals mark the issue instant and the end of the horizon. They are the same instants on both lanes only if the two platforms share a time base. An illustration: nothing in it is measured. Source: `book/figures/09p_connectivity.py`.

**And it may repeat your own estimate.** Connectivity brings the double counting of section 9.5 back in two more ways. Two platforms that track the same third agent broadcast forecasts computed from overlapping information, and fusing both as independent counts it twice. And a neighbour’s forecast conditioned partly on a message you sent is your own estimate returning under another name. The remedy is the same: account for the dependence or inflate for it, and never assume independence because a message travelled.

Cooperative forecasting is still experimental [337, 360], and no cooperative gain is quoted here.

**Needs.** Equipped neighbours, a shared time base, a link.  
**Emits.** Whatever the sender emits, plus its age.  
**Pays.** Airtime shared with every other platform, and $T$ shortened by transport and processing.  
**Fails when.** No neighbour is equipped, or the message is stale, wrong or your own estimate returned. It falls back to the system that works with no messages.

The case study that follows forecasts the platform’s own motion alone.

## References

[74] ETSI. ETSI EN 302 637-2 V1.4.1: Intelligent transport systems (ITS); vehicular communications; basic set of applications; part 2: Specification of cooperative awareness basic service. European Standard, European Telecommunications Standards Institute, 2019. URL <https://www.etsi.org/deliver/etsi_en/302600_302699/30263702/01.04.01_60/en_30263702v010401p.pdf>. V1.4.1 (2019-04). Accessed 2026-09-17.

[120] Yushan Han, Hui Zhang, Huifang Li, Yi Jin, Congyan Lang, and Yidong Li. Collaborative perception in autonomous driving: Methods, datasets, and challenges. *IEEE Intelligent Transportation Systems Magazine*, 15(6):131–151, 2023. doi: [10.1109/MITS.2023.3298534](https://doi.org/10.1109/MITS.2023.3298534). Open-access preprint: [arXiv:2301.06262](https://arxiv.org/abs/2301.06262).

[274] SAE International. SAE J3186_202303: Application protocol and requirements for maneuver sharing and coordinating service. SAE International standard, issued 23 March 2023, 2023. URL <https://www.sae.org/standards/content/j3186_202303/>. First edition. Accessed 2026-09-17.

[275] SAE International. SAE J2735_202409: V2X communications message set dictionary. SAE International standard, revised 16 September 2024, 2024. URL <https://www.sae.org/standards/j2735-v2x-communications-message-set-dictionary>. Supersedes the editions titled "Dedicated Short Range Communications (DSRC) Message Set Dictionary". Accessed 2026-09-17.

[334] Tsun-Hsuan Wang, Sivabalan Manivasagam, Ming Liang, Bin Yang, Wenyuan Zeng, and Raquel Urtasun. V2VNet: Vehicle-to-vehicle communication for joint perception and prediction. In *Computer Vision – ECCV 2020*, Lecture Notes in Computer Science, pages 605–621. Springer International Publishing, 2020. doi: [10.1007/978-3-030-58536-5_36](https://doi.org/10.1007/978-3-030-58536-5_36). Open-access preprint: [arXiv:2008.07519](https://arxiv.org/abs/2008.07519).

[337] Zehao Wang, Yuping Wang, Zhuoyuan Wu, Hengbo Ma, Zhaowei Li, Hang Qiu, and Jiachen Li. CMP: Cooperative motion prediction with multi-agent communication. *IEEE Robotics and Automation Letters*, 10(4):3876–3883, 2025. doi: [10.1109/LRA.2025.3546862](https://doi.org/10.1109/LRA.2025.3546862). Open-access preprint: [arXiv:2403.17916](https://arxiv.org/abs/2403.17916).

[360] Haibao Yu, Wenxian Yang, Hongzhi Ruan, Zhenwei Yang, Yingjuan Tang, Xu Gao, Xin Hao, Yifeng Shi, Yifeng Pan, Ning Sun, Juan Song, Jirui Yuan, Ping Luo, and Zaiqing Nie. V2X-Seq: A large-scale sequential dataset for vehicle-infrastructure cooperative perception and forecasting. In *2023 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 5486–5495, 2023. doi: [10.1109/CVPR52729.2023.00531](https://doi.org/10.1109/CVPR52729.2023.00531). Open-access preprint: [arXiv:2305.05938](https://arxiv.org/abs/2305.05938).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Shared Intent: What Connectivity Buys", Section 9.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/shared-intent/

```bibtex
@incollection{mohamed2026nvmt-9-7-shared-intent,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Shared Intent: What Connectivity Buys}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {382--383},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/shared-intent/}
}
```

## For AI agents

- What this is: Section 9.7 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/shared-intent/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/shared-intent/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
