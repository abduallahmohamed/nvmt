# Chapter 5. GNSS: The Signal from Space

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 180 to 209.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/>

How GNSS receivers turn satellite signals into a position, and when not to trust the answer. Covers pseudorange solving, coordinate frames, differential methods, multipath in city streets, phone receivers, and checking a fix before it reaches a tracker.

[PDF, 30 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch05-gnss.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

An inertial sensor tells you how a device is moving. It never tells you where it is. Integrate an accelerometer once and you have velocity plus a growing error; integrate again and position drifts without bound, the runaway section 1.5 put numbers on. That drift is an observability problem. An inertial sensor measures changes in motion, so position enters its equations only as a constant of integration, and no inertial measurement can reveal that constant or pull a wrong one back.

Breaking the spiral takes a sensor that measures position itself. Any such sensor works: ultra-wideband ranging to fixed anchors, a camera matched against a map, or wheel odometry snapped to a road network, and section 12.5 meets several more.[111] A Global Navigation Satellite System (GNSS) is the one this book uses and this chapter’s subject. A receiver reports an absolute position anywhere on the planet, in a coordinate system the whole world agrees on, and its error does not grow with time. Leave a device still for an hour and the inertial solution wanders away, while the GNSS solution stays put and jitters around the truth. The two sensors fail in opposite ways, which is the whole reason chapter 6 fuses them.

That is the good news. The reason this chapter exists is the bad news. The position a receiver hands you is not the clean truth its data sheet implies. A quoted “position accuracy: 2 m” is a fair-weather, open-sky figure. Move into a city, under a tree canopy, or beside a lake, and the same receiver can be wrong by tens of meters, and wrong in a biased way rather than a merely noisy one. Worse, it rarely tells you that it is wrong.

This chapter treats GNSS the way chapter 1 treated the IMU, as a sensor to understand before you trust it. We cover what the signal is and how a position falls out of it, what the hardware sets as the achievable floor, what real environments do to the signal, and why the resulting errors break the clean Gaussian assumption every downstream filter would like to make. The chapter closes with a first conditioning module that throws out the worst fixes before they reach a filter. Turning that conditioned signal into a fused track is the job of chapter 6, on outdoor tracking. Here we stay at the level of the signal itself.

## Sections

- [5.1 What GNSS Is, and Who Provides It](what-gnss-is-and-who-provides-it/index.md), p. 181
- [5.2 The Signal Itself](the-signal-itself/index.md), p. 182
- [5.3 The Hardware: Frequencies and Antennas](the-hardware/index.md), p. 189
- [5.4 Differential GNSS](differential-gnss/index.md), p. 190
- [5.5 Getting the First Fix](getting-the-first-fix/index.md), p. 192
- [5.6 The Environment Wrecks the Signal](the-environment-wrecks-the-signal/index.md), p. 194
- [5.7 Why GNSS Errors Are Not Gaussian](why-gnss-errors-are-not-gaussian/index.md), p. 201
- [5.8 Conditioning and Enhancing the GNSS Signal](conditioning-and-enhancing-the-gnss-signal/index.md), p. 204
- [5.9 Case Study: Conditioning Across Environments](case-study/index.md), p. 206
- [5.10 Takeaways](takeaways/index.md), p. 207

## References

[111] Paul D. Groves. Navigation using inertial sensors [Tutorial]. *IEEE Aerospace and Electronic Systems Magazine*, 30(2):42–69, 2015. doi: [10.1109/MAES.2014.130191](https://doi.org/10.1109/MAES.2014.130191).

[All 380 references of the book](../references/index.md)

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "GNSS: The Signal from Space", Chapter 5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/

```bibtex
@incollection{mohamed2026nvmt-gnss,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{GNSS: The Signal from Space}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {180--209},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/}
}
```

## For AI agents

- What this is: The opening page of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
