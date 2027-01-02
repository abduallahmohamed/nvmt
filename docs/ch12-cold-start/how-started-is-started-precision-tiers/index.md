# 12.2 How Started Is Started? Precision Tiers

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 12, Cold Start: The Art of the First Estimate. Printed pages 479 to 484.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/how-started-is-started-precision-tiers/>

> **Key Idea**
>
> “Where am I” is four questions: which city, street, side of the street, lane. The tier is a requirement set by the product and claimed at a percentile; time-to-tier counts until the estimate is inside it and the covariance says so.

“Where am I” is four questions rather than one, and a system that has just powered on usually has an answer to some of them and not to others. The answers are worth naming rather than numbering, because each is defined by a decision it unlocks and not by a count of metres. Which *city* you are in. Which *street* you are on. Which *side* of that street you are standing on. Which *lane* you are driving in. Those four names are this book’s precision tiers, and fig. 12.2 draws them to scale. The drawing makes the point that a list does not: these are not four notches on one dial. A city is kilometres across and a lane is a few metres wide, so the ladder spans about four orders of magnitude, and each rung is a different engineering problem rather than a sharper version of the one below it.

![Four labelled bands on a logarithmic axis of horizontal position error, decade ticks from one metre to ten kilometres, coarsest at the right and finest at the left: which city, which street, which side of the street, which lane. Each band carries the decision it unlocks as a direct label; the lane band is dashed and unfilled and is labelled as the one rung this book’s suite does not reach at power-on. No numeric annotation appears beyond the decade ticks](../img/10_tiers.svg)

**Figure 12.2.** Knowing where you are is not one question. The four named tiers sit orders of magnitude apart on a logarithmic axis of the horizontal position error each decision needs you to beat, coarsest at the right, and each rung is a different engineering problem rather than a sharper version of the one below it. The decade ticks are the scale: the bands themselves are schematic and the drawing claims no dimension for any of them, because feature sizes vary by city, road class and country and this book quotes no geometry standard for them. The lane rung is dashed and unfilled because it is a different regime rather than one notch better, being the one rung this book’s suite does not reach at power-on. No standards target appears here; targets are labelled as such in table 12.2. Source: `book/figures/10_tiers.py`.

The tier is a requirement, and it comes from the product rather than from the sensor suite. City tier already buys more than it appears to: which map to load, which time zone and units to use, which local magnetic field model a heading needs (section 1.6.3), and which satellites are above the horizon at all, since a rough position is exactly what an assisted receiver wants in order to narrow its search (section 5.5). Street tier is what a map view needs before it can show a plausible starting point and what a routing engine needs before it can choose a first road. Side-of-street tier decides which way the arrow points when a user steps out of a building, and which kerb a driver should watch for a waiting passenger. Lane tier is a driving requirement, and it is the rung this book’s sensor suite does not reach on its own at power-on.

Read the ladder from the bottom up and it becomes a budget. The cheapest tier that serves the decision is the one to buy, and a fair amount of cold-start engineering is spent buying a tier the product never needed. The opposite mistake is the expensive one. A system that needs side-of-street tier and ships street tier looks correct in almost every test, and is wrong in the one moment the user is watching it.

**Table 12.1.** The four precision tiers. Each is named for the decision it turns on rather than for a number of metres, because the bound that matters is set by the geographic feature that distinguishes the choices: a lane is decided by lane width, a side of a street by half a street width. The last column is a pointer, not a promise; what each source actually reaches, and whether the figure quoted for it is measured or a standards target, is in table 12.2.

| **Tier** | **The decision it turns on** | **The bound it implies** | **Where it can come from at power-on** |
| --- | --- | --- | --- |
| City | Which map, time zone and units; which field model; which satellites are overhead | Smaller than the spacing between towns | A cached last-known position, a single cellular cell, one database hit |
| Street | The first road of a route; a plausible pin on a map | Smaller than a block, so the right road beats its neighbours | A beacon-database lookup; an assisted first fix under open sky |
| Side-of-street | Which kerb the arrow points to; where a waiting passenger stands | Smaller than half a street width | Not satellite geometry alone in a canyon (section 12.2.1); ranging, or a visibility argument |
| Lane | Lane-level guidance and driver assistance | Smaller than a lane width | Not reached by this book’s suite at power-on; named so the ladder is complete |

