# 13.4 Measuring People Without Watching Them

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 13, Production Assessment: What the Field Tells You. Printed pages 544 to 548.  
Web page: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/measuring-people-without-watching-them/>

> **Key Idea**
>
> A location trace is close to an identifier, so removing the name does not make it anonymous. The rule is not to anonymize traces but never to collect one: compute on the device, send distributions, and pay for privacy with noise sized to the decision.

Most product analytics measure what people did with a product. The telemetry in this chapter measures where a person went, and location is not one attribute among many. A trace is close to an identifier on its own. In a study covering fifteen months of mobility for one and a half million subscribers, four approximate points in space and time were enough to single out ninety-five percent of individuals, and that uniqueness fell only as roughly the one-tenth power of spatial and temporal resolution, so blurring the data buys far less than intuition promises [64].

The practical consequence is blunt, and it is the position this section takes rather than a caveat it adds. Stripping the account identifier off a trace does not de-identify the trace. European regulators have a word for what that operation actually achieves, pseudonymisation, and they state plainly that it is not anonymisation [19]. Enlarging the group each record hides in, the classical $k$-anonymity idea [313], was designed for tables of static attributes and does not transfer to a path through a city, because a path has as many quasi-identifiers as it has points. So the rule this chapter follows is not *anonymize the traces you collect*. It is **do not collect a trace**. Aggregate on the device, report distributions, add calibrated noise where counts are small, and break the link between who reported and what was reported.

The same regulators supply the three tests worth designing against, and they are a better checklist than any intuition about which fields feel identifying. Can one person be *singled out* in what you release? Can two records be *linked* as belonging to one person, whether inside this release or against some other dataset in the world? Can an attribute be *inferred* about a person with high confidence, even without singling them out [19]? A release that fails any one of the three is personal data whatever the schema calls it. Most of the techniques below are aimed at one or two of the three rather than at all three, which is why they ship in combination rather than as alternatives.

**The techniques, and what each one actually buys.** *Aggregate on the device.* The statistic is computed where the raw data already lives and only the statistic leaves (fig. 13.2). This is the technique with the largest effect and the least mathematics, because a number that was never uploaded cannot be re-identified, breached, subpoenaed, or joined against anything. Its cost is that you must choose the statistic before you know the question, which is the incremental-growth problem of section 13.3 and the reason a cheap general-purpose field added early beats a precise one added late.

*Report distributions rather than events.* A per-session histogram with fixed bin edges answers most of what a stream of timestamped events would answer, in the percentile vocabulary the book already uses (section 6.6), and without carrying the ordering that reconstructs a path. Which of the two shapes crosses the boundary is a separate decision and it is worth making explicitly: this book’s own schema computes the histogram on the device and releases a few fixed percentiles from it, which is why the histogram rung of fig. 13.2 sits on the device side of the line there. A histogram that is itself released is equally legitimate and composes better across a fleet (section 13.3.3); it simply costs more bytes and more bins to defend.

*Suppress small groups.* A segment holding one device is a report about one person no matter what the segment is called. The count behind a statistic passes a threshold before the statistic is released, and that threshold is a policy number written down once rather than a judgement made per dashboard.

*Coarsen spatial detail.* Reporting a region instead of a point has a formal version, geo-indistinguishability, which grants a guarantee that holds within a radius and weakens in a stated way as the radius grows [12]. Coarsening is worth doing and it is not sufficient alone: repeated coarse reports from one device re-sharpen into a trace, which is the fifteen-month result above arriving a second time.

*Break linkability.* Encode, shuffle, analyze. The component that receives reports never learns who sent them and the component that can query never receives raw reports [33]. The shuffler is not organizational decoration: it buys a quantified amplification of the guarantee, which is what makes a useful privacy level affordable at a population size you actually have [73]. This architecture is not theoretical. The randomization defined below was collecting browser telemetry from millions of users by 2014 [72] and is used in a mobile platform that spends a per-feature daily privacy budget [18], though the second of those is a vendor account of deployed practice rather than a proof of anything.

*Add calibrated noise.* That one has a definition, a parameter, and a price, and it is worth doing properly once.

