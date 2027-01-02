# 7.4 When the Inertial Stream Is Not Enough: Control Inputs

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 7, Classical Motion Models. Printed pages 271 to 275.  
Web page: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/when-the-inertial-stream-is-not-enough/>

> **Key Idea**
>
> An inertial sensor feels what the platform did, not what it was told. Platform signals such as wheel speeds, steering, or rotor commands can settle what inertial data leaves unclear. On a car the wheel speed pays most, as insurance against a bad starting state.

An inertial sensor measures the result of the forces acting on a platform. It does not measure the commands that produced them. Most of the time that distinction is harmless, because the result is what the filter wants. It stops being harmless when the result is ambiguous, when it arrives too late to be useful, or when the quantity that would resolve it is already sitting on a bus somewhere on the platform, unread. This section is the one home for that question, for hand-written and learned models alike. Section 7.2 named the input $\boldsymbol{u}$ as part of each model’s form and deferred here; this is where it gets obtained, timed, and trusted.

## 7.4.1 The Quadrotor: Thrust Resolves What Drag Leaves Ambiguous

Equation (7.6) already showed that a multirotor’s horizontal velocity is partially observable from inertial data, because rotor drag writes velocity into the horizontal specific force. Partially is the operative word. That observability runs entirely through the drag coefficient matrix $\boldsymbol{K}$ [312], and $\boldsymbol{K}$ is small, so the velocity signal it produces is small, and it degrades in exactly the regimes where the platform is hardest to track.

Adding the collective thrust as a model input changes the situation qualitatively rather than incrementally. With thrust magnitude and attitude both known, eq. (7.6) predicts acceleration through the dynamics instead of merely observing it after the fact, which converts the model from reactive to predictive [204]. For a platform whose accelerations are large and brief, that difference matters more than any amount of filter tuning.

> **Warning: A commanded thrust is not a measured one**
>
> Thrust is almost never measured. It is inferred from motor commands or rotor speed through a thrust model that battery sag, propeller wear, and airspeed all shift. A filter that treats a command as a measurement is over-confident exactly when the thrust model fails.

## 7.4.2 The Road Vehicle: the Bus Already Knows

A road vehicle is the opposite situation, and it is the more common one in practice. The quantity you want is not merely inferable, it is broadcast. Wheel speed and steering angle are published on the vehicle’s controller area network (CAN) bus, sampled at rates comparable to an inertial sensor, and wheel speed in particular is a velocity source whose error structure is completely unlike an inertial one: it does not drift with time. Feeding it to the bicycle model of eq. (7.4) changes the character of a tunnel coast rather than merely its size, because the speed being integrated no longer drifts with the clock, and no phone riding in the same vehicle has access to that signal at all. What it does not do is make the coast accurate on its own. Section 7.4.3 runs three arms over the same forty seconds of real driving and finds that the wheel speed is the channel that pays, that heading taken from the steering angle is the weaker channel, and that the benefit is largest not where the coast starts from a good state but where it starts from a bad one.

Three failure modes deserve naming, because each has a different fix. Wheel slip breaks the rolling assumption and, as section 7.2.5 noted, does so with a sign rather than symmetrically. Scale error is systematic: wheel speed is derived from rotation, so it inherits any error in the assumed rolling radius, and tyre wear, load, and pressure all move that radius. Section 8.6 measures this effect on real vehicle data, because it is the cleanest example of scale error in the book. Latency is the third: a bus signal is timestamped when it is received rather than when the wheel turned, which is the timing problem of section 1.8.7 and the multi-rate arrival problem of section 4.8 in a new costume.

> **Field Note: Timestamps, signs, and speeds in a real vehicle log**
>
> The log’s satellite fixes are also stamped on arrival, so every result uses fix times corrected by one constant calibrated against the reference pose (section 11.1). Its steering is positive for a *left* turn, opposite to this book’s convention; the loader stays faithful and the tracker flips the sign at use (section 1.7.4). Fusing its vehicle speed with the wheel speeds counts one piece of evidence twice, as overlapping windows do in section 8.7.

A CAN bus usually publishes a vehicle speed and the individual wheel speeds, and in the vehicle log behind this chapter the vehicle speed is their mean to within a few centimetres per second, so fusing both counts one piece of evidence twice. The per-wheel signals do carry something their mean does not, and it costs nothing to use. The difference between the left and right wheel speeds is a yaw rate, through the same differential relation eq. (7.5) applied to a two-wheeled robot, with the vehicle’s track width standing in for the robot’s.

