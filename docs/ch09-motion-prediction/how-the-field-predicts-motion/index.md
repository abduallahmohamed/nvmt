# 9.3 How the Field Predicts Motion

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 358 to 372.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/how-the-field-predicts-motion/>

> **Key Idea**
>
> Predictors differ in how their mapping is obtained (written down, fitted, or borrowed from language) and in what they may know (own motion, a maneuver or goal, neighbours, a map, text). Every step toward knowing more is an input someone must supply at run time.

Which kinds of predictor exist, and what must each one be fed? Three questions sort every method, and fig. 9.5 draws the first two.

*How is the mapping from past to future obtained?* It can be written down as equations of motion, which is the classical answer. It can be fitted to recorded trajectories, which is the data-driven answer. Or it can be borrowed from a model trained on language.

*What is the predictor allowed to know?* First its own motion; then a maneuver or a goal; then the other agents; then a map; then text. The field’s own surveys sort by this second question, for vehicles [178] and for people [269]. It also decides what a device can run, because somebody has to supply every one of those inputs at run time.

![Map of the prediction families on two axes: what the predictor may know, from its own motion to language, against how the mapping from past to future is obtained, classical, data-driven or language-based](../img/09p_survey_map.svg)

**Figure 9.5.** The families of this section on two axes. Across, what the predictor is allowed to know, each step an input that must exist at run time. Down, how the mapping from past to future is obtained. The two marked cells are the ones this book measures on its own recordings (section 9.3.9). Source: `book/figures/09p_survey_map.py`.

*Which platform is it?* This changes the problem more than any architecture does (table 9.1). A walker can stop or turn inside one step, so the open question on foot is mostly intent. A road vehicle follows lanes, so a map answers much of the question. An aircraft on a flight plan has declared its intent, and a small drone that has not is the least studied of the three.

**Table 9.1.** Three platforms, three prediction problems. Horizons are the ones each literature reports [53, 75, 114, 207, 320, 343, 363], not recommendations. LiDAR means the depth sensor on some phones and tablets or the scanning unit on an equipped car, and neither can be assumed present. The drone and aircraft column rests on far less published measurement than the other two.

|  | Pedestrian | Road vehicle | Drone or aircraft |
| --- | --- | --- | --- |
| Dynamics limit | can stop or turn within a step | no sideways motion; bounded steering and braking; lanes | three-dimensional, no lanes, wind on the airframe |
| Horizon in the literature | about five seconds as the standard case; up to a minute with a goal | three to eight seconds | minutes on a flight plan; five seconds in one small-drone preprint |
| Where intent comes from | a destination, a navigation session, the scene | the route, the lane graph, signals | a filed plan when cooperative, nothing when not |
| Usually on board | inertial, satellite, barometer; camera and depth LiDAR on some devices, rarely looking at the world | inertial, satellite, wheel speed, steering; camera, radar, scanning LiDAR and a map on equipped cars | inertial, satellite, barometer, camera |
| Typical failure | the unannounced turn or stop | the rare maneuver | gusts and aggressive maneuvers |

For full coverage, go to the surveys [1, 269] and to a review of the distance between a benchmark result and something deployable [331]. End-to-end driving, human pose, crowd simulation, and joint prediction and planning stay outside. Multi-object tracking (MOT) is covered as literature but not as code, since this book ships no detector and holds no commercially licensed multi-object recording.

**What every predictor pays.** Each family below ends on four lines: **Needs**, **Emits**, **Pays** and **Fails when**. The cost line uses three counts: the horizon steps $H$ the model decodes, the candidate futures $M$ it emits, and the agents $A$ it predicts for.

The three counts do not multiply alike. $H$ multiplies the cost of a predictor that works through the horizon one step at a time, but not of one that emits the whole horizon in a single pass. $M$ multiplies only the decoder, the output half of the network, when the futures share one encoding of the past. It multiplies the whole computation when each future is a separate sample. $A$ is one for a device forecasting its own motion, and grows as $A^2$ when every agent attends to every other.

## 9.3.1 Classical: Roll the Model Forward

The classical family knows the least: only the platform’s own present motion. Take the models of chapter 7. Instead of advancing them one step and correcting, advance them $h$ steps and do not correct. This is a *roll-out*. The equations do not change. What changes is that no measurement limits the extrapolation, so each model is good only for as long as its own assumption describes the platform.

A roll-out is cheap, needs no training, and fails in a way an engineer can read off the equations. Every later family has to beat it. Its members differ in what they assume:

- **Constant velocity** assumes the platform keeps doing what it is doing. It stops being valid at a turn or a speed change. Its error grows smoothly and its stated uncertainty grows with it, so it stays roughly aware of how wrong it is becoming.
- **Constant acceleration** lets the speed ramp up or down. Over a horizon that is a liability, because real acceleration is brief: a walker who has just set off, extrapolated two seconds, is jogging. The **correlated-noise** model of section 7.2.2 limits the damage by letting the acceleration fade.
- **Coordinated turn** gives a curved path and needs a turn rate to do it. With position fixes about once a second, a walker’s turn rate is not observable (section 7.3.2), and a bad value is carried for the rest of the horizon.
- **The platform models**, the bicycle model of section 7.2.4 and the step model of section 7.2.7, are driven by an input such as a steering angle or a cadence. A filter *measures* that input. A forecast has to *assume* it, because the future steering angle has not been applied yet.

**Needs.** The filter’s own posterior; a turn-rate state for the coordinated turn; an assumed control for the platform models.  
**Emits.** One Gaussian per horizon step, mean and covariance.  
**Pays.** A few matrix products per step, so $H$ multiplies it and $M$ and $A$ are one; no parameters to train, no accelerator.  
**Fails when.** The platform turns, stops or changes speed inside the horizon. It has no fallback: it is what every other family falls back to.

## 9.3.2 Maneuver-Based Prediction: Classify, Then Extrapolate

The second family models the decision directly. Decide which maneuver the platform is executing, and extrapolate with the model that maneuver implies. Carry a weight for each candidate instead of committing to one. One published road-vehicle design puts a Bayesian classifier over maneuvers on top of kinematic extrapolation [286]. Its output is a weighted set of futures, so it is the first family that avoids the averaging of eq. (9.4).

It fits a platform whose maneuvers are few and easy to tell apart. The filter bank of section 7.3.2 is the same idea inside a filter, where the next measurement corrects a wrong maneuver. Over a horizon a wrong maneuver compounds to the end.

The limit is what the sensors can distinguish. On a real pedestrian recording, that section’s bank separated standing from walking but did not respond to turns at any tuning it swept.

**Needs.** A maneuver set, which is a design decision; a classifier with features the platform actually produces; the kinematic models underneath.  
**Emits.** A weighted set of $M$ Gaussian sequences, one per maneuver.  
**Pays.** $M$ classical roll-outs plus a classifier, usually the smaller term; $H$ multiplies it.  
**Fails when.** The sensors on board cannot tell the maneuvers apart. It falls back to the single roll-out of section 9.3.1.

