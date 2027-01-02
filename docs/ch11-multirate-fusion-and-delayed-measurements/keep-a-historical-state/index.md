# 11.5 Keep a Historical State: Stochastic Cloning

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 459 to 460.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-a-historical-state/>

> **Key Idea**
>
> Instead of rerunning history, carry a copy of a past state inside the filter, together with how its error relates to today’s. A late measurement of that past state then corrects the present directly, through that link.

There is another way to make an old measurement expressible: keep its state inside the filter. Section 8.7.2 already developed stochastic cloning for a learned displacement between two epochs [225, 268]. Here the observation is simpler. It measures one historical position rather than a displacement between two positions. The reason to retain the cross-covariance is the same.

Write the augmented state with the current epoch first and a retained past epoch second:

$$
\boldsymbol{x}^{\mathrm{aug}}= \begin{bmatrix}\boldsymbol{x}_n\\\boldsymbol{x}_p\end{bmatrix},\qquad \boldsymbol{P}^{\mathrm{aug}}= \begin{bmatrix}\boldsymbol{P}_{nn}&\boldsymbol{P}_{np}\\\boldsymbol{P}_{pn}&\boldsymbol{P}_{pp}\end{bmatrix}.
$$

The subscripts $n$ and $p$ denote now and past. In particular, $\boldsymbol{P}_{np}=\operatorname{Cov}(\boldsymbol{x}_n-\hat{\boldsymbol{x}}_n,\boldsymbol{x}_p-\hat{\boldsymbol{x}}_p)$ is the current-to-past error cross-covariance. It records how an error in the historical estimate is associated with an error in the present estimate. Two separately saved covariance matrices contain no such relationship.

Only the current epoch advances under propagation. With current-state transition $\boldsymbol{F}$ and process covariance $\boldsymbol{Q}$, independent of the existing joint error,

$$
\begin{aligned} \boldsymbol{P}_{nn}&\leftarrow\boldsymbol{F}\boldsymbol{P}_{nn}\boldsymbol{F}^{\!\top}+\boldsymbol{Q},& \boldsymbol{P}_{np}&\leftarrow\boldsymbol{F}\boldsymbol{P}_{np},\\ \boldsymbol{P}_{pn}&\leftarrow\boldsymbol{P}_{pn}\boldsymbol{F}^{\!\top},& \boldsymbol{P}_{pp}&\leftarrow\boldsymbol{P}_{pp}. \end{aligned} \tag{11.2}
$$

The one-sided cross-block propagation in eq. (11.2) keeps the two physical times distinct. The historical estimate stays fixed during this prediction step. It can still be corrected by a later measurement.

**The old observation has a current gain.** Let the delayed measurement be $\boldsymbol{z}_p=h(\boldsymbol{x}_p)+\boldsymbol{v}_p$, with noise covariance $\boldsymbol{R}_p$ independent of the joint state error. Its Jacobian touches only the past block:

$$
\begin{aligned} \boldsymbol{H}^{\mathrm{aug}}&=\begin{bmatrix}\boldsymbol{0}&\boldsymbol{H}_p\end{bmatrix},\\ \boldsymbol{S}&=\boldsymbol{H}_p\boldsymbol{P}_{pp}\boldsymbol{H}_p^{\!\top}+\boldsymbol{R}_p,\\ \boldsymbol{K}_n&=\boldsymbol{P}_{np}\boldsymbol{H}_p^{\!\top}\boldsymbol{S}^{-1},\qquad \boldsymbol{K}_p=\boldsymbol{P}_{pp}\boldsymbol{H}_p^{\!\top}\boldsymbol{S}^{-1}. \end{aligned} \tag{11.3}
$$

Here $\boldsymbol{S}$ is the delayed measurement’s innovation covariance. All covariance blocks in this expression are the joint prior immediately before the delayed correction, conditioned on the observations already used. The two mean corrections are $\boldsymbol{K}_n\boldsymbol{\nu}_p$ and $\boldsymbol{K}_p\boldsymbol{\nu}_p$, with the same historical residual $\boldsymbol{\nu}_p=\boldsymbol{z}_p-h(\hat{\boldsymbol{x}}_p)$, the historical residual of eq. (11.1). The current block changes even though the measurement Jacobian has zeros in its current-state columns. The cross-covariance is the path.

The corresponding current covariance update is

$$
\boldsymbol{P}^{+}_{nn}=\boldsymbol{P}^{-}_{nn} -\boldsymbol{P}^{-}_{np}\boldsymbol{H}_p^{\!\top}\boldsymbol{S}^{-1}\boldsymbol{H}_p\boldsymbol{P}^{-}_{pn}.
$$

