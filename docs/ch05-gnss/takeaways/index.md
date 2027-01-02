# 5.10 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed pages 207 to 209.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/takeaways/>

GNSS is a sensor that gives an absolute position, the thing an inertial sensor never can, and this chapter treated it as a sensor to understand before trusting.

- **GNSS is ranging from space, and GPS is one of several systems.** A receiver measures its distance to satellites whose positions it knows and solves for its own. A modern receiver pools four global constellations, and the number and spread of satellites in view, not any single system, decides whether a fix is good.
- **The raw observable is a pseudorange, and the answer lives in a global frame.** A pseudorange is a distance corrupted by the receiver’s own clock, which is why a fix needs four satellites, not three. Solving them is a short Gauss-Newton iteration, and with exactly four satellites the equations can have two roots, one of which only plausibility or a fifth satellite rejects. The position is born in ECEF, is read out as geodetic latitude, longitude, and height on the WGS84 ellipsoid, and only later drops into the local NED frame the IMU uses. Height above the ellipsoid is not height above sea level.
- **Hardware sets the floor.** A second civil frequency removes the ionospheric error instead of modeling it and resists multipath, and the antenna, its polarization, ground plane, and placement, is half the receiver.
- **Differential correction cancels the shared error, within limits.** A base station’s correction removes the errors it shares with a nearby rover, but the benefit decorrelates with baseline distance, not optical line of sight, and needs a link to carry it. SBAS, RTK, and PPP are the family.
- **The environment biases the signal, it does not just add noise.** NLOS reception adds a one-signed range bias, and multipath alongside a direct signal adds a geometry-driven error of either sign, both worst in the urban canyon, which also starves the geometry. In a canyon the two sides of a street are not equivalent: each sidewalk sees a different half of the sky and a different set of reflections, so the error is largest across the street and depends on where you stand. This is the single most important fact in the chapter.
- **Weather and self-heating are mostly overrated.** Rain does not attenuate the L-band signal; the real atmospheric error is the tropospheric delay, whose variable water-vapor part weather nudges by decimeters. A device’s own heat is a genuine but second-order effect: it detunes the antenna and lifts the receiver noise floor a little, while the bigger heat-driven degradation on a phone is duty cycling, a power decision, not the warmth itself.
- **So the errors are not Gaussian, and low visibility is a geometry failure.** In open sky the residual is near-Gaussian and the classical filter is fine; in harsh environments the range error is skewed toward longer ranges and multimodal, and the position inherits the heavy tail but not a consistent sign. Too few satellites means a high DOP. Below five satellites the receiver cannot detect its own outliers, and below six it cannot exclude one, so a bare four-satellite fix is unmonitored rather than merely imprecise.
- **Condition the signal before you fuse it.** The chapter’s shipped module masks and weights by signal quality, gates on geometry, rejects outliers by their residuals, and fits robustly, emitting a cleaned fix and a quality flag. It is a first version, and it cannot invent a fix the geometry never allowed.
- **The first fix costs time.** Time to first fix is set by what the receiver remembers, cold, warm, or hot, and assisted GNSS collapses it by delivering the ephemeris over the network instead of the slow signal.

Section 5.9 put that chain to work end to end, running the conditioning module from open sky to a deep urban canyon. Its retained fixes have lower P50 and P90 than the full raw population, but selection contributes to that comparison and the open-sky maximum worsens. The synthetic canyon retains only $9\%$ of epochs. A useful assessment must report both the error of retained fixes and how much evidence was rejected.

Chapter 6 takes a GNSS fix and its quality flag and fuses them with the inertial sensors of the earlier chapters, loosely coupled, to carry a track through the gaps GNSS cannot cover on its own. It also confronts the cost this chapter deferred: moving a fix between the global geodetic frame and the local NED frame (section 6.4), and the precision that conversion can quietly lose.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 5.10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/takeaways/

```bibtex
@incollection{mohamed2026nvmt-5-10-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {207--209},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/takeaways/}
}
```

## For AI agents

- What this is: Section 5.10 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
