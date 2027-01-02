# 10.7 The Same Filter, Many Estimators

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 424 to 433.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-same-filter-many-estimators/>

> **Key Idea**
>
> The Kalman filter is one corner of a family that differs in two ways: how much past the estimator keeps, and how often it re-linearizes. Ask which of the two changed before believing an optimizer beat a filter. Iterate first, widen the window second.

Everything this chapter has built so far is a *problem*: a state, a process model, one measurement row per satellite (eq. (10.4)), and the two covariances that say how much to trust each. The extended Kalman filter is not part of that problem. It is one way of solving it, chosen in section 4.2.4 and not revisited until now. The literature on this exact problem is full of alternatives that sound fundamentally different. They are not.

Two questions organize the whole family. How much of the past does the estimate still hold on to? And how often is the nonlinear model re-linearized? Table 10.3 places every estimator in this section against those two questions, including the one that avoids the second question altogether. This is more useful than a catalogue, because it says what each step buys and what it costs.

## 10.7.1 One axis, not a catalogue

The strongest form of that claim is a theorem. Take a sliding-window factor graph over this chapter’s problem, assume the state is Markov, and shrink the window to a single epoch. With matching measurement information, linearizations and prior treatment, the optimizer reduces algebraically to an iterated extended Kalman filter. Two-stage marginalization does what the filter’s covariance propagation does [303]. The result was demonstrated on tightly-coupled urban satellite and inertial data, which is this chapter’s own problem.

So the filter is not the alternative to the optimizer. It is the one-epoch corner of the same picture. The practical consequence is immediate. A comparison that reports an optimizer beating a filter has not, by itself, told you which of the two differences produced the gain: the longer memory or the repeated linearization. That is why this section does not accept the sentence “optimization beats filtering”, or its reverse.

Two points on this axis are already built in this book, under other names. Stochastic cloning (section 8.7.2) keeps exactly one extra epoch inside a filter so that a two-epoch measurement becomes expressible. The multi-state constraint filter family generalizes that to a short window of past poses, carried inside the filter’s own state, used and then dropped [224]. Neither is an optimizer and neither is a plain filter. Both keep more of the past without changing how often they re-linearize.

## 10.7.2 What each estimator keeps, and what it costs to keep it

Writing the window problem down once, with this chapter’s own factors in it, makes the rest concrete. Number the $W$ epochs currently held by $j = 1, \dots, W$, oldest first, and keep $k$ for the satellite index as eq. (10.4) uses it:

$$
\begin{aligned} \min_{\{\boldsymbol{x}_j\}_{j=1}^{W}}\; &\big\lVert \boldsymbol{r}^{\mathrm{prior}}(\boldsymbol{x}_1) \big\rVert^{2}_{\boldsymbol{\Lambda}} \;+\; \sum_{j=1}^{W-1} \big\lVert \boldsymbol{r}^{\mathrm{ins}}_{j} \big\rVert^{2}_{\boldsymbol{Q}_j^{-1}} \\ &\;+\; \sum_{j=1}^{W} \sum_{k \in \mathcal{S}_j} \frac{\big(\rho_{k,j} - \hat{\rho}_k(\boldsymbol{x}_j)\big)^{2}}{\sigma_{k,j}^{2}}, \end{aligned} \tag{10.7}
$$

where $\boldsymbol{r}^{\mathrm{prior}}$ is what the epochs already dropped left behind, weighted by their information $\boldsymbol{\Lambda}$. $\mathcal{S}_j$ is the set of satellites visible at epoch $j$, and $\hat{\rho}_k(\boldsymbol{x}_j)$ is the pseudorange eq. (5.1) predicts from that epoch’s state. $\sigma_{k,j}$ is the weight that section 10.4 already argued should come from what the receiver tells you about that satellite.

This is not a new objective. It is eq. (4.14), which section 4.2.5 derived for the attitude trajectory, written for this chapter’s problem instead. The residual $\boldsymbol{r}^{\mathrm{ins}}_{j}$ linking consecutive epochs is the preintegrated inertial increment of section 6.3 [87]. A clock residual goes with it, carrying eq. (10.3)’s process noise. The reference factors of the attitude problem have become one scalar range residual per satellite per epoch. Set $W = 1$, take a single Gauss-Newton step, and what comes out is the update this chapter has been running all along.

