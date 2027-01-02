# 8.1 Learned Motion Models with the Inertial Stream as Input

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 8, Learned Motion Models. Printed pages 281 to 291.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/learned-motion-models-with-the-inertial-stream-as-input/>

> **Key Idea**
>
> A learned motion model does not learn to navigate. It reads a short window of inertial samples and reports how far the platform moved, with an uncertainty, for the filter to fuse. Frame, input rate, and training data matter more than the network.

A learned motion model answers a narrower question than the name suggests. It does not learn to navigate. It receives a short window of conditioned inertial samples and reports how far the platform moved over that window, and how uncertain that number is. The filter of section 6.2 then treats the answer as it treats any other measurement. That narrowness is the design’s main virtue. Regressing a displacement over a second of data is a supervised problem with a bounded output and a well-posed target. It leaves position, heading, and bias estimation with the estimator, which is already good at them.

> **Definition: Learned motion model**
>
> A *learned motion model* is a function $f_{\boldsymbol{\theta}}$, fit to data, that maps a window of conditioned inertial samples to a motion increment and an uncertainty for that increment, expressed in a frame the filter can use. Writing the window ending at time $k$ as $\boldsymbol{w}_k$,
>
> $$
> (\hat{\boldsymbol{d}}_k,\ \boldsymbol{R}_k) = f_{\boldsymbol{\theta}}(\boldsymbol{w}_k), \tag{8.1}
> $$
>
> where $\hat{\boldsymbol{d}}_k$ is the predicted displacement over the window and $\boldsymbol{R}_k$ its covariance.

The choice of symbol on the right of eq. (8.1) is deliberate. That covariance is the same measurement-noise covariance the tracker of section 6.2 already uses, because that is what the model’s uncertainty becomes once the increment is fused (section 8.7). Whether the number a network puts there can be trusted is the question of section 8.5, and the answer is not a comfortable one.

**What goes in, and what supervises it.** In the default design this chapter builds, the input is a fixed-length window of specific force and angular rate. It is calibrated (chapter 2) and conditioned (chapter 3) before the model sees it. Three numbers define it: the window length, the input rate, and the stride, which is the time step between successive windows. All three are design parameters in this section and measured effects in section 8.6. Figure 8.1 shows the whole path from those samples to the filter. The four decisions marked on it are the four this section discusses.

The supervision target is the true displacement over the same window. So training data is a ground-truth problem before it is a quantity problem. A corpus with hours of inertial data and no motion truth at window resolution cannot supervise this model at all.

**Three of the four decisions are menus.** The figure draws one path through the design space, the one this chapter builds. The input rate is a number you tune, not an option you pick from a list, and so is the window’s length; the paragraphs below cover both. The other three choices are options from a list: how the window is cut, which frame it is expressed in, and what form the output takes. Each has more settings than the one drawn.

Start with the window, which does not have to be cut by a clock. A fixed-length window sliding at a fixed stride is the default and the easiest to batch. A window can instead be cut by an event in the motion. The step model of section 7.2.7 already works that way, with one increment per detected step. Its learned counterpart segments a foot-mounted stream into strides and regresses each stride’s length with a convolutional network [121].

The trigger can also come from the signal instead of the gait. You emit a sample only when the preintegrated motion (section 4.2.6) has changed by more than a threshold since the last one, so a turn produces many samples and a straight corridor few. Existing learned models retrained on input built this way were reported to lose up to about a fifth of their trajectory error and to tolerate a change of sensor rate [143].

An event-cut window lines the input up with the basic unit of the motion, such as a step, and its compute follows the motion instead of the clock. It has two costs. The span of each increment is no longer constant, so the filter has to be told the span it is fusing (section 8.7.2). And the trigger becomes part of the model: a step the detector misses is an increment that never arrives.

The frame is a choice too, though the options are not equally good. The gravity-aligned frame argued for below needs an attitude estimate upstream and inherits its tilt error. The raw body frame needs nothing, which is why the earliest regressor in this line used it [55]. It pays for that independence in data, augmentation, or capacity, because the model must then learn a symmetry it could have been given.

The output can take any of the four forms this chapter compares later: a bare increment, a Gaussian, a mixture, or samples from a generative model (section 8.4, fig. 8.3). The figure shows a mean and a covariance because a Kalman filter accepts that form directly, not because it is the only one a network can emit.

![The data path of a learned motion model, with the four decisions that decide whether it works. The drawn path is the default this chapter builds; each card lists the other settings its decision can take, with the default marked.](../img/07_learned_arch.svg)

