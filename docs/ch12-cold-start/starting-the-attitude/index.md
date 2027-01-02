# 12.3 Starting the Attitude: One Vector Short of an Orientation

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 12, Cold Start: The Art of the First Estimate. Printed pages 485 to 489.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/starting-the-attitude/>

> **Key Idea**
>
> Gravity fixes the vertical and leaves heading unobservable, not merely unknown. Gyrocompassing needs a better gyroscope than consumer parts, in-motion alignment needs speed, and the magnetometer earns trust only by passing a test at boot. Otherwise, declare the heading relative.

Section 4.4 already did the estimator-level work: seed the orientation analytically from the first clean sample with the two-vector solution of section 4.1.1, size $\boldsymbol{P}_0$ to match how much that seed is worth, and warm-start the gyroscope bias from stored calibration rather than from zero. None of that is repeated here. The question this chapter adds is the one a product has to answer before any of it runs: at power-on, which of those reference vectors may be believed at all?

Start with what a single reference direction buys. Recall the geometry from section 1.5: a rotation has three degrees of freedom, and measuring one known direction in body axes fixes two of them. At rest the accelerometer measures specific force, which points opposite gravity, so it identifies the vertical, and every orientation that puts the vertical where the accelerometer says it is remains admissible. Those orientations form a one-parameter family, a ring: take any admissible orientation and spin it about the local vertical by any angle and it is still admissible. That free angle is heading, and the important word is not *unknown* but *unobservable*. An unknown quantity that the measurements constrain gets better while you wait. This one does not. A device sitting perfectly still for an hour with only an accelerometer knows its heading exactly as badly at the end as at the start, because nothing in the measurement is a function of it (fig. 12.4).

The book’s own tracker makes the point better than an argument does. Its attitude initializer takes one accelerometer sample, sets the downward axis from it, and then, when no magnetic field is supplied, projects an arbitrary horizontal axis into the level plane and calls that north. The function is not being lazy. There is nothing else it can do, and every accelerometer-only initializer in every system ends up making the same arbitrary choice somewhere. What matters is whether the system then tells the truth about it, which means declaring the heading *relative* and sizing $\boldsymbol{P}_0$ so that the first real heading evidence can move it.

![Gravity pins two degrees of freedom and leaves heading free: a ring of equally valid orientations about the vertical, with a magnetic reference selecting one of them](../img/10_heading_dof.svg)

**Figure 12.4.** Gravity alone leaves one degree of freedom unresolved. A level accelerometer reading fixes the direction of the vertical and says nothing about rotation around it, so every orientation on the ring is equally consistent with the same measurement, and an accelerometer-only start may pick any of them. It must therefore declare its choice as relative rather than absolute. The second panel is the only thing that breaks the tie: a magnetic reference *selects* a member of the ring, which is a different operation from pinning a third axis, and whether that reference may be believed at the moment of boot is a calibration question rather than an estimation one (section 2.2.10). Illustration, not measurement: the geometry is drawn, and no cache stands behind it. Source: `book/figures/10_heading_dof.py`.

There are exactly two ways to make heading observable without a magnetometer, and it is worth knowing why neither is available to most of the systems this book is about.

The first is *gyrocompassing*, and it is a sensor-grade decision dressed as an algorithm. The Earth turns once per sidereal day, so a gyroscope fixed to the ground senses a constant rotation of about $15\,^\circ/\mathrm{h}$. Only the horizontal part of that vector points north, and at latitude $\varphi$ its magnitude is $\Omega \cos\varphi$, which at mid-latitudes is roughly $10.6\,^\circ/\mathrm{h}$ [110]. A gyroscope that could measure that vector’s direction could find north while standing perfectly still. The obstacle is arithmetic. A horizontal gyroscope bias $\varepsilon_g$, meaning the horizontal component of the bias vector $\boldsymbol{b}_g$ that eq. (12.5) later carries as a state, adds to the sensed rate and rotates the apparent north direction by

$$
\delta\psi \;\approx\; \arctan\!\frac{\varepsilon_g}{\Omega\cos\varphi}, \tag{12.3}
$$

