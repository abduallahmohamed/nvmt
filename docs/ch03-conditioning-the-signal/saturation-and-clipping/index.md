# 3.5 Saturation and Clipping: Detection and Partial Reconstruction

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 3, Conditioning the Signal. Printed pages 126 to 130.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/saturation-and-clipping/>

> **Key Idea**
>
> A saturated sensor pins at its limit and quietly loses the area above it, a one-sided error that integration never washes out. Always detect the rail; reconstruct only short, smooth gaps; never throw the railed samples away.

When motion drives a sensor past its measurement range, the output stops tracking the input and pins at the rail. A hard footstrike saturates a low-range accelerometer; a fast spin saturates a low-range gyroscope; a magnetometer saturates near a strong field. The clipped samples are not merely noisy. They are systematically too small, flat-topped at the full-scale value, and because integration accumulates that deficit, a clipped stretch biases everything downstream that integrates the signal. Saturation is the one corruption that looks calm, a smooth flat line, while doing real damage.

## 3.5.1 What the rail destroys

The damage is not the flat top itself; it is the area missing under it. An accelerometer reports specific force, and the quantities a tracker builds from it, velocity and position, are its integrals, so what a clipped stretch removes is the integral of the excursion the rail cut off. Clip a peak that would have reached $a_\mathrm{peak}$ down to the rail $a_{\mathrm{FS}}$ for a duration $\Delta t$, and the recorded signal is short by roughly $(a_\mathrm{peak} - a_{\mathrm{FS}})\,\Delta t$ in velocity. That deficit never washes out, because it is a one-sided error: the rail can only ever cut a peak down, never build one up, so every clipped sample errs in the same direction and no downstream average cancels it. Two things set how bad it is, and they are the two knobs the experiments below sweep: how far the true peak overshot the rail, and how long the signal stayed pinned. A tall but brief clip loses a little; a deep, long one loses a lot.

Figure 3.6 makes this concrete on a controlled, documented-synthetic experiment, where the over-range is injected onto a real inertial trace so the true peak is known. As the event is made larger, so that the fixed rail sits at $90\%$ and then down to $30\%$ of its peak, the velocity a downstream integrator accumulates over the event drifts steadily further from truth, monotonically in the clip depth. For a representative brief over-range of about $50\,\mathrm{ms}$, the recorded velocity comes up short by roughly $0.37\,\mathrm{m/s}$, and because nothing at the signal level supplies the missing area, that deficit is permanent.

![A controlled, documented-synthetic over-range injected onto a real inertial trace so the true peak is known. Left: the velocity a downstream integrator loses grows monotonically as the event grows past a fixed rail.](../img/04_clip_experiments.svg)

**Figure 3.6.** A controlled, documented-synthetic over-range injected onto a real inertial trace so the true peak is known. Left: the velocity a downstream integrator loses grows monotonically as the event grows past a fixed rail. Centre: the reconstruction residual grows with the saturated-gap length, and past the module’s refusal limit of roughly $100\,\mathrm{ms}$ gaps are flagged, not filled. Right: integrated through a brief ($\approx 50\,\mathrm{ms}$) over-range, blanking the saturated span to zero is worst at about $0.92\,\mathrm{m/s}$, keeping the samples as a lower bound gives about $0.37\,\mathrm{m/s}$, a two-sided spline reconstruction is the dependable best at about $0.24\,\mathrm{m/s}$, and a one-sided forward extrapolation lands close here (near $0.07\,\mathrm{m/s}$) but is unreliable; the step is permanent at the signal level. The over-range is documented-synthetic, since a consumer part logged here does not flat-top on its own, and this is disclosed in the provenance sidecar. Source: `book/figures/04_clip_experiments.py`.

## 3.5.2 Detecting the rail

Detection is the easy half and should always be done, whether or not you attempt repair. A rail shows two signatures: samples sitting at or very near the known full-scale value $\pm a_{\mathrm{FS}}$, and flat-topping, a run of consecutive samples frozen at that value where the real signal would still be moving. Either alone can be a coincidence; together, at the full-scale value, they are saturation. Because $a_{\mathrm{FS}}$ is a known device constant, this detector needs no tuning and costs almost nothing, and it should run always so that the downstream estimator is at least told when its input railed.

## 3.5.3 Reconstruction and its limits

Repair is the harder half, and it is only sometimes legitimate. The clipped samples’ true values were never recorded, so any reconstruction is a model asserting what the signal “must have” been doing in the gap. That assertion is defensible only when two conditions hold: the gap is short relative to the signal’s bandwidth, a few samples, and the underlying motion is smooth enough that a low-order model interpolates it well. Under those conditions a cubic-spline or low-order polynomial infill across the clipped window, anchored on a few clean samples on each side, recovers a peak that is close to the truth, and published restoration methods for clipped acceleration report good accuracy in exactly that short-gap regime [52]. Outside those conditions, reconstruction is fabrication. A long saturated stretch, or a case where the clipped peak’s height is itself the quantity you need, offers the model nothing real to anchor on, and a confident interpolation there invents a number that the filter will trust as if measured. Figure 3.7 contrasts a short clip, where the spline infill recovers most of the peak’s magnitude but not all of it, with a long saturated stretch flagged as unrecoverable rather than filled.

The short case is worth looking at closely, because the figure draws its failure mode instead of smoothing it away. A railed sample is not a missing sample. It is a one-sided measurement, an assertion that the true magnitude was at least the rail, and that is real information an interpolator is free to ignore. In panel (c) it does exactly that: across the first of the two rail runs the spline comes back inside the rail, to a magnitude the recorded data had already ruled out, and there it is a worse estimate than the railed sample it replaced. The cheap guard is a clamp. On every sample the detector flagged, hold the reconstruction at the rail or beyond it. That removes a failure the measurement alone is enough to catch, and the arithmetic is one line. It does not make the rest of the interpolation right, which is the point of the whole subsection: a reconstruction is a model, and a model is not a measurement. The conditioning module ships with that clamp on by default; fig. 3.7 is drawn with it deliberately switched off, because a guard you cannot see teaches nothing.