**Figure 8.1.** The data path of a learned motion model, with the four decisions that decide whether it works. The drawn path is the default this chapter builds; each card lists the other settings its decision can take, with the default marked. The window length and input rate set both the accuracy and the compute budget (section 8.3). The frame handling keeps the model from learning the compass directions of its training site. The output form determines whether the filter can weight the result at all. The network in the middle is deliberately drawn as a plain box, because it is the least consequential of the four. The frame card describes the rotation applied to the input window; the heading that returns the output to the navigation frame is supplied separately, and section 8.8 names the one each result used. Source: `book/figures/07_learned_arch.py`.

**The frame question comes first.** The most common way to wire one of these models up wrong is to be careless about the frame of its input and output, so settle that first. A displacement is a vector, and a vector needs a frame (section 1.2). There are three candidates, and two of them are mistakes.

Regressing in the navigation frame looks the most convenient. It asks the model to report North and East displacement, which is what the filter ultimately wants. But that also asks the model to know the platform’s heading, and an inertial window does not contain heading. The model would have to infer it from whatever accidental correlation the training set offers, such as the corridor orientations of one building or the street grid of one city. It will carry that correlation into deployment as a bias.

Regressing in the raw body frame fails in the opposite way: it is harmless but wasteful. The same physical walk recorded with the device rolled ninety degrees produces a completely different input and a completely different target. So the model spends capacity learning a rotational symmetry that could have been imposed for free.

The working answer is a gravity-aligned, window-anchored frame. Take the attitude estimate at the start of the window, which chapter 4 already produces. Use it to rotate the whole window so that one axis lies along gravity, pointing Down in the sense section 1.2 fixes for the navigation frame. State explicitly which way that axis points. Much of the published code a reader will start from builds a $z$-up window frame instead. The two choices differ by a sign in every rotation between this frame and the navigation frame, including the vertical basis vector the clone Jacobian of section 8.7.2 shares between them.

Set the heading of that frame from the device’s own yaw at the window start, not from North, and express the target displacement in the same frame. The learning problem is then invariant to how the platform happened to be oriented in the world. The gravity direction is pinned, so the model can tell level walking from a stair climb. The remaining yaw convention is device-relative, which is precisely the information an inertial window does contain. The filter rotates the output back to the navigation frame through the attitude it is already tracking.

The input rotation and the output rotation are separate decisions, so name each one. In this book’s model the input window is levelled with Down from the attitude filter and turned by that filter’s yaw at the window start, as drawn in fig. 8.1. The output is a displacement relative to the course, the direction of travel, for a reason the next paragraphs give. So the heading that returns it to the navigation frame is a course, and every filter-level result says which course it used. In section 8.8 there are three: the tracker’s own, a gyro-carried one, and the reference course as a bound.

The anchor model of the field, the published model this chapter takes as its main reference, uses this construction [192]. The symmetry it approximates by hand has since been imposed exactly, as a gravity-preserving equivariance built into the network architecture and demonstrated on two established models [144]. Equivariance here means that rotating the input about gravity rotates the output in the same way.

> **Field Note: Two tests that catch a frame error before deployment does**
>
> A frame mistake is silent: training loss falls and same-building validation looks fine. Two cheap checks find it. Rotate a test recording about the vertical and re-run: the prediction in the model’s own frame must not change. Re-run with the device rolled and pitched: after gravity alignment the output should barely change. Failing either means the model learned the site, not the motion.

**The frame anchor that broke the first model.** The first model trained for this chapter was worthless, and the cause was not the network. Its median per-window error was $1.205\,\mathrm{m}$ on windows whose true displacement was about that size. That is what a model that has learned to predict nothing looks like.

The fault was in the target frame. The target’s heading was anchored to the attitude filter’s own yaw plus one constant offset per track, which assumes that the offset is constant. On this corpus the angle between the filter’s yaw and the true course varied by roughly $1692^\circ$ over a single $347\,\mathrm{s}$ track. The reference trajectory here is position-only, so it yields a course and not a device yaw. The variation therefore cannot be separated into filter drift and the subject genuinely re-orienting the device relative to travel. Either way, a per-track constant cannot absorb an angle that moves. The target direction was inconsistent from window to window, and the only model that could be fitted was one that predicted approximately nothing.

The fix is two drift-free anchors. Rotate the input by the filter’s own yaw at the window start. The drift cancels exactly there, because the same integration produced both terms, and what is left is a device-relative window. Rotate the target by the truth course at that same instant, which is drift-free by construction. What remains between the two frames is the physical carry angle, which is roughly constant for a given carry mode and can be learned.

