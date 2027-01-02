# 11.9 Case Study: The Same Walk, Different Arrival Times

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 467 to 472.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/case-study/>

> **Key Idea**
>
> One real walk, seven ways of handling late fixes. Replay with enough history to admit every fix matches the in-order available-now reference. At walking speed that buys little accuracy over the naive shortcut, and on this walk dropping late fixes is far worse. At car speed replay is better on every one of 22 drives. Correct timing and better accuracy are different claims.

The experiment changes when evidence arrives while leaving what it says unchanged. All seven arms receive the same prepared pedestrian recording, sensor values and acquisition epochs; only their treatment of the injected delivery schedule differs. A separate small Gaussian problem tests the mean and covariance algebra, where a correct answer can be established independently of route accuracy.

**A real walk with an injected delivery schedule.** The recording is ULISS S1/TEST_01, distributed under the Etalab Open License 2.0 [93]. The experiment reuses the prepared inertial stream, satellite fixes and independent foot-mounted reference from section 6.11. Original host-arrival times are absent, so every delivery delay below is injected; none measures receiver or operating-system latency. The prepared cache has already resampled the auxiliary inertial channels onto the accelerometer timeline and decimated the native 200 Hz inertial recording to 50 Hz. The 180 s clip begins at the first actual GNSS fix, 0.777445 s into the original inertial timebase. The experiment therefore tests delayed fix handling on that prepared recording, rather than a raw multirate sensor driver. Its 1,801 current-state outputs lie on a common 10 Hz grid; 1,700 outputs remain after excluding the first 10 s for the error summaries.

**One adapter and one prior.** Every real-data arm uses the same checkpointable, loosely coupled inertial EKF. Its nominal state contains position, velocity, a unit quaternion, and gyroscope and accelerometer biases; its error covariance is $15\times15$. The adapter reuses the tracker’s process and GNSS measurement models, with a Joseph covariance update and a first-order right-error attitude reset. Event-boundary splitting and checkpoint restoration are additional machinery. Consequently this is a shared model comparison within this experiment, not a numerical rerun of the historical tracker results in chapter 6.

The first actual GNSS fix initializes position and velocity at its acquisition epoch. The available acceleration supplies tilt, heading starts at the zero convention with broad uncertainty, and both bias estimates start at zero. The common prior and tuning are recorded in the emitted cache. The bootstrap fix is excluded from subsequent updates. The foot reference supplies neither an initial state nor an update.

The prepared inertial samples are held over their declared intervals, and every arm and correctness reference visits the same integration grid, including event boundaries. The real INS uses a first-order discretization: this shared grid matters because its propagation does not have the exact split-interval identity of the linear fixture below. Each GNSS candidate attempts a position correction and then, if that gate passes, a velocity correction. All arms share the recorded measurement uncertainties, the same `ULISS_REAL_CFG` tuning and the same position gate, whose configured squared Mahalanobis threshold is 100.

**A disclosed tail, not measured hardware latency.** Number the 177 post-bootstrap fixes by $i=1,\ldots,177$. The base delay is $0.15+0.05(i\bmod4)$ seconds. Every fifth fix instead has zero delay; every seventeenth has 0.8 s, every twenty-ninth 1.5 s, and every forty-seventh 2.5 s, with later rules taking precedence. The resulting injected latency has median 0.20 s, mean 0.297 s, P90 0.80 s and maximum 2.50 s. No fix measured in the last 2.5 s of the clip is used, so that the last arrivals can drain. Deliveries are processed at their exact injected arrival epochs.

The wrong-current arm stamps each delivered fix with its arrival epoch and corrects the current state. Drop-late admits only the zero-delay fixes. The five replay arms admit fixes within histories of 0.25, 0.5, 1, 2 and 3 s, respectively, inserting each at its acquisition epoch and replaying every subsequent candidate and propagation. All checkpointed quantities, including covariance, are restored; state-dependent gates are recomputed. The 3 s history admits the entire injected tail.

**Compare the same available information.** At every common output epoch, an available-now reference processes in acquisition order only the fixes that have already arrived. That is the correctness reference for the all-admitted replay arm. The implementation reuses a prefix preceding the earliest unavailable observation and reconstructs the remaining suffix; seven additional fresh-from-origin audits check that optimization. Across this run, the recorded maximum difference between 3 s replay and the available-now reference is zero in every nominal-state component and covariance entry. All seven audits also record zero difference. This establishes numerical agreement for this run and implementation, rather than a proof that any nonlinear replay scheme is exact.

A separate no-delay trajectory is a counterfactual with earlier information. It is not ranked as a fair online competitor. It supplies the common scoring frame: one rigid planar rotation and translation, without scale, aligns the independent foot reference to that no-delay trajectory over the full clip. The same alignment is applied to every arm. This retrospective fit never enters a filter, but it conditions the reported route errors. The foot reference is independent, not exact truth; these results support no NEES or uncertainty-coverage claim.

**Table 11.2.** Same ULISS clip, common current output epochs and one common reference alignment. Horizontal errors are in meters, over the 1,700 scored outputs. Counts refer to 177 unique post-bootstrap fixes. “Admitted” records the temporal policy; it does not mean passing an innovation gate. No admitted position candidate is gated out in this run. The delivery schedule is injected.

