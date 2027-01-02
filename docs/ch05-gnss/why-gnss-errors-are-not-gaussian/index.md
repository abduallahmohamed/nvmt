# 5.7 Why GNSS Errors Are Not Gaussian

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed pages 201 to 203.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/why-gnss-errors-are-not-gaussian/>

> **Key Idea**
>
> In open sky the error is close to Gaussian; in harsh places it is not. Range errors skew long; position keeps a heavy tail but loses the sign. Too few or clustered satellites amplify error and leave no spare to catch a bad one.

Every filter you might point at a GNSS stream wants the measurement error to be zero-mean Gaussian noise. That assumption is what makes a Kalman filter both optimal and simple. This section is about the two questions a skeptic asks before believing it: what does the error distribution actually look like, and what happens when there are too few satellites. Both have honest, sourced answers, and neither is the comfortable one.

## 5.7.1 The distribution is not Gaussian, except when it is

The honest answer has two halves, so state both. In open sky with a decent receiver, the residual pseudorange error, after the satellite and atmosphere corrections of the earlier sections, really is close to zero-mean Gaussian: receiver noise plus small leftovers. Here the Gaussian assumption is not a lie, it is a good working model, and the classical least-squares fix and the Kalman filter earn their keep. On a real open-sky highway drive, the fix error across track, which the fix-time lag of section 11.1 does not touch, spreads only about 0.15 m around a steady offset of about 0.65 m. That record is one slowly varying series, too autocorrelated to reveal a distribution shape, but it sets the scale the harsh case departs from.[283] A chapter that told you GNSS error is always non-Gaussian would be overselling.

The moment the environment turns harsh, the shape changes, and it changes differently at the two levels a receiver works on. Start with one satellite’s range. As section 5.6 established, multipath and NLOS do not sprinkle symmetric noise around the truth. NLOS reception adds a one-signed bias, because the reflected path it measures is always longer than the blocked direct one. Multipath alongside a direct signal can pull the range either way, depending on the reflection’s relative phase.[110] Where the direct signal is often blocked, the range error is therefore skewed, with its tail on the long side, and often multimodal, with one cluster near the truth and another out at the reflection delay.

Now follow that error into the fix. Part of the bias is common to every satellite in view, and the clock column of the geometry matrix in section 5.2.3 absorbs that part exactly, as a clock error rather than a position error. The rest reaches position through the lines of sight, which point in many directions, so it pushes the fix one way on some epochs and the other way on others. Position inherits the heavy tail, large errors far more often than a Gaussian of the same width predicts, but not the sign. One spot in a canyon under one sky can still be pulled consistently one way, which is the side-of-street effect of fig. 5.5. Across positions and changing geometry, that direction washes out and the tail does not. In deep-urban data the departure from Gaussian is stark, and the literature that models these errors reaches for heavier-tailed forms, Student-t distributions and Gaussian mixtures among them, precisely because a single Gaussian cannot cover the tail.[215, 377] Figure 5.6 shows both levels on a simulated canyon.

![Two simulated urban-canyon error distributions against fitted Gaussians: per-satellite range error skewed toward longer ranges, and signed horizontal position error that is evenly split between the two sides but heavy-tailed, with far more large errors than the Gaussian predicts](../img/05_nongaussian.svg)

**Figure 5.6.** Where the skew lives, and where the tail goes. (a) Per-satellite range error in a simulated urban canyon, receiver clock removed. The one-signed NLOS-style bias skews it toward longer ranges: two thirds of the errors are positive, and while the median is 3.6 m the 90th and 99th percentiles reach 64 m and 80 m. (b) Signed horizontal position error from the same simulated epochs, on a logarithmic density axis. The sign is gone, with half the errors on each side, but the tail is not: the excess kurtosis is 4.1 against a Gaussian’s 0, and 2.2 % of fixes lie beyond three robust standard deviations, eight times the 0.27 % a Gaussian of that robust width would put there. The drawn Gaussian, with the same mean and standard deviation, is wider and still underpredicts the largest errors. Positive means a longer measured range in (a) and a fix displaced away from the visible sky in (b), and the even split in (b) is the point: across the simulated positions and skies, no consistent side survives the solve. Both panels are disclosed-synthetic, built on the one-signed NLOS-style physics of section 5.6 and consistent with the urban-GNSS literature.[215, 377] Source: `book/figures/05_nongaussian.py`.