The median error fell from $1.205\,\mathrm{m}$ to $0.438\,\mathrm{m}$ with no change to the network at all. Both of those are scored in the model’s own training frame, the one anchored on the truth course. That is the right frame for measuring what a change to the model did, and the wrong one for measuring what a deployed tracker would get. In section 8.2 the deployable-frame figure is printed alongside it, with the reason the two differ.

Two rules apply beyond this dataset. First, check what a corpus’s ground truth actually contains before choosing it. A corpus whose truth is position-only cannot support a device-attitude-anchored frame at all, which is why the published models that use one train on corpora whose truth carries attitude.

Second, notice what the target frame commits you to at inference. Using an increment expressed in a course frame requires a heading from somewhere. During a satellite outage, which is the case this whole construction is intended for, that heading can degrade. The comparison in section 8.8 therefore runs under three sources of it. One is the tracker’s own course estimate. Another is the course at the last fixes, carried through the gap by the yaw gyro. The third is the reference course, which no device has and which is printed only as a bound. The distance between the bound and the other two is what the heading costs. The fallback ladder of section 8.7 also has to take heading degradation into account.

**The lineage, and what survived it.** The line begins with end-to-end regressors that replaced the whole dead-reckoning stack with a network. The first of them mapped a window of inertial samples to a polar displacement with a recurrent model and integrated the result directly. The argument was that a learned model could avoid the drift that double integration guarantees [55]. It worked well enough to start a field and badly enough to show the flaw. If you integrate a network’s output with no estimator around it, you inherit every one of the network’s errors. Nothing corrects them, and nothing says how much to trust any single prediction.

The second step made the learning problem well posed. Instead of asking for a world-frame trajectory, regress velocity in a heading-agnostic frame, train on a large and deliberately varied corpus, and evaluate on held-out subjects [127]. That work established the frame rules described above and the evaluation protocol the field still uses. It is the main reason this section treats the input-design decisions as more consequential than the choice of network.

The third step put the learned increment back inside a filter, in the model this chapter treats as its anchor, Tight Learned Inertial Odometry (TLIO) [192]. A one-dimensional convolutional residual network takes a one-second window of gravity-aligned inertial data and emits a three-dimensional displacement together with a diagonal covariance. The filter uses both, with the covariance setting the weight of the update. The architecture is unremarkable by design. What matters is the interface: a mean and a covariance. An extended Kalman filter is built to accept exactly that, and section 8.4 makes the same argument for the Gaussian output form.

So the interface and the input rules survived. The ambition of the first step did not. Replacing the estimator with the network does not hold up, for the reason section 8.5 develops at length. A network’s own uncertainty estimate, taken at face value, is not good enough to be the only protection a user has against a wrong position.

Two 2026 preprints indicate where the current effort is going [81, 380]. One attacks the micro-drift and mode-transition failures of fixed-window regression with a gated prediction head. The other uses a mixture of experts, several specialist networks weighted by a learned gate, conditioned on how the device is carried. Both are recent and unrefereed, so they only point to a direction here and nothing rests on their numbers. The first is a differentiable, learned form of the stillness detection that section 2.3.1 promised would come back [300, 327]. The second is a direct attack on the motion-mode limit section 8.6 measures.

> **Warning: Two different meanings of “tight”**
>
> TLIO’s “tight” is not chapter 10’s. In section 10.1 it concerns the *satellite* interface (raw ranges, not the receiver’s position). Here it concerns the *learning* interface: displacement and covariance enter the filter update directly. The axes are independent; a model fused this way fits the loosely-coupled design of chapter 6 unchanged.

**Input scaling is not a formality.** A network fed raw sensor units sees channels that differ by an order of magnitude and carry different physical dimensions. Specific force sits near $g$, while the angular rate of a walking device sits near a radian per second. Standardize the input using statistics computed on the training split alone, and store those statistics beside the weights. If the inference path recomputes normalization from the current window, it adds a silent scale error that varies with the motion, and later it will look like a mysterious speed dependence.

Small networks tolerate this least. They have few parameters and no normalization layers to absorb the mismatch, so a badly scaled channel tends to contribute very little, and it looks as if the model ignores the gyroscope. One caution is specific to this problem. Standardize the accelerometer triad with one shared scale and the gyroscope triad with another, not with one scale per axis. Per-axis scaling destroys the rotational symmetry the frame handling was chosen to preserve.