## 9.3.3 Sequence Models: The Recurrent Era

A sequence model learns the mapping from recorded tracks. An encoder reads the observed trajectory and compresses it into a hidden vector. A decoder turns that vector into the future, a step at a time or in one pass. Recurrent networks came first. An early example gives each agent one long short-term memory (LSTM) network and lets neighbouring hidden states influence one another [6].

It fits when the observed window holds more than a position and a velocity can summarize.

It fails in three ways of its own. A decoder that works step by step feeds on its own output, so its error grows faster with horizon than the training loss suggests. A squared-error training objective returns the average of the possible futures, the object eq. (9.4) showed is not a future, and the symptom is a model that under-turns at corners. And a model trained in a site-fixed frame learns the site. The remedy is a frame that moves with the platform (section 8.1). The vehicle literature reached the same requirement [376].

Two published results question the whole family. On a social benchmark, a plain recurrent encoder with no interaction modelling was competitive with far more elaborate models [29]. On the standard pedestrian benchmarks, a properly fed constant-velocity model outperformed published neural predictors [285]. Both are measured on top-down pedestrian tracks recovered from video at about five seconds, so the platform, the sensing and the horizon are not this book’s.

**Needs.** An observed trajectory of a stated length in a stated frame, and a training corpus drawn from the deployment’s own population.  
**Emits.** A point trajectory or one Gaussian per step; a mixture or samples with a richer output (section 9.3.6).  
**Pays.** Decoder steps times $H$ when step by step, one pass when not. This book’s own network, the learned motion model of section 8.1 together with its forecasting output, has $46004$ parameters and returned in under a millisecond at the median, on the one development host it was timed on (table 9.5).  
**Fails when.** The deployment leaves the training population or the training frame. It falls back to the classical roll-out, which on the standard benchmarks was already competitive.

## 9.3.4 Predicting Agents Together: Graph-Based Approaches

> **Key Idea**
>
> Graph-based predictors let the neighbours into the forecast. Their reputation rests on short, non-commercial benchmarks and a best-of-twenty score. Their per-step outputs omit how successive positions co-vary, which is exactly what a filter needs.

The graph family lets the other agents into the answer. If two people are walking toward the same doorway, what each does next depends on the other, and no extrapolation of either track alone recovers that. The idea is older than deep learning. A classical model gives each pedestrian a driving force toward a goal and a repulsive force from neighbours and obstacles [126]. The learned models that followed descend from that repulsion.

Social-STGCNN, a social spatio-temporal graph convolutional neural network, shows the typical design [220]. The agents at each time step are the nodes of a graph. The weight between two agents is the inverse of the distance between them, normalized. Graph convolutions compress the observed history, and the whole future comes out in one pass, as one two-dimensional Gaussian per predicted position. The hand-picked distance rule is a guess about who influences whom, and its successors treat it as the weak point [292]. Table 9.2 lists the peers by the decision each one changed.

**Table 9.2.** Interaction-aware predictors by the one decision each changed, and what that change cost. Read it as a menu of separable choices, not as a ranking: none of these results is recomputed here, because the benchmark sequences carry no licence permitting commercial use.

| Model | What it changed | What it paid |
| --- | --- | --- |
| Social-LSTM [6] | a recurrent state per agent, neighbours pooled | a pooling rule designed by hand; step-by-step decoding |
| Social-GAN [114] | several sampled futures per agent | set the best-of-twenty scoring convention the family inherited |
| Social-STGCNN [220] | a graph in place of pooling; whole horizon in one pass | the adjacency kernel is still designed by hand; no covariance across time |
| SGCN [292] | a learned, sparse, directed adjacency | the sparsity pattern is a fitted object with no independent check |
| Trajectron++ [278] | the decoder emits controls, integrated through a dynamics model | feasible is not the same as correct |
| STAR [359] | attention weights in place of the kernel | who counts as a neighbour is still a distance threshold |
| Social-Implicit [221] | trains and scores the whole sample set | a set is not what a Gaussian filter consumes |
| Wayformer class [230] | attention over all inputs, no designed graph | data and compute beyond a single device |

Two things make the family’s published results hard to read.

*The score.* It is the best of twenty samples, inherited from the earliest of these papers [6, 114]. A later paper from inside the family criticizes it as blind to the rest of the sample set [221].

*The benchmark.* It is short, and its predictable structure has been measured [11, 134]. Interaction in the standard sequences was never controlled for, so an interaction-centric benchmark had to be built [167]. Papers also differ in sampling rate, split and pre-processing, so two published numbers on the same named sequences are not automatically comparable [56].

This book adds one observation. One Gaussian per predicted position says nothing about how consecutive positions vary together. A best-of-twenty score never notices. A filter needs that missing covariance to fuse more than one step of a forecast without counting the same evidence twice (section 9.5).

> **Field Note: What the numbers here can and cannot be**
>
> The standard protocol observes about three seconds and predicts about five. A ranking there is not evidence about the one-second horizon, where a forecast enters this book’s filter. Nearly all these results use two small sets of top-down pedestrian sequences from fixed cameras [179, 243], with no licence permitting commercial use. This book cites them and never computes on them.

**Needs.** The other agents’ recent tracks, which a phone in a pocket never has and a vehicle has only through a perception stack.  
**Emits.** One Gaussian per agent per step, or a set of sampled trajectories.  
**Pays.** $A$ enters, as $A^2$ where every agent attends to every other, on top of $H$ and $M$. The two smallest published designs have parameters in the thousands [220, 221], and most of the family is far larger.  
**Fails when.** No neighbours are observed, or nothing in the scene interacts; it is then a sequence model with extra cost. It also has no map and no knowledge of intent: it will predict a path through a wall.

## 9.3.5 Goal- and Intent-Conditioned Prediction

Much of a forecast’s width is ignorance about where the agent is going. This family splits the problem in two. Predict first *where*, as a distribution over goals, then predict the trajectory that gets there:

$$
p(\boldsymbol{s} \mid \boldsymbol{x}) \;=\; \sum_{g} \; \underbrace{p(g \mid \boldsymbol{x})}_{\text{which goal}} \; \underbrace{p(\boldsymbol{s} \mid g, \boldsymbol{x})}_{\text{how it gets there}} . \tag{9.5}
$$

A wrong forecast is then either a wrong goal or a wrong path to a right goal, and those have different fixes.

On foot the goal is an endpoint: predict the destination first and the path second [206]. That is what makes horizons of up to a minute tractable [207]. On the road the goal is a target on the lane graph, taken from a handful of candidates [372] or from a dense set in which every reachable point is scored [112]. The oldest version, called planning-based, assumes that the agent moves efficiently toward a destination and reasons backward from that [378].