Two things follow. First, the non-Gaussianity is present at both levels, in different forms: the raw pseudorange error is skewed and multimodal, and the position that falls out of it keeps the heavy tail while the clock and the spread of lines of sight strip away its consistent sign. Second, and this is the practical sting, a fusion filter that assumes Gaussian measurement noise will trust these measurements far too much. It will be pulled toward the outliers while reporting a tight, confident covariance, the worst combination: wrong and sure of itself. That is the motivation for the conditioning module in section 5.8, and for the gating and robust estimation that sections 6.7 and 10.4 bring to the filter itself. It is also why every accuracy number in this book is reported as a P50, a P90, and a worst case, never a bare mean: the mean is exactly the statistic the tail corrupts.

## 5.7.2 What too few satellites really does

The second question is what happens when the sky is starved. The intuition “fewer satellites, less accuracy” is right but hides the mechanism, and the mechanism is geometry.

> **Definition: Dilution of precision (DOP)**
>
> *Dilution of precision* is a single number that captures how much the satellite geometry amplifies ranging error into position error. Widely spread satellites give a low DOP and a well-constrained fix; satellites clustered in one part of the sky give a high DOP and a fragile one. To first order the position error is the ranging error multiplied by the DOP. It is reported by component, most usefully as horizontal (HDOP) and vertical (VDOP), with vertical almost always the worse of the two because every satellite sits above the horizon.

A fix needs at least four satellites, as eq. (5.1) showed, but four is only a count, and what scales the error is where those four sit. Spread across the sky, their lines of sight, the rows of the geometry matrix in section 5.2.3, point in very different directions and the position is pinned down. Clustered into the strip of sky a canyon leaves open, those rows point almost the same way, and a small ranging error smears into a large position error. That amplification is the DOP, and it is why multi-constellation help matters most exactly here: thirty satellites across four systems almost always contain a well-spread subset, where a single system might not.[153]

There is a second, sharper failure that the count hides. With exactly four satellites you can compute a fix, but you have no redundancy, no spare measurement to check the others against. You cannot tell whether one of the four is an NLOS outlier quietly biasing the answer. Detecting a faulty satellite needs a fifth; identifying and excluding it while keeping a good fix needs a sixth. This is the basis of receiver autonomous integrity monitoring, which flags or removes a satellite whose measurement is inconsistent with the others.[240] So a four-satellite fix in a canyon is not merely less accurate, it is unmonitored: the receiver cannot police itself, and one reflected signal corrupts the position with no warning. As the sky closes further and the count falls below four, the fix stops being possible at all. A good receiver then reports no fix rather than a bad one, and the system has to coast on dead reckoning until the sky reopens. That handoff, from a GNSS that has gone silent to an inertial solution carrying the track, is exactly what chapter 6 is built to manage.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[153] Elliott D. Kaplan and Christopher J. Hegarty, editors. *Understanding GPS/GNSS: Principles and Applications*. Artech House, Boston, MA, 3rd edition, 2017. ISBN 978-1-63081-058-0.

[215] Daniel Medina, Haoqing Li, Jordi Vilà-Valls, and Pau Closas. Robust statistics for GNSS positioning under harsh conditions: A useful tool? *Sensors*, 19(24):5402, 2019. doi: [10.3390/s19245402](https://doi.org/10.3390/s19245402).

[240] Bradford W. Parkinson and Penina Axelrad. Autonomous GPS integrity monitoring using the pseudorange residual. *Navigation*, 35(2):255–274, 1988. doi: [10.1002/j.2161-4296.1988.tb00955.x](https://doi.org/10.1002/j.2161-4296.1988.tb00955.x).

[283] Harald Schäfer, Eder Santana, Andrew Haden, and Riccardo Biasini. A commute in data: The comma2k19 dataset. [arXiv:1812.05752](https://arxiv.org/abs/1812.05752), 2018.

[377] Ni Zhu, Juliette Marais, David Bétaille, and Marion Berbineau. GNSS position integrity in urban environments: A review of literature. *IEEE Transactions on Intelligent Transportation Systems*, 19(9):2762–2778, 2018. doi: [10.1109/TITS.2017.2766768](https://doi.org/10.1109/TITS.2017.2766768).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Why GNSS Errors Are Not Gaussian", Section 5.7 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/why-gnss-errors-are-not-gaussian/

```bibtex
@incollection{mohamed2026nvmt-5-7-why-gnss-errors-are-not-gaussian,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Why GNSS Errors Are Not Gaussian}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {201--203},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/why-gnss-errors-are-not-gaussian/}
}
```

## For AI agents

- What this is: Section 5.7 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/why-gnss-errors-are-not-gaussian/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/why-gnss-errors-are-not-gaussian/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