so the heading error is set by the ratio of the part’s bias to a signal of about ten degrees per hour. Read table 1.3 with that ratio in hand and the answer stops being a matter of opinion. A consumer part, whose bias instability starts at ten degrees per hour, is being asked to resolve a signal smaller than its own drift, and eq. (12.3) returns tens of degrees of heading error. An industrial part at one degree per hour lands near five degrees, which is interesting but not yet a heading source. Only at the good end of tactical grade, a tenth of a degree per hour, does the error fall below a degree and gyrocompassing become the thing you would actually do; the two grade bands share their boundary, so the same arithmetic applies at either name. Nothing about the algorithm changes across those rows. The part does.

The second is *in-motion* or kinematic alignment, which takes heading from the direction of the velocity vector rather than from any rotation sensor. Once a platform moves in the direction it faces, and most vehicles do, a velocity estimate is a heading measurement. Its quality follows the same shape as eq. (12.3), with speed in the denominator: for a velocity uncertainty $\sigma_v$ per axis and a speed $\lVert\boldsymbol{v}\rVert$, the heading it implies is uncertain by roughly $\sigma_v / \lVert\boldsymbol{v}\rVert$ radians. A velocity uncertainty one tenth the size of the speed gives about six degrees, which is a usable start. A velocity uncertainty half the size of the speed gives close to thirty, which is not a heading, it is a rumour. That is the whole story of why a moving vehicle can align itself and a person standing at a bus stop cannot, and it is why practitioner documentation for systems that align in motion states a minimum speed [233] below which the mode simply refuses to run.

Which leaves the magnetometer, and with it an absolute heading, conditionally. The condition is not whether the sensor works. It is whether its calibration is valid at this moment, in this place, for this device, and a device that has just powered on is in the worst position to answer that. Its hard-iron state may date from another battery, another accessory or another building. Its surroundings are unknown, and section 1.6.6 was blunt about what indoor structural steel does to a field measurement. The magnetometer is the only cheap absolute heading reference available, and it is least trustworthy exactly at boot.

That tension is the real argument for keeping the online calibrators of chapter 2 running continuously, and it is stronger than the usual one. A calibrator that runs all the time is not only buying accuracy for the current session. It is buying the *next* cold start a calibration it can trust and a seed it can start from, so that the first orientation after power-on comes from parameters estimated in known conditions rather than from parameters fitted in whatever conditions the boot happens to occur in (section 2.2.12, section 2.3.6). Calibration state is one of the few things worth persisting across a power cycle, and a system that discards it is choosing to have a harder cold start every single time.

The decision itself should be made by a test rather than by hope. Section 2.2.10 gives truth-free checks that need no reference: is the measured field magnitude close to the magnitude the geomagnetic model predicts here, and is the angle between the field and gravity close to the predicted inclination? Run them on the first clean samples and treat the result as an admission test. If the field passes, seed an absolute heading and size $\boldsymbol{P}_0$ to the residual. If it fails, the honest outcome is a relative heading with a wide prior. It is never a confident wrong one. The whole failure mode of section 12.8 is manufactured in moments like this, where a system decides that a plausible-looking measurement must be good because it needs a heading.

One dependency is worth naming here and resolving elsewhere. A magnetometer measures the direction of the magnetic field, so what it delivers is magnetic heading, and converting that to true heading needs the local declination, which comes from a geomagnetic model indexed by position. At the exact moment the system most wants a heading, it may not yet have a position. That sounds like a deadlock and it is not, because declination varies slowly enough over the ground that only a coarse position is needed to look it up. Section 12.2 settles how coarse, which is a satisfying place for it to land: the weakest tier on the ladder pays for the strongest heading reference. The mechanics of declination and of the geomagnetic model itself are already built and are not repeated here (section 1.6.3, section 2.2.11).