**Marginalization, and why memory is not free.** When the window slides forward, the oldest epoch has to leave. Deleting its graph node and incident factors without retaining their effect throws away evidence. Keeping it makes the problem grow without bound. *Marginalization* does neither. It eliminates the state and keeps its evidence as a prior on whatever that state was connected to, which is where the $\boldsymbol{\Lambda}$ term in eq. (10.7) comes from [298]. Algebraically it is a Schur complement of the problem’s information matrix. In covariance form the retained Gaussian marginal is simply the appropriate mean and covariance sub-block; section 11.6 distinguishes this operation from conditioning on a known removed state.

Marginalization is easy to confuse with the consider formulation of section 10.6. Consider keeps a state’s uncertainty while refusing to correct it. Marginalization keeps a state’s evidence while refusing to carry it at all.

Two costs come with it, and the first is smaller here than the literature will lead you to expect. Eliminating a state makes its neighbours mutually dependent, so every pair of states the eliminated one touched becomes directly coupled. The information matrix *fills in*, and a sparse problem stops being sparse [49]. What that costs is set by how many states the eliminated one touched, and in this chapter’s window that number is one. The oldest epoch’s range and clock residuals touch nothing but itself, and a single preintegrated inertial factor links it to its successor. Eliminating it therefore changes only that successor’s own block and creates no new edges at all. The window is block-tridiagonal before the marginalization and block-tridiagonal after it. Fill-in is real, but it arrives with landmarks, with loop closure, and with any factor that touches several epochs at once. It does not arrive with a chain.

The second cost is the one that matters here. The prior is computed at one linearization point and then frozen there, exactly like the fixed linearization point that section 10.2 required before a sequential update equals a stacked one. A window that re-linearizes everything inside itself is still anchored to a prior that cannot re-linearize.

**Re-linearizing only what moved.** Re-solving the whole window on every epoch repeats work that mostly did not change, because a new measurement typically moves a few variables and leaves the rest where they were. Incremental smoothing uses that directly. Keep the factorization, and update only the part the new measurement touched. Re-linearize a variable only when its estimate has moved far enough to make the old Jacobian wrong [151]. The per-epoch cost then depends on how much of the problem actually moved rather than on how long the system has been running. That is the single reason a batch-quality estimate can be affordable at all.

Table 10.3 puts the family side by side. Read the cost column against section 10.9, which prices this chapter’s own filter: everything here is quoted as a multiple of that filter’s per-epoch work.

One row in that table does not answer the second question. The unscented filter [148] keeps exactly what the extended filter keeps, one state and one covariance. But it forms no Jacobian at all, so there is nothing to re-linearize. It pushes a deterministic set of sample points, called sigma points, through the nonlinear model itself and reads the predicted mean and covariance off what comes back. Seen from the Gaussian-filtering side, Taylor linearization, statistical linearization and the unscented transform are three special cases of one framework whose moments are integrals against the prior [280]. The sigma points are one way of taking those integrals. The *never* in its re-linearization cell is therefore not the bottom rung of that axis. It is a different answer to why linearization hurts in the first place. This book never builds one, and the row is here because the literature is full of them.

**Table 10.3.** The estimator family as two questions. “Keeps” is the memory column: it is what the estimator must hold between epochs, and it is why a window is expensive in a way an iteration is not. Per-epoch cost is quoted as a multiple of the filter’s own, which section 10.9 prices. The output-age column describes the interface named in each row, rather than measured execution time. A window can return a current provisional estimate and an older finalized estimate (section 11.6). There is no accuracy column on purpose, because accuracy belongs to the data and not to the estimator. The measured comparison on this chapter’s own problem is table 10.4.

| Estimator | Keeps | Re-linearizes | Per-epoch cost | Output age |
| --- | --- | --- | --- | --- |
| Extended Kalman filter (section 4.2.4) | one state and its covariance | once, about the prediction | the reference | none |
| Iterated update | one state and its covariance | repeatedly inside one update, until the correction stops moving | the update repeated a few times; propagation unchanged | none |
| Unscented filter | one state and its covariance | never; propagates sample points instead of a Jacobian | a propagation per sample point, and no Jacobian to derive or debug | none |
| Fixed-lag smoother, window $W$ | $W$ states, plus the prior left behind by marginalization | every state in the window, every solve | about $W$ times the reference, per solver iteration | current provisional; older finalized |
| Full batch | every state since the start | everything, every solve | grows without bound with run length | the whole run |
| Incremental smoothing | every state, but re-solves only what moved | only variables whose estimate moved past a threshold | set by the affected subset, not by run length | none for the newest state |

