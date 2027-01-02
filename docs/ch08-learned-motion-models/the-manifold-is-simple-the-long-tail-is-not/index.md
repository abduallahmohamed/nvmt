# 8.2 The Manifold Is Simple; the Long Tail Is Not

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 8, Learned Motion Models. Printed pages 292 to 297.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/the-manifold-is-simple-the-long-tail-is-not/>

> **Key Idea**
>
> Most motion is nearly constant velocity, so a simple kinematic model already handles the bulk, and an average error mostly measures that easy part. Any value a learned model adds would sit in the tail: stops, turns, stairs, and carry changes.

The rest of this chapter rests on one claim: the manifold of real motion, the set of motions a platform actually makes, is simple. For most of the time that any platform spends moving, it moves at nearly constant velocity, in nearly the direction it was moving a moment earlier. That is not a simplification made for tractability. It is a property of bodies with mass, actuated by finite forces, doing tasks that reward smooth motion. It is why the two-line model of section 7.2.1 is far harder to beat than its simplicity suggests.

Two consequences follow. One is about averages, and the other is about where a learned model can be worth something.

Start with averages. If most windows in a dataset are nearly constant velocity, then a large share of the total error in any aggregate metric comes from windows a constant-velocity model already handles well. How large a share has to be measured. But a tail holding a tenth of the windows at ten times the bulk’s error carries as much error as the other nine tenths put together. So this chapter reports the shape of the distribution and does not assume it.

The shape is badly lopsided. We scored the constant-velocity model over $1011$ one-second windows from a subject held out of training, with the baseline fed the state a tracker would actually hold, not the reference trajectory. Its median error is $0.29\,\mathrm{m}$ and its ninetieth percentile $0.62$. Now cut that same distribution at its own upper decile, which is the definition of the tail this section adopts below. The median is $0.28\,\mathrm{m}$ in the bulk and $0.79$ in the tail, and the tail’s own ninetieth percentile is $1.33$. So the hard tenth costs about three times the bulk median, and the hard tenth of that hard tenth about five times it, on a corpus that contains no running at all.

Whatever that ratio is, averaging hides the tail. A model that is dramatically better on the hard tenth of the data and merely equal on the easy nine tenths moves the mean by a tenth of its improvement. The reverse is worse: a model slightly better in the bulk and catastrophically worse in the tail can win on the mean and lose in production. An aggregate error number on motion data is dominated by the part of the problem nobody needed help with.

The second consequence is that any engineering value would sit in the tail, and the tail can be listed. Starts and stops, where the model has to decide that the platform is not moving. Turns, where the direction of travel and the device’s own orientation change together. Stairs, where the vertical channel for once carries real signal. The pocket-to-hand transition, where the same walk produces a completely different signal. And the platform-specific quirks that no hand-written model encodes. No aggregate metric exposes these situations, and they are exactly where a learned model could be worth paying for.

**An operational definition of the tail.** A list of examples is not a definition. The forecasting literature supplies one: score every window by the error that a linear extrapolation makes on it, then define the tail as the upper quantiles of that score [205]. The definition is circular in a useful way. It says the hard cases are exactly the cases where the model you are trying to beat fails, which is the only definition that makes the comparison fair. It also makes the tail a computable subset of any dataset and not a matter of taste. Two people can disagree about a model and still agree about which windows they are arguing over.

**What the literature can and cannot lend this argument.** Two results support the claim. A constant-velocity model, given only the recent positions of a pedestrian, outperforms a collection of published neural predictors on the standard benchmarks of its field [285]. And the difficulty score just described was introduced precisely to expose how much of a benchmark’s headline number comes from its easy majority [205].

Both are trajectory-forecasting results: they predict future positions from past positions. That is not the problem this chapter solves; it is the subject of chapter 9. They are evidence that a simple bulk with a heavy tail is a property of how people and vehicles move, not an artifact of one dataset or one sensor. They are not evidence about inertial displacement regression, and this book does not use them that way. For that, the support is the measured distribution of our own corpus, in fig. 8.2.

First the numbers behind that figure. They cover $17{,}923$ one-second windows from six tracks and two subjects, with speed taken as net displacement over the window. The median window speed is $1.30\,\mathrm{m/s}$ and the ninetieth percentile is $1.53\,\mathrm{m/s}$. The gap between a typical window and a brisk one is about a quarter of a metre per second, and the fastest window in the entire corpus reaches $1.84\,\mathrm{m/s}$. Direction is nearly as tight: half of the walking windows turn by less than $15^\circ$ over their second, and nine in ten by less than $56^\circ$.