The walker between the shop door and the curb is this family’s textbook case. One published treatment takes a bank of switching models like the one in section 7.3.2 and gives it three cues from a camera: where the walker is looking, how far the curb is, and how close an approaching vehicle will pass. At a horizon of one second it predicts the path better than the same bank without them [165]. The cues told the bank which future it was in.

Intent does not always have to be inferred. An active navigation session knows the destination and the route, and an aircraft has filed a plan. Then $p(g \mid \boldsymbol{x})$ in eq. (9.5) is a fact and the sum has one term. For a device that cannot see, this is the largest reduction in uncertainty on offer, and section 9.8 puts an upper bound on it. A destination guessed from the user’s history is a different object with its own rules (section 12.6).

**Needs.** A goal source: a goal set from a map or a scene, context cues from a camera, or a declared route.  
**Emits.** A mixture indexed by goal; a single future when the goal is given.  
**Pays.** $M$ is the number of goals scored, times the path decoder; a declared route costs a lookup.  
**Fails when.** The goal is wrong or is abandoned on the way. The forecast then stays confident and wrong (section 9.6). It falls back to the unconditioned predictor underneath.

## 9.3.6 Multimodal Outputs, Multimodal Inputs

> **Key Idea**
>
> Multimodal means two things: several weighted futures out, or more than the agent’s own past in. A device usually lacks the extra inputs, so design for the map-free case, emit one Gaussian sequence by default, and keep separate futures apart rather than averaging them.

> **Definition: Two senses of multimodal**
>
> **Multimodal output.** The predictor emits several candidate futures with weights, because the future is ambiguous and one answer would average alternatives no platform takes.
>
> **Multimodal input.** The predictor consumes more than the target’s own history: a map, a scene context, the states of nearby agents, or semantic labels on any of those. This book calls the separate streams *input modalities*.
>
> Either property can hold without the other. Neither is the *motion mode* of section 8.6.2, which is one kind of motion or one way of carrying the device.

**Several futures out.** Four families generate candidate futures instead of one average, in roughly the order the field tried them.

- *Anchors and learned queries* fix the set of futures in advance, as candidate endpoints or paths that the network scores and refines [293]. A candidate therefore cannot silently vanish in training.
- *Latent-variable models* put the ambiguity in a random variable and decode one trajectory per sample. Trajectron++ is an example [278].
- *Adversarial samplers* train a generator to produce paths that look real, not paths close to one recorded future [114]. They faded because training is unstable and the samples tend to collapse onto a few futures.
- *Diffusion samplers* produce each sample by removing noise step by step. They are expressive and can be steered [145], at a higher cost than the families above.

**Needs.** The target’s own history at least; a training corpus large enough to identify the separate futures.  
**Emits.** A weighted set of trajectories, or samples.  
**Pays.** $M$ on the decoder for anchors and queries; $M$ on the whole pass for samplers, times the denoising steps for diffusion.  
**Fails when.** The consumer can only average: collapsed to one Gaussian it returns the future nobody takes (section 9.2). It falls back to a Gaussian sequence.

**More inputs in: maps.** The vehicle literature conditions on a map, in two forms. The older one draws lanes, neighbours and history as an image, then chooses among a fixed set of candidate trajectories [248] or corrects each of them [51]. The newer one encodes lane centrelines and agent histories as lines in a graph [95, 185]. It matches or improves on the image form at a small fraction of its cost. Both assume that the map is correct and that the platform is placed correctly on it. Where map and world disagree, a confident wrong lane is worse than none.

Map-conditioned methods fit a road vehicle with a current map. A phone in a pocket has no map stream, while the same phone in a navigation session has a map, a route and a declared destination. So the map-free case is the default to design for.

That case is less far behind than a leaderboard suggests, as the two results in section 9.3.3 showed for pedestrians. Predictors also lose accuracy when moved between driving corpora [82], so part of what a map-conditioned model knows is what its corpus looked like.

**Needs.** A vector map the platform is localized against, present only in some sessions; neighbours’ states where interaction is modelled.  
**Emits.** A mixture over anchors, lanes or goals.  
**Pays.** The scene encoding, shared across futures; $A^2$ where agents attend to each other; about half a million to about four million parameters in one published comparison [104].  
**Fails when.** The map is stale, missing or mislocalized. It falls back to the map-free predictor.

**The idea worth stealing.** Put the motion model inside the decoder. A network can emit a control or an acceleration and integrate it through a kinematic model, as Trajectron++ does [278]. The trajectory is then feasible by construction, while a free sequence of points can slide a walker sideways. So the classical catalogue is a component of the learned one.

For a single-device tracker the advice follows. Emit a Gaussian sequence by default. Move to a small mixture only when three things hold: the ambiguity is about intent, the horizon is long enough for the futures to separate by more than their own uncertainty, and the consumer can branch or choose instead of averaging. No method in this subsection is built or measured in this book.

## 9.3.7 Language-Based Prediction

Two different things are called language-based. In the first, no language model is involved. The motion is cut into tokens, and a network predicts the next token exactly as a language model is trained [289, 345]. In the second, a pretrained language model *is* the predictor. Coordinates are written as text, the scene is described in words, and the model answers with a trajectory.

The second kind fits when the useful information already exists as words, such as a stated destination. The published evidence for it is limited. By its authors’ own tables, a small fine-tuned language model reaches parity to modest gains over numerical predictors on pedestrian benchmarks, at latencies measured on desktop graphics processors [20]. One survey of the family, a preprint, reports weak numerical grounding and a high decoding cost [354]. One driving system pairs a slow language model with a conventional fast predictor [318]. This book builds none of it.

**Needs.** Words (a stated destination, a scene description) or a resident large model.  
**Emits.** Tokens, decoded to a trajectory or a sampled set.  
**Pays.** $H$ times the tokens per step, for every sample.  
**Fails when.** The answer must be numerically exact or arrive inside a short deadline. It falls back to the numerical predictor it runs beside.

## 9.3.8 Comparing the Families

> **Key Idea**
>
> The families are ordered by what they must be fed, not by quality. Strike every family whose inputs the device cannot supply, then compare the rest. The choice matters only in a middle band of horizons.

Which family should a device use? Table 9.3 collects the four lines that closed each family. Read the *Needs* column first, to strike every row this device cannot feed, and only then the rest.

**Table 9.3.** The families side by side. Each row abbreviates the four lines that close its subsection, where the full statement and its fallback are. $H$, $M$ and $A$ are the horizon steps decoded, the futures emitted and the agents predicted for. A dagger marks the two families this book measures (section 9.3.9). There is no accuracy column: published accuracies come from benchmarks with their own horizons and scoring rules and do not combine into a ranking. There is no latency column either: where a published time on phone-class hardware was looked for, none was found.