**What the published comparison actually says.** One head-to-head study runs on this chapter’s exact problem: code pseudoranges fused with inertial data through an urban canyon, in both the loose and the tight arrangement [340]. Loosely coupled, the reported two-dimensional mean error falls from 9.14 m with the filter to 7.01 m with the optimizer. Tightly coupled, it falls from 8.03 m to 3.64 m. But both optimizer arms solve the entire 256 s record at once. So the study compares a filter against a full batch, and not against anything that was running in real time. Those numbers are means with standard deviations, which is that paper’s convention and not this book’s. Read them against each other and not against any percentile printed elsewhere in these chapters.

Two things in that paper matter more than the headline. The first is the mechanism its authors give, and it is not that optimization is inherently better. They attribute the gain to two things: the optimizer iterates, and it exploits the time correlation between measurements and states across the window. Each belongs to a different one of our two questions. A filter can iterate without retaining more trajectory nodes, though it still pays for the extra calculation. Exploiting time correlation is not free, because it requires keeping the past. A one-epoch estimator’s only alternatives are the two section 10.4 already gave: model the correlation with a state of its own, or difference it away.

The second is the window sweep, which is the part of the study most worth reading. With the window shrunk to one second, the error rises to 5.18 m. With thirty seconds it is 3.74 m. With the whole 256 s record, which is the batch arm the headline already quoted, it is 3.65 m. That paper reports its batch arm twice, as 3.64 m in its results table and 3.65 m in the sweep. The two sit one centimetre apart on a mean whose standard deviation is 2.84 m, so read them as one number and not as a result. Almost the whole gain arrives inside a modest window. The step from thirty seconds to the full batch buys under a tenth of a metre.

Look also at that one-second arm. At that setting the optimizer holds the current epoch and the one before it. Unlike the filter it is being compared against, it carries no prior forward from anything earlier. The study calls it an “EKF-like” estimator, meaning like a filter in how little past it holds rather than in how it holds it. It still reads 5.18 m against the same paper’s filter at 8.03 m. The arm holding *less* of the past is the one that wins. So whatever explains the difference has to lie in the other question, how often it re-linearizes, and the paper attributes it to the number of iterations. The two arms are separate implementations and differ in more than their iteration count. So this is a pointer, not a decomposition, but it points in the direction the two-question view predicts.

This book measures the same comparison on its own tightly-coupled problem, where the truth is exact by construction. It also measures the one column the literature does not publish. Accuracy and runtime are reported everywhere. Memory is reported almost nowhere for a satellite and inertial smoother. That is why a benchmark that measures accuracy, per-frame time and memory together on embedded hardware is cited so often, despite being a camera study [66].

Six arms run on sixty seconds of this chapter’s own scenario, three draws, with exact injected truth. They share the raw stream, $\boldsymbol{Q}$, $\boldsymbol{R}$, the initial state and covariance, and the same pseudorange row.

Two things about the scoring are not matched. The first is the scoring populations. Each draw has sixty-one measurement epochs and sixty-one scored filter states, but sixty-two nodes for each smoother, incremental and batch arm. The latent initial node and the first measurement state share the start timestamp. Both enter the smoother’s accuracy and normalized estimation error squared (NEES) pooling, which adds weight at startup. So this is not a comparison on matched measurement-epoch populations.

The second is what each arm knows when it is scored. The filter supplies its online estimate, the windows supply finalized historical estimates, and batch supplies the final whole-record trajectory. The window’s retired estimate includes observations assimilated while it lived, but excludes the new observation whose arrival triggered retirement. Accuracy therefore compares both estimation choices and available hindsight, as table 10.4 makes explicit.

Before reading those results, check the filter corner. With one retained epoch and one linearization, the Gaussian information update is algebraically the batch extended Kalman update under the same model and prior. The reference here uses the shipped filter’s batch measurement form, not its default per-satellite re-linearization (section 10.2). The measured maximum state difference is $1.3\times10^{-7}$ m. The program that produces the results refuses to emit them above $10^{-5}$ m, and a separate engine regression retains its stricter $10^{-6}$ m threshold. These are numerical checks, not a promise of bitwise identity. The smoother retains a $10^{-9}$ ridge in its process and normal equations, and finite precision matters when the first joint system is ill-conditioned.