A tier is a claim about a distribution, not about a point. Position error is a skewed quantity with a long tail, so a tier is claimed at a percentile, in exactly the vocabulary section 6.6 already set out and this section does not restate. “Inside the street bound at the ninetieth percentile” is a claim; “about street level” is not. Two systems both described as street tier, one quoting its median and the other its ninety-fifth-percentile radius, are not making the same claim at all. And being inside the bound is only half of it, because an estimate can be inside by luck. If the reported covariance is wide enough that its ninety-fifth-percentile radius spills past the bound, the system does not know it is at that tier even when it is, and a consumer that acts on the tier is acting on something the estimator never asserted.

> **Definition: Precision tier and time-to-tier**
>
> A **precision tier** is a named bound on horizontal position error together with the percentile at which the bound is claimed: *city*, *street*, *side-of-street*, *lane* (table 12.1). **Time-to-tier** is the elapsed time from power-on until the estimate is inside a stated tier and stays there, with the reported covariance supporting the claim:
>
> $$
> \begin{multline} t_{\mathrm{tier}} = \min\Bigl\{\, t \;:\; \forall s \ge t, \;\; \bigl\lVert \hat{\boldsymbol{p}}(s) - \boldsymbol{p}(s) \bigr\rVert \le r_{\mathrm{tier}} \\ \;\;\text{and}\;\; r_{95}\bigl(\boldsymbol{P}(s)\bigr) \le r_{\mathrm{tier}} \,\Bigr\}, \tag{12.2} \end{multline}
> $$
>
> where $r_{\mathrm{tier}}$ is the tier’s bound and $r_{95}(\boldsymbol{P})$ is the radius of the smallest circle about the estimate holding ninety-five percent of the probability mass the covariance describes.

The second condition’s $r_{95}(\boldsymbol{P})$ is the model-based twin of section 6.6’s R95, and the two are not the same kind of number. R95 is an *empirical* percentile of radial errors over a distribution of them; $r_{95}(\boldsymbol{P})$ is read off a *single* reported covariance. Its smallest-circle convention has to be named, because an anisotropic covariance does not collapse to one radius on its own. Like every other accuracy statement in this book, time-to-tier is reported as a distribution over sessions, never from a single boot.

Three things in eq. (12.2) are deliberate. The quantifier over every later instant is doing real work: the first moment an error dips under a bound is not the moment a tier is reached, and a metric that accepts the dip rewards a filter that wanders back and forth across the boundary. The second condition is what separates this from “time to converge”, which quietly assumes the thing it is measuring; the estimate has to be right *and* known to be right, because a system that is inside the bound and cannot say so cannot act on it. And the first condition needs truth, which makes time-to-tier a benchmark metric measured against a reference trajectory. A shipping device can evaluate only the second half. When a device announces street tier four seconds after power-on, it is reporting what it believes, and section 12.8 is about the case where that belief is manufactured. Chapter 13 carries this metric into fleet telemetry, inherits exactly that difficulty, and does not redefine the metric.

Heading has its own three-rung version of the same idea, and it belongs here only far enough to keep the two ladders apart. A heading can be *unknown*, *relative* to an arbitrary reference direction that stays consistent, or *absolute*. Section 12.3 develops that ladder and what moves a system up it. The point for a requirements discussion is that the two ladders are independent: a device can sit comfortably at street tier and be pointing exactly backwards. That is why the interface in section 12.9 carries a heading flag beside the position tier, and why section 12.8 treats a reversed heading as a failure shape of its own rather than as a large position error.

One rule before the sources, because it governs how every accuracy figure in the rest of this chapter may be read. Positioning technologies quote accuracy in two currencies that look alike. A *measured* number comes from a campaign: a corpus, an environment, a percentile, and a reference system it was scored against. A *target* is a number a standards body writes down as the requirement a future release should meet, which is a statement of intent by people who do not yet have the result. The two are often the same order of magnitude and they mean nothing alike. So every accuracy figure in table 12.2 is labelled with which it is, a target is never allowed to set a tier, and a sub-metre number with no campaign behind it buys nothing at power-on.