| Family | Needs | Emits | Pays | Fails when |
| --- | --- | --- | --- | --- |
| Classical roll-out$^{\dagger}$ | Filter posterior; turn rate or assumed control for some models | One Gaussian per step | A few matrix products times $H$; no parameters | A turn, stop or speed change inside the horizon |
| Maneuver-based | A maneuver set; a classifier; the kinematic models | $M$ weighted Gaussian sequences | $M$ roll-outs plus a classifier, times $H$ | Sensors cannot tell the maneuvers apart |
| Sequence models$^{\dagger}$ | Observed track in a stated frame; a corpus from the deployment population | A trajectory or one Gaussian per step | Decoder steps times $H$, or one pass; this book’s network: table 9.5 | Deployment leaves the training population or frame |
| Interaction and graph | Other agents’ recent tracks | One Gaussian per agent per step, or samples | $A$, up to $A^2$, on top of $H$ and $M$ | No neighbours observed, or nothing interacts |
| Goal and intent | A goal set, camera cues, or a declared route | A mixture by goal; one mode if the goal is given | $M$ goals times the path decoder; a route is a lookup | The goal is wrong or abandoned; stays confident |
| Multimodal outputs | Own history; a corpus large enough to identify modes | Weighted trajectories, or samples | $M$ on the decoder, or on the whole pass for samplers | The consumer can only average |
| Map-conditioned | A vector map the platform is localized against | A mixture over anchors, lanes or goals | Scene encoding; $A^2$ with attention | Map stale, missing or mislocalized |
| Language-based | Words, or a resident large model | Tokens, decoded to trajectories | $H$ times tokens per step, per sample | Exact numbers or a short deadline are required |

Two horizon limits apply to every row. Below the crossover of eq. (9.2) the filter limits a forecast, not the forecaster. There the family barely matters and the state estimate does. At some longer horizon a family that cannot represent the motion is not rescued by more capacity. In principle, choosing well pays in the band of horizons between the two.

On this book’s recordings no upper edge of that band was found on foot. There the classical roll-out’s stated uncertainty covers its errors from one second out to the longest horizon tested, and fails at half a second (fig. 9.6). In the car the correlated-noise model falls just below the nominal level at five seconds.

The next subsection measures two families that need only the device’s own data.

## 9.3.9 The Families on This Book’s Recordings

> **Key Idea**
>
> Fed the state a real tracker holds, the two-line constant-velocity roll-out has a lower median error than a trained network on foot at every horizon the filter could use. In the car a different classical model leads, and the network is not usable.

How did the two families this book can feed compare on its own recordings? One is the classical roll-out. The other is a small trained network. It takes the learned motion model of section 8.1 as its main body, called the *backbone*, and adds a small forecasting output, the *learned head*.

Every forecaster is fed the state a deployed tracker would hold: the filter’s own posterior on the same route. Nothing is taken from the reference trajectory, except in comparisons that are labelled as such. Models are scored on recordings they were not fitted on. Each classical model’s free parameters were fitted on a validation track and frozen. The pass criteria for these comparisons were fixed before the runs, and the scorecard is in the repository.

On foot, the held-out level is the *subject*: the predictor is fitted without the walker it is scored on. The corpus has only two subjects, so this is the only holdout that means anything for a model of human motion. The reference is foot-mounted and two-dimensional, so every pedestrian number here is horizontal. It is independent of the filter’s inputs but is not survey truth.

In the car, the held-out level is the *drive*. The reference is *pseudo-truth*: a trajectory that was itself computed with the satellite stream. A few later segments were logged in another sensor configuration, with a gyro about ten times faster and a magnetometer. They are kept apart as a configuration-shift set and never pooled with the rest.

> **Field Note: The two corpora**
>
> Pedestrian: ULISS [93], Etalab Open License 2.0, held out by subject, scored against a two-dimensional foot-mounted reference. Car: comma2k19 [283], MIT licence, held out by drive, scored against pseudo-truth. Its satellite fixes are logged when they arrive rather than when they are valid, so the loader moves each one earlier by one constant calibrated against the reference pose (section 11.1).

Figure 9.6 shows both families at the four horizons of section 9.2, and table 9.4 puts the tail beside every median. All are displacement errors, so lower is better.

![How far ahead a roll-out is worth anything. Left, the ULISS pedestrian corpus against its two-dimensional foot-mounted reference; right, comma2k19 against that corpus’s own vision-aided pose, which is pseudo-truth.](../img/09p_horizon.svg)

**Figure 9.6.** How far ahead a roll-out is worth anything. Left, the ULISS pedestrian corpus against its two-dimensional foot-mounted reference; right, comma2k19 against that corpus’s own vision-aided pose, which is pseudo-truth. Top row: median displacement error, ninetieth percentile dotted. Rows below: the uncertainty each arm reports, its coverage against the nominal level, and how much worse the turning tail is than the rest, per metre travelled. CV is constant velocity, CA constant acceleration and Singer the correlated-noise model; `hold` predicts no motion and is drawn in the top row only; in the car column the dashed learned-head line is the network trained whole on car drives. Source: `book/figures/09p_horizon.py`.

**On foot, the two-line kinematic model has the lower median, mean and ninetieth-percentile error at every horizon this book’s filter could use, one second and longer.** At one second the constant-velocity roll-out’s median error is $0.331\,\mathrm{m}$ against the learned head’s $0.444$. At five seconds it is $1.70$ against $2.88$.

The head wins one median, the one at half a second, at $0.423$ against $0.479$, and loses the other three statistics there. At one, two and five seconds it has the smaller maximum. So from one second out the roll-out is better in the middle of the distribution and the network at its extreme edge.

**Table 9.4.** The tail beside every median. Displacement error from the forecast’s own anchor, in metres, so a forecaster is not charged for the tracker’s position error. Pedestrian blocks hold one thousand scored forecasts per cell and car blocks three hundred and twenty-nine. The car’s learned head is a car-trained head on the pedestrian backbone. The two corpora are two findings and not one comparison.