> **Definition: The privacy parameter, and the coin that buys it**
>
> A randomized mechanism $\mathcal{M}$ satisfies *$\varepsilon$-differential privacy* if, for any two datasets $\mathcal{D}$ and $\mathcal{D}'$ differing in the data of a single person, and for every set $S$ of possible outputs,
>
> $$
> \Pr\!\left[\mathcal{M}(\mathcal{D}) \in S\right] \;\le\; e^{\varepsilon}\, \Pr\!\left[\mathcal{M}(\mathcal{D}') \in S\right]. \tag{13.1}
> $$
>
> No report becomes more than $e^{\varepsilon}$ times more likely because your data was included [70]. Small $\varepsilon$ is a strong guarantee.

The oldest mechanism satisfying it is a coin [338]. Take one yes-or-no question a device can answer about a session, say whether the session ever dropped to a fallback rung. The device flips a fair coin. On heads it reports the truth. On tails it flips again and reports yes for heads, no for tails. A device whose true answer is yes reports yes with probability $\tfrac{1}{2} + \tfrac{1}{4} = \tfrac{3}{4}$; a device whose true answer is no reports yes with probability $\tfrac{1}{4}$. No output is more than three times as likely under one answer as under the other, so eq. (13.1) holds with $\varepsilon = \ln 3 \approx 1.1$. The randomization happens on the device before anything leaves it, so the guarantee does not depend on trusting whoever collects the reports.

The statistic survives the noise. If a fraction $p$ of sessions truly hit a fallback rung, the observed yes-rate has expectation $q = \tfrac{1}{4} + \tfrac{p}{2}$, so $\hat{p} = 2\hat{q} - \tfrac{1}{2}$ is unbiased, with variance $4\,q(1-q)/n$ over $n$ independent devices. Because $q$ is confined to $[\tfrac{1}{4}, \tfrac{3}{4}]$, the standard error never falls below $\sqrt{3}/(2\sqrt{n}) \approx 0.87/\sqrt{n}$, even when the true rate is exactly zero or one and a direct count would have had no error at all. That floor is the price, in one line.

Turning the knob: report the truth with probability $\gamma$ and answer at random otherwise. The ratio of the two conditional yes-probabilities is $(1+\gamma)/(1-\gamma)$, so $\varepsilon = \ln\frac{1+\gamma}{1-\gamma}$, and the estimator’s variance is $q(1-q)/(n\gamma^2)$. For a tight guarantee $\gamma \approx \varepsilon/2$, and the standard error grows like $1/(\varepsilon\sqrt{n})$. Two consequences are worth memorizing before any design meeting: halving the measurement error at a fixed guarantee costs four times the population, and halving $\varepsilon$ at a fixed error costs four times the population.

**Buy the precision the decision needs, and no more.** Every technique above makes the measurement worse. That is not a reason to skip them, it is a reason to size them, and the sizing question is not *how private can we be* but *what precision does the decision require*. Suppose the decision is whether a hardware revision raised the rate at which sessions fall back by more than two percentage points. That fixes everything else: the estimator needs a standard error comfortably under one point at the segment sizes you actually have, which fixes $\varepsilon$, which fixes the minimum segment size, and all of it is arithmetic available before anyone writes code. Figure 13.3 draws the trade so it can be read off rather than argued about. Below some population the injected noise exceeds the effect you were trying to measure, and the honest response is a larger segment, a longer window, or the admission that the question cannot be answered at that granularity. It is not a tighter estimator. This is the discipline of chapter 12’s named precision tiers pointed at measurement instead of at position: decide which tier the decision needs, buy that one, and do not pay for a finer one you will not use.

Budgets compose, which is the part teams discover late. Each additional statistic released from the same population spends from the same allowance, so the guarantee is a property of everything you publish in a period rather than of any single number. Production systems therefore run per-feature, per-period budgets and treat a new metric as a spend rather than as a free addition [18].

![Two panels sharing a vertical axis of standard error of the recovered rate: on the left the standard error against the privacy parameter at three population sizes, on the right the standard error against population size at the fair coin, with a shaded band across both marking where the noise exceeds the two-point effect, and the crossing marked on the right at about two thousand one hundred devices](../img/11_dp_cost.svg)

**Figure 13.3.** The price of a privacy guarantee, available before anyone writes code. Both panels plot the standard error of the recovered rate under the randomized response defined above, computed from the closed form of that mechanism rather than measured or simulated: there is no corpus and no seed. On the left the privacy parameter is swept at three population sizes; on the right the population is swept at the definition’s own fair coin, $\varepsilon = \ln 3$. The shaded band is the region where the injected noise exceeds the two-point effect this section prices, so a curve inside it means the question cannot be answered at that size, not that the estimator needs improving. At the fair coin that boundary falls near $2{,}100$ reporting devices. Read it as a floor rather than as a sizing target: it is where the noise merely equals the effect, and the rule this section actually uses, a standard error comfortably under one point, costs at least four times that population by the same four-times-for-half law drawn beside it. Both panels assume a true rate of one session in ten. At the fair coin the standard error changes by less than a sixth across every possible true rate, and by less than that at any tighter guarantee, so what is drawn there is a property of the mechanism rather than of the rate. Source: `book/figures/11_dp_cost.py`.

**What becomes unanswerable.** Three classes of question leave with the raw data, and saying so plainly is better engineering than discovering it during an incident. The first is *rare events in small segments*. Noise destroys the tail before it touches the bulk, and the tail is the part you wanted, which makes this the sharpest tension in the chapter: section 13.7 is entirely about chasing tails. The resolution is a division of labour rather than a trick. The fleet *detects* that a condition exists and roughly how common it is; a consented capture from the smaller populations of section 13.2 *diagnoses* what it is. There is also a private form of tail collection worth naming, because the deployed estimator already reports its own uncertainty and its own fallback rung: the device can nominate its hard windows without shipping any of them, and what crosses the boundary is the nomination, not the trace.

The second is *anything that follows one device across sessions*. Aging is exactly such a question, which is why section 13.9 cannot be answered by whatever telemetry happens to exist. The lifetime of the identifier in a record is the real privacy knob here, and rotating it, which is the right default, breaks longitudinal analysis by design rather than by accident. The third is the question support teams actually ask, *what happened to this user*. Telemetry cannot answer it, and a team that keeps trying will gradually build the identifying join it set out to avoid. That question needs a capture and a consent, which is a different instrument.

> **Warning: Two safe metrics can add up to an identifying release**
>
> A coarse home-region bucket and a histogram of session start times are each defensible alone. Shipped against the same device-week they publish where somebody sleeps and when they leave: a commute, which is a person. Ask what each *pair* of fields identifies, and re-run the review whenever a field is added, because a new metric is a new release.

**Consent and retention are engineering constraints, not boilerplate.** When a user opts out, the estimator keeps running and the reports stop. The consequence is not that you measure a slightly smaller fleet, it is that you measure a population selected by a criterion you cannot observe, and the people who opted out are precisely the people you now know nothing about. Every fleet statistic is therefore conditioned on the reporting population, which is this book’s standing question pointed at your own dashboard: true given what? The cheap discipline is to report the reporting rate beside the statistic and to segment on it where you can, so a change in participation cannot be read as a change in behaviour.

Retention has a sharper consequence, and it decides which questions exist. A thirty-day record lifetime makes a two-year aging curve impossible unless the aggregation into age cohorts happens as the data arrives, which is a schema decision taken years before anybody asks the question. That is a genuine tension and this section does not resolve it falsely: either you anticipate the longitudinal question early enough to aggregate for it, or you do not get to ask it later. What you must not do is retain raw records against a question you have not defined, which is the same instinct as logging everything, wearing better clothes.

**Keeping the computation where the data is.** Federated approaches invert the usual arrangement: the computation travels to the devices and only its result comes back [214]. The principles worth importing are focused collection and minimization, applied at design time rather than as a cleanup step [152]. The costs are real and are usually understated in product write-ups: engineering complexity, heterogeneous devices and stragglers, and debugging a computation you cannot observe. The most important caveat is that federation is not privacy on its own. An update computed from one person’s data is a function of one person’s data, so it still needs noise, and a shuffler or secure aggregation, layered on top [152].

**Where this meets the cold start.** A hot-start prior mined from a population (section 12.6) is this same problem wearing a navigation hat. It is a statistic about where people are, computed from where people were, and every technique in this section applies to producing one: aggregate on the device, suppress the small cells, add noise sized to the decision, and accept that the precision tier such a prior can serve (chapter 12) is bounded by the privacy you must keep rather than by the estimator you can write. The two chapters agree on where the line sits. Chapter 12 owns the prior as an estimation object; this section owns the machinery that lets one exist without anyone collecting a trace. There is public precedent for exactly this, a release of mobility aggregates under a formal guarantee with the anonymization process documented rather than asserted [5].

**The regulatory picture, in one paragraph.** In the European Union, data is personal when a person is identifiable by any means reasonably likely to be used, which is a test about the whole context rather than about your field names [76]. Two of that regulation’s provisions read as engineering instructions. Minimisation makes collecting only what the purpose requires an obligation rather than a good habit, and data protection by design and by default puts the obligation at design time, which is where this section put it as well [76]. The United States has no single equivalent statute, and its clearest signal is enforcement: in 2024 the Federal Trade Commission settled the first order barring a data broker from selling sensitive precise location data [321]. California’s law is worth knowing for a different reason, which is that it is specific enough to build to. It defines precise geolocation as data used to locate a consumer within a circle of radius 1,850 feet, roughly 560 metres, and lists it among the sensitive categories whose use a consumer may direct a business to limit [306]. That turns *coarsen the spatial detail* from a virtue into a specification with a number in it.

> **Not legal advice**
>
> Everything above is engineering context. Regimes differ by jurisdiction and change faster than a book does, and only a lawyer can say what applies to a given product. The design principles outlive the specific citations: collect the statistic rather than the event, decide the precision the decision needs, and treat every new field as a new release.

## References

[5] Ahmet Aktay, Shailesh Bavadekar, Gwen Cossoul, John Davis, Damien Desfontaines, Alex Fabrikant, et al. Google COVID-19 community mobility reports: Anonymization process description (version 1.1). [arXiv 2004.04145](https://arxiv.org/abs/2004.04145), 2020. URL <https://arxiv.org/abs/2004.04145>.

[12] Miguel E. Andrés, Nicolás E. Bordenabe, Konstantinos Chatzikokolakis, and Catuscia Palamidessi. Geo-indistinguishability: Differential privacy for location-based systems. In *Proceedings of the 2013 ACM SIGSAC Conference on Computer and Communications Security*, pages 901–914. ACM, 2013. doi: [10.1145/2508859.2516735](https://doi.org/10.1145/2508859.2516735).

[18] Apple Differential Privacy Team. Learning with privacy at scale. Apple Machine Learning Journal, December 2017. URL <https://machinelearning.apple.com/research/learning-with-privacy-at-scale>. Published 6 December 2017; now hosted as Apple Machine Learning Research.

[19] Article 29 Data Protection Working Party. Opinion 05/2014 on anonymisation techniques. WP216, adopted 10 April 2014, 2014. URL <https://ec.europa.eu/justice/article-29/documentation/opinion-recommendation/files/2014/wp216_en.pdf>.

[33] Andrea Bittau, Úlfar Erlingsson, Petros Maniatis, Ilya Mironov, Ananth Raghunathan, David Lie, Mitch Rudominer, Ushasree Kode, Julien Tinnes, and Bernhard Seefeld. Prochlo: Strong privacy for analytics in the crowd. In *Proceedings of the 26th Symposium on Operating Systems Principles (SOSP ’17)*, pages 441–459. ACM, 2017. doi: [10.1145/3132747.3132769](https://doi.org/10.1145/3132747.3132769). Preprint: [arXiv 1710.00901](https://arxiv.org/abs/1710.00901).

[64] Yves-Alexandre de Montjoye, César A. Hidalgo, Michel Verleysen, and Vincent D. Blondel. Unique in the crowd: The privacy bounds of human mobility. *Scientific Reports*, 3:1376, 2013. doi: [10.1038/srep01376](https://doi.org/10.1038/srep01376). Article number 1376.

[70] Cynthia Dwork, Frank McSherry, Kobbi Nissim, and Adam Smith. Calibrating noise to sensitivity in private data analysis. In *Theory of Cryptography (TCC 2006)*, volume 3876 of *Lecture Notes in Computer Science*, pages 265–284. Springer, 2006. doi: [10.1007/11681878_14](https://doi.org/10.1007/11681878_14).

[72] Úlfar Erlingsson, Vasyl Pihur, and Aleksandra Korolova. RAPPOR: Randomized aggregatable privacy-preserving ordinal response. In *Proceedings of the 2014 ACM SIGSAC Conference on Computer and Communications Security*, pages 1054–1067. ACM, 2014. doi: [10.1145/2660267.2660348](https://doi.org/10.1145/2660267.2660348).

[73] Úlfar Erlingsson, Vitaly Feldman, Ilya Mironov, Ananth Raghunathan, Kunal Talwar, and Abhradeep Thakurta. Amplification by shuffling: From local to central differential privacy via anonymity. In *Proceedings of the Thirtieth Annual ACM-SIAM Symposium on Discrete Algorithms (SODA 2019)*. SIAM, 2019. [arXiv 1811.12469](https://arxiv.org/abs/1811.12469).

[76] European Parliament and Council of the European Union. Regulation (EU) 2016/679 (general data protection regulation). Official Journal of the European Union L 119, 4 May 2016, pp. 1–88; CELEX 32016R0679, 2016. URL <https://eur-lex.europa.eu/eli/reg/2016/679/oj>.

[152] Peter Kairouz, H. Brendan McMahan, et al. Advances and open problems in federated learning. *Foundations and Trends in Machine Learning*, 14(1-2):1–210, 2021. doi: [10.1561/2200000083](https://doi.org/10.1561/2200000083). 58 authors; [arXiv 1912.04977](https://arxiv.org/abs/1912.04977).

[214] H. Brendan McMahan, Eider Moore, Daniel Ramage, Seth Hampson, and Blaise Agüera y Arcas. Communication-efficient learning of deep networks from decentralized data. In *Proceedings of the 20th International Conference on Artificial Intelligence and Statistics (AISTATS)*, volume 54 of *Proceedings of Machine Learning Research*, pages 1273–1282, 2017. [arXiv 1602.05629](https://arxiv.org/abs/1602.05629).

[306] State of California. California civil code sec. 1798.140, as amended by the california privacy rights act. California Consumer Privacy Act definitions, including “precise geolocation” and sensitive personal information, 2020.

[313] Latanya Sweeney. k-anonymity: A model for protecting privacy. *International Journal of Uncertainty, Fuzziness and Knowledge-Based Systems*, 10(5):557–570, 2002. doi: [10.1142/S0218488502001648](https://doi.org/10.1142/S0218488502001648).

[321] United States Federal Trade Commission. In the matter of X-mode social, inc. and Outlogic, LLC. FTC Matter No. 2123038; complaint and consent order, proposed order announced 9 January 2024, final order approved April 2024, 2024.

[338] Stanley L. Warner. Randomized response: A survey technique for eliminating evasive answer bias. *Journal of the American Statistical Association*, 60(309):63–69, 1965. doi: [10.1080/01621459.1965.10480775](https://doi.org/10.1080/01621459.1965.10480775).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Measuring People Without Watching Them", Section 13.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch13-production-assessment/measuring-people-without-watching-them/

```bibtex
@incollection{mohamed2026nvmt-13-4-measuring-people-without-watching-them,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Measuring People Without Watching Them}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {13},
  pages     = {544--548},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch13-production-assessment/measuring-people-without-watching-them/}
}
```

## For AI agents

- What this is: Section 13.4 of Chapter 13, Production Assessment: What the Field Tells You, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch13-production-assessment/measuring-people-without-watching-them/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch13-production-assessment/measuring-people-without-watching-them/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/telemetry.py), [book/code/ch11/11_telemetry_session.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_telemetry_session.py), [book/code/ch11/11_notruth_metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_notruth_metrics.py), [book/code/tests/test_telemetry.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_telemetry.py), [book/code/ch11/datacard.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/datacard.py), [book/code/ch11/11_data_card.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch11/11_data_card.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
