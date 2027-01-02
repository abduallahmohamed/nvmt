# 11.4 Rewind, Correct, and Replay

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 456 to 458.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/rewind-correct-and-replay/>

> **Key Idea**
>
> Keep a short history. When a late measurement arrives, go back to just before its moment, apply it once, and rerun everything that happened since, uncertainty and accept/reject decisions included.

The most direct late-data handler keeps a short history and runs part of the filter again [223]. Its purpose is to make today’s estimate descend from the corrected past estimate. Moving the state backward and then adding a correction to the old present would not accomplish that. The later trajectory and its covariance have to be reconstructed together.

The replay transaction has five steps.

1. Restore a checkpoint before the delayed event’s place in the chronological stream.
2. Propagate to the measurement epoch using the stored inputs and their timestamps.
3. Apply the delayed correction once, with its measurement covariance and quality rules.
4. Replay every intervening propagation and correction in event order until the former current epoch is reached.
5. Replace the affected history and publish the reconstructed present with its covariance.

The state *before* the inserted event is essential. A checkpoint whose covariance already contains an observation cannot receive that observation a second time without double-counting it. The event identity and the checkpoint’s processed boundary must agree.

> **Example: The observation between the observation and now**
>
> A fix stamped $10.2$ s arrives at $10.5$ s, after the filter has used a velocity observation stamped $10.4$ s. Replay: checkpoint before $10.2$ s, propagate, correct position, propagate to $10.4$ s, correct velocity, propagate to $10.5$ s. Replaying only inertial samples loses the velocity observation; starting from a state that already contains it spends it twice. So the log records corrections as well as inputs.

Figure 11.2 shows why the endpoint must be reconstructed. The two paths finish at the same physical time, but the lower path begins from a past state that has learned something the upper path did not know.

![A corrected past produces a reconstructed present. In this hypothetical event history, a late satellite observation belongs before another sensor’s correction already used by the filter.](../img/10_timing_replay.svg)

**Figure 11.2.** A corrected past produces a reconstructed present. In this hypothetical event history, a late satellite observation belongs before another sensor’s correction already used by the filter. Restore before the late event, insert it once, and replay every later propagation and correction, with the covariance and trajectory-dependent decisions. Both rows finish at the same physical epoch; the lower row uses the newly available information. Source: `book/figures/10_timing_replay.py`.

**The covariance and decisions belong to the replay.** At every replayed step, recompute the covariance propagation and measurement update using the revised state. For the error-state filter, the nominal-state correction and error-state reset follow the same convention as section 6.2. Reusing old Jacobians is a separate frozen linearization approximation; it is not automatically the filter just described. Reusing an old covariance with a revised mean makes a different, generally inconsistent estimator.

Gates create a less obvious dependency. An observation rejected against the old trajectory may be accepted against the corrected one, or the reverse. Preserve candidate events and recompute state-dependent decisions during replay. A log containing only previously accepted observations cannot reconstruct that counterfactual. Fixed external quality flags can stay fixed; a Mahalanobis gate depends on the state and covariance being replayed. Mode changes, calibration versions, and state-dependent preprocessing need the same accounting.

For a linear Gaussian model with independent noises, exact arithmetic and the same admitted observations, replay must reproduce chronological filtering over the available information. This is a stronger test than obtaining a smaller trajectory error on one walk. For a nonlinear filter, replay should reproduce the selected chronological algorithm, including its order, linearizations and gates. It need not equal a separately iterated optimizer. The test fixes the information and the algorithm before judging the implementation.

**What the checkpoint contains.** Saving position alone is insufficient. Save the complete nominal state, its error covariance, the epoch and event boundary, and the configuration needed to resume the process model. For this book’s inertial tracker that includes attitude and bias estimates. Preserve the input and observation records that can be revisited, with their uncertainty and source identities. When a correction changes the retained history, replace later checkpoints derived from the old history. Otherwise the next delayed arrival can resurrect an already superseded path.

Replaying estimator arithmetic must not replay external side effects. A command previously sent to an actuator has already happened. A published trajectory may need a revision identifier or a correction message, but issuing the historical command again is not an estimation operation. The real-time consumer receives the newly estimated present according to the interface contract.

**Where preintegration helps, and where it does not.** The relative rotation, velocity and position increments of sections 4.2.6 and 6.3 summarize high-rate inertial motion between selected endpoints. Their uncertainty and bias sensitivities make repeated evaluation cheaper [87]. That is useful when a trajectory is repeatedly revised. It does not decide which endpoint a late measurement belongs to.

A short rewind in a conventional filter can simply replay the stored raw samples. If a preintegrated interval is used, its endpoint model and covariance must remain valid after the correction. A late observation inside that interval requires splitting or rebuilding the factor, or an explicitly derived interpolation model. A factor connecting its endpoints has not automatically retained an independent state at every time inside it. Likewise, the first-order bias correction has a local validity range; a sufficiently large bias change requires a fresh integration. The computation may be compressed. The temporal meaning cannot be discarded.

> **Rule of thumb**
>
> Replay is attractive when the retained interval is short and late corrections are infrequent enough that rebuilding it meets the deadline. Measure the longest replay burst as well as average work. Several late observations received together can be inserted before one replay, which makes burst structure as relevant as mean arrival frequency.

## References

[87] Christian Forster, Luca Carlone, Frank Dellaert, and Davide Scaramuzza. On-manifold preintegration for real-time visual-inertial odometry. *IEEE Transactions on Robotics*, 33(1):1–21, 2017. doi: [10.1109/TRO.2016.2597321](https://doi.org/10.1109/TRO.2016.2597321). Preprint: [arXiv:1512.02363](https://arxiv.org/abs/1512.02363).

[223] Tom Moore. State estimation nodes. robot_localization documentation, version 2.4.8, 2019. URL <https://github.com/cra-ros-pkg/robot_localization/blob/2.4.8/doc/state_estimation_nodes.rst>. Sections smooth_lagged_data and history_length; accessed 2026-09-12.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Rewind, Correct, and Replay", Section 11.4 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/rewind-correct-and-replay/

```bibtex
@incollection{mohamed2026nvmt-11-4-rewind-correct-and-replay,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Rewind, Correct, and Replay}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {456--458},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/rewind-correct-and-replay/}
}
```

## For AI agents

- What this is: Section 11.4 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/rewind-correct-and-replay/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/rewind-correct-and-replay/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