| Policy | P50 (m) | Mean (m) | P90 (m) | Max (m) | Admitted | Too old |
| --- | --: | --: | --: | --: | --: | --: |
| Wrong current | 1.50 | 1.52 | 2.69 | 3.26 | 177 | 0 |
| Drop late | 2.49 | 5.11 | 13.04 | 64.46 | 32 | 145 |
| Replay 0.25 s | 1.51 | 1.62 | 2.90 | 4.54 | 127 | 50 |
| Replay 0.5 s | 1.68 | 1.73 | 2.92 | 4.64 | 158 | 19 |
| Replay 1 s | 1.62 | 1.68 | 2.88 | 4.23 | 168 | 9 |
| Replay 2 s | 1.61 | 1.68 | 2.84 | 4.22 | 174 | 3 |
| Replay 3 s | 1.47 | 1.61 | 2.88 | 4.22 | 177 | 0 |

![Correct timing does not guarantee a smaller error on one recording. (a) Arrival-as-epoch and 3 s replay both admit all 177 post-bootstrap fixes; replay has a lower median but higher mean, P90 and maximum.](../img/10_timing_results.svg)

**Figure 11.3.** Correct timing does not guarantee a smaller error on one recording. (a) Arrival-as-epoch and 3 s replay both admit all 177 post-bootstrap fixes; replay has a lower median but higher mean, P90 and maximum. The drop-late note retains its adverse outcome and smaller admitted population. (b) Injected GNSS latency, not measured device latency. (c) Points label replay horizons: admitting more of the tail costs more numeric payload. This counts checkpoints and measurements, excluding Python overhead, input, master-grid and output arrays, and lifetime audit/identity records; it is not resident memory. ULISS S1/TEST_01 supplies real prepared 50 Hz inputs; delivery is synthetic. Errors use 1,700 common current epochs over $[10.877,180.777]$ s in the original inertial timebase against the shared retrospectively aligned independent foot reference. No series is decimated; no live publication age or deadline is measured. Source: `book/figures/10_timing_results.py`.

The result in table 11.2, shown directly in fig. 11.3, is mixed. The correctly timed 3 s replay has a median about 3 cm below wrong-current, but its mean, P90 and maximum are all larger. Increasing history does not improve accuracy monotonically either. This run does not identify the cause of those differences, and correct timestamp semantics are not an accuracy theorem for one imperfect nonlinear model and reference. They do ensure that the correction refers to the physical time described by the observation. The available-now audit tests that property without substituting route error for a correctness test.

One slow walk is also the kindest case for the shortcut. The injected latency averages 0.3 s, so a late fix is stale by about a third of a meter at walking pace, and by more than seven meters in a car at 25 m/s. Repeating the comparison with the same injected delays shows it. On all six walks of this corpus, replay has the lower P90 on four and the shortcut on two. On 22 real car drives of about a minute each [283], with fixes thinned to one per second, replay has the lower median and the lower P90 on every drive. The median drive’s P90 is 1.6 m with replay and 8.4 m with the shortcut.

Dropping every delayed fix rejects 145 of 177 observations, or 81.9%, and produces a 64.46 m maximum error on this clip. The history sweep exposes the rejected tail directly: the 0.25 s arm discards 50 fixes, the 1 s arm discards nine, and the 3 s arm discards none. That is an information-budget result. Its costs must be read alongside the errors.

**The retained history has a measured cost.** Table 11.3 counts work over the full 180 s clip, including initialization-time outputs excluded from the error summaries. A candidate evaluation includes the position gate and its possible position/velocity corrections; it is not a count of scalar observations. Repeated evaluations are replay work, not newly admitted evidence. For example, 3 s replay admits 177 unique fixes but evaluates 189 candidates.

**Table 11.3.** Work and retained numeric payload for the full clip. Runtime is the median of three serial offline runs on a shared Apple M3 desktop with Python 3.13.1 and NumPy 2.1.3; Basic Linear Algebra Subprograms (BLAS) thread limits are one. Payload is a defined subset of storage, not resident memory. Execution time, injected transport delay and output age are separate quantities.

| Policy | Propagations | Candidates | Checkpoints | Bytes | Time (s) |
| --- | --: | --: | --: | --: | --: |
| Wrong current | 11 118 | 177 | 1 | 1 928 | 4.35 |
| Drop late | 11 118 | 32 | 1 | 1 928 | 5.48 |
| Replay 0.25 s | 12 058 | 127 | 19 | 36 984 | 4.72 |
| Replay 0.5 s | 12 492 | 158 | 35 | 67 832 | 5.87 |
| Replay 1 s | 12 932 | 168 | 66 | 127 600 | 6.94 |
| Replay 2 s | 13 458 | 180 | 128 | 247 488 | 6.73 |
| Replay 3 s | 13 907 | 189 | 190 | 367 376 | 10.19 |