| Horizon | Median | Mean | P90 | Max |
| --- | --: | --: | --: | --: |
| *Pedestrian, constant velocity* |  |  |  |  |
| $0.5\,\mathrm{s}$ | 0.48 | 0.47 | 0.80 | 1.41 |
| $1\,\mathrm{s}$ | 0.33 | 0.37 | 0.64 | 2.17 |
| $2\,\mathrm{s}$ | 0.64 | 0.74 | 1.25 | 4.23 |
| $5\,\mathrm{s}$ | 1.70 | 1.98 | 3.55 | 11.44 |
| *Pedestrian, correlated noise* |  |  |  |  |
| $0.5\,\mathrm{s}$ | 0.48 | 0.47 | 0.80 | 1.45 |
| $1\,\mathrm{s}$ | 0.34 | 0.39 | 0.68 | 2.22 |
| $2\,\mathrm{s}$ | 0.68 | 0.78 | 1.36 | 4.35 |
| $5\,\mathrm{s}$ | 1.75 | 2.07 | 3.67 | 12.00 |
| *Pedestrian, learned head* |  |  |  |  |
| $0.5\,\mathrm{s}$ | 0.42 | 0.49 | 1.01 | 1.46 |
| $1\,\mathrm{s}$ | 0.44 | 0.46 | 0.81 | 1.80 |
| $2\,\mathrm{s}$ | 0.94 | 0.97 | 1.67 | 3.58 |
| $5\,\mathrm{s}$ | 2.88 | 2.80 | 4.41 | 9.01 |
| *Car, correlated noise* |  |  |  |  |
| $0.5\,\mathrm{s}$ | 0.03 | 0.06 | 0.09 | 2.28 |
| $1\,\mathrm{s}$ | 0.11 | 0.17 | 0.28 | 4.87 |
| $2\,\mathrm{s}$ | 0.45 | 0.67 | 1.22 | 10.54 |
| $5\,\mathrm{s}$ | 3.17 | 4.49 | 9.38 | 34.45 |
| *Car, constant velocity* |  |  |  |  |
| $0.5\,\mathrm{s}$ | 0.08 | 0.11 | 0.19 | 1.78 |
| $1\,\mathrm{s}$ | 0.25 | 0.34 | 0.66 | 2.94 |
| $2\,\mathrm{s}$ | 0.85 | 1.20 | 2.47 | 7.47 |
| $5\,\mathrm{s}$ | 5.15 | 6.69 | 13.93 | 35.64 |
| *Car, learned head* |  |  |  |  |
| $0.5\,\mathrm{s}$ | 2.70 | 3.24 | 6.40 | 9.93 |
| $1\,\mathrm{s}$ | 5.24 | 6.38 | 12.69 | 19.75 |
| $2\,\mathrm{s}$ | 10.73 | 12.37 | 24.79 | 38.20 |
| $5\,\mathrm{s}$ | 29.44 | 32.21 | 58.85 | 90.36 |

**In the car the best classical model changes and the learned head is not usable.** There the correlated-noise model leads constant velocity on the median, mean and ninetieth percentile at every horizon, at $0.451\,\mathrm{m}$ against $0.851$ in the median at two seconds. Constant velocity has the smaller maximum at half a second, one and two seconds. On foot the median order at two seconds is the reverse, so which model to choose is a property of the platform and not of the family.

The pedestrian network applied to a car does the same as predicting no motion at all: $42.425\,\mathrm{m}$ at two seconds against $42.456$ for that zero-motion arm.

Two networks trained for the car had to pass an acceptance criterion on validation drives at two seconds: beat the zero-motion arm and land within a factor of $1.25$ of the constant-velocity roll-out. A car-trained head on the frozen pedestrian backbone, the arm in table 9.4, read $22.22\,\mathrm{m}$ and did not beat the zero-motion arm’s $19.54$. The same network trained whole on car drives read $5.557\,\mathrm{m}$ against a threshold of about $1.46$. So no car head is offered for deployment, and both arms are drawn in fig. 9.6.

Starting the same roll-outs from the reference instead of from the tracker does not give an upper bound. Across five roll-out models (constant velocity, constant acceleration, correlated noise, coordinated turn and no motion) and four horizons on foot, the reference-seeded arm is the worse of the pair in sixteen of twenty cells and tied in the other four. The reason is that the reference is foot-mounted, so its derivative is the foot’s velocity and not the body’s. In the car the reference-seeded arm is better in fifteen, tied in four and worse in one.

So the cheap classical forecast is the one to beat. The next section asks what a device can run, and at what cost.

## References

