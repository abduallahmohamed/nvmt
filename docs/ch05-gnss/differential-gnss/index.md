# 5.4 Differential GNSS

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed pages 190 to 191.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/differential-gnss/>

> **Key Idea**
>
> Nearby receivers share most errors. A base on a known point measures the shared part and broadcasts it for a rover to subtract. It works while the two stay close and the link holds; it cannot remove local multipath.

Everything so far describes a receiver working alone, computing its position from what it can hear. That is autonomous positioning, and it tops out at a few meters. There is a way to do far better, and the trick is to stop working alone.

## 5.4.1 The idea: cancel the shared error

Two receivers standing near each other see almost the same errors. The satellite-clock and ephemeris errors are identical, because they are properties of the satellite, not the receiver. The ionospheric and tropospheric delays are nearly identical, because the two signals took nearly the same path through the atmosphere. Only multipath and receiver noise differ, because those are local to each antenna.

Differential GNSS turns that shared error into a correction. Put one receiver, the base or reference station, at a position you have surveyed and therefore already know. It compares its measured pseudoranges against the ranges it knows are true, and the difference is the common error in its neighborhood. It broadcasts that difference, and a nearby rover subtracts it, cancelling the shared part of its own error and keeping only the local part.[110] Figure 5.3 shows the arrangement.

![A surveyed base station broadcasts its measured common-mode error to a nearby rover, which subtracts it; the correction weakens as the baseline between them grows](../img/05_differential.svg)

**Figure 5.3.** Differential GNSS. A base station on a known point measures the error shared across its neighborhood and broadcasts it; a nearby rover subtracts that correction. The benefit fades as the baseline grows, because the atmosphere the two receivers see slowly stops matching. Source: `book/figures/05_differential.py`.

## 5.4.2 The limits: baseline and the correction link

Two limits decide whether it helps. The first is the baseline, the distance between base and rover. The errors are shared only because the two receivers sit close together. As they separate, the slice of atmosphere each one looks through decorrelates, and the correction stops matching the rover’s actual error. Local-area differential GNSS holds meter-level accuracy within tens of kilometers of the base and degrades past about a hundred.[110] It is worth being blunt about the mechanism, because it is often described loosely as a line-of-sight limit. The limit is not optical. It is the spatial decorrelation of the atmospheric error with distance, plus the practical reach of whatever link carries the corrections.

The second limit is that link. The rover has to actually receive the corrections, over radio, cellular, or a satellite broadcast, and receive them fresh enough that they still describe the current atmosphere.

## 5.4.3 The family: SBAS, RTK, and PPP

Differential correction comes in a family, and it is worth placing the members even though this book never builds them: section 10.8 carries the carrier-phase side as far as it goes here, naming the integer-ambiguity machinery that real-time kinematic (RTK) positioning rests on without developing it. Satellite-based augmentation systems (SBAS) such as the ones operating over North America, Europe, and Japan broadcast wide-area corrections from geostationary satellites, for free, reaching meter to sub-meter accuracy. A phone uses them quietly, with no setup. RTK positioning uses the carrier phase rather than the code and reaches one to two centimeters, but it needs a base within roughly ten to twenty kilometers and a live link. Precise point positioning (PPP) uses global correction streams with no local base at all, at the cost of tens of minutes to converge.[316]

> **Field Note: When the correction is worth it**
>
> Correct when the shared terms, atmosphere and satellite, dominate your error and a link can carry the correction. In open sky SBAS is free and automatic: take it. RTK earns its cost when you need centimeters and can stay near a base. In an urban canyon the dominant error is local, multipath and non-line-of-sight reception, which no correction removes; a good multi-constellation, dual-frequency receiver and section 5.8 do more.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[316] Peter J. G. Teunissen and Oliver Montenbruck, editors. *Springer Handbook of Global Navigation Satellite Systems*. Springer, Cham, Switzerland, 2017. ISBN 978-3-319-42926-7. doi: [10.1007/978-3-319-42928-1](https://doi.org/10.1007/978-3-319-42928-1).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Differential GNSS", Section 5.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/differential-gnss/

```bibtex
@incollection{mohamed2026nvmt-5-4-differential-gnss,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Differential GNSS}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {190--191},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/differential-gnss/}
}
```

## For AI agents

- What this is: Section 5.4 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/differential-gnss/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/differential-gnss/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
