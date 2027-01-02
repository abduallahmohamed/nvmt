# 12.7 The Pedestrian Case: Standing Still Is the Hard Start

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 12, Cold Start: The Art of the First Estimate. Printed page 508.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/the-pedestrian-case/>

> **Key Idea**
>
> A phone switched on while its owner stands still indoors defeats both magnetometer-free heading sources and corrupts the magnetometer at once. Buy position from outside, reuse the last session’s calibration, declare heading relative, and wait for walking to supply a direction of travel.

Every method in this chapter has now been described in general terms. It is worth spending a short section on the one case this book cares about most, because it is the case where several of those methods fail at the same time, for reasons that are not coincidental.

Picture the start honestly. A phone or a wearable powers on in a pocket or a bag, indoors, while its owner stands still. Nothing about that description is unusual, and every clause of it is hostile. The satellite receiver is beginning its own acquisition against attenuated signals, so the first fix is late and the first few are poor. The magnetic environment is a building. The device is not moving. And nobody knows how it is oriented relative to the person carrying it.

The knot at the centre is a heading knot, and it is tight. Section 12.3 named two ways to get an absolute heading without a magnetometer. A standing pedestrian defeats both, and defeats them independently. Gyrocompassing is unavailable because of the part: a wearable or a phone carries a consumer-grade gyroscope, and eq. (12.3) showed what that does to the sensed Earth rate. Kinematic alignment is unavailable because of the motion, or rather its absence: there is no velocity vector to take a direction from, and at the speeds a person reaches in the first seconds after standing up, the direction of a noisy velocity is not a heading. So the pedestrian cold start leans entirely on the magnetometer, indoors, at the moment section 1.6.6 says a magnetometer is least worth believing. That is not bad luck. Standing still indoors is simultaneously the state that removes the motion-based heading sources and the state that corrupts the field-based one.

Both halves of that knot are measurable on this book’s own pedestrian corpus, and the measurement is sharper than the argument. The chapter’s sweep runs two records, one per subject. On each, the tracker’s accelerometer-only initializer, which does not consult the magnetometer, seeds a heading. On one record that seed can be checked, and it is $70.4$ degrees out, which is nothing but how that walker happened to be holding the device. On the other it cannot be checked at all, because the sensor was turned fast between the seed and the walk. The alignment that would correct it is not available when it is wanted, either: the first course over ground above half a metre per second, the floor this sweep sets for in-motion alignment, comes from walking only $45.4$ and $118.8$ seconds into the records. Those two findings are one fact seen from both ends. The heading is arbitrary until the person walks, and the only measurement that could reveal *how* arbitrary is the course over ground, which is exactly what the seed error above is measured against. It does not arrive until the walk does. One checked seed on one record is a demonstration rather than a population, but nothing in the mechanism depends on the sample size.

There is a second unknown that the other sections did not need to raise. Even a perfect device heading is not a travel heading, because the rotation between the device and the person is unknown at power-on and changes when they move the device. A phone in a swinging hand, a phone held flat and read, a phone in a trouser pocket and a wearable on a wrist are four different rigid relationships, and the step-based models that consume a heading (section 7.2.7) assume one of them. Recognizing which one is in force is a classification problem that this book names as a dependency and does not build [309], exactly as section 7.3 does. What a cold start can honestly do is start from a population-typical step model as a prior with a covariance wide enough to cover the population it came from, and let the first tens of steps sharpen it [123, 157]. The failure to avoid is the familiar one: adopting the population’s median parameters as though they were this person’s.

The boot window does not rescue this either, and it is worth seeing why not, because the reason is the chapter’s spine again in different clothes. A window of still data is an excellent window: it observes the gyroscope biases beautifully and it levels the device precisely. It observes heading not at all. A boot window solved over stillness and handed forward without inspection is precisely the manufactured-certainty case of section 12.4, and the pedestrian start is where a product is most likely to walk into it.

So what does work. Position comes from outside, through the interface of section 12.5.2, at whatever tier the available sources reach, which indoors is usually the coarser end of the ladder. The calibration and the last-known-good state come from the previous session rather than from this one (section 12.6), which is the cheapest advantage available and the one most often left on the table. And the heading is declared relative, with the flag of section 12.3, until the person walks far enough for the direction of travel to be a measurement. The honest summary of the pedestrian cold start is that you buy position from outside and you wait for motion to buy a direction of travel. That is still not the heading of a hand-held device, which walking alone did not find (section 6.5). Every product decision in this modality follows from accepting that rather than working around it.

## References

[123] Robert Harle. A survey of indoor inertial positioning systems for pedestrians. *IEEE Communications Surveys & Tutorials*, 15(3):1281–1293, 2013. doi: [10.1109/SURV.2012.121912.00075](https://doi.org/10.1109/SURV.2012.121912.00075).

[157] Itzik Klein. Pedestrian inertial navigation: An overview of model and data-driven approaches. *Results in Engineering*, 25:104077, 2025. doi: [10.1016/j.rineng.2025.104077](https://doi.org/10.1016/j.rineng.2025.104077). Preprint [arXiv:2407.21676](https://arxiv.org/abs/2407.21676).

[309] Melania Susi, Valérie Renaudin, and Gérard Lachapelle. Motion mode recognition and step detection algorithms for mobile phone users. *Sensors*, 13(2):1539–1562, 2013. doi: [10.3390/s130201539](https://doi.org/10.3390/s130201539).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Pedestrian Case: Standing Still Is the Hard Start", Section 12.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/the-pedestrian-case/

```bibtex
@incollection{mohamed2026nvmt-12-7-the-pedestrian-case,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Pedestrian Case: Standing Still Is the Hard Start}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {508},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/the-pedestrian-case/}
}
```

## For AI agents

- What this is: Section 12.7 of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/the-pedestrian-case/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/the-pedestrian-case/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