[1] Nadya Abdel Madjid, Abdulrahman Ahmad, Murad Mebrahtu, Yousef Babaa, Abdelmoamen Nasser, Sumbal Malik, Bilal Hassan, Naoufel Werghi, Jorge Dias, and Majid Khonji. Trajectory prediction for autonomous driving: Progress, limitations, and future directions. *Information Fusion*, 126:103588, 2026. doi: [10.1016/j.inffus.2025.103588](https://doi.org/10.1016/j.inffus.2025.103588). Open-access preprint: [arXiv:2503.03262](https://arxiv.org/abs/2503.03262).

[6] Alexandre Alahi, Kratarth Goel, Vignesh Ramanathan, Alexandre Robicquet, Li Fei-Fei, and Silvio Savarese. Social LSTM: Human trajectory prediction in crowded spaces. In *2016 IEEE Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 961–971, 2016. doi: [10.1109/CVPR.2016.110](https://doi.org/10.1109/CVPR.2016.110).

[11] Javad Amirian, Bingqing Zhang, Francisco Valente Castro, Juan José Baldelomar, Jean-Bernard Hayet, and Julien Pettré. OpenTraj: Assessing prediction complexity in human trajectories datasets. In *Computer Vision – ACCV 2020*, Lecture Notes in Computer Science, pages 566–582. Springer International Publishing, 2021. doi: [10.1007/978-3-030-69544-6_34](https://doi.org/10.1007/978-3-030-69544-6_34). Open-access preprint: [arXiv:2010.00890](https://arxiv.org/abs/2010.00890).

[20] Inhwan Bae, Junoh Lee, and Hae-Gon Jeon. Can language beat numerical regression? Language-based multimodal trajectory prediction. In *2024 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 753–766, 2024. doi: [10.1109/CVPR52733.2024.00078](https://doi.org/10.1109/CVPR52733.2024.00078). Open-access preprint: [arXiv:2403.18447](https://arxiv.org/abs/2403.18447).

[29] Stefan Becker, Ronny Hug, Wolfgang Hübner, and Michael Arens. RED: A simple but effective baseline predictor for the TrajNet benchmark. In *Computer Vision – ECCV 2018 Workshops*, Lecture Notes in Computer Science, pages 138–153. Springer International Publishing, 2019. doi: [10.1007/978-3-030-11015-4_13](https://doi.org/10.1007/978-3-030-11015-4_13). Preprint, under the earlier title "An Evaluation of Trajectory Prediction Approaches and Notes on the TrajNet Benchmark": [arXiv:1805.07663](https://arxiv.org/abs/1805.07663).

[51] Yuning Chai, Benjamin Sapp, Mayank Bansal, and Dragomir Anguelov. MultiPath: Multiple probabilistic anchor trajectory hypotheses for behavior prediction. In *Proceedings of the Conference on Robot Learning (CoRL 2019)*, volume 100 of *Proceedings of Machine Learning Research*, pages 86–99. PMLR, 2020. URL <https://proceedings.mlr.press/v100/chai20a.html>. Open-access preprint: [arXiv:1910.05449](https://arxiv.org/abs/1910.05449).

[53] Ming-Fang Chang, John Lambert, Patsorn Sangkloy, Jagjeet Singh, Slawomir Bak, Andrew Hartnett, De Wang, Peter Carr, Simon Lucey, Deva Ramanan, and James Hays. Argoverse: 3D tracking and forecasting with rich maps. In *2019 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 8740–8749, 2019. doi: [10.1109/CVPR.2019.00895](https://doi.org/10.1109/CVPR.2019.00895). Open-access preprint: [arXiv:1911.02620](https://arxiv.org/abs/1911.02620).

[56] Jiahe Chen, Jinkun Cao, Dahua Lin, Kris Kitani, and Jiangmiao Pang. MGF: Mixed gaussian flow for diverse trajectory prediction. In *Advances in Neural Information Processing Systems 37 (NeurIPS 2024)*, 2024. URL <https://proceedings.neurips.cc/paper_files/paper/2024/hash/69f3eb242c7c9df9ea2f2b66ea8b3c0f-Abstract-Conference.html>. Open-access preprint: [arXiv:2402.12238](https://arxiv.org/abs/2402.12238).

[75] Scott Ettinger, Shuyang Cheng, Benjamin Caine, Chenxi Liu, Hang Zhao, Sabeek Pradhan, Yuning Chai, Ben Sapp, Charles Qi, Yin Zhou, Zoey Yang, Aurelien Chouard, Pei Sun, Jiquan Ngiam, Vijay Vasudevan, Alexander McCauley, Jonathon Shlens, and Dragomir Anguelov. Large scale interactive motion forecasting for autonomous driving: The Waymo open motion dataset. In *2021 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 9690–9699, 2021. doi: [10.1109/ICCV48922.2021.00957](https://doi.org/10.1109/ICCV48922.2021.00957). Open-access preprint: [arXiv:2104.10133](https://arxiv.org/abs/2104.10133).

[82] Lan Feng, Mohammadhossein Bahari, Kaouther Messaoud Ben Amor, Éloi Zablocki, Matthieu Cord, and Alexandre Alahi. UniTraj: A unified framework for scalable vehicle trajectory prediction. In *Computer Vision – ECCV 2024*, Lecture Notes in Computer Science, pages 106–123. Springer Nature Switzerland, 2024. doi: [10.1007/978-3-031-73254-6_7](https://doi.org/10.1007/978-3-031-73254-6_7). Open-access preprint: [arXiv:2403.15098](https://arxiv.org/abs/2403.15098).

[93] Hanyuan Fu. Pedestrian inertial navigation dataset with wearable sensor. Dataset, version 2.1, Recherche Data Gouv (Université Gustave Eiffel), 2023. <https://doi.org/10.57745/ZCBIIB>

[95] Jiyang Gao, Chen Sun, Hang Zhao, Yi Shen, Dragomir Anguelov, Congcong Li, and Cordelia Schmid. VectorNet: Encoding HD maps and agent dynamics from vectorized representation. In *2020 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 11522–11530, 2020. doi: [10.1109/CVPR42600.2020.01154](https://doi.org/10.1109/CVPR42600.2020.01154). Open-access preprint: [arXiv:2005.04259](https://arxiv.org/abs/2005.04259).

[104] Carlos Gómez-Huélamo, Marcos V. Conde, Rafael Barea, Manuel Ocaña, and Luis M. Bergasa. Efficient baselines for motion prediction in autonomous driving. *IEEE Transactions on Intelligent Transportation Systems*, 25(5):4192–4205, 2024. doi: [10.1109/TITS.2023.3331143](https://doi.org/10.1109/TITS.2023.3331143). Open-access preprint: [arXiv:2309.03387](https://arxiv.org/abs/2309.03387).

[112] Junru Gu, Chen Sun, and Hang Zhao. DenseTNT: End-to-end trajectory prediction from dense goal sets. In *2021 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 15283–15292, 2021. doi: [10.1109/ICCV48922.2021.01502](https://doi.org/10.1109/ICCV48922.2021.01502). Open-access preprint: [arXiv:2108.09640](https://arxiv.org/abs/2108.09640).

[114] Agrim Gupta, Justin Johnson, Li Fei-Fei, Silvio Savarese, and Alexandre Alahi. Social GAN: Socially acceptable trajectories with generative adversarial networks. In *2018 IEEE/CVF Conference on Computer Vision and Pattern Recognition*, pages 2255–2264, 2018. doi: [10.1109/CVPR.2018.00240](https://doi.org/10.1109/CVPR.2018.00240).

[126] Dirk Helbing and Péter Molnár. Social force model for pedestrian dynamics. *Physical Review E*, 51(5):4282–4286, 1995. doi: [10.1103/PhysRevE.51.4282](https://doi.org/10.1103/PhysRevE.51.4282).

[134] Ronny Hug, Stefan Becker, Wolfgang Hübner, and Michael Arens. Quantifying the complexity of standard benchmarking datasets for long-term human trajectory prediction. *IEEE Access*, 9:77693–77704, 2021. doi: [10.1109/ACCESS.2021.3082904](https://doi.org/10.1109/ACCESS.2021.3082904). Open-access preprint: [arXiv:2005.13934](https://arxiv.org/abs/2005.13934).

[145] Chiyu Max Jiang, Andre Cornman, Cheolho Park, Benjamin Sapp, Yin Zhou, and Dragomir Anguelov. MotionDiffuser: Controllable multi-agent motion prediction using diffusion. In *2023 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 9644–9653, 2023. doi: [10.1109/CVPR52729.2023.00930](https://doi.org/10.1109/CVPR52729.2023.00930). Open-access preprint: [arXiv:2306.03083](https://arxiv.org/abs/2306.03083).

[165] Julian Francisco Pieter Kooij, Nicolas Schneider, Fabian Flohr, and Dariu M. Gavrila. Context-based pedestrian path prediction. In *Computer Vision – ECCV 2014*, volume 8694 of *Lecture Notes in Computer Science*, pages 618–633. Springer, 2014. doi: [10.1007/978-3-319-10599-4_40](https://doi.org/10.1007/978-3-319-10599-4_40).

[167] Parth Kothari, Sven Kreiss, and Alexandre Alahi. Human trajectory forecasting in crowds: A deep learning perspective. *IEEE Transactions on Intelligent Transportation Systems*, 23(7):7386–7400, 2022. doi: [10.1109/TITS.2021.3069362](https://doi.org/10.1109/TITS.2021.3069362). Open-access preprint: [arXiv:2007.03639](https://arxiv.org/abs/2007.03639).

[178] Stéphanie Lefèvre, Dizan Vasquez, and Christian Laugier. A survey on motion prediction and risk assessment for intelligent vehicles. *ROBOMECH Journal*, 1(1):1, 2014. doi: [10.1186/s40648-014-0001-z](https://doi.org/10.1186/s40648-014-0001-z).

[179] Alon Lerner, Yiorgos Chrysanthou, and Dani Lischinski. Crowds by example. *Computer Graphics Forum*, 26(3):655–664, 2007. doi: [10.1111/j.1467-8659.2007.01089.x](https://doi.org/10.1111/j.1467-8659.2007.01089.x).

[185] Ming Liang, Bin Yang, Rui Hu, Yun Chen, Renjie Liao, Song Feng, and Raquel Urtasun. Learning lane graph representations for motion forecasting. In *Computer Vision – ECCV 2020*, Lecture Notes in Computer Science, pages 541–556. Springer International Publishing, 2020. doi: [10.1007/978-3-030-58536-5_32](https://doi.org/10.1007/978-3-030-58536-5_32). ECCV 2020 Oral. The method is named LaneGCN. Open-access preprint: [arXiv:2007.13732](https://arxiv.org/abs/2007.13732).

[206] Karttikeya Mangalam, Harshayu Girase, Shreyas Agarwal, Kuan-Hui Lee, Ehsan Adeli, Jitendra Malik, and Adrien Gaidon. It is not the journey but the destination: Endpoint conditioned trajectory prediction. In *Computer Vision – ECCV 2020*, volume 12347 of *Lecture Notes in Computer Science*, pages 759–776. Springer, 2020. doi: [10.1007/978-3-030-58536-5_45](https://doi.org/10.1007/978-3-030-58536-5_45). Open-access preprint: [arXiv:2004.02025](https://arxiv.org/abs/2004.02025). The method is named PECNet.

[207] Karttikeya Mangalam, Yang An, Harshayu Girase, and Jitendra Malik. From goals, waypoints & paths to long term human trajectory forecasting. In *2021 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 15213–15222, 2021. doi: [10.1109/ICCV48922.2021.01495](https://doi.org/10.1109/ICCV48922.2021.01495). Open-access preprint: [arXiv:2012.01526](https://arxiv.org/abs/2012.01526). The method is named Y-net.

[220] Abduallah Mohamed, Kun Qian, Mohamed Elhoseiny, and Christian Claudel. Social-STGCNN: A social spatio-temporal graph convolutional neural network for human trajectory prediction. In *2020 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 14412–14420, 2020. doi: [10.1109/CVPR42600.2020.01443](https://doi.org/10.1109/CVPR42600.2020.01443). Open-access preprint: [arXiv:2002.11927](https://arxiv.org/abs/2002.11927).

[221] Abduallah Mohamed, Deyao Zhu, Warren Vu, Mohamed Elhoseiny, and Christian Claudel. Social-implicit: Rethinking trajectory prediction evaluation and the effectiveness of implicit maximum likelihood estimation. In *Computer Vision – ECCV 2022*, Lecture Notes in Computer Science, pages 463–479. Springer Nature Switzerland, 2022. doi: [10.1007/978-3-031-20047-2_27](https://doi.org/10.1007/978-3-031-20047-2_27). Open-access preprint: [arXiv:2203.03057](https://arxiv.org/abs/2203.03057).

[230] Nigamaa Nayakanti, Rami Al-Rfou, Aurick Zhou, Kratarth Goel, Khaled S. Refaat, and Benjamin Sapp. Wayformer: Motion forecasting via simple & efficient attention networks. In *2023 IEEE International Conference on Robotics and Automation (ICRA)*, pages 2980–2987, 2023. doi: [10.1109/ICRA48891.2023.10160609](https://doi.org/10.1109/ICRA48891.2023.10160609). Open-access preprint: [arXiv:2207.05844](https://arxiv.org/abs/2207.05844).

[243] S. Pellegrini, Andreas Ess, Konrad Schindler, and Luc Van Gool. You’ll never walk alone: Modeling social behavior for multi-target tracking. In *2009 IEEE 12th International Conference on Computer Vision*, pages 261–268, 2009. doi: [10.1109/ICCV.2009.5459260](https://doi.org/10.1109/ICCV.2009.5459260).

[248] Tung Phan-Minh, Elena Corina Grigore, Freddy A. Boulton, Oscar Beijbom, and Eric M. Wolff. CoverNet: Multimodal behavior prediction using trajectory sets. In *2020 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 14062–14071, 2020. doi: [10.1109/CVPR42600.2020.01408](https://doi.org/10.1109/CVPR42600.2020.01408). Open-access preprint: [arXiv:1911.10298](https://arxiv.org/abs/1911.10298).

[269] Andrey Rudenko, Luigi Palmieri, Michael Herman, Kris M. Kitani, Dariu M. Gavrila, and Kai O. Arras. Human motion trajectory prediction: a survey. *The International Journal of Robotics Research*, 39(8):895–935, 2020. doi: [10.1177/0278364920917446](https://doi.org/10.1177/0278364920917446). Open-access preprint: [arXiv:1905.06113](https://arxiv.org/abs/1905.06113).

[278] Tim Salzmann, Boris Ivanovic, Punarjay Chakravarty, and Marco Pavone. Trajectron++: Dynamically-feasible trajectory forecasting with heterogeneous data. In *Computer Vision – ECCV 2020*, Lecture Notes in Computer Science, pages 683–700. Springer International Publishing, 2020. doi: [10.1007/978-3-030-58523-5_40](https://doi.org/10.1007/978-3-030-58523-5_40). Open-access preprint: [arXiv:2001.03093](https://arxiv.org/abs/2001.03093).

[283] Harald Schäfer, Eder Santana, Andrew Haden, and Riccardo Biasini. A commute in data: The comma2k19 dataset. [arXiv:1812.05752](https://arxiv.org/abs/1812.05752), 2018.

[285] Christoph Schöller, Vincent Aravantinos, Florian Lay, and Alois Knoll. What the constant velocity model can teach us about pedestrian motion prediction. *IEEE Robotics and Automation Letters*, 5(2):1696–1703, 2020. doi: [10.1109/LRA.2020.2969925](https://doi.org/10.1109/LRA.2020.2969925). Preprint [arXiv:1903.07933](https://arxiv.org/abs/1903.07933).

[286] Matthias Schreier, Volker Willert, and Jürgen Adamy. An integrated approach to maneuver-based trajectory prediction and criticality assessment in arbitrary road environments. *IEEE Transactions on Intelligent Transportation Systems*, 17(10):2751–2766, 2016. doi: [10.1109/TITS.2016.2522507](https://doi.org/10.1109/TITS.2016.2522507).

[289] Ari Seff, Brian Cera, Dian Chen, Mason Ng, Aurick Zhou, Nigamaa Nayakanti, Khaled S. Refaat, Rami Al-Rfou, and Benjamin Sapp. MotionLM: Multi-agent motion forecasting as language modeling. In *2023 IEEE/CVF International Conference on Computer Vision (ICCV)*, pages 8545–8556, 2023. doi: [10.1109/ICCV51070.2023.00788](https://doi.org/10.1109/ICCV51070.2023.00788). Open-access preprint: [arXiv:2309.16534](https://arxiv.org/abs/2309.16534).

[292] Liushuai Shi, Le Wang, Chengjiang Long, Sanping Zhou, Mo Zhou, Zhenxing Niu, and Gang Hua. SGCN: Sparse graph convolution network for pedestrian trajectory prediction. In *2021 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 8990–8999, 2021. doi: [10.1109/CVPR46437.2021.00888](https://doi.org/10.1109/CVPR46437.2021.00888). Open-access preprint: [arXiv:2104.01528](https://arxiv.org/abs/2104.01528).

[293] Shaoshuai Shi, Li Jiang, Dengxin Dai, and Bernt Schiele. Motion transformer with global intention localization and local movement refinement. In *Advances in Neural Information Processing Systems 35 (NeurIPS 2022)*, pages 6531–6543, 2022. doi: [10.52202/068431-0473](https://doi.org/10.52202/068431-0473). Open-access preprint: [arXiv:2209.13508](https://arxiv.org/abs/2209.13508). The method is named MTR.

[318] Xiaoyu Tian, Junru Gu, Bailin Li, Yicheng Liu, Yang Wang, Zhiyong Zhao, Kun Zhan, Peng Jia, Xianpeng Lang, and Hang Zhao. DriveVLM: The convergence of autonomous driving and large vision-language models. arXiv preprint [arXiv:2402.12289](https://arxiv.org/abs/2402.12289), 2024. v5, 25 June 2024; no venue on the record.

[320] Syed Izzat Ullah and Jose Baca. AeroCast: Probabilistic 3D trajectory prediction for non-cooperative aerial obstacles via Transformer-MDN architecture. arXiv preprint [arXiv:2606.25122](https://arxiv.org/abs/2606.25122), 2026. v1; preprint, no venue.

[331] Letian Wang, Marc-Antoine Lavoie, Sandro Papais, Barza Nisar, Yuxiao Chen, Wenhao Ding, Boris Ivanovic, Hao Shao, Abulikemu Abuduweili, Evan Cook, Yang Zhou, Peter Karkus, Jiachen Li, Changliu Liu, Marco Pavone, and Steven Waslander. Trends in motion prediction toward deployable and generalizable autonomy: A revisit and perspectives. arXiv preprint [arXiv:2505.09074](https://arxiv.org/abs/2505.09074), 2025. v1 14 May 2025, v4 11 November 2025; no venue and no journal reference on the record.

[343] Benjamin Wilson, William Qi, Tanmay Agarwal, John Lambert, Jagjeet Singh, Siddhesh Khandelwal, Bowen Pan, Ratnesh Kumar, Andrew Hartnett, Jhony Kaesemodel Pontes, Deva Ramanan, Peter Carr, and James Hays. Argoverse 2: Next generation datasets for self-driving perception and forecasting. In *Proceedings of the Neural Information Processing Systems Track on Datasets and Benchmarks*, 2021. Open-access preprint: [arXiv:2301.00493](https://arxiv.org/abs/2301.00493) (posted 2 January 2023).

[345] Wei Wu, Xiaoxin Feng, Ziyan Gao, and Yuheng Kan. SMART: Scalable multi-agent real-time motion generation via next-token prediction. In *Advances in Neural Information Processing Systems 37 (NeurIPS 2024)*, pages 114048–114071, 2024. doi: [10.52202/079017-3622](https://doi.org/10.52202/079017-3622). Open-access preprint: [arXiv:2405.15677](https://arxiv.org/abs/2405.15677).

[354] Yi Xu, Ruining Yang, Yitian Zhang, Jianglin Lu, Mingyuan Zhang, Yizhou Wang, Lili Su, and Yun Fu. Trajectory prediction meets large language models: A survey. arXiv preprint [arXiv:2506.03408](https://arxiv.org/abs/2506.03408), 2025. v2; preprint, no venue on record.

[359] Cunjun Yu, Xiao Ma, Jiawei Ren, Haiyu Zhao, and Shuai Yi. Spatio-temporal graph transformer networks for pedestrian trajectory prediction. In *Computer Vision – ECCV 2020*, Lecture Notes in Computer Science, pages 507–523. Springer International Publishing, 2020. doi: [10.1007/978-3-030-58610-2_30](https://doi.org/10.1007/978-3-030-58610-2_30). The method is named STAR. Open-access preprint: [arXiv:2005.08514](https://arxiv.org/abs/2005.08514).

[363] Weili Zeng, Xiao Chu, Zhengfeng Xu, Yan Liu, and Zhibin Quan. Aircraft 4D trajectory prediction in civil aviation: A review. *Aerospace*, 9(2):91, 2022. doi: [10.3390/aerospace9020091](https://doi.org/10.3390/aerospace9020091).

[372] Hang Zhao, Jiyang Gao, Tian Lan, Chen Sun, Ben Sapp, Balakrishnan Varadarajan, Yue Shen, Yi Shen, Yuning Chai, Cordelia Schmid, Congcong Li, and Dragomir Anguelov. TNT: Target-driven trajectory prediction. In *Proceedings of the 2020 Conference on Robot Learning (CoRL 2020)*, volume 155 of *Proceedings of Machine Learning Research*, pages 895–904. PMLR, 2021. URL <https://proceedings.mlr.press/v155/zhao21b.html>. Open-access preprint: [arXiv:2008.08294](https://arxiv.org/abs/2008.08294).

[376] Zikang Zhou, Luyao Ye, Jianping Wang, Kui Wu, and Kejie Lu. HiVT: Hierarchical vector transformer for multi-agent motion prediction. In *2022 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pages 8813–8823, 2022. doi: [10.1109/CVPR52688.2022.00862](https://doi.org/10.1109/CVPR52688.2022.00862).

[378] Brian D. Ziebart, Nathan Ratliff, Garratt Gallagher, Christoph Mertz, Kevin Peterson, J. Andrew Bagnell, Martial Hebert, Anind K. Dey, and Siddhartha Srinivasa. Planning-based prediction for pedestrians. In *2009 IEEE/RSJ International Conference on Intelligent Robots and Systems*, pages 3931–3936, 2009. doi: [10.1109/IROS.2009.5354147](https://doi.org/10.1109/IROS.2009.5354147).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "How the Field Predicts Motion", Section 9.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/how-the-field-predicts-motion/

```bibtex
@incollection{mohamed2026nvmt-9-3-how-the-field-predicts-motion,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{How the Field Predicts Motion}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {358--372},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/how-the-field-predicts-motion/}
}
```

## For AI agents

- What this is: Section 9.3 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/how-the-field-predicts-motion/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/how-the-field-predicts-motion/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