**Window length.** The window has to be long enough to contain the basic unit of motion being measured and short enough that the platform’s velocity is roughly constant across it. For walking the natural unit is the step, and walking cadence sits near two steps per second [199]. A one-second window covers about two steps and is the usual starting point. A longer window averages more sensor noise and predicts a larger increment, so the target’s signal-to-noise ratio improves. It also depends more on the assumption of steady motion, which a turn or a stop violates. The point where the loss outweighs the gain can be measured, and section 8.6 measures it.

**Input rate: two different sentences.** It is tempting to compress the input-rate argument into “lower rates work fine”. There are really two separate statements, and they are easy to confuse.

The first is that the bandwidth of human and vehicle motion is low, so a model *trained* at a low input rate loses very little and costs proportionally less to run. Decimating a two-hundred-hertz stream to twenty before the window is formed cuts the multiply-accumulate (MAC) count roughly in proportion, for a target whose useful content sits below a few hertz. Always anti-alias first. Decimating without the low-pass folds vibration irreversibly into the motion band (section 1.8.6), and a learned model has no way to distinguish folded energy from real motion. It will happily learn that a particular vibration signature means walking.

The second statement is that a model trained at one rate and *run* at another can degrade. Recent work reports that neural displacement priors, networks that predict displacement from an inertial window, fail to generalize across input sampling rates. Keeping a baseline honest across a range of rates takes deliberate rate augmentation during training [143].

The attempt to reproduce that effect here found no measurable degradation. Taking the model trained at two hundred hertz and running it on fifty-hertz windows moved the median by $0.016\,\mathrm{m}$. The spread across training seeds is $0.103\,\mathrm{m}$, so the seed-to-seed noise is six times the effect being measured. At the ninetieth percentile the mismatched model was the *better* of the two, and an effect that changes sign between percentiles is not an effect.

Read this result narrowly. It is one mismatch, in one direction, implemented in one benign way, with the shorter window zero-padded to the length the network expected. It says this architecture at this window length tolerated this particular mismatch. It does not say rate mismatch is harmless, and it is far too small an experiment to argue with a published result that tested more. The practical lesson is that the experiment is cheap enough to run on your own model, so you need not inherit either conclusion.

The two statements do not conflict. Pick the rate the product will deploy at and train there. If the deployed rate can vary across devices, put that variation into the training distribution; do not hope the model tolerates it.

**Architecture families, compared on fit rather than fashion.** Four families cover essentially everything in this literature. The useful comparison is what each assumes about the signal; section 8.3 covers the cost side.

A multilayer perceptron (MLP) on hand-built window features is the baseline almost nobody publishes and everybody should run first. Feed it the mean and variance of the specific-force magnitude, the dominant cadence peak, the integrated angular rate, and a handful of similar summaries. On benign walking it comes uncomfortably close to a deep model, and that is the reason to run it. The gap between this baseline and a deep model tells you how much of a benchmark number is the easy bulk of section 8.2 and how much was genuinely learned.

A convolutional neural network (CNN) over the time axis, in practice a residual stack or a temporal convolutional network (TCN), is the field’s default, and it deserves to be. Convolution matches the signal’s structure, since the patterns that matter are local and their position within the window is not meaningful. The receptive field, the span of samples one output can see, is a design parameter and not something the model has to discover. The computation also parallelizes across the window. Both the anchor filter-coupled model [192] and the smallest published microcontroller-class model [276] are in this family.

A recurrent neural network (RNN) carries a small persistent state across samples. That is attractive when the model runs continuously at the sensor rate and not on discrete windows, and the earliest work in the line used one [55]. The costs are real. It processes samples one after another, so it cannot exploit a window in parallel. Its persistent state is also a second thing that has to be reset correctly when the stream gaps (section 6.9).

Attention-based variants appear throughout recent surveys of the field [54, 60]. They are a poor fit for short-window displacement regression. The long-range dependence attention exists to capture is largely absent from one or two seconds of gait, and the cost grows with the square of the window length. They suit longer-horizon problems, not this one.

> **Rule of thumb**
>
> Run the MLP on window features first, because it tells you how much of the benchmark was easy. Ship a CNN, in practice a TCN, once the accuracy target justifies the budget. Use an RNN only when the model has to consume the stream continuously and not in windows, and attention only when the window is long enough for long-range structure to exist.

The choice among these families moves the error by less than the input design does. The strongest available evidence for that ordering is a compression result. The smallest published model in this space is one to two orders of magnitude smaller than the full-size models it is compared against. It pays roughly a factor of two on one public benchmark and considerably more on a harder one [276]; section 8.3 returns to those numbers. So reducing capacity costs accuracy gradually. Frame handling and input rate are correctness conditions: getting either wrong does not degrade the model, it breaks it.

