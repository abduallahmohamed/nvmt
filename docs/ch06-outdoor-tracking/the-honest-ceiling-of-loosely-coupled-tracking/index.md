# 6.10 The Honest Ceiling of Loosely-Coupled Tracking

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed page 244.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-honest-ceiling-of-loosely-coupled-tracking/>

> **Key Idea**
>
> Three limits are built into this tracker, not tuning problems: satellite outages let the inertial drift run, the satellite error is heavy-tailed rather than Gaussian, and a loose filter needs four satellites. Later chapters push each of them back; none removes them all.

The tracker built in this chapter works, and it is worth stating plainly where it stops working, because that boundary is the reason the book continues. Three limits are structural, not tuning problems, and no amount of care with the parts already in hand removes them.

The first is the satellite outage. When the fixes stop, under a bridge, in a tunnel, in the shadow of a building, the tracker has nothing to arrest the inertial drift and coasts on the preintegrated motion alone, and the position error grows as time squared exactly as section 6.1 warned. The preintegration of section 6.3 makes the coasting efficient and correctable, but it does not make it drift-free; a consumer-grade inertial sensor coasting through a long outage still walks away, and the only real fixes are outside this chapter, tighter coupling to use partial satellite visibility, or an additional constraint like a zero-velocity update when the platform is known to be still [88, 300]. The second limit is the shape of the satellite error itself. The measurement model eq. (6.4) treats the fix noise as Gaussian, and it is not: in the environments where tracking is hardest, the urban canyon and the tree canopy, the error is heavy-tailed, and at a given spot multipath biases it (section 5.7), and a Gaussian filter fed a biased, heavy-tailed measurement believes it more than it should. The Mahalanobis gate of section 6.7 catches the gross outliers, but it cannot fix a fix that is wrong by a plausible-looking few meters in a consistent direction. The third limit is the architecture. A loosely-coupled filter needs a computed fix, which needs four satellites, so the moment visibility drops below four it gets nothing at all, while a tightly-coupled filter would still use the two or three it can see. That floor belongs to the receiver’s snapshot solution rather than to a filter that carries its own clock, and section 10.3 makes the argument in full. The accuracy gain measured from coupling tightly, largest exactly where the sky is degraded, is section 10.1’s subject [78]. The loose architecture is the simple one, and simplicity is exactly what caps it.

So the honest summary is that this chapter reached the grounding, not the destination. The signals going into the tracker are calibrated (chapter 2), conditioned (chapter 3), and temperature-compensated (chapter 4); the motion model is preintegrated; the metrics are honest. And it is still not enough for the hard environments, because the outage, the non-Gaussian error, and the loose architecture set a ceiling that better signal processing cannot lift. Lifting it is the subject of what comes next. Better motion models come first, because they decide how slowly the estimate walks away while nothing is correcting it: chapter 7 replaces this chapter’s double-integrated inertial assumption with a named, hand-written model of how the platform actually moves, and chapter 8 fits the parts of real motion nobody wrote down. Chapter 10 then changes the architecture itself, using raw satellite observables through outages and partial visibility. Chapter 12 takes apart the cold start this chapter only named, including the case where the satellites are unavailable while it happens. Each exists because this one was honest about where it stops.

> **Warning: A clean track today is not a clean track downtown**
>
> An open-sky benchmark can look excellent and say almost nothing about the urban canyon where the tracker will be used: it does not exercise the outage, the multipath-biased fix, or the drop below four satellites. Report the environment with the number, evolve the benchmark into the hard cases, and treat a good open-sky result as the floor of the problem, not the solution to it.

## References

[78] Gianluca Falco, Marco Pini, and Gianluca Marucco. Loose and tight GNSS/INS integrations: Comparison of performance assessed in real urban scenarios. *Sensors*, 17(2):255, 2017. doi: [10.3390/s17020255](https://doi.org/10.3390/s17020255).

[88] Eric Foxlin. Pedestrian tracking with shoe-mounted inertial sensors. *IEEE Computer Graphics and Applications*, 25(6):38–46, 2005. doi: [10.1109/MCG.2005.140](https://doi.org/10.1109/MCG.2005.140).

[300] Isaac Skog, Peter Händel, John-Olof Nilsson, and Jouni Rantakokko. Zero-velocity detection—an algorithm evaluation. *IEEE Transactions on Biomedical Engineering*, 57(11):2657–2666, 2010. doi: [10.1109/TBME.2010.2060723](https://doi.org/10.1109/TBME.2010.2060723).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Honest Ceiling of Loosely-Coupled Tracking", Section 6.10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-honest-ceiling-of-loosely-coupled-tracking/

```bibtex
@incollection{mohamed2026nvmt-6-10-the-honest-ceiling-of-loosely-coupled-tracking,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Honest Ceiling of Loosely-Coupled Tracking}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {244},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-honest-ceiling-of-loosely-coupled-tracking/}
}
```

## For AI agents

- What this is: Section 6.10 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-honest-ceiling-of-loosely-coupled-tracking/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/the-honest-ceiling-of-loosely-coupled-tracking/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
