# 7.1 The Inertial Sensor Wears Two Hats

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 7, Classical Motion Models. Printed pages 252 to 255.  
Web page: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-inertial-sensor-wears-two-hats/>

> **Key Idea**
>
> An inertial sensor can play two parts in a tracking filter: push the state forward between fixes, as in the last chapter, or serve as evidence that corrects it. Move it to the evidence side and a motion model must push the state forward.

Recall the single job the inertial sensors held in chapter 6. Every accelerometer and gyroscope sample entered the process model of eq. (6.3), where the specific force was rotated into the navigation frame, corrected for gravity, and integrated once into velocity and twice into position. Later the same samples were summarized into the preintegrated increment of section 6.3, which changed the bookkeeping and left the role untouched. The satellite fix propagated nothing. It arrived, corrected the state, and left. In that architecture the inertial measurement unit (IMU) is an *input*. It is the thing that drives the state forward between corrections, and the extended Kalman filter (EKF) wrapped around it never treats its output as something to be explained.

Nothing forces that arrangement. The same sensor can sit on the other side of the same filter. Take a window of inertial samples, read it as *evidence* about how the platform moved over that window, hand it to some model, and let the model report a displacement or a velocity with an uncertainty attached. The inertial data now enters as a measurement. It gets a measurement model, a measurement covariance, and a gate, exactly like a satellite fix. Every learned model in chapter 8 lives on this side of the filter, which is why they supplement an inertial process model rather than compete with one.

The consequence is structural, and it is the reason this chapter exists. If the inertial stream moves to the measurement side, the prediction step still has to run, so something else must describe what the state does between corrections. That description is a motion model. Turn it around and the same statement holds for chapter 6: its tracker did have a motion model, and the model was dead reckoning on the inertial stream. That choice was the simplest defensible one, and it was not free. Section 6.2 had to set the accelerometer process noise more than an order of magnitude above the sensor’s own random walk, because $\boldsymbol{Q}$ was covering the error in the motion model and not just the noise in the sensor. The moment you read that sentence as a statement about a *model* rather than about a sensor, the question of this chapter is unavoidable. What else could that model be?

> **Definition: Motion model (process model)**
>
> A *motion model* is the state-transition description a filter propagates on: what the state does between corrections. Driven by a measured input, it is a dead-reckoning integrator, such as the inertial process model of eq. (6.3). Driven by an assumed dynamics, it is a statement about what the platform is likely to do next, with constant velocity the simplest member. Either way, the process-noise covariance $\boldsymbol{Q}$ must cover the model’s own error, so a badly-chosen model shows up as a filter told to distrust itself.

One word needs pinning down before the catalogue starts, because chapter 6 and this chapter fill it differently, and that is where a first reading loses the thread. In the prediction step every model has the form $f(\boldsymbol{x}, \boldsymbol{u})$, and $\boldsymbol{u}$ is whatever the model is handed that it does not have to estimate, bias corrections aside. In the last chapter that was the inertial stream, so calling the IMU an input was exact. From here on the word names whatever enters the prediction port, and for most of this catalogue that is the platform’s own published signals: a wheel speed, a steering angle, a pair of encoder rates, a rotor command. That leaves three cases. The kinematic models take no input at all, and they are what this chapter calls input-free. The vehicle, robot, and quadrotor models take $\boldsymbol{u}$ from the platform, and section 7.4 is where those signals are obtained, timed, and trusted. For those two groups the inertial stream no longer drives the prediction, which frees it to move to the measurement side of fig. 7.1, where the learned models of the next chapter read it. The step model of section 7.2.7 is the third case and the clearest instance of the rule: its input is a step length and a heading, both derived from the inertial stream, so the same sensor feeds the prediction port through a model rather than through an integrator. The cases also mix. One of the arms section 7.4.2 runs takes its speed from the bus and its heading rate from the gyroscope, so a gyroscope can stay an input while the accelerometer is simply not read, and nothing in the wiring stops a filter from reading it as evidence instead. What the label tracks is the port a signal enters, not the sensor it came from.

The two forms are not merely two options on a menu. They are the signatures of two literatures that grew up solving different problems: target tracking, which must assume a dynamics, and inertial navigation, which measures one.

> **Field Note: Two literatures, two habits**
>
> Target tracking, the source of section 7.2, uses no control input: a radar cannot know what the pilot did, so it assumes a dynamics and lets process noise absorb the manoeuvre [184]. Inertial navigation (chapter 6) drives the state with the platform’s own inertial stream [80, 110]. This chapter borrows tracking’s models for when the inertial input fails, and navigation’s habit of using every measured input.

Four families make up the rest of this chapter and the next, and it helps to have their names before the details arrive.

> **Definition: Four families of motion model**
>
> *Kinematic* models encode only position, velocity, and acceleration, with no knowledge of the platform: constant velocity and its higher-order relatives. *Platform* models encode what a specific vehicle can physically do, usually what it *cannot* do, such as move sideways. *Learned* models fit the map from an inertial window to a motion increment on data (chapter 8). *Hybrid* arrangements run several at once and blend or switch between them (section 7.3).

Figure 7.1 shows the wiring that all four share.

![The inertial sensor wears two hats. Panel (a) is the arrangement of chapter 6, where the inertial stream is the input that propagates the state and the satellite fix corrects it.](../img/07_dual_role.svg)

**Figure 7.1.** The inertial sensor wears two hats. Panel (a) is the arrangement of chapter 6, where the inertial stream is the input that propagates the state and the satellite fix corrects it. Panel (b) is the same filter with the inertial stream read as evidence, consumed by a motion model whose displacement estimate and covariance enter the correction step, leaving the prediction step to an assumed dynamics or a control input. The filter is unchanged. Only the port the inertial arrow lands on has moved. Source: `book/figures/07_dual_role.py`.

There is a third role, and it is the subject of a later chapter rather than of this one. Both forms above answer what the state does between corrections, over one step, with a correction waiting at the end of it. The same equations can instead be asked what the platform will do over a horizon that has no corrections in it at all. That is a different question, with an uncertainty that grows differently and a consumer that is often outside the filter, and chapter 9 takes it up. The catalogue below is what it starts from.

## References

[80] Jay A. Farrell. *Aided Navigation: GPS with High Rate Sensors*. McGraw-Hill, New York, 2008. ISBN 978-0-07-149329-1.

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[184] X. Rong Li and V. P. Jilkov. Survey of maneuvering target tracking. part I: Dynamic models. *IEEE Transactions on Aerospace and Electronic Systems*, 39(4):1333–1364, 2003. doi: [10.1109/TAES.2003.1261132](https://doi.org/10.1109/TAES.2003.1261132).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Inertial Sensor Wears Two Hats", Section 7.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-inertial-sensor-wears-two-hats/

```bibtex
@incollection{mohamed2026nvmt-7-1-the-inertial-sensor-wears-two-hats,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Inertial Sensor Wears Two Hats}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {7},
  pages     = {252--255},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-inertial-sensor-wears-two-hats/}
}
```

## For AI agents

- What this is: Section 7.1 of Chapter 7, Classical Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-inertial-sensor-wears-two-hats/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch07-classical-motion-models/the-inertial-sensor-wears-two-hats/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/motion.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/motion.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