The implementation also gets two kinds of bookkeeping right. First, its outgoing marginalization prior retains the local mean offset, and it summarizes a completely retiring window without rebuilding its already-used measurements. Those choices alter finite-window trajectories. Second, each reported position-and-velocity consistency score uses the full covariance marginal paired with that state’s accepted mean and information epoch. Only the first affects accuracy, and only for finite windows. The filter and full-batch accuracies do not depend on it.

**Table 10.4.** Six estimators on three sixty-second synthetic urban drives at one hertz, with exact truth and shared sensor inputs. Each draw scores sixty-one filter states versus sixty-two nodes per smoother arm, because the extra latent startup node enters both accuracy and NEES pooling. The scoring populations are therefore not matched by measurement epoch. Filter accuracy uses online states; window accuracy uses finalized states; batch uses the complete record. NEES uses each mean’s own full position-and-velocity covariance, averaged over seeds, then over correlated scored nodes. “Floats held” counts retained state entries plus their dense information matrix. Times are the first draw’s shared-desktop measurements, with a TeX build overlapping; they are not a controlled speed ranking. The horizon concerns historical finalization, not the solver’s provisional current output. Source: `book/code/09_methods.py`.

| Arm | P50 (m) | Max (m) | NEES | ms/epoch | Floats held | Horizon |
| --- | --: | --: | --: | --: | --: | --- |
| Filter, $W = 1$ epoch | 1.78 | 10.89 | 10.4 | 4.3 | 306 | none |
| Smoother, $W = 5$ s | 1.62 | 3.73 | 10.0 | 69 | 14 280 | 5 s |
| Smoother, $W = 15$ s | 1.47 | 2.37 | 11.4 | 199 | 83 810 | 15 s |
| Smoother, $W = 30$ s | 1.46 | 2.35 | 12.3 | 396 | 296 480 | 30 s |
| Incremental, $W = 30$ s | 1.46 | 2.35 | 12.3 | 384 | 296 480 | 30 s |
| Full batch | 1.39 | 2.35 | 12.4 | 435 | 1 111 970 | full record |

On this full run, the window improves both median and tail. Median horizontal error falls from $1.78$ m for the filter to $1.62$, $1.47$ and $1.46$ m at five, fifteen and thirty seconds. The corresponding worst errors fall from $10.89$ m to $3.73$, $2.37$ and $2.35$ m. The thirty-second median is $0.82$ times the filter’s, with much of that gain already present at fifteen seconds. These are pooled observations from one synthetic scenario, not a general law about which estimator is better.

The tail needs one more fact. The filter’s $10.89$ m is the first scored state of one draw, before the filter has settled, and after the first ten seconds its worst error is $2.89$ m. The windows shrink it by revising that state once later measurements are in. The five- and fifteen-second windows’ live output, the estimate they give as each epoch arrives, still carries the full $10.89$ m.

Batch reaches a median of $1.39$ m against the thirty-second window’s $1.46$ m, a ratio of $0.95$. That last gain is under a tenth of a metre, like the modest remaining gain in the published sweep above, although the two experiments have different data and error scales. Batch can use the whole minute to revise its earliest states; the fixed window cannot. More hindsight does not guarantee lower realized error. The thirty-second window’s maximum is slightly below batch’s, although both round to $2.35$ m. The incremental arm nearly matches the thirty-second window’s accuracy here. It implements the idea of threshold re-linearization; it is not a reproduction of a Bayes-tree solver. Across the six arms, the ninetieth-percentile errors range from $2.08$ to $2.57$ m.

The timing column holds only for the conditions of this run. BLAS and OpenMP were limited to one thread, but a full TeX preview build overlapped the run on the shared desktop. The filter’s $4.3$ ms is a whole-run time divided by its epoch count, while smoother medians come from individually timed epochs. Batch’s median and ninetieth-percentile times are $435$ and $721$ ms, against $396$ and $438$ ms for the thirty-second window. Neither these values nor their ratios establish a controlled algorithm speed ranking. They document the Python implementations under this load. An embedded budget needs a measurement on its intended hardware and schedule.

The memory comparison carries over to other machines better. The filter holds $306$ floats: its seventeen states and their covariance. The thirty-second window holds $296\,480$ and batch $1\,111\,970$ after one minute, counting the retained states and their dense joint matrix. This is not total resident memory. The measured resident-set difference is about $320$ MiB for batch, above an empty child process. The filter and the two shortest windows land at the measurement floor. Such a zero means below the noise of this baseline-subtracted method, not that an arm used no memory.