Checkpoints and retained candidates are pruned to the declared history, with one earlier boundary checkpoint kept for insertion. The table reports peak checkpoint counts and peak numeric bytes for checkpoints and measurement payload, including the base state. It excludes Python object overhead, preloaded inputs, the master integration grid, output arrays, and lifetime identity/audit metadata. That last record still grows with the stream; a production implementation needs its own bounded or persistent duplicate-detection policy. A bounded checkpoint window alone does not bound the whole program’s memory.

The timings include scheduling, checkpoint copies and result collection. They exclude file input/output (I/O), reference construction, scoring and cache writing. A short warmup precedes three serial repetitions on a shared desktop; the host was not reserved, and concurrent activity, thermal conditions and scheduling were not controlled. Repeat variation is substantial: the 3 s replay arm took 7.66–11.20 s across its three runs. These measurements establish neither a stable ranking of arm runtimes nor a worst-case execution-time bound. Per-call distributions are also emitted for inspection. The interface requests the current physical state epoch; live wall-clock publication age was not measured, and the offline runtimes establish no real-time guarantee.

The emitted position innovation statistic is the squared Mahalanobis residual before its correction, at the epoch selected by the arm. Diagnostics retain the latest chronological version after replay. Pooling original and replayed copies would count the same evidence repeatedly. These values are useful for inspection, but they are not independent samples or a consistency certificate.

**A small exact problem tests the covariance.** The separate six-second linear fixture has $\boldsymbol{x}=[p,v]^{\!\top}$, with position in meters and velocity in meters per second. Over interval $\Delta t$,

$$
\begin{gathered} \boldsymbol{F}(\Delta t)=\begin{bmatrix}1&\Delta t\\0&1\end{bmatrix},\\ \boldsymbol{Q}(\Delta t)=q \begin{bmatrix}\Delta t^3/3&\Delta t^2/2\\\Delta t^2/2&\Delta t\end{bmatrix}, \qquad q=0.2\;\mathrm{m^2/s^3}. \end{gathered}
$$

This is continuous white acceleration, with zero known input, not one random acceleration held constant over each interval. Its transition and process covariance do satisfy the split-interval identities. The initial mean is $[0,1.5]^{\!\top}$ and the covariance is $\operatorname{diag}(4,1)$ in the corresponding position–velocity units. The seed is 20260912. Known-input ticks are 200 Hz; 49 position observations occur at $0.103+0.1i$ seconds, beginning at $i=0$, with variance $0.25\,\mathrm{m^2}$. One independent velocity observation at a shared epoch has variance $0.04\,\mathrm{m^2/s^2}$.

The fixture compares replay with a covariance-form historical-state window, each retaining 2 s, against chronological processing of the same arrived, admitted events. Historical nodes are created at their scheduled epochs, retain the full joint covariance and are marginalized by selecting the retained covariance blocks. This is a genuine linear Gaussian trajectory window, but it has no nonlinear optimizer or relinearization. There is no real-data 15-state clone or smoother arm in the comparison above.

Replay records zero maximum difference from the chronological calculation. The historical window’s largest componentwise mean difference is $1.42\times10^{-13}$, and its largest covariance-entry difference is $1.11\times10^{-14}$; both pass the declared componentwise $10^{-9}$ tolerance. This single seeded fixture checks numerical equivalence, not Monte Carlo coverage. Unlike the real-data delivery loop, it collects arrivals on a 0.05 s output grid, so its processing age can include an additional collection interval beyond transport delay.

The scalar witness reproduces section 11.5: the current marginal variance after the old-state correction is $1.8\,\mathrm{m^2}$, whereas conditioning on an exactly known past would give $1.0\,\mathrm{m^2}$. Behavioral tests additionally exercise duplicate delivery, future timestamps, time reversal, expired history, split-interval covariance and an intervening velocity correction whose omission changes the answer. Together these witnesses test the error bookkeeping that a route plot cannot establish.

> **Code Pointer: Reproduce the timing experiments**
>
> From the repository root run `python3 book/code/10_timing_fusion.py`; the implementation is `book/code/timing/` (`ReplayFilter`, `HistoricalKF`, `TimingINS`). It writes the scalar, linear and ULISS `10_timing_*` caches; sidecars record configuration, input and source hashes and the license chain. Tests: `book/code/tests/test_timing.py`. `NVMT_FAST=1` writes separate smoke-test caches (three-second fixture, 30-second clip), not the numbers printed here.

## References

[93] Hanyuan Fu. Pedestrian inertial navigation dataset with wearable sensor. Dataset, version 2.1, Recherche Data Gouv (Université Gustave Eiffel), 2023. <https://doi.org/10.57745/ZCBIIB>

[283] Harald Schäfer, Eder Santana, Andrew Haden, and Riccardo Biasini. A commute in data: The comma2k19 dataset. [arXiv:1812.05752](https://arxiv.org/abs/1812.05752), 2018.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Case Study: The Same Walk, Different Arrival Times", Section 11.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/case-study/

```bibtex
@incollection{mohamed2026nvmt-11-9-case-study,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Case Study: The Same Walk, Different Arrival Times}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {467--472},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/case-study/}
}
```

## For AI agents

- What this is: Section 11.9 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/case-study/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/case-study/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