Some of that narrowness comes from the recording, not from human motion in general, because this corpus contains one carry mode, two people, and no running at all. The width of this particular distribution does not generalize. What generalizes is that the distribution has a dense interior, and that a model spends almost all of its evaluation there.

Figure 8.2 shows the same thing in one picture. In the dense core the per-window speed sits in a narrow band around a walking pace and the heading barely turns. Everything else is spread thinly around it.

You might expect the hard windows to be the fast ones. They are not. The windows in the baseline’s own worst decile have a median speed of $1.36\,\mathrm{m/s}$ against $1.33$ in the bulk. That difference has no practical size on a corpus whose whole speed range is a few tenths of a metre per second wide. The error is large where the motion stops resembling the model, and speed does not measure that resemblance. This is why the tail is defined by the baseline’s error and not by a range of speeds. It is also why the per-pocket breakdown in section 8.6 describes the corpus and does not explain the difficulty.

![The motion manifold, measured. Each cell counts the one-second windows of a real pedestrian corpus that share a speed and a heading change, with the horizontal axis the speed the platform held over the window.](../img/07_manifold.svg)

**Figure 8.2.** The motion manifold, measured. Each cell counts the one-second windows of a real pedestrian corpus that share a speed and a heading change, with the horizontal axis the speed the platform held over the window. The dense core holds most of the windows and is the near-constant-velocity motion that the baseline of section 7.2.1 already handles well. The sparse region around it holds the starts, turns, and transitions a deployed system actually fails on. The stops sit in the greyed strip at the left, where there is no displacement and so no heading to change. The baseline’s error is reported per speed bucket in fig. 8.5 and not overlaid here, because it is scored on a different windowing and merging the two would imply a correspondence that does not exist. An aggregate error metric averages over this whole picture, which is why it says so little. Source: `book/figures/07_manifold.py`.

That picture shapes the rest of the chapter. Section 8.6 is long because only a per-pocket report summarizes an error distribution of this shape honestly. Section 8.5 matters more than another point of benchmark accuracy, because a model that knows when it is in the tail is worth more to a filter than a model that is slightly better in the core. And the case study reports a table, because a single number would give you nothing to act on.

> **Warning: The headline number is measuring the easy part**
>
> A single mean or root-mean-square error is dominated by the bulk a two-line kinematic model already handles. Two models with equal mean error can differ where it counts: one degrades gracefully through a stop, the other invents motion. Never ship on an aggregate. Ask for the per-pocket breakdown and the two scalars of section 8.6; if a paper gives only the aggregate, treat the tail as unknown.

**A prediction this chapter is willing to be judged on.** The claim makes a prediction about the case study at the end of this chapter, and it can fail. A modestly sized model trained on part of half an hour of handheld walking, which is nearly all bulk, should not beat a well-tuned constant-velocity model in the bulk. If it does not, the claim holds; the experiment has not failed. Such a model has to prove its worth in the tail: at the stops, through the turns, and when its input degrades.

The prediction was written down before the experiment ran, and it held on both of the folds this corpus supports. Train on the first walker and score on the second, in the frame a deployed system would actually have to work in. The learned model’s median per-window error is $0.65\,\mathrm{m}$ against the tuned constant-velocity baseline’s $0.29$. Swap the two walkers and the order is the same, $0.52$ against $0.35$ over $764$ windows. The classical model is ahead on both, and the three speed buckets populated well enough to report in both folds agree with it. That agreement is worth more than either figure on its own. A corpus of two people supports exactly two folds, so a result that appeared in one and vanished in the other would be a statement about a walker, not about the models.

Inside a filter, with sixty seconds of satellite fixes masked, the picture changes but does not reverse. Letting the filter coast gives a median of $64.5\,\mathrm{m}$ across outage placements. With the heading taken from the tracker’s own course estimate, constant velocity brings that to $16.19\,\mathrm{m}$ and the recalibrated learned model to $17.14$. With the course at the last fixes carried through the gap by the yaw gyro, the pair is $12.91$ and $14.84$. Given the reference course, which no device has, it is $10.10$ and $10.63$, and that pair is a bound, not a result.

The learned model wins one of the four placements under each heading source, and at another placement coasting beats every increment. Those observations do not establish statistical equivalence or a population ranking. Section 8.8 reports the whole sweep. The coasting spread in it is nearly eighteenfold, and the sweep does not separate the effect of the incoming state from the motion inside each gap.