The covariance diagnostic asks a different question: does the reported uncertainty match the error? At each scored node it evaluates the position-and-velocity error with the matching full six-by-six marginal. It averages over the independent seeds, then takes a descriptive mean over that arm’s correlated node sequence. Those means range from $10.0$ to $12.4$. The nominal expectation is six, for zero-mean Gaussian errors with a correctly specified covariance (section 6.6), so all of them are above it. The scored samples are temporally correlated and the arms have different information horizons. These averages therefore neither certify consistency nor rank intrinsic calibration quality. The smallest median error does not by itself validate its reported uncertainty. Nor does this comparison identify a common model-error cause merely because $\boldsymbol{Q}$ and $\boldsymbol{R}$ were shared.

The short reproduction is a separate experiment: two twenty-second draws, each scoring twenty-one filter states versus twenty-two nodes per smoother arm. Its thirty-second window covers the entire record and therefore matches the batch accuracy. That is a fact about window length, not independent evidence that online and batch estimation are equivalent. Compared with a version that lacks this bookkeeping, the full-run window errors are lower, but the short run’s five- and fifteen-second ninetieth-percentile errors are higher. Correct bookkeeping does not guarantee that every realized accuracy statistic improves.

Finally, five iterations instead of one in the one-epoch arm move the state by at most $3.6$ mm in the full run. That measures the effect of iteration on this problem; it is not a comparison to an independent iterated-filter implementation. Iteration needs less retained history than widening the window. It still costs computation, and it should pass the same accuracy and resource checks before you adopt it.

> **Code Pointer: The window solver in `nvmt`**
>
> `book/code/sim/smoother.py` solves eq. (10.7) by fixed-lag Gauss-Newton. Window length, iterations and a re-linearization threshold set its arms in table 10.4. It reuses the row of `sim/tight.py`, so arms cannot differ by measurement model, and it runs the boot window of section 12.4. `tests/test_smoother.py` checks its one-epoch arm against the batch-form filter.

## 10.7.3 Switching models is a different question

Section 7.3.2 described a bank of filters running in parallel with mixing between them, and left the algebra for here. It is short, and one term that first implementations get wrong appears in it twice. What follows is the standard construction [35, 213], in this book’s notation.

Write $M$ for the number of models, $\mu_{i,k}$ for the probability that model $i$ is active at epoch $k$, and $\pi_{ij}$ for the assumed probability of switching from model $i$ to model $j$ between epochs. The cycle begins by asking, for each model $j$ about to run, where the bank’s belief should come from:

$$
\mu_{i|j,k-1} = \frac{\pi_{ij}\,\mu_{i,k-1}}{\bar{c}_j}, \qquad \bar{c}_j = \sum_{i=1}^{M} \pi_{ij}\,\mu_{i,k-1}. \tag{10.8}
$$

Each filter is then re-initialized from a blend of *all* the filters’ previous estimates, weighted by those mixing probabilities,

$$
\begin{aligned} \hat{\boldsymbol{x}}^{0j}_{k-1} &= \sum_{i=1}^{M} \mu_{i|j,k-1}\, \hat{\boldsymbol{x}}^{i}_{k-1}, \\ \boldsymbol{P}^{0j}_{k-1} &= \sum_{i=1}^{M} \mu_{i|j,k-1} \Big[ \boldsymbol{P}^{i}_{k-1} \\ &\qquad\qquad + \big(\hat{\boldsymbol{x}}^{i}_{k-1} - \hat{\boldsymbol{x}}^{0j}_{k-1}\big) \big(\hat{\boldsymbol{x}}^{i}_{k-1} - \hat{\boldsymbol{x}}^{0j}_{k-1}\big)^{\!\top} \Big]. \end{aligned} \tag{10.9}
$$

Each filter then runs its ordinary predict and update from that starting point. Its mode probability is refreshed in proportion to $\bar{c}_j$ times the likelihood its own innovation had under its own innovation covariance. The bank then reports one estimate,

