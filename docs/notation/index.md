# Notation

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages xiv to xvi.  
Web page: <https://abduallahmohamed.com/nvmt/notation/>



This page lists every symbol macro the book defines, grouped exactly as in `book/notation.tex`. The *Defined in* column points to the section that first establishes a symbol in prose; a dash marks a symbol used by convention with no single home. Vectors and matrices are set in bold throughout.



 

## Vectors and matrices

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $\boldsymbol{x}$ | Vector, set in bold lowercase. | – |
| $\boldsymbol{A}$ | Matrix, set in bold uppercase. | – |
| $\boldsymbol{A}^{\!\top}$ | Transpose. | – |

## Estimation core

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $\hat{\boldsymbol{x}}$ | Estimate of a quantity (a hat). | section 4.2.4 |
| $\hat{\boldsymbol{x}}^{-}$ | Prior, predicted value before the measurement update. | section 4.2.4 |
| $\hat{\boldsymbol{x}}^{+}$ | Posterior, updated value after the measurement update. | section 4.2.4 |
| $\boldsymbol{x}$ | State vector, the hidden quantity being estimated. | section 4.2.4 |
| $\boldsymbol{z}$ | Measurement vector. | section 4.2.4 |
| $\boldsymbol{u}$ | Control input. | – |
| $\boldsymbol{K}$ | Kalman gain. | section 4.2.4 |
| $\boldsymbol{P}$ | State covariance. | section 4.2.4 |
| $\boldsymbol{Q}$ | Process-noise covariance. | section 4.2.4 |
| $\boldsymbol{R}$ | Measurement-noise covariance. | section 4.2.4 |
| $\boldsymbol{F}$ | State-transition matrix. | section 4.2.4 |
| $\boldsymbol{H}$ | Measurement matrix. | section 4.2.4 |

## Measurement timing

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $t_m$ | Measurement or acquisition epoch, expressed on the estimator’s common clock. | section 11.1 |
| $t_a$ | Arrival epoch at the fusion node, expressed on the estimator’s common clock. | section 11.1 |
| $t_f$ | Physical epoch represented by the filter state. | section 11.1 |

## Probability

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $\operatorname{\mathbb{E}}[\cdot]$ | Expectation. | – |
| $\operatorname{Cov}(\cdot)$ | Covariance operator. | – |
| $\operatorname{Var}(\cdot)$ | Variance operator. | – |
| $\mathcal{N}(\boldsymbol{\mu}, \boldsymbol{\Sigma})$ | Gaussian (normal) distribution with mean and covariance. | – |
| $\boldsymbol{x} \mid \boldsymbol{z}$ | Conditioning bar, read as “given”. | – |

## Machine learning

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $\mathcal{L}$ | Loss or objective function. | – |
| $\boldsymbol{\theta}$ | Parameter vector. | – |
| $\mathcal{D}$ | Dataset. | – |
| $\mathbb{R}^{n}$ | Real coordinate space. | – |

## Reference frames

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $(\cdot)^{\mathrm{n}}$ | Navigation frame, NED (North-East-Down), a local tangent plane. | section 1.2 |
| $(\cdot)^{\mathrm{b}}$ | Body or sensor frame, FRD (Forward-Right-Down). | section 1.2 |
| $(\cdot)^{\mathrm{e}}$ | ECEF frame, Earth-centred and Earth-fixed (rotates with the Earth). | section 5.2.4 |
| $(\cdot)^{\mathrm{i}}$ | ECI frame, Earth-centred and inertial (non-rotating). | section 5.2.4 |
| $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$ | Direction-cosine matrix mapping the body frame to the navigation frame. | section 1.2 |

## Attitude and quaternions

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $\boldsymbol{q}$ | Unit quaternion, the attitude state (Hamilton, scalar-first). | section 4.1.2 |
| $\boldsymbol{p} \otimes \boldsymbol{q}$ | Quaternion (Hamilton) product. | section 4.1.2 |
| $\boldsymbol{q}^{*}$ | Quaternion conjugate. | section 4.1.2 |
| $[\boldsymbol{\omega}]_{\times}$ | Skew-symmetric (cross-product) matrix of a 3-vector. | section 4.2.1 |
| $\delta\boldsymbol{\theta}$ | Attitude error 3-vector of the multiplicative EKF (MEKF). | section 4.2.4 |
| $\boldsymbol{\nu}$ | Measurement innovation (residual); subscripted, $\boldsymbol{\nu}_k$, the innovation of a single scalar measurement such as one satellite’s pseudorange. | section 4.2.4 |
| $\mathring{\boldsymbol{r}}$ | Unit reference direction, a known gravity or field unit vector. | section 4.1.1 |

## GNSS receiver clock

| Symbol | Meaning | Defined in |
| --- | --- | --- |
| $b_{\mathrm{clk}}$ | Receiver clock bias, carried as a range in metres. | section 10.2 |
| $d_{\mathrm{clk}}$ | Receiver clock drift, carried as a range rate in metres per second. | section 10.2 |



## Cite this page

Mohamed, A. and Claudel, C. (2026). "Notation", in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/notation/

```bibtex
@incollection{mohamed2026nvmt-notation,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Notation}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  pages     = {xiv--xvi},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/notation/}
}
```

## For AI agents

- What this is: The page “Notation” of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/notation/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/notation/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this page” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