**What bounds the choice is the device.** The four families are a starting set, not a closed list. Attention has been applied to this exact problem, and transformer models for inertial navigation report gains over convolutional baselines on their own benchmark evaluations [232, 258]. The rule of thumb above is a statement about cost per unit of accuracy at a one-second window, not a ban.

Self-supervision, training on signals that need no labels, is available too, and it helps directly with the label shortage this section ends on. One model used rotation equivariance as a label-free training signal. Trained on under a third of the labelled data, it matched one trained on all of it, in its authors’ experiments [48]. Masked pretraining on unlabelled inertial streams, where a network learns to fill in hidden parts of the signal, yields encoders that transfer across sensing tasks [350].

The architecture can also be searched for. Neural architecture search (NAS) scores candidate networks automatically. The smallest published model for this problem was found by a search that measured every candidate on the target microcontroller itself [276]. That follows the platform-aware practice of timing candidates on the phone instead of counting their operations [314].

What limits the list is the device, not taste. Ask which processor will run the model: a microcontroller core, a signal processor, a graphics processor, or a dedicated neural accelerator. Ask which operators that target’s runtime executes natively, because one operator that falls back to the general-purpose core can cost more than the rest of the network together. Ask how many milliseconds and how much working memory each increment may spend, and what the duty cycle, the fraction of time the model is running, does to the battery. A family that wins on a workstation and has no accelerated path on the product is not a candidate, whatever its benchmark row says. Section 8.3 does the costing. The instruction here is only about order: write the device budget down before you compare architectures.

One option changes the question itself. The product may already keep a large model in memory for other features, either a large language model (LLM) or another foundation model. Its memory and its accelerator time are then already paid for. A motion task can run on that shared engine as a small trained head or adapter, and the purpose-built network is never designed at all.

The pieces of this idea have been demonstrated separately, and the whole has not. A phone-class language model of about three billion parameters has been shipped serving many features from one frozen set of weights. Each feature is specialized by a low-rank adapter, a small set of extra weights, of tens of megabytes swapped in at run time [113]. An inertial foundation model pretrained on more than a hundred hours of multi-platform data has been adapted to unseen tasks by training about a million adapter parameters [373]. And inertial streams have been fed to a language model through a pretrained encoder and a projection layer, for answering questions about activity on a server-scale backbone [137]. What we did not find in print is the combination: a displacement regressor running as an adapter on a resident on-device language model, with its latency, energy, and calibration measured.

Treat it as a design direction with a real argument behind it and one open cost. The argument is memory: the extra footprint is close to the adapter alone. The cost is energy. Waking a backbone of billions of parameters several times a second is very different from running a network of tens of thousands. Whether the shared engine’s duty cycle can absorb an always-on motion task is a measurement we did not find published. An adapter also needs the calibration of section 8.5 and the battery of section 8.6, exactly as a small network does.

**The motions the product must support shape the model.** One more input to the design is not a property of the signal. It is the list of motions the product promises to handle: walking and running, a device in the hand, in a pocket, in a bag, a staircase, a ride in a vehicle. Every entry widens the distribution one set of weights has to cover. As section 8.2 explains, that is expensive in a specific place: the easy bulk is shared across motions, and the tail is where they differ. With capacity to spare, one network and a diverse corpus is the simplest answer and the right first try. Under a tight memory or compute budget that answer runs out, as section 8.6 measures and section 8.6.3 diagnoses. The design then has to get smarter, not larger.

Four patterns do that. A shared trunk with one small head per mode spends the memory once on what the motions have in common [50]. A mode classifier in front can gate which head or which model runs. Step-based dead reckoning has long used that pattern to switch its step-length gain with the way the phone is carried [158]. A mixture of experts lets a learned gate weight several specialists [141], and one of the preprints cited above applies it to carry mode [380]. Or a single network can be conditioned on the mode as an extra input.

None of them is free. A gate’s mistake becomes a displacement error at the transition between modes, which is the tail again. Hard gating, where exactly one expert runs per window, keeps compute flat, while storage grows with every expert added. And each is the learned version of the classical bank of section 7.3.2, with the same question of who decides the mode. Settle the motion list before sizing the model, because it decides more of the design than the choice of family does.

