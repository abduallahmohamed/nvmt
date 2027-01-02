# 6.3 From Double Integration to IMU Preintegration

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 218 to 219.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-double-integration-to-imu-preintegration/>

> **Key Idea**
>
> Between two fixes, the many inertial samples can be summed once into a single change in velocity and position. The summary stays usable when the bias estimate is nudged, so the filter can revise the past without re-summing every sample.

The process model of eq. (6.3) integrates the inertial sensors one sample at a time, which is the obvious thing to do and, for a plain recursive filter that steps at the inertial rate, the correct thing to do. But look at what happens between two satellite fixes. A hundred or two hundred inertial samples arrive, each pushed through the strapdown equations, accumulating into a single change in position and velocity that the next fix will correct. If the filter ever wants to *revise* its estimate of the state at the start of that interval, because a later fix arrived, or because it improved its bias estimate, the naive approach must re-integrate all two hundred samples from the corrected starting point. That is wasteful, and *preintegration* is the technique that avoids it.

**The idea, carried over from attitude.** Section 4.2.6 already built preintegration for the rotation part of the problem: it combined all the gyroscope samples between two keyframes into a single relative-rotation increment $\Delta\boldsymbol{q}_{ij}$ (eq. (4.15)), computed once and reused, with a first-order bias-correction Jacobian (eq. (4.16)) so a small later change to the bias estimate adjusts the stored increment without touching a raw sample. The scope note there was explicit: that was the attitude-only slice, and preintegrating the accelerometer into velocity and position increments follows the identical recipe. This is where that recipe is carried out. The lineage is worth naming: preintegration was introduced to recover inertial motion between keyframes without re-integrating at every optimizer step [197], and put on a rigorous manifold footing, with the bias Jacobians and noise propagation used here, by later work [87].

**The delta-velocity and delta-position factors.** Between two fixes at times $i$ and $j$, accumulate the bias-corrected, attitude-rotated specific force into a velocity increment and a position increment,

$$
\begin{gathered} \Delta\boldsymbol{v}_{ij} = \sum_{k=i}^{j-1} \Delta\boldsymbol{R}_{ik}\big(\tilde{\boldsymbol{f}}_k - \hat{\boldsymbol{b}}_a\big)\,\Delta t, \\ \Delta\boldsymbol{p}_{ij} = \sum_{k=i}^{j-1}\Big(\Delta\boldsymbol{v}_{ik} + \tfrac{1}{2}\Delta\boldsymbol{R}_{ik}\big(\tilde{\boldsymbol{f}}_k - \hat{\boldsymbol{b}}_a\big) \Delta t\Big)\Delta t, \end{gathered} \tag{6.6}
$$

computed once from the raw accelerometer, with gravity held out and added back analytically at the endpoints because it is known in the navigation frame and does not need re-summing. Here $\Delta\boldsymbol{R}_{ik}$ is the relative rotation from keyframe $i$ to sample $k$, the rotation-matrix form of the increment section 4.2.6 built (eq. (4.15)), so the sums accumulate in the body frame at $i$, not the navigation frame. Anchoring the increment at $i$ is the whole point: it makes $\Delta\boldsymbol{v}_{ij}$ and $\Delta\boldsymbol{p}_{ij}$ independent of the absolute pose at $i$, so they can be reused unchanged when that pose is later revised, and the navigation-frame change is recovered only when the increment is applied, as $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}(\boldsymbol{q}_i)\,\Delta\boldsymbol{v}_{ij}$. This is the keyframe-relative construction of [87], and it is what makes the first-order bias correction below reusable. The two increments summarize the entire inter-fix inertial motion into six numbers plus a covariance $\boldsymbol{\Sigma}_{ij}$ propagated by the same forward pass, exactly as the rotation increment did. The process model eq. (6.3) then advances the state across the whole interval in one step using eq. (6.6), instead of two hundred.

**Reuse the increment within its bias-correction range.** The increments in eq. (6.6) were built with a particular accelerometer-bias estimate $\hat{\boldsymbol{b}}_a$, and the filter keeps refining that bias. Re-summing the interval each time the bias nudges would throw away the saving, so preintegration carries the increments’ sensitivity to the bias, the accelerometer-bias Jacobians $\partial\Delta\boldsymbol{v}_{ij}/\partial\boldsymbol{b}_a$ and $\partial\Delta\boldsymbol{p}_{ij}/\partial\boldsymbol{b}_a$, alongside the increments. The increments also depend on the gyroscope bias through the rotation $\Delta\boldsymbol{R}_{ik}$ inside eq. (6.6), but that sensitivity is second order over a short inter-fix interval, and the basic implementation here keeps only the dominant accelerometer-bias term. A later bias correction $\delta\boldsymbol{b}$ then adjusts the stored increments to first order,