$$
\begin{aligned} \hat{\boldsymbol{x}}_{k} &= \sum_{j=1}^{M} \mu_{j,k}\, \hat{\boldsymbol{x}}^{j}_{k}, \\ \boldsymbol{P}_{k} &= \sum_{j=1}^{M} \mu_{j,k} \Big[ \boldsymbol{P}^{j}_{k} \\ &\qquad\qquad + \big(\hat{\boldsymbol{x}}^{j}_{k} - \hat{\boldsymbol{x}}_{k}\big) \big(\hat{\boldsymbol{x}}^{j}_{k} - \hat{\boldsymbol{x}}_{k}\big)^{\!\top} \Big]. \end{aligned} \tag{10.10}
$$

Equation (10.10) is the equation section 7.3.2 warned about. Its second term is the probability-weighted spread of the members about the combined mean. Drop it, and a bank whose members disagree reports the confidence of a bank that agrees. The identical term appears in eq. (10.9), one step earlier in the same cycle, where it is easier to overlook because nothing downstream inspects $\boldsymbol{P}^{0j}$ directly. Omit it there and every filter begins the cycle more confident than the bank’s own disagreement justifies. That is the same defect in a place nobody is looking.

None of this is a point on the window axis. The model set is a separate question, and the two can be combined. Nothing in eqs. (10.8) to (10.10) cares what estimator each member of the bank is, only that each returns a mean and a covariance. A bank of smoothers is as legitimate as a bank of filters, and correspondingly expensive. Before reaching for either, recall what section 7.3.2 measured on a real pedestrian record. The bank did not beat the best single model chosen in hindsight. What it bought was not having to choose.

## 10.7.4 Which one to reach for

Take the moves in order of what they cost. That order is close to the inverse of the order people try them in.

Try iteration before retaining more history. Re-linearizing an update needs more computation but no additional trajectory nodes. Under the matching assumptions of the theorem above, a filter can do this part of a windowed optimizer’s calculation too. Its benefit still has to be measured.

Widen the window when the measurement errors are correlated in time. This is section 10.4’s correlated-error problem seen from the other side. A window can help because holding several epochs at once permits constraints across those epochs. Keeping the past does not itself model correlated observation noise. And stop widening early. The published sweep saturates well before the batch, and the marginalization prior at the back of the window is frozen at its own linearization point regardless of how long you make the window.

Consider incremental work before repeatedly solving the whole record. Batch provides a reference with more hindsight, not an accuracy ceiling. The nonlinear objective, its linearization and the chosen model do not guarantee an error ordering. Its final trajectory also has a different publication time from the filter’s online output.

And a filter still wins on a fixed small budget. The canonical statement of the trade comes from visual estimation rather than from this book’s sensors, so here it is in its own terms. Filtering keeps a niche at low processing budget, while keyframe optimization gives the most accuracy per unit of computing time [308]. Read that against section 8.3’s costing of an embedded model: a great deal of this book’s hardware lives in that niche.

Keeping the past has one more payoff, which section 6.9 promised. A measurement can arrive late, after the filter has already moved past the epoch it belongs to. That is genuinely awkward for a filter and needs dedicated machinery to handle properly [25]. For an estimator whose window still contains that epoch, it is not a special case at all: add the factor where it belongs and re-solve. Keeping the past is what makes revising it possible.

> **Rule of thumb**
>
> Iterate first, widen second, and go incremental before you go batch. If a comparison tells you an optimizer beat a filter, ask what changed: how much past it kept, or how often it re-linearized. Often part of the gain was available to the filter the whole time.

This section has two limits. First, everything above holds the measurement model fixed. Robustness to a measurement that is simply wrong is section 10.4’s subject, and it is a separate matter from this axis. Remember that when reading the literature: a comparison that changes the estimator and the outlier handling together has measured their sum. Second, nothing here carries landmarks or revisits a place the platform has already been. That is a larger problem with a different name, and section 10.10 names it as an open gap.

## References