**Training data is the binding constraint.** A learned motion model generalizes over the motion it has seen and not much further. The variation that matters is not the number of hours. It is the number of distinct people, the number of distinct ways the device is carried, and the range of speeds covered. Take a model trained on one population walking one way with the device held one way. On a different population, a different carry mode, or a different speed regime it will report confident, wrong displacements. The assessment battery of section 8.6 exists largely to find that before a user does.

The second constraint is licensing, and any reader trying to reproduce this work will hit it immediately. This book is for sale, so it applies here too. Almost every corpus this literature trains on carries a non-commercial licence. Several distribute no licence text at all, which is more restrictive, not less. We checked authoritative licence fields, not README prose. The anchor model’s own data release, the large smartphone-carry corpora, and the standard benchmark set are all unavailable for commercial use. They can be cited as literature and cannot be used as data. What did clear an authoritative check is roughly two and a half hours of pedestrian inertial data with usable motion truth, across about four people, pooled from three commercially-safe sources.

Keep that pooled figure apart from the one that describes the model. The case study of section 8.8 draws its training data from the largest single cleared source, half an hour of walking, and holds the other two entirely for evaluation. That makes the train and test split trivially clean and the limits easy to state. Two and a half hours is what the licences permit. Half an hour is the source the model comes from, and it is fit on only two of that source’s six tracks, both by one walker. Every claim in this chapter about what the model learned rests on the smaller number. A reader with institutional access to the restricted corpora will get better numbers. A reader shipping a product will face exactly the constraint described here.

**The model this chapter measures, and what it is not allowed to say.** Every learned number in this chapter comes from one deliberately small model design. It is a temporal convolutional stack of about $43{,}000$ parameters that takes a one-second window at fifty hertz in the frame just described. It was trained on one walker’s tracks from the largest cleared source and evaluated on a subject it never saw.

Two scoring passes appear in this chapter. Know which is which, because their window counts differ and no quantity may be carried between them. Figures about the model in isolation, including everything in section 8.6.3, come from $1015$ non-overlapping one-second windows from that held-out subject, scored in the model’s own training frame. Every figure that compares the model against a classical baseline comes from a different, single pass. In that pass both are scored together over $1011$ shared windows, each fed the same estimated state, which is the only arrangement in which the two are comparable at all. Both passes cover the span where the inertial record and the reference trajectory exist, and both use five training seeds with the median run reported. Windows are strided by a tenth of a second during training, as augmentation, and never during evaluation. So the headline numbers do not contain the double-counting that section 8.5 warns about.

Two properties of the model limit what may be claimed from it, and both are consequences of the data, not of the design. First, it emits a two-dimensional horizontal displacement and two variances, not three of each. The reference trajectory supervising it carries no vertical channel, so a third output would be unsupervised. Nothing in this chapter is therefore evidence about a learned model’s vertical accuracy, including the staircase case named in section 8.2. Second, its parameter count is small enough that whether capacity binds has to be measured, not assumed, and section 8.6.3 does that.

> **Code Pointer**
>
> The learned model lives in the book’s motion module behind the same interface the classical models of section 7.2 implement, so the tracker cannot tell which is plugged in. `book/code/07_learned_model.py` trains it and exports the inference path that section 8.7 wires into the filter. Seeds, deterministic evaluation, and the train and test split, the easiest thing to get quietly wrong, live in the script.

## References