The same experiment measures how repair degrades (fig. 3.6, centre panel): the reconstruction residual grows with the length of the saturated gap. The module is set to refuse any gap longer than about $100\,\mathrm{ms}$ and flag it instead, so past that length the residual steps up to the full railed deficit. That limit is a setting, not a measured crossover. Up to that limit the residual grew from about $0.07$ to about $0.24\,\mathrm{m/s}$. Measure your own recovery residual against injected truth for your sensor and motion, and treat the point where it takes off as the edge of legitimacy rather than trusting a fixed rule of thumb.

![Clipping injected at a rail of pm 18 m/s^2 on a real accelerometer trace.](../img/04_clipping.svg)

**Figure 3.7.** Clipping injected at a rail of $\pm 18\,\mathrm{m/s^2}$ on a real accelerometer trace. **(a)** The four-second record: the dashed curve is the true unclipped signal, the solid curve is what the sensor recorded, and both railed events are marked with the area lost to the rail tinted. **(b)** The long event, $266\,\mathrm{ms}$ pinned at the rail while the truth climbs to $28.8\,\mathrm{m/s^2}$. No reconstruction is drawn, because the module flags the gap as unrecoverable rather than filling it: nothing clean survives inside it to anchor an interpolation. **(c)** The short event, a $70\,\mathrm{ms}$ gap in two rail runs separated by a single clean sample. The spline infill reaches a magnitude of $18.6\,\mathrm{m/s^2}$ against a true $20.0$, so it is $7\%$ short of the peak and recovers about $30\%$ of the excursion past the rail. Across the first of the two runs the spline comes back *inside* the rail, to $17.2$ where the truth is $18.9$, and that is drawn rather than smoothed away: an unconstrained interpolator does not know that a railed sample already asserts a minimum magnitude. The conditioning module clamps to the rail by default; this panel is drawn with that guard switched off, to show what it prevents. The clipping is documented-synthetic, injected on a real trace and disclosed in the provenance sidecar. Source: `book/figures/04_clipping.py`.

> **Pitfall**
>
> The dangerous case is a saturated peak whose height is the measurement you care about, a peak acceleration or a shock magnitude. Reconstruction cannot recover a peak the sensor never recorded; it can only draw a plausible curve through the gap. If the peak value matters, the answer is a higher-range sensor, not a cleverer interpolation.

## 3.5.4 After the clip: the downstream cost

Detecting and repairing the rail is only half the story, because the error a clip injects outlives the clipped samples. Figure 3.6 (right panel) integrates the event under several signal-level strategies, and the ordering is instructive. The worst thing you can do is throw the railed samples away: blanking the saturated span to zero discards even the rail’s lower bound and loses the whole event area. Simply keeping the railed samples as an honest lower bound is far better, because the rail value still bounds the true signal from below. A two-sided spline reconstruction, anchored on clean samples after the rail clears as well as before, is the dependable best. A one-sided forward extrapolation of the rising edge is the wildcard: here it happens to land very close to truth, but that is luck rather than reliability, because how well it lands depends on the local trend and where the event falls, so it can overshoot badly in other cases and is not a strategy to trust.

> **Result: Velocity lost through a brief clip**
>
> Integrated through the $\approx 50\,\mathrm{ms}$ over-range: blanking to zero loses about $0.92\,\mathrm{m/s}$, keeping the railed samples about $0.37\,\mathrm{m/s}$, the two-sided spline about $0.24\,\mathrm{m/s}$; the one-sided extrapolation lands near $0.07\,\mathrm{m/s}$ by luck. All four come from a run with the rail clamp switched off, to match the figure.

Turning the clamp on, which is what the shipped module does, can only move the reconstruction arm toward truth, because the clamp lifts only those samples the rail had already proved lay outside it, and it leaves the other three strategies untouched. The lesson is blunt: never blank a railed sample, because it is a real lower bound; do not lean on a one-sided guess; and earn a reconstruction only with two-sided evidence.

This is the signal-level companion to a policy that the next chapter, chapter 4, establishes at the filter level. There, a saturated or missing measurement is handled inside the estimator: the filter coasts on its prediction, widens its covariance, and re-converges when good data returns (section 4.8). Here, upstream, you detect the rail on the raw signal and either reconstruct a short gap or mark it unusable before it ever reaches calibration. The two are complementary. Signal-level reconstruction can rescue a brief clip so the filter never sees a gap; the filter’s coast logic catches everything the signal level flags as too long to repair. Magnetometer saturation near a strong field is handled the same way, detected here, coasted there (section 4.8).

## References

[52] Zoe Y. S. Chan, Chloe Angel, Daniel Thomson, Reed Ferber, Sharon M. H. Tsang, and Roy T. H. Cheung. Evaluation of a restoration algorithm applied to clipped tibial acceleration signals. *Sensors*, 23(10):4609, 2023. doi: [10.3390/s23104609](https://doi.org/10.3390/s23104609).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Saturation and Clipping: Detection and Partial Reconstruction", Section 3.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/saturation-and-clipping/

```bibtex
@incollection{mohamed2026nvmt-3-5-saturation-and-clipping,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Saturation and Clipping: Detection and Partial Reconstruction}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {126--130},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/saturation-and-clipping/}
}
```

## For AI agents

- What this is: Section 3.5 of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/saturation-and-clipping/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/saturation-and-clipping/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