[25] Yaakov Bar-Shalom. Update with out-of-sequence measurements in tracking: Exact solution. *IEEE Transactions on Aerospace and Electronic Systems*, 38(3):769–777, 2002. doi: [10.1109/TAES.2002.1039398](https://doi.org/10.1109/TAES.2002.1039398).

[35] H. A. P. Blom and Y. Bar-Shalom. The interacting multiple model algorithm for systems with Markovian switching coefficients. *IEEE Transactions on Automatic Control*, 33(8):780–783, 1988. doi: [10.1109/9.1299](https://doi.org/10.1109/9.1299).

[49] Nicholas Carlevaris-Bianco, Michael Kaess, and Ryan M. Eustice. Generic node removal for factor-graph SLAM. *IEEE Transactions on Robotics*, 30(6):1371–1385, 2014. doi: [10.1109/TRO.2014.2347571](https://doi.org/10.1109/TRO.2014.2347571).

[66] Jeffrey Delmerico and Davide Scaramuzza. A benchmark comparison of monocular visual-inertial odometry algorithms for flying robots. In *2018 IEEE International Conference on Robotics and Automation (ICRA)*, pages 2502–2509. IEEE, 2018. doi: [10.1109/ICRA.2018.8460664](https://doi.org/10.1109/ICRA.2018.8460664).

[87] Christian Forster, Luca Carlone, Frank Dellaert, and Davide Scaramuzza. On-manifold preintegration for real-time visual-inertial odometry. *IEEE Transactions on Robotics*, 33(1):1–21, 2017. doi: [10.1109/TRO.2016.2597321](https://doi.org/10.1109/TRO.2016.2597321). Preprint: [arXiv:1512.02363](https://arxiv.org/abs/1512.02363).

[148] Simon J. Julier and Jeffrey K. Uhlmann. Unscented filtering and nonlinear estimation. *Proceedings of the IEEE*, 92(3):401–422, 2004. doi: [10.1109/JPROC.2003.823141](https://doi.org/10.1109/JPROC.2003.823141).

[151] Michael Kaess, Hordur Johannsson, Richard Roberts, Viorela Ila, John J. Leonard, and Frank Dellaert. iSAM2: Incremental smoothing and mapping using the Bayes tree. *The International Journal of Robotics Research*, 31(2):216–235, 2012. doi: [10.1177/0278364911430419](https://doi.org/10.1177/0278364911430419).

[213] E. Mazor, A. Averbuch, Y. Bar-Shalom, and J. Dayan. Interacting multiple model methods in target tracking: A survey. *IEEE Transactions on Aerospace and Electronic Systems*, 34(1):103–123, 1998. doi: [10.1109/7.640267](https://doi.org/10.1109/7.640267).

[224] Anastasios I. Mourikis and Stergios I. Roumeliotis. A multi-state constraint Kalman filter for vision-aided inertial navigation. In *Proceedings 2007 IEEE International Conference on Robotics and Automation*, pages 3565–3572. IEEE, 2007. doi: [10.1109/ROBOT.2007.364024](https://doi.org/10.1109/ROBOT.2007.364024).

[280] Simo Särkkä. *Bayesian Filtering and Smoothing*. Cambridge University Press, 2013. ISBN 978-1-107-03065-7. doi: [10.1017/CBO9781139344203](https://doi.org/10.1017/CBO9781139344203).

[298] Gabe Sibley, Larry Matthies, and Gaurav Sukhatme. Sliding window filter with application to planetary landing. *Journal of Field Robotics*, 27(5):587–608, 2010. doi: [10.1002/rob.20360](https://doi.org/10.1002/rob.20360).

[303] Baoshan Song, Ruijie Xu, Zhi Zhan, and Li-Ta Hsu. Degeneration of sliding-window factor graph optimization into iterated extended Kalman filtering. *npj Wireless Technology*, 2(1):58, 2026. doi: [10.1038/s44459-026-00069-4](https://doi.org/10.1038/s44459-026-00069-4). Article number 58. Open access, CC BY 4.0. Preprint: [arXiv 2511.00306](https://arxiv.org/abs/2511.00306) (v1 2025-10-31, v2 2026-06-01).

[308] Hauke Strasdat, J. M. M. Montiel, and Andrew J. Davison. Visual SLAM: Why filter? *Image and Vision Computing*, 30(2):65–77, 2012. doi: [10.1016/j.imavis.2012.02.009](https://doi.org/10.1016/j.imavis.2012.02.009).

[340] Weisong Wen, Tim Pfeifer, Xiwei Bai, and Li-Ta Hsu. Factor graph optimization for GNSS/INS integration: A comparison with the extended Kalman filter. *NAVIGATION*, 68(2):315–331, 2021. doi: [10.1002/navi.421](https://doi.org/10.1002/navi.421).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Same Filter, Many Estimators", Section 10.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-same-filter-many-estimators/

```bibtex
@incollection{mohamed2026nvmt-10-7-the-same-filter-many-estimators,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Same Filter, Many Estimators}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {424--433},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-same-filter-many-estimators/}
}
```

## For AI agents

- What this is: Section 10.7 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-same-filter-many-estimators/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/the-same-filter-many-estimators/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