$$
\begin{gathered} \Delta\boldsymbol{v}_{ij}(\hat{\boldsymbol{b}} + \delta\boldsymbol{b}) \approx \Delta\boldsymbol{v}_{ij}(\hat{\boldsymbol{b}}) + \frac{\partial\Delta\boldsymbol{v}_{ij}}{\partial\boldsymbol{b}}\,\delta\boldsymbol{b}, \\ \Delta\boldsymbol{p}_{ij}(\hat{\boldsymbol{b}} + \delta\boldsymbol{b}) \approx \Delta\boldsymbol{p}_{ij}(\hat{\boldsymbol{b}}) + \frac{\partial\Delta\boldsymbol{p}_{ij}}{\partial\boldsymbol{b}}\,\delta\boldsymbol{b}, \end{gathered} \tag{6.7}
$$

the linear analog of the rotation increment’s one-multiply correction eq. (4.16). Within the local validity range of that first-order approximation, no raw sample is touched. A bias change large enough to invalidate the approximation requires re-integrating the stored samples and their uncertainty at the new bias estimate [87]. The acceptable range depends on the motion, interval length, and declared error budget; reuse is not an unlimited correction guarantee. Section 11.4 adds the timing constraint: inserting a delayed observation inside an interval may require splitting or rebuilding its preintegrated factor. This is how preintegration coexists with online bias estimation and corrections to the past. Figure 6.3 puts the claim on a satellite gap, which is where it is easiest to check: the summarized increment traces the same drift as the per-sample integration it replaces, so what preintegration changes is the cost and the correctability, not the answer.

**An efficiency, not a requirement.** A plain error-state EKF that propagates eq. (6.3) at the inertial rate does not *need* preintegration at all; sample-by-sample strapdown mechanization is the textbook loosely-coupled filter, and it is correct. Preintegration earns its place three ways. It lets the filter step at the *fix* rate rather than the inertial rate, one increment per interval with an honest covariance. It keeps that increment reusable under small changes to the bias estimate through eq. (6.7). And it is the exact factor a sliding-window or tightly-coupled system reuses, so building it here is the bridge to chapter 10 and to the batch methods beyond it. Both papers that introduced it [87, 197] did so for batch and graph optimization, not for a single-epoch filter, so presenting it as mandatory for a basic tracker would overstate it. It is the right tool once the system grows, and building it now means the growth costs nothing.

![Position over a simulated satellite outage: naive per-sample double integration and the preintegrated-factor track produce the same trajectory, but the preintegrated version reaches it at the fix rate](../img/06_preintegration.svg)

**Figure 6.3.** Preintegration over a satellite gap, on a synthetic tracker simulation with exact injected truth. Across the simulated outage, the per-sample double integration and the preintegrated increment (eq. (6.6)) trace the same drift, but the preintegrated form reaches it at the fix rate and, by eq. (6.7), can be corrected when the bias estimate later improves, which this run does not exercise. Synthetic data. Source: `book/figures/06_preintegration.py`.

## References

[87] Christian Forster, Luca Carlone, Frank Dellaert, and Davide Scaramuzza. On-manifold preintegration for real-time visual-inertial odometry. *IEEE Transactions on Robotics*, 33(1):1–21, 2017. doi: [10.1109/TRO.2016.2597321](https://doi.org/10.1109/TRO.2016.2597321). Preprint: [arXiv:1512.02363](https://arxiv.org/abs/1512.02363).

[197] Todd Lupton and Salah Sukkarieh. Visual-inertial-aided navigation for high-dynamic motion in built environments without initial conditions. *IEEE Transactions on Robotics*, 28(1):61–76, 2012. doi: [10.1109/TRO.2011.2170332](https://doi.org/10.1109/TRO.2011.2170332).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "From Double Integration to IMU Preintegration", Section 6.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-double-integration-to-imu-preintegration/

```bibtex
@incollection{mohamed2026nvmt-6-3-from-double-integration-to-imu-preintegration,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{From Double Integration to IMU Preintegration}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {218--219},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-double-integration-to-imu-preintegration/}
}
```

## For AI agents

- What this is: Section 6.3 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-double-integration-to-imu-preintegration/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/from-double-integration-to-imu-preintegration/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