The two evaluations also test different things. Per-window error measures a predictor on supplied deployment-style inputs. The outage comparison measures accumulated filter error, with the frame of each increment supplied and then treated as exact. Neither result alone establishes how a filter would perform if it modelled the error in its own heading.

**The tail, with both models on the same diet.** Now apply the operational definition above to this corpus, with both models fed the same inputs. Everything in this paragraph is cut on the first of the two folds. On the second fold the speed buckets and the bulk agree. The tail there is a tie: the learned model is ahead by less than one per cent, well inside the spread between training runs. So neither fold shows the learned model winning the tail.

The baseline leads in both halves under either cut. First cut the held-out windows at the ninetieth percentile of the classical baseline’s own error, as that definition prescribes. The baseline leads $0.28$ against $0.63\,\mathrm{m}$ in the bulk, and $0.79$ against $0.82$ in the tail. Cut instead at the ninetieth percentile of the *learned* model’s error, the cut most favourable to it, and the tail gap widens, $0.32$ against $1.17$. So the learned model does not prove its worth in the tail here either, and the prediction of this section holds a second time. Half an hour of one carry mode has the least data exactly where the tail is, so a model fit to part of it knows least precisely where it would be worth the most. The training seeds make the point more strongly than the medians do. Across five training runs the learned model’s tail error spans $0.75$ to $0.88\,\mathrm{m}$ against the baseline’s fixed $0.79$. The single seed that beats the baseline in the tail beats it by less than the spread between seeds. A result that does not survive a change of seed is not a result.

The same split shows something more useful than a winner. The two models have largely disjoint failure modes, with a minority of windows that are hard for both. Of the $102$ windows in each model’s tail, $23$ are shared, against the $10$ or so that chance alone would place in both. That excess is real, about $2.2$ times what independence would give. So the failures are largely disjoint but not independent. The other fold says the same thing more strongly, at $5.0$ times chance. The two folds hold different numbers of windows, so do not compare their raw overlap counts, $23$ and $39$. Only the multiples of chance can be compared, because each is already measured against its own fold’s chance baseline.

More than three quarters of each model’s worst windows, $77$ percent of them, are nonetheless ordinary windows for the other model. Each model is nearly indifferent to what defeats the other. The classical baseline degrades by a factor of $1.08$ on the learned model’s worst windows, and the learned model by $1.29$ on the baseline’s. On their *own* worst windows they degrade by $2.86$ and $1.91$. They are wrong in different places, which is the honest argument for carrying both and routing between them, and it needs neither model to win.

The per-pocket table of section 8.6 agrees on who leads. The baseline leads in every bucket holding enough windows to report, on both folds. The single bucket where the learned model comes out ahead holds fifteen windows, below this chapter’s own minimum for quoting a pocket at all.

A comparison reported as a winner and a loser hides how close the race was, so report the size of a win as well. In the tail of the first fold, the margin between the two is three percent. In the bulk of the same fold it is a hundred and twenty-eight percent. Both are in the same units on the same windows, so one calibrates the other. A hundred and twenty-eight percent is what a real difference between these two models looks like, and three percent is close to a tie.

## References

[205] Osama Makansi, Özgün Çiçek, Yassine Marrakchi, and Thomas Brox. On exposing the challenging long tail in future prediction of traffic actors. In *2021 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 13127–13137, 2021. doi: [10.1109/ICCV48922.2021.01290](https://doi.org/10.1109/ICCV48922.2021.01290).

[285] Christoph Schöller, Vincent Aravantinos, Florian Lay, and Alois Knoll. What the constant velocity model can teach us about pedestrian motion prediction. *IEEE Robotics and Automation Letters*, 5(2):1696–1703, 2020. doi: [10.1109/LRA.2020.2969925](https://doi.org/10.1109/LRA.2020.2969925). Preprint [arXiv:1903.07933](https://arxiv.org/abs/1903.07933).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Manifold Is Simple; the Long Tail Is Not", Section 8.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/the-manifold-is-simple-the-long-tail-is-not/

```bibtex
@incollection{mohamed2026nvmt-8-2-the-manifold-is-simple-the-long-tail-is-not,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Manifold Is Simple; the Long Tail Is Not}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {292--297},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/the-manifold-is-simple-the-long-tail-is-not/}
}
```

## For AI agents

- What this is: Section 8.2 of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/the-manifold-is-simple-the-long-tail-is-not/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/the-manifold-is-simple-the-long-tail-is-not/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