The ladder has a consumer the reader has already met, and it is the reason this section is not merely an enumeration. A magnetometer measures the local field, so what it gives is heading relative to *magnetic* north; a heading a map can use needs the declination, and declination is indexed by the position you do not yet have (section 1.6.3 owns the correction, section 2.2.11 the field model). Written that way it looks like a deadlock at $t=0$, and it is not one. Declination varies slowly with position, so the accuracy it demands of a cold-start position is very weak, and the honest test is a comparison rather than an assumption: does the declination change across your position uncertainty stay small against the field model’s own stated uncertainty at that latitude [59]? Computed rather than assumed, that comparison is not close at mid-latitude, and the weakest rung on this ladder discharges the dependency with room to spare, which is worth knowing before anyone builds a boot sequence that waits for a satellite fix to enable the compass. Where the horizontal field is weak, near the magnetic poles above all, the same position error swings the modelled declination by orders of magnitude more and the comparison has a different answer entirely. Even computed on the model, the comparison describes the model’s spatial gradient and nothing else: local anomalies, indoor disturbance and residual calibration error (section 1.6.4) are all excluded, and all larger in a building. Compute it for the deployment rather than inheriting a number from a paragraph like this one.

> **Result: How coarse may a position be and still index the field model?**
>
> Twelve sites (seven mid-latitude, five high), position errors of one to a thousand kilometres, worst of twenty-four bearings [59]. Mid-latitude: $10\,\mathrm{km}$ of error moves declination at most about $0.1^\circ$; all seven stay inside the model’s own uncertainty out to roughly $20\,\mathrm{km}$, then the steepest cross, and there the seven differ by a factor of three. Near the north magnetic pole the same $10\,\mathrm{km}$ moves it about $10^\circ$.

## 12.2.1 The Side of the Street

> **Key Idea**
>
> Side-of-street is the tier a running system earns with time and a starting system cannot: at power-on there is no trajectory shape to match, and a street canyon starves exactly the across-street direction. Asking which satellites are visible supplies what ranging lacks.

Of the four tiers, side-of-street is the one that sounds like a rounding error, and section 5.6.4 already showed that it is not. Recall that finding rather than rebuilding it. In a canyon the direct signals that survive run along the street, each pavement sees a different half of the sky and a different set of reflections, and the pull those leave is one-signed and different on the two sides, which is why a raw fix often cannot say which pavement it is on (fig. 5.5). Two consequences carry forward into a cold start. It is a geometry result rather than a noise result, so collecting more fixes does not fix it: averaging suppresses the zero-mean part of an error and the part that survives here is biased. And it is the across-street direction specifically that is starved, which is the one direction this tier is defined by.

What this chapter adds is when that hurts most. A moving tracker has a way out that a starting one does not. Over a walk or a drive, the shape of the trajectory carries information no single fix does, and matching that shape onto a road or pavement network is standard machinery (section 12.6). At $t=0$ there is no shape. The first estimate has no history to match, no direction of travel to project onto, and no turn coming for several seconds. Side-of-street is therefore the tier a running system can earn with time and a starting system cannot, which is exactly why it appears in a cold-start chapter at all. It is also the boundary with section 10.4, which asks a different question: how a filter already running should treat individual satellites it has reason to distrust.

Section 5.6.4 named the principled answer, which is to change the question rather than the estimator: ranging asks how far away each satellite is, shadow matching asks which satellites you can see at all, and a building model turns that into a comparison per candidate position [109]. What a practitioner has to weigh sits in the other half of that comparison. A receiver does not report “visible”. It reports a carrier-to-noise-density ratio per satellite, so turning an observation into a visibility decision, or better into a soft score, is where the method’s engineering actually lives [329]. The conditioning module of section 5.8 already hands this chapter exactly that per-satellite quality signal, so a reader who has followed the book has the observed half in hand. What is missing is the predicted half, and that is infrastructure rather than algorithm. Notice also why the two informations are complementary rather than redundant: the direction along which predicted visibility changes fastest is the across-street direction, which is precisely the one the ranging geometry starved. Figure 12.3 evaluates that difference for one street and one satellite set.

