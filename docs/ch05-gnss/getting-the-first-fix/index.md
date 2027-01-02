# 5.5 Getting the First Fix

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed pages 192 to 193.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/getting-the-first-fix/>

> **Key Idea**
>
> Time to first fix depends on what the receiver already knows. With no orbit data it must download them slowly from the satellites, taking minutes; with recent data, seconds. Phones skip the wait with assisted GNSS (A-GNSS), fetching the data over the network.

A receiver that has just been switched on does not report a position instantly. Before it can solve eq. (5.1) it has to find satellites in the sky and collect the data needed to use them, and how long that takes, the time to first fix, depends almost entirely on what the receiver already knows. This is a property of signal acquisition, not of the tracking loops, and it is the GNSS half of the cold-start problem section 6.5 inherits. Chapter 12 takes that problem up for the whole device, where the interval measured here is one of four distinct things the phrase “cold start” names.

To place a satellite, the receiver needs that satellite’s precise orbit, the ephemeris, and to know which satellites to look for at all it needs a coarse catalog of the whole constellation, the almanac, plus the current time. The ephemeris is broadcast inside the slow navigation message, and downloading a fresh copy from the signal itself takes on the order of tens of seconds per satellite. Whether the receiver has to wait for that download is what separates the three start modes; table 5.3 lays them out.

**Table 5.3.** Receiver start modes. The time to first fix is set by how much of the ephemeris, almanac, and time the receiver already holds, and therefore how much it must download from the slow navigation message before it can compute a position.

| Start mode | What it already knows | Must acquire | Typical time to first fix |
| --- | --- | --- | --- |
| Cold | Nothing usable | Almanac, then ephemeris, time | Minutes |
| Warm | Almanac, time, position | Fresh ephemeris | Tens of seconds |
| Hot | Recent ephemeris, time, position | Only reacquire the signals | A few seconds |

A cold receiver knows nothing usable. It has to search blindly for any satellite, then read the almanac to learn where the rest are, then download each ephemeris. That is the minutes-long fix people remember from early handheld units. A warm receiver still holds a recent almanac, the time, and a rough position, so it knows what to expect and only needs fresh ephemeris. A hot receiver has current ephemeris and only has to reacquire the signals, so it fixes in a second or a few.[153]

> **Field Note: Why a phone fixes in seconds, cold**
>
> A modern phone almost never does a true cold start: with A-GNSS it downloads the ephemeris and almanac, plus a rough position and time, over the cellular or Wi-Fi network in a fraction of a second.[323] The slow part of a cold start is that download, so the fix time collapses from minutes to seconds. That is why a phone stepping outside shows a plausible location at once: it only needs to see the sky.

## References

[153] Elliott D. Kaplan and Christopher J. Hegarty, editors. *Understanding GPS/GNSS: Principles and Applications*. Artech House, Boston, MA, 3rd edition, 2017. ISBN 978-1-63081-058-0.

[323] Frank van Diggelen. *A-GPS: Assisted GPS, GNSS, and SBAS*. Artech House, Norwood, MA, 2009. ISBN 978-1-59693-374-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Getting the First Fix", Section 5.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/getting-the-first-fix/

```bibtex
@incollection{mohamed2026nvmt-5-5-getting-the-first-fix,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Getting the First Fix}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {192--193},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/getting-the-first-fix/}
}
```

## For AI agents

- What this is: Section 5.5 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/getting-the-first-fix/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/getting-the-first-fix/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
