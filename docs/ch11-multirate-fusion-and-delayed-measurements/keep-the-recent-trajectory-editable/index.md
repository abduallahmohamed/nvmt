# 11.6 Keep the Recent Trajectory Editable

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 461 to 463.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-the-recent-trajectory-editable/>

> **Key Idea**
>
> Keep the last stretch of the trajectory open to revision, so a late measurement attaches where it belongs. A fresh current answer and a delayed final answer are different outputs. Dropping old states must keep what they taught.

Instead of selecting a few historical states, retain a recent trajectory and allow its states to change together. A fixed-lag smoother keeps a window such as

$$
[\boldsymbol{x}_{k-N},\ldots,\boldsymbol{x}_{k-1},\boldsymbol{x}_k],
$$

where $N$ is the number of intervals retained in this schematic regular grid. The actual implementation may use irregularly spaced epochs and a time-based horizon. A measurement stamped at $t_{k-2}$ attaches to $\boldsymbol{x}_{k-2}$, and the process constraints connect that state to its neighbors and eventually to the present. Equation (10.7) already gives the objective for the book’s satellite and inertial problem; the new operation is insertion at the factor’s historical epoch rather than at the newest node.

An observation need not move every state by a visible amount. Its influence depends on the measurement geometry, the process uncertainty, and the other constraints. What the window provides is a joint problem in which that influence can be represented. Retaining more states alone does not guarantee a smaller error. The information received and the linearization policy remain the two separate choices of section 10.7.

**The window length is not a mandatory output delay.** A system can publish its newest state after each solve while keeping recent historical states open to revision. It can also publish an older state when that state leaves the revision window. The first output is current and provisional. The second is deliberately delayed and finalized under the configured late-data policy. They are useful for different consumers.

A control loop generally needs the first interface; a trajectory logger may want the second. The timestamp-order buffer in section 11.3 spends age to avoid replay, but it is not itself a smoother. Conversely, a smoother with a two-second window need not delay every current estimate by two seconds. State epoch, publication time and finalization policy must be reported separately. Finalized means no longer revised by this system, not immune to useful information that arrives after the system’s chosen deadline.

**Marginalization depends on the representation.** The window cannot retain old states indefinitely. Removing an old state must preserve the information already learned about the states that remain. For a joint Gaussian with retained variables $\boldsymbol{x}_a$ and removed variables $\boldsymbol{x}_b$, write

$$
\begin{bmatrix}\boldsymbol{x}_a\\\boldsymbol{x}_b\end{bmatrix} \sim\mathcal{N}\left( \begin{bmatrix}\boldsymbol{\mu}_a\\\boldsymbol{\mu}_b\end{bmatrix}, \begin{bmatrix}\boldsymbol{P}_{aa}&\boldsymbol{P}_{ab}\\\boldsymbol{P}_{ba}&\boldsymbol{P}_{bb}\end{bmatrix} \right).
$$

Integrating out $\boldsymbol{x}_b$ gives the marginal

$$
p(\boldsymbol{x}_a)=\mathcal{N}(\boldsymbol{\mu}_a,\boldsymbol{P}_{aa}). \tag{11.4}
$$

In covariance form, retain the appropriate mean and covariance sub-block. There is no extra covariance reduction to apply. The observations already assimilated into that block remain represented by it [280, Appendix A.1].

This can appear to contradict the Schur complement in section 10.7.2. It does not: that section works in *information* form. With information matrix $\boldsymbol{\Lambda}=\boldsymbol{P}^{-1}$ and information vector $\boldsymbol{\eta}=\boldsymbol{\Lambda}\boldsymbol{\mu}$, partitioned into the same $a,b$ variables, eliminating $b$ gives

$$
\begin{aligned} \boldsymbol{\Lambda}_{\mathrm{marg}} &=\boldsymbol{\Lambda}_{aa} -\boldsymbol{\Lambda}_{ab}\boldsymbol{\Lambda}_{bb}^{-1}\boldsymbol{\Lambda}_{ba},\\ \boldsymbol{\eta}_{\mathrm{marg}} &=\boldsymbol{\eta}_a -\boldsymbol{\Lambda}_{ab}\boldsymbol{\Lambda}_{bb}^{-1}\boldsymbol{\eta}_b. \end{aligned} \tag{11.5}
$$

For a nonsingular Gaussian, eq. (11.5) gives the information parameters of exactly eq. (11.4). Numerical code solves the indicated linear systems rather than forming explicit inverses. An exact newborn clone may be singular, so it must not be converted through an ordinary covariance inverse simply to apply this display.

> **Example: Marginal is not conditional**
>
> After the delayed correction in section 11.5, the current/past covariance is $\bigl[\begin{smallmatrix}1.8&0.8\\0.8&0.8\end{smallmatrix}\bigr]$ m$^2$. Dropping the past variable leaves the current variance at $1.8$ m$^2$. A Schur complement of that *covariance* would give $1.8-0.8^2/0.8=1.0$ m$^2$: the variance if the past position were known exactly, which it is not. Marginalization removes a variable; conditioning supplies its value. Confusing them manufactures confidence.

In a factor graph, deleting an old node and its incident factors without replacing their effect would discard evidence. Marginalization retains that effect as a prior [298]. Its connections are determined by the eliminated node’s neighbors. Eliminating a simple chain endpoint with one remaining neighbor creates a prior on that neighbor; it does not automatically create a dense web among the whole trajectory. The fill-in costs for richer connections are already priced in section 10.7.2.

For nonlinear models, the retained prior describes the local Gaussian approximation at the marginalization linearization point. It does not retain the removed nonlinear factors in a form that permits arbitrary later relinearization. A very late measurement attached to a node that no longer exists cannot simply be added as though it had survived. Reject it under a declared policy, retain the additional information an older-data algorithm needs, or rebuild a larger problem without double-counting evidence already absorbed into the prior.

> **Practice note**
>
> A window bounds which history remains editable. Marginalization preserves the retained Gaussian information; it does not make every possible future observation of a removed state processable. Choose the late-data horizon and the publication policy together.

## References

[280] Simo Särkkä. *Bayesian Filtering and Smoothing*. Cambridge University Press, 2013. ISBN 978-1-107-03065-7. doi: [10.1017/CBO9781139344203](https://doi.org/10.1017/CBO9781139344203).

[298] Gabe Sibley, Larry Matthies, and Gaurav Sukhatme. Sliding window filter with application to planetary landing. *Journal of Field Robotics*, 27(5):587–608, 2010. doi: [10.1002/rob.20360](https://doi.org/10.1002/rob.20360).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Keep the Recent Trajectory Editable", Section 11.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-the-recent-trajectory-editable/

```bibtex
@incollection{mohamed2026nvmt-11-6-keep-the-recent-trajectory-editable,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Keep the Recent Trajectory Editable}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {461--463},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-the-recent-trajectory-editable/}
}
```

## For AI agents

- What this is: Section 11.6 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-the-recent-trajectory-editable/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/keep-the-recent-trajectory-editable/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