[48] Xiya Cao, Caifa Zhou, Dandan Zeng, and Yongliang Wang. RIO: Rotation-equivariance supervised learning of robust inertial odometry. In *2022 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 6604–6613, 2022. doi: [10.1109/CVPR52688.2022.00650](https://doi.org/10.1109/CVPR52688.2022.00650). Preprint [arXiv:2111.11676](https://arxiv.org/abs/2111.11676).

[50] Rich Caruana. Multitask learning. *Machine Learning*, 28(1):41–75, 1997. doi: [10.1023/A:1007379606734](https://doi.org/10.1023/A:1007379606734).

[54] Changhao Chen and Xianfei Pan. Deep learning for inertial positioning: A survey. *IEEE Transactions on Intelligent Transportation Systems*, 25(9):10506–10523, 2024. doi: [10.1109/TITS.2024.3381161](https://doi.org/10.1109/TITS.2024.3381161). Preprint [arXiv:2303.03757](https://arxiv.org/abs/2303.03757).

[55] Changhao Chen, Xiaoxuan Lu, Andrew Markham, and Niki Trigoni. IONet: Learning to cure the curse of drift in inertial odometry. In *Proceedings of the AAAI Conference on Artificial Intelligence (AAAI)*, volume 32, 2018. doi: [10.1609/aaai.v32i1.12102](https://doi.org/10.1609/aaai.v32i1.12102).

[60] Nadav Cohen and Itzik Klein. Inertial navigation meets deep learning: A survey of current trends and future directions. *Results in Engineering*, 24:103565, 2024. doi: [10.1016/j.rineng.2024.103565](https://doi.org/10.1016/j.rineng.2024.103565). Preprint [arXiv:2307.00014](https://arxiv.org/abs/2307.00014).

[81] Dapeng Feng, Yizhen Yin, Zhiqiang Chen, Yuhua Qi, and Hongbo Chen. GNIO: Gated neural inertial odometry. arXiv preprint [arXiv:2603.15281](https://arxiv.org/abs/2603.15281), 2026.

[113] Tom Gunter, Zirui Wang, Chong Wang, Ruoming Pang, et al. Apple intelligence foundation language models. arXiv preprint [arXiv:2407.21075](https://arxiv.org/abs/2407.21075), 2024.

[121] Julius Hannink, Thomas Kautz, Cristian F. Pasluosta, Jens Barth, Samuel Schülein, Karl-Günter Gaßmann, Jochen Klucken, and Bjoern M. Eskofier. Mobile stride length estimation with deep convolutional neural networks. *IEEE Journal of Biomedical and Health Informatics*, 22(2):354–362, 2018. doi: [10.1109/JBHI.2017.2679486](https://doi.org/10.1109/JBHI.2017.2679486). Preprint [arXiv:1609.03321](https://arxiv.org/abs/1609.03321).

[127] Sachini Herath, Hang Yan, and Yasutaka Furukawa. RoNIN: Robust neural inertial navigation in the wild: Benchmark, evaluations, & new methods. In *2020 IEEE International Conference on Robotics and Automation (ICRA)*, pages 3146–3152, 2020. doi: [10.1109/ICRA40945.2020.9196860](https://doi.org/10.1109/ICRA40945.2020.9196860).

[137] Sheikh Asif Imran, Mohammad Nur Hossain Khan, Subrata Biswas, and Bashima Islam. LLaSA: A sensor-aware LLM for natural language reasoning of human activity from IMU data. arXiv preprint [arXiv:2406.14498](https://arxiv.org/abs/2406.14498), 2024.

[141] Robert A. Jacobs, Michael I. Jordan, Steven J. Nowlan, and Geoffrey E. Hinton. Adaptive mixtures of local experts. *Neural Computation*, 3(1):79–87, 1991. doi: [10.1162/neco.1991.3.1.79](https://doi.org/10.1162/neco.1991.3.1.79).

[143] Royina Karegoudra Jayanth, Yinshuang Xu, Evangelos Chatzipantazis, Kostas Daniilidis, and Daniel Gehrig. Neural inertial odometry from Lie events. In *Robotics: Science and Systems (RSS)*, 2025. Preprint [arXiv:2505.09780](https://arxiv.org/abs/2505.09780).

[144] Royina Karegoudra Jayanth, Yinshuang Xu, Ziyun Wang, Evangelos Chatzipantazis, Daniel Gehrig, and Kostas Daniilidis. EqNIO: Subequivariant neural inertial odometry. In *International Conference on Learning Representations (ICLR)*, 2025. URL <https://openreview.net/forum?id=C8jXEugWkq>. Preprint [arXiv:2408.06321](https://arxiv.org/abs/2408.06321).

[158] Itzik Klein, Yuval Solaz, and Guy Ohayon. Pedestrian dead reckoning with smartphone mode recognition. *IEEE Sensors Journal*, 18(18):7577–7584, 2018. doi: [10.1109/JSEN.2018.2861395](https://doi.org/10.1109/JSEN.2018.2861395).

[192] Wenxin Liu, David Caruso, Eddy Ilg, Jing Dong, Anastasios I. Mourikis, Kostas Daniilidis, Vijay Kumar, and Jakob Engel. TLIO: Tight learned inertial odometry. *IEEE Robotics and Automation Letters*, 5(4):5653–5660, 2020. doi: [10.1109/LRA.2020.3007421](https://doi.org/10.1109/LRA.2020.3007421). Preprint [arXiv:2007.01867](https://arxiv.org/abs/2007.01867).

[199] Hamish G. MacDougall and Steven T. Moore. Marching to the beat of the same drummer: The spontaneous tempo of human locomotion. *Journal of Applied Physiology*, 99(3):1164–1173, 2005. doi: [10.1152/japplphysiol.00138.2005](https://doi.org/10.1152/japplphysiol.00138.2005).

[232] Son Minh Nguyen, Duc Viet Le, and Paul Havinga. iMoT: Inertial motion transformer for inertial navigation. In *Proceedings of the AAAI Conference on Artificial Intelligence (AAAI)*, volume 39, pages 6209–6217, 2025. doi: [10.1609/aaai.v39i6.32664](https://doi.org/10.1609/aaai.v39i6.32664). Preprint [arXiv:2412.12190](https://arxiv.org/abs/2412.12190).

[258] Bingbing Rao, Ehsan Kazemi, Yifan Ding, Devu M. Shila, Frank M. Tucker, and Liqiang Wang. CTIN: Robust contextual transformer network for inertial navigation. In *Proceedings of the AAAI Conference on Artificial Intelligence (AAAI)*, volume 36, pages 5413–5421, 2022. doi: [10.1609/aaai.v36i5.20479](https://doi.org/10.1609/aaai.v36i5.20479). Preprint [arXiv:2112.02143](https://arxiv.org/abs/2112.02143).

[276] Swapnil Sayan Saha, Sandeep Singh Sandha, Luis Antonio Garcia, and Mani Srivastava. TinyOdom: Hardware-aware efficient neural inertial navigation. *Proceedings of the ACM on Interactive, Mobile, Wearable and Ubiquitous Technologies*, 6(2):1–32, 2022. doi: [10.1145/3534594](https://doi.org/10.1145/3534594). Article 71.

[300] Isaac Skog, Peter Händel, John-Olof Nilsson, and Jouni Rantakokko. Zero-velocity detection—an algorithm evaluation. *IEEE Transactions on Biomedical Engineering*, 57(11):2657–2666, 2010. doi: [10.1109/TBME.2010.2060723](https://doi.org/10.1109/TBME.2010.2060723).

[314] Mingxing Tan, Bo Chen, Ruoming Pang, Vijay Vasudevan, Mark Sandler, Andrew Howard, and Quoc V. Le. MnasNet: Platform-aware neural architecture search for mobile. In *2019 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 2815–2823, 2019. doi: [10.1109/CVPR.2019.00293](https://doi.org/10.1109/CVPR.2019.00293). Preprint [arXiv:1807.11626](https://arxiv.org/abs/1807.11626).

[327] Brandon Wagstaff, Valentin Peretroukhin, and Jonathan Kelly. Robust data-driven zero-velocity detection for foot-mounted inertial navigation. *IEEE Sensors Journal*, 20(2):957–967, 2020. doi: [10.1109/JSEN.2019.2944412](https://doi.org/10.1109/JSEN.2019.2944412). Preprint: [arXiv:1910.00529](https://arxiv.org/abs/1910.00529).

[350] Huatao Xu, Pengfei Zhou, Rui Tan, Mo Li, and Guobin Shen. LIMU-BERT: Unleashing the potential of unlabeled data for IMU sensing applications. In *Proceedings of the 19th ACM Conference on Embedded Networked Sensor Systems (SenSys)*, pages 220–233, 2021. doi: [10.1145/3485730.3485937](https://doi.org/10.1145/3485730.3485937).

[373] Shibo Zhao, Sifan Zhou, Raphael Blanchard, Yuheng Qiu, Wenshan Wang, and Sebastian Scherer. Tartan IMU: A light foundation model for inertial positioning in robotics. In *2025 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 22520–22529, 2025. doi: [10.1109/CVPR52734.2025.02097](https://doi.org/10.1109/CVPR52734.2025.02097).

[380] Junye Zou, Huiyi Yan, Xinning Xu, Xiaolei Li, Pengkun Zhou, Jinhui Zhang, and Ziyang Meng. MosaicIMU: Composing carrier experts for generalizable neural inertial odometry. arXiv preprint [arXiv:2606.09355](https://arxiv.org/abs/2606.09355), 2026.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Learned Motion Models with the Inertial Stream as Input", Section 8.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/learned-motion-models-with-the-inertial-stream-as-input/

```bibtex
@incollection{mohamed2026nvmt-8-1-learned-motion-models-with-the-inertial-stream-as-input,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Learned Motion Models with the Inertial Stream as Input}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {281--291},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/learned-motion-models-with-the-inertial-stream-as-input/}
}
```

## For AI agents

- What this is: Section 8.1 of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/learned-motion-models-with-the-inertial-stream-as-input/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/learned-motion-models-with-the-inertial-stream-as-input/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