This expression exposes the information transfer; an implementation should use the stable joint covariance update of the existing filter. Zeroing the cross block changes the assumed joint distribution. It does not preserve the model while making its arithmetic cheaper.

**A correction can travel from the past.** A scalar example makes the path concrete. Consider position only. The past position has variance $4$ m$^2$. Since that epoch, independent process noise has added $1$ m$^2$, so the current/past joint covariance is

$$
\boldsymbol{P}^{\mathrm{aug}}= \begin{bmatrix}5&4\\4&4\end{bmatrix}\ \mathrm{m}^2.
$$

A delayed observation of the past position has variance $1$ m$^2$ and innovation $1$ m. The innovation variance is $5$ m$^2$ and both gains are $0.8$, so the historical estimate and the current estimate both move by $0.8$ m. The updated joint covariance is

$$
\boldsymbol{P}^{\mathrm{aug},+}= \begin{bmatrix}1.8&0.8\\0.8&0.8\end{bmatrix}\ \mathrm{m}^2.
$$

Rewind and replay give the same current variance: correcting the past leaves $0.8$ m$^2$, and replay adds the independent $1$ m$^2$ accumulated since then. With the cross block incorrectly set to zero, the current gain would instead be zero. The example is algebraic, not a measured accuracy comparison.

**A clone carries uncertainty from birth.** The exact full-state copy in eq. (8.3) starts with four identical covariance blocks. That joint covariance is singular by construction: copying a random variable has not created an independent one. A partial clone $g(\boldsymbol{x})$ uses its Jacobian $\boldsymbol{J}$, giving the augmentation

$$
\boldsymbol{P}^{\mathrm{aug}}= \begin{bmatrix} \boldsymbol{P}&\boldsymbol{P}\boldsymbol{J}^{\!\top}\\ \boldsymbol{J}\boldsymbol{P}&\boldsymbol{J}\boldsymbol{P}\boldsymbol{J}^{\!\top} \end{bmatrix}.
$$

Clone only the quantities a historical measurement will need. A delayed position observation may require only a position clone, while a relative observation expressed in a historical body frame also needs the appropriate historical attitude, as eq. (8.4) showed. An algorithm that demands a positive-definite inverse of the entire covariance at the instant of exact copying has imposed a requirement the model cannot satisfy.

The informal word pinning can mislead here. The pinned object’s *epoch* is fixed; its estimate is uncertain and remains correctable. It is not the zero-uncertainty anchor of a known pose, nor the consider state held out of a correction in section 10.6.2. The full joint uncertainty must survive ordinary current-state corrections too, since those corrections can improve the historical estimate through the same cross blocks.

> **Warning: A saved pose is not a stochastic clone**
>
> Saved historical means and separate variances cannot enter eq. (11.3): they lack $\boldsymbol{P}_{np}$. Copying the current state when an old packet arrives does not recreate the absent historical state either. Retain the epochs and correlations in advance, or use a history method. Cloning also leaves the shared-input correlations of learned inertial measurements, the separate limitation of section 8.7.2.

Repeated observations of retained endpoints can make cloning attractive because they do not require rebuilding the entire interval after every arrival. The price is a larger joint covariance, with dense storage quadratic in the number of retained scalar states. Whether that is cheaper than replay depends on the retained blocks, arrival bursts and platform budget. The method does not supply a universal sensor-count threshold.

## References

[225] Anastasios I. Mourikis, Stergios I. Roumeliotis, and Joel W. Burdick. SC-KF mobile robot localization: A stochastic cloning Kalman filter for processing relative-state measurements. *IEEE Transactions on Robotics*, 23(4):717–730, 2007. doi: [10.1109/TRO.2007.900610](https://doi.org/10.1109/TRO.2007.900610).

[268] Stergios I. Roumeliotis and Joel W. Burdick. Stochastic cloning: A generalized framework for processing relative state measurements. In *Proceedings 2002 IEEE International Conference on Robotics and Automation (ICRA)*, volume 2, pages 1788–1795, 2002. doi: [10.1109/ROBOT.2002.1014801](https://doi.org/10.1109/ROBOT.2002.1014801).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Keep a Historical State: Stochastic Cloning", Section 11.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-a-historical-state/

```bibtex
@incollection{mohamed2026nvmt-11-5-keep-a-historical-state,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Keep a Historical State: Stochastic Cloning}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {459--460},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-a-historical-state/}
}
```

## For AI agents

- What this is: Section 11.5 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-a-historical-state/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-a-historical-state/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
