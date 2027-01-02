# 5.1 What GNSS Is, and Who Provides It

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed page 181.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/what-gnss-is-and-who-provides-it/>

> **Key Idea**
>
> GNSS is the umbrella; the Global Positioning System (GPS) is one of four global systems, plus two regional ones. A receiver turns signal time into distance and pools every constellation it hears; satellite count and spread shape fix quality.

GNSS stands for Global Navigation Satellite System. The name is the umbrella, and the Global Positioning System (GPS) is one system beneath it. This is the first thing to get straight, because “GPS” gets used loosely to mean any satellite positioning, the way “Kleenex” means any tissue. In a modern receiver, GPS is one of several constellations feeding a single solution.

The idea behind all of them is ranging from space. Each satellite broadcasts its own position and a very precise time. A receiver measures how long the signal took to arrive, multiplies that travel time by the speed of light to get a distance, and with distances to several satellites at once it solves for its own location. That is the entire principle. Everything else in this chapter is about why that distance measurement is harder than it sounds.

Four global systems broadcast today, each an independent constellation of a few dozen satellites in medium Earth orbit, run by a different operator, and each giving global coverage on its own: the United States’ GPS, Russia’s GLONASS, the European Union’s Galileo, and China’s BeiDou.[316] Two regional systems add coverage over their home skies, Japan’s Quasi-Zenith Satellite System (QZSS) and India’s NavIC (Navigation with Indian Constellation). Table 5.1 lays them out.

> **Definition: GNSS, GPS, constellation, provider**
>
> **GNSS** (Global Navigation Satellite System) is the umbrella term for any satellite positioning system with global reach. A **constellation** is one such system’s set of satellites, run by one **provider** (operator). GPS (United States), GLONASS (Russia), Galileo (European Union), and BeiDou (China) are the four global constellations. **GPS** is therefore one constellation, not a synonym for GNSS. A multi-constellation receiver uses satellites from several providers at once.

A receiver does not care which operator owns a satellite. It tracks every signal it can decode, from every constellation, and pools them into one position solution. This is the practical reason multi-constellation support matters. Where GPS alone might put six or eight satellites above a narrow slot of visible sky, a four-constellation receiver in the same spot can see thirty or more, and, as the rest of the chapter shows, it is the number of satellites and how they spread across the sky, not any one system, that decides whether a fix is trustworthy.

**Table 5.1.** The operational GNSS constellations and their civil signals. Satellite counts are nominal full-constellation sizes; the live count drifts as spacecraft are launched and retired. Sources: operator interface control documents and the Springer Handbook of GNSS.[316]

| System | Provider | Satellites | Civil signals | Coverage |
| --- | --- | :-: | --- | --- |
| GPS | United States | 24+ | L1 C/A, L2C, L5 | Global |
| GLONASS | Russia | 24 | L1OF, L2OF, L3OC | Global |
| Galileo | European Union | 24+ | E1, E5a, E5b, E6 | Global |
| BeiDou | China | 35 | B1I, B1C, B2a, B3 | Global |
| QZSS | Japan | 4 | L1, L5, L6 | Asia-Pacific |
| NavIC | India | 7 | L5, S-band | India |

> **Field Note: Every provider offers more than one service**
>
> Each system offers a free open service plus higher tiers. Galileo’s High Accuracy Service went live free in January 2023, making Galileo the first GNSS to broadcast free worldwide precise point positioning corrections, over E6-B and the internet. It targets about 20 cm horizontal at full service and now delivers decimeter level after a few minutes of convergence.[77] Phones use the open service; these tiers are satellite-borne cousins of the differential techniques in section 5.4.

## References

[77] European Union Agency for the Space Programme (EUSPA). Galileo high accuracy service (HAS). EUSPA / European GNSS Service Centre, service webpage, 2023. URL <https://www.euspa.europa.eu/galileo-has>.

[316] Peter J. G. Teunissen and Oliver Montenbruck, editors. *Springer Handbook of Global Navigation Satellite Systems*. Springer, Cham, Switzerland, 2017. ISBN 978-3-319-42926-7. doi: [10.1007/978-3-319-42928-1](https://doi.org/10.1007/978-3-319-42928-1).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "What GNSS Is, and Who Provides It", Section 5.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/what-gnss-is-and-who-provides-it/

```bibtex
@incollection{mohamed2026nvmt-5-1-what-gnss-is-and-who-provides-it,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{What GNSS Is, and Who Provides It}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {181},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/what-gnss-is-and-who-provides-it/}
}
```

## For AI agents

- What this is: Section 5.1 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/what-gnss-is-and-who-provides-it/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/what-gnss-is-and-who-provides-it/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
