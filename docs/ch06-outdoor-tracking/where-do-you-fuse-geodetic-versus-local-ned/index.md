# 6.4 Where Do You Fuse? Geodetic versus Local NED

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 220 to 222.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/where-do-you-fuse-geodetic-versus-local-ned/>

> **Key Idea**
>
> The filter can fuse in an Earth-centered frame or in a flat local frame pinned near the start. The local frame is not lossy if coordinates are kept in double precision; it does need a new pin as the track travels far, because the Earth curves.

The state of eq. (6.1) put position in a local navigation frame, and glossed over a real design decision hiding in that choice. A satellite receiver reports position as geodetic coordinates, latitude, longitude, and height on the reference ellipsoid (chapter 5). The filter has to run its arithmetic somewhere, and there are two defensible choices. It can fuse directly in an Earth-centered frame, keeping position as geodetic or Earth-centered Cartesian coordinates throughout. Or it can *anchor* a local tangent frame at a nearby reference point, strip each incoming fix into local North-East-Down coordinates relative to that anchor (section 1.2), run the whole filter in that flat local frame, and reconstruct a geodetic position for output only when it is needed. The frame definitions themselves, the ellipsoid, the Earth-centered frame, and the conversions between them, belong to chapter 5 and are not redefined here; what belongs here is which frame to fuse in and what each choice costs.

The local-frame choice is the natural partner of the error-state filter, because the strapdown process model eq. (6.3) is written in a locally-level navigation frame and the small-angle error state eq. (6.2) lives most comfortably in local Cartesian meters. It is also the choice most low-cost trackers make. Its cost is the round trip: each output requires converting local North-East-Down back through the Earth-centered frame to geodetic, and that reconstruction is where precision quietly leaks. Two mechanisms deserve to be understood separately, because one of them is an avoidable engineering mistake and only the other is a genuine limit.

**The storage pitfall, and it is the common one.** Latitude and longitude in degrees are large numbers that a position needs to resolve to the meter or better. One degree of latitude is about $111\,\mathrm{km}$, so resolving a meter means keeping roughly eight significant figures, and resolving a centimeter means ten. A single-precision float carries about seven significant decimal digits, which means storing a geodetic coordinate in single precision quantizes position at the decimeter-to-meter level before any filtering happens, a floor of about two tenths of a meter at a typical latitude and up to a little under a meter near the far meridian, flat regardless of how far the track has run because it is a property of the number, not the geometry. This is not a geodesy problem; it is a data-type problem, and it is by far the most common way a real tracker silently loses precision. The fix is to keep geodetic coordinates, and the anchor point, in double precision, where the same worst case is nanometers, and to do the local-frame arithmetic in the small numbers the tangent frame provides. Doing the round trip in double precision costs sub-millimeter accuracy, which is to say the local-frame choice is *not* inherently lossy. Get the data types right and this mechanism vanishes.

**The curvature limit, which is real.** A local tangent frame is flat, and the Earth is not, so a tangent frame anchored at one point drifts away from the true vertical as you travel from the anchor. The error is second order in the ratio of distance traveled to the Earth’s radius, so it stays small close to the anchor, below even the single-precision floor out to roughly $1.6\,\mathrm{km}$, but it grows with distance: it overtakes that floor there, becomes a real bias over tens of kilometers, and climbs to hundreds of meters at a hundred kilometers. On the same scale the transport-rate and Earth-rotation terms the basic process model dropped (section 6.2) also become significant. The remedy is to re-anchor: when the track has traveled far enough from its tangent point that the curvature error exceeds the accuracy you need, drop a new anchor at the current position and continue. This is bookkeeping, not approximation error, as long as it is done. A global, long-range system avoids re-anchoring altogether, either by working in an Earth-centered frame throughout or by carrying a local-level frame along with the vehicle, and [110] develops both; a basic outdoor tracker over local distances is well served by an anchored tangent frame that re-anchors when it must. Figure 6.4 puts the two pipelines side by side and, more usefully, plots the two error mechanisms against distance from the anchor, where they are easy to tell apart: the precision floor is flat and the curvature term rises. A flat error curve and a rising one call for different fixes, which is the whole reason to separate them.

**How an airliner carries its frame across an ocean.** A long-haul airliner shows the continuous form of that re-anchoring. It navigates on a navigation-grade inertial navigation system (table 1.3) built from ring-laser gyroscopes, a grade specified to drift less than 1.5 km horizontally in its first unaided hour [111]. It does not fuse in one tangent frame pinned at the departure gate. The North-East-Down frame over Paris points its axes in different directions than the one over New York, so the mechanization carries a local-level frame along with the aircraft, turning it at the transport rate, ground velocity over the Earth’s radius of curvature. That rotation is exact bookkeeping, not drift. North and east are undefined at the poles, so a system that must fly polar routes uses an Earth-centered frame or a wander-azimuth frame, whose level axes sit off north by an angle that evolves with position [111]. Satellite fixes then change which state is hard. Each fix pulls the position covariance back to about the fix’s own accuracy, so after the first fix position error is bounded, not growing. Heading is the state that stays weak: a position or velocity fix sees a heading error only through the velocity error it causes under horizontal acceleration, so heading is calibrated only when the aircraft maneuvers [111]. On the ground, before takeoff, a gyroscope of this grade can find north from the Earth’s rotation, which consumer parts cannot (section 12.3). The same split between a pinned position and a weak heading is the subject of section 6.2.1, and a pedestrian filter meets it in section 6.5.

> **Warning: A global position reconstructed from a local frame can lie**
>
> Reconstructing latitude and longitude from a local state hides two traps. Single-precision storage of the geodetic coordinates or the anchor quantizes the output at the decimeter level, invisible until the track snaps to a grid on a map. A tangent frame never re-anchored drifts as the track leaves it, with no error flag. Keep geodetic coordinates and the anchor in double precision, and re-anchor on a distance threshold.

![Two fusion-frame pipelines side by side, and reconstruction error versus distance from the tangent-frame anchor: single-precision storage has a nearly flat floor of about 0.2 metres in this sweep, double-precision round-trip error is negligible, and tangent-curvature error rises with distance. These are coordinate-representation errors, not sensor accuracy.](../img/06_frames_precision.svg)

**Figure 6.4.** Where the precision goes. Left: fusing in an Earth-centered frame versus anchoring a local tangent frame and reconstructing geodetic output. Right: reconstruction error against distance from the anchor. In this sweep, single-precision storage produces a nearly flat decimetre-scale floor of about $0.2$ m, a coordinate-representation artifact rather than sensor error. Double-precision round-trip error is negligible; the separate tangent-curvature error rises with distance, becoming significant over tens of kilometers. Source: `book/figures/06_frames_precision.py`.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[111] Paul D. Groves. Navigation using inertial sensors [Tutorial]. *IEEE Aerospace and Electronic Systems Magazine*, 30(2):42–69, 2015. doi: [10.1109/MAES.2014.130191](https://doi.org/10.1109/MAES.2014.130191).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Where Do You Fuse? Geodetic versus Local NED", Section 6.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/where-do-you-fuse-geodetic-versus-local-ned/

```bibtex
@incollection{mohamed2026nvmt-6-4-where-do-you-fuse-geodetic-versus-local-ned,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Where Do You Fuse? Geodetic versus Local NED}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {220--222},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/where-do-you-fuse-geodetic-versus-local-ned/}
}
```

## For AI agents

- What this is: Section 6.4 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/where-do-you-fuse-geodetic-versus-local-ned/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/where-do-you-fuse-geodetic-versus-local-ned/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