Whichever way the admission test goes, say so downstream. A wide covariance is not the same statement as a missing reference, so carry an explicit flag in the same shape as the health flag of section 3.7: heading absolute, heading relative, heading unknown. The flag is cheaper to consume than a covariance and survives every interface boundary between the filter and the screen. Do not invent a second vocabulary for it; the one the conditioning chapter already established is the one the rest of the system speaks.

> **Field Note: Say north is unknown, do not pretend it is not**
>
> A declared relative heading costs almost nothing. A map display can rotate with the user instead of the world, a route follower can wait rather than issue a turn, and a step-based tracker can count distance without committing to a direction. None of that is possible from a heading and a covariance alone: by the time a wide covariance reaches a product, it is usually being ignored.

There is one more case, and the book signposts it rather than builds it. Everything above assumes the heading belief is a single hump: one best guess and a spread around it. Sometimes it genuinely is not. Two magnetic environments may be equally consistent with the measurement, a corridor may admit two opposite directions of travel, and the classic case in this book’s domain is a device that is either pointing the way its user walks or exactly the opposite way. The right object there is a weighted bank of hypotheses, a Gaussian sum, carried until evidence collapses it, and the wrong object is a single Gaussian fitted over the top: its mean sits between the modes, at the one heading no hypothesis actually supports (fig. 12.5). The bank machinery is not new to the book, since section 7.3.2 already runs a bank of models with weights and mixing, and a heading initializer is that idea applied to one state at one moment. It is named here so a reader meeting a genuinely multimodal heading recognizes it, and it is not built here.

![Heading belief as a weighted bank of hypotheses at boot and after evidence arrives, with a single-Gaussian moment match drawn over the multimodal belief in both](../img/10_heading_gsf.svg)

**Figure 12.5.** When the heading evidence is genuinely multimodal, a single Gaussian is the wrong object, and the overlay is the argument rather than the decoration. (a) At boot, two hypotheses at fifty-five and forty-five per cent: the moment-matched single Gaussian sits between them, at a heading *no* hypothesis supports, which is the failure mode in one picture. (b) After evidence, the bank collapses to ninety-three and seven per cent, and the single Gaussian is still the wrong object, because the seven per cent left behind more than doubles its width against the surviving hypothesis. That second panel is the one worth dwelling on: collapsing a bank does not make a unimodal summary honest, it only makes it less dishonest. Carrying the weighted bank until the evidence resolves it is the principled answer, and this book signposts it rather than building it. Analytic: the mixture parameters are stipulated and the curves evaluated, so nothing here is measured. Source: `book/figures/10_heading_gsf.py`.

Why spend a whole section on one angle? Because heading is the initial error that grows. A position error is a constant offset until something corrects it, and something usually does. A heading error is a rotation applied to everything the system computes from then on, so dead reckoning a distance $d$ through a heading error $\delta\psi$ puts the endpoint

$$
\lVert \boldsymbol{e} \rVert \;=\; 2 d \sin\frac{\delta\psi}{2} \;\approx\; d\,\delta\psi \tag{12.4}
$$

away from where it should be. Ten degrees of heading error over a hundred metres of walking is about seventeen metres of position error, produced by a state nobody measured and no fix contradicts. Half a turn of heading error puts the endpoint twice the travelled distance away, on the far side of where the walk began, which is the shape of the most distinctive failure in this book’s domain (section 12.8). It is also why the tier language of section 12.2 has to carry a heading qualifier: a system that knows its position to street level and its heading not at all will not stay at street level for long.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[233] NovAtel, part of Hexagon. System start-up and alignment techniques. OEM7 documentation, SPAN Operation, 2026. URL <https://docs.novatel.com/OEM7/Content/SPAN_Operation/Startup_Alignment_Techniques.htm>. Undated living documentation; accessed 2026-08-22.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Starting the Attitude: One Vector Short of an Orientation", Section 12.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/starting-the-attitude/

```bibtex
@incollection{mohamed2026nvmt-12-3-starting-the-attitude,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Starting the Attitude: One Vector Short of an Orientation}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {485--489},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/starting-the-attitude/}
}
```

## For AI agents

- What this is: Section 12.3 of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/starting-the-attitude/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/starting-the-attitude/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