> **Result: Recovering the track width from two wheel-speed channels**
>
> Over the $2222$ turning samples of real driving, the fit returns an effective track width of $1.596\,\mathrm{m}$ against the manufacturer’s $1.570\,\mathrm{m}$, within $2.6\,\mathrm{cm}$. Effective, because each side averages a steered front and a fixed rear wheel; a rear-pair fit would isolate the true quantity. The fit’s sign corroborates the book’s rotation convention (section 1.4.2).

The relation also yields a yaw rate that does not come from the gyroscope, which is precisely the error-independent input the next subsection argues for.

> **Pitfall**
>
> Fit a platform model where its signal lives. On real driving, a steering-ratio fit on the high-steering samples gives $18.8$ to one; pooled over the whole log, where near-zero steering is mostly noise, it gives $25.1$, a third too high, and the worst segment $41.4$. Fit on high steering, validate on the rest.

## 7.4.3 The General Pattern

Stated once, so it transfers to platforms this book does not cover: any measured or commanded quantity upstream of the motion is a candidate model input. Three questions decide whether to use it. Is it available, at a usable rate, with a usable timestamp? Is its error independent of the inertial error, which is what determines whether it adds information or merely adds correlation? And is it a measurement or a command, since a command tells you what was asked for rather than what happened?

The non-holonomic constraint of section 7.2.4 is worth revisiting in this light, because it answers all three questions perfectly and costs nothing. The statement "this vehicle does not travel sideways" needs no sensor, no bus access, and no timestamp, and its error is entirely independent of the inertial error. It is cheap, and in long satellite gaps it is among the most useful inputs in this section [68]. Wheel-speed and non-holonomic aiding are standard practice in land navigation for exactly this reason [235].

This chapter does not test the constraint. It was tested later in this book’s filter, on $66$ thirty-second gaps over $22$ car drives. The sideways statement alone takes the median error at the end of the gap from $53\,\mathrm{m}$ to $24$. Adding the vertical statement of section 7.2.4 helps much less, leaving $45\,\mathrm{m}$, and it makes some drives worse, because real roads slope. Take care on hills, and with a sensor that is not mounted squarely.

Figure 7.4 is the measurement behind this section. Three arms dead-reckon the last forty seconds of the same minute of real driving forward from one filter state, with no satellite fix reaching any of them afterwards: inertial data alone, the bicycle model driven by the bus’s wheel speed and steering angle, and the bus’s speed with the inertial heading.

> **Result: Three arms over a forty-second coast of real driving**
>
> Drawn-coast medians: $11.2\,\mathrm{m}$ inertial, $3.3$ bicycle, $4.2\,\mathrm{m}$ bus speed with inertial heading; endpoints $69$, $48$ and $26\,\mathrm{m}$. The bus arms swap order: the steering arm is close for most of the coast and far at its end. Over coasts of five to thirty seconds, the order (bus speed with inertial heading, bicycle, inertial) holds at five of six horizons; at ten seconds the inertial arm’s $3.6\,\mathrm{m}$ beats the bicycle’s $4.3$.

Across the sweep the gap between the inertial arm and the bus speed with inertial heading opens with the coast, from $5.8\%$ at five seconds to a factor of $2.76$ at thirty, where their min-to-max bands stop overlapping, while the placements behind each horizon fall from thirteen to five. That is the shape to expect when a velocity that does not drift is set against one obtained by integrating: the advantage accumulates. The placements are a handful, not a separation with a confidence interval attached.

Which channel carries the value is the sharper question, and the two bus arms are built to answer it, because they differ only in where the heading comes from. Taking the heading from the inertial stream instead of the steering angle brings the twenty- and thirty-second medians from $10.6$ to $6.9\,\mathrm{m}$ and from $26.0$ to $15.2$. The wheel speed is the part that pays. Steering is the weak channel, which is what should be expected of a signal that reports what the driver asked for rather than what the vehicle did, and its error compounds in the way heading errors do: a small steering-ratio error becomes a heading error, and a heading error becomes an unbounded position error as soon as the car turns.

The accuracy ordering is not the strongest argument for reading the bus, and the strongest one only appears when the arms are started badly.