![Two polar sky plots side by side, azimuth around and elevation radially, for a candidate on the west pavement and a candidate on the east pavement of the same north-south street. Both plots carry the same eight satellites in the same places; the tinted region is the strip of sky that candidate can still see, and it leans east in the first panel and west in the second. Satellites inside it are drawn filled and those outside it are crossed. Beneath the plots a strip names the four satellites the two candidates disagree about, each of them a separate mark in a separate direction](../img/10_visibility.svg)

**Figure 12.3.** The information that separates the two sides of a street, computed rather than illustrated. One satellite set at one epoch, two candidate positions differing only in which pavement they stand on: the tinted lens is the strip of sky each candidate can still see, and it swings to the far side of the street between the panels, which is the argument in one shape. The two disagree about four of the eight satellites above the horizon mask, and the epoch was chosen so that no two of those eight share a line of sight, so the four are four distinct directions. Geometry only, on the parameters stated on the figure: two flat facades, an elevation mask computed from that geometry, and no building model. Figure 5.5 draws the geometry that produces this; here it is evaluated. The sky is a synthetic Walker constellation at one reception epoch rather than a broadcast almanac, disclosed because the counts depend on it. Source: `book/figures/10_visibility.py`.

> **Result: What a building model buys**
>
> Shadow matching plus ranging corrected with the same city model, called three-dimensional-mapping-aided positioning: $6.1\,\mathrm{m}$ horizontal root-mean-square error against $25.9\,\mathrm{m}$ for conventional positioning [3]. Static occupations of surveyed sites in one city, a few minutes each, one city model; no moving platform, no cold start. Evidence the information is real and large, not an urban figure to quote.

A building model makes that information large, and its cost is the reason this book stops at the principle. A city model is infrastructure someone has to build, licence, and keep current as buildings go up, which puts it in the same category as the beacon databases of section 12.5: powerful, and not yours. The pedestrian form of the question, asked on a phone rather than on survey equipment, is an active line of work [341]. This book does not build any of it. What is worth carrying out of this subsection is the principle and the geometry underneath it, both of which survive without a building model: given a street’s orientation and the sky above it, you can compute which satellites are cut off from each pavement and watch the information exist. That is what fig. 12.3 draws, and it is the honest boundary of a non-visual field guide on this question.

## References

[3] Mounir Adjrad and Paul D. Groves. Intelligent urban positioning: Integration of shadow matching with 3D-mapping-aided GNSS ranging. *The Journal of Navigation*, 71(1):1–20, 2018. doi: [10.1017/S0373463317000509](https://doi.org/10.1017/S0373463317000509).

[59] Arnaud Chulliat, William Brown, Manoj Nair, Nicolas Gomez Perez, Le-Ying Young, Charles Watson, Nasya Boneh, Ciarán Beggan, Brian Meyer, and Milan Paniccia. The US/UK world magnetic model for 2025-2030: Technical report. Technical report, National Centers for Environmental Information, NOAA, 2025. <https://doi.org/10.25923/prbc-s316>

[109] Paul D. Groves. Shadow matching: A new GNSS positioning technique for urban canyons. *Journal of Navigation*, 64(3):417–430, 2011. doi: [10.1017/S0373463311000087](https://doi.org/10.1017/S0373463311000087).

[329] Lei Wang, Paul D. Groves, and Marek K. Ziebart. GNSS shadow matching: Improving urban positioning accuracy using a 3D city model with optimized visibility scoring scheme. *NAVIGATION*, 60(3):195–207, 2013. doi: [10.1002/navi.38](https://doi.org/10.1002/navi.38).

[341] Duojie Weng, Wu Chen, Mengyu Ding, Simin Liu, and Jingxian Wang. Sidewalk matching: A smartphone-based GNSS positioning technique for pedestrians in urban canyons. *Satellite Navigation*, 6(1):4, 2025. doi: [10.1186/s43020-025-00159-8](https://doi.org/10.1186/s43020-025-00159-8).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "How Started Is Started? Precision Tiers", Section 12.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/how-started-is-started-precision-tiers/

```bibtex
@incollection{mohamed2026nvmt-12-2-how-started-is-started-precision-tiers,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{How Started Is Started? Precision Tiers}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {479--484},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/how-started-is-started-precision-tiers/}
}
```

## For AI agents

- What this is: Section 12.2 of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/how-started-is-started-precision-tiers/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/how-started-is-started-precision-tiers/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