> **Result: Insurance against a bad starting state**
>
> Handed an unsettled filter state, the inertial arm’s thirty-second median degrades by a factor of five, from $42$ to $218\,\mathrm{m}$, over five settled and six unsettled starts. The bus-driven arms do not degrade; their unsettled medians even come in lower, which shows insensitivity rather than benefit, since the windows differ.

The mechanism is not subtle: the bus-driven arms take their velocity from outside the filter, so it does not inherit the filter’s errors about itself. That is insurance on top of accuracy, and insurance pays out on exactly the occasions nobody schedules.

For a learned model (chapter 8), all of this simply becomes extra input channels, and this is where a learned model has a structural advantage over a hand-written one. The mapping from commands to motion is the most platform-specific part of the whole problem, full of the aerodynamic and mechanical detail that is tedious to model and easy to measure. A network fit on a specific airframe or a specific vehicle learns that mapping without anyone writing it down, at the cost of only being valid for platforms resembling the one it was fit on.

![The platform’s own signals buy accuracy over a coast, and they buy something worth more: insurance against a bad starting state.](../img/07_control_input.svg)

**Figure 7.4.** The platform’s own signals buy accuracy over a coast, and they buy something worth more: insurance against a bad starting state. The same measured segment dead-reckoned three ways from one filter state, with no fix reaching any arm afterwards: from inertial data alone; from the vehicle’s wheel speed and steering angle entering the kinematic bicycle model of eq. (7.4) as inputs; and from the wheel speed with the inertial heading. From a settled state the bus-driven arms are ahead at five of the six coast lengths swept here; at ten seconds the inertial arm edges the steering-driven one. The number worth carrying is not who wins, it is that the gap between the inertial arm and the bus speed with inertial heading opens with the coast: $5.8\%$ at five seconds, a factor of $2.76$ at thirty. The drawn placement ends $48$ and $26\,\mathrm{m}$ out against the inertial arm’s $69\,\mathrm{m}$. Handed an unsettled state, the inertial arm’s median over a thirty-second coast goes from $42$ to $218\,\mathrm{m}$ while the bus-driven arms do not degrade at all. Steering angle reports what the driver asked for rather than what the vehicle did, and it is the weaker of the two bus channels here. The reference is the dataset’s vision-aided pose, which is a pseudo-truth rather than an independent survey-grade reference, so read the gaps between the arms rather than any arm’s absolute error. Source: `book/figures/07_control_input.py`.

## References

[68] G. Dissanayake, S. Sukkarieh, E. Nebot, and H. Durrant-Whyte. The aiding of a low-cost strapdown inertial measurement unit using vehicle model constraints for land vehicle applications. *IEEE Transactions on Robotics and Automation*, 17(5):731–747, 2001. doi: [10.1109/70.964672](https://doi.org/10.1109/70.964672).

[204] Robert Mahony, Vijay Kumar, and Peter Corke. Multirotor aerial vehicles: Modeling, estimation, and control of quadrotor. *IEEE Robotics & Automation Magazine*, 19(3):20–32, 2012. doi: [10.1109/MRA.2012.2206474](https://doi.org/10.1109/MRA.2012.2206474).

[235] Wei Ouyang, Yuanxin Wu, and Hongyue Chen. INS/odometer land navigation by accurate measurement modeling and multiple-model adaptive estimation. *IEEE Transactions on Aerospace and Electronic Systems*, 57(1):245–262, 2021. doi: [10.1109/TAES.2020.3011998](https://doi.org/10.1109/TAES.2020.3011998). Preprint [arXiv:2007.10543](https://arxiv.org/abs/2007.10543).

[312] James Svacha, Giuseppe Loianno, and Vijay Kumar. Inertial yaw-independent velocity and attitude estimation for high-speed quadrotor flight. *IEEE Robotics and Automation Letters*, 4(2):1109–1116, 2019. doi: [10.1109/LRA.2019.2894220](https://doi.org/10.1109/LRA.2019.2894220).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "When the Inertial Stream Is Not Enough: Control Inputs", Section 7.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/when-the-inertial-stream-is-not-enough/

```bibtex
@incollection{mohamed2026nvmt-7-4-when-the-inertial-stream-is-not-enough,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{When the Inertial Stream Is Not Enough: Control Inputs}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {7},
  pages     = {271--275},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/when-the-inertial-stream-is-not-enough/}
}
```

## For AI agents

- What this is: Section 7.4 of Chapter 7, Classical Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/when-the-inertial-stream-is-not-enough/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/when-the-inertial-stream-is-not-enough/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/motion.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/motion.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
