# 5.2 The Signal Itself

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed pages 182 to 188.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/the-signal-itself/>

> **Key Idea**
>
> Each satellite gives one distance, spoiled by the same receiver clock error. Position plus clock makes four unknowns, so a fix needs four satellites, solved by guess-and-correct iteration. The answer lives in an Earth-centered frame, read out as latitude, longitude, height.

A receiver’s job is to turn radio signals into one number you can act on, a position. This section follows the signal from the antenna to that position and stops there. How the receiver electronically locks onto and holds each signal, the tracking loops, is a receiver-design subject and outside the scope this chapter set for itself. What matters here is the measurement the receiver produces and the frame the answer lives in.

## 5.2.1 The signal carries three things

One GNSS broadcast layers three things onto a single microwave carrier. The *carrier* is a sinusoid at a fixed frequency; the primary civil band, L1, sits at 1575.42 MHz. Onto the carrier the satellite modulates a *ranging code*, a fixed pseudo-random sequence of chips that it repeats on a known schedule. Every satellite in a constellation uses a different code, which is how a receiver separates satellites that all share one frequency, and it is the code that carries distance. Layered on more slowly is the *navigation message*, a low-rate data stream giving the satellite’s own orbit and clock parameters, so the receiver knows where the transmitter was and what its clock read at the instant of transmission.[153]

To measure distance, the receiver generates its own copy of a satellite’s ranging code and slides that copy in time until it aligns with the incoming code. The time shift needed for alignment is the signal’s travel time from satellite to antenna. Multiply by the speed of light and you have a distance. We stop at this distance. It is the raw observable everything downstream is built on.

## 5.2.2 The pseudorange, and why it is “pseudo”

> **Definition: Pseudorange**
>
> The *pseudorange* is the receiver’s raw distance measurement to one satellite: the signal’s measured travel time multiplied by the speed of light. It is called *pseudo* because the measured time is corrupted by the receiver’s own clock error, so the number is the true geometric distance plus a common offset shared by every satellite measured in the same instant.

The “pseudo” is not false modesty, it is a specific defect. A satellite carries an atomic clock; a receiver carries a quartz oscillator worth a few cents. The two disagree by some unknown offset, and because light travels about 300 m in a microsecond, a clock error of a single microsecond is 300 m of range error. Every pseudorange measured in one epoch is timed against that same imperfect receiver clock, so they all carry the same offset. Writing the measurement out,

$$
\rho_k \;=\; \bigl\lVert \boldsymbol{p}^{\mathrm{e}}_k - \boldsymbol{p}^{\mathrm{e}} \bigr\rVert \;+\; c\,\delta t \;+\; \varepsilon_k , \tag{5.1}
$$

where $\rho_k$ is the pseudorange to satellite $k$, $\boldsymbol{p}^{\mathrm{e}}$ is the unknown receiver position and $\boldsymbol{p}^{\mathrm{e}}_k$ the known satellite position (both in the ECEF frame defined below), $c$ is the speed of light, $\delta t$ is the receiver clock bias, and $\varepsilon_k$ collects the atmospheric, multipath, and noise errors that the rest of the chapter is about.

Count the unknowns in eq. (5.1). The receiver position is three numbers, and the clock bias $\delta t$ is a fourth, shared across all satellites. Each satellite you track adds one pseudorange equation, so a fix needs at least four satellites, not three. Three locate you only when something else supplies the fourth constraint, such as a known altitude.

## 5.2.3 Solving for the Fix: A Worked Example

> **Key Idea**
>
> The equations are nonlinear, so the receiver guesses, linearizes, corrects, and repeats, converging in a few steps. Four equations can have two exact answers; a fifth satellite, or knowing the receiver is near the ground, picks the right one.

Four equations in four unknowns do not make the answer obvious. The range term is a square root of a sum of squares, so the system is nonlinear and there is no matrix to invert directly. It can also have more than one exact solution, so counting equations alone does not settle where you are.[2, 159] A receiver therefore solves it the way most nonlinear problems get solved: guess, linearize about the guess, correct, and repeat.[110, 219]

Take a current guess of position $\hat{\boldsymbol{p}}^{\mathrm{e}}$ and clock term $c\,\hat{\delta t}$, both in meters in the Earth-centered frame that section 5.2.4 makes precise. The unit vector from that guess toward satellite $k$ is

$$
\mathring{\boldsymbol{u}}^{\mathrm{e}}_k \;=\; \frac{\boldsymbol{p}^{\mathrm{e}}_k - \hat{\boldsymbol{p}}^{\mathrm{e}}} {\bigl\lVert \boldsymbol{p}^{\mathrm{e}}_k - \hat{\boldsymbol{p}}^{\mathrm{e}} \bigr\rVert} . \tag{5.2}
$$

Moving the receiver by a small $\Delta\boldsymbol{p}^{\mathrm{e}}$ changes its range to satellite $k$ by $-\bigl(\mathring{\boldsymbol{u}}^{\mathrm{e}}_k\bigr)^{\!\top}\Delta\boldsymbol{p}^{\mathrm{e}}$ to first order, and changing the clock term by $\Delta(c\,\delta t)$ adds that amount to every pseudorange. Stacking the four satellites gives one linear system,

$$
\underbrace{\begin{bmatrix} \rho_1 - \hat{\rho}_1 \\ \vdots \\ \rho_4 - \hat{\rho}_4 \end{bmatrix}}_{\Delta\boldsymbol{\rho}} \;\approx\; \underbrace{\begin{bmatrix} -\bigl(\mathring{\boldsymbol{u}}^{\mathrm{e}}_1\bigr)^{\!\top} & 1 \\ \vdots & \vdots \\ -\bigl(\mathring{\boldsymbol{u}}^{\mathrm{e}}_4\bigr)^{\!\top} & 1 \end{bmatrix}}_{\boldsymbol{G}} \begin{bmatrix} \Delta\boldsymbol{p}^{\mathrm{e}} \\ \Delta(c\,\delta t) \end{bmatrix}, \tag{5.3}
$$

where $\hat{\rho}_k$ is the pseudorange the guess predicts. $\boldsymbol{G}$ is the *geometry matrix*: one row per satellite, the negative line of sight followed by a 1 for the shared clock. With four satellites it is square and the step is one $4\times 4$ solve. With more, the step is the least-squares solution $(\boldsymbol{G}^{\!\top}\boldsymbol{G})^{-1}\boldsymbol{G}^{\!\top}\Delta\boldsymbol{\rho}$. Add the step to the guess, rebuild the lines of sight, and solve again. That loop is the Gauss-Newton method, and it is how a receiver computes a single-epoch fix. The same matrix returns in section 5.7.2, because how badly geometry amplifies ranging error is set by $(\boldsymbol{G}^{\!\top}\boldsymbol{G})^{-1}$. Its rows return in eq. (10.1), where each one becomes a measurement row of a fusion filter.

**Solving four pseudoranges, one step at a time.** Place a receiver at a mid-latitude point 40 m above the ellipsoid and four satellites at the GPS orbital radius of 26 560 km, at elevations of 68, 41, 27, and 21 degrees spread around the sky. Give the receiver clock a bias worth 300 m of range, about one microsecond. The pseudoranges are exact, with no noise, so the only question is whether the solver finds the answer.

Start Gauss-Newton from the worst reasonable guess, the Earth’s center with a zero clock, 6367 km from the truth. The first lines of sight are badly wrong, but each step rebuilds them from a better guess, and the error collapses:



| Update | Position error | Clock term $c\,\delta t$ |
| --: | --: | --: |
| start | 6367 km | 0 m |
| 1 | 1353 km | 1 389 474 m |
| 2 | 52 km | 55 332 m |
| 3 | 84 m | 387 m |
| 4 | 0.2 mm | 300 m |

Two further updates only polish, until the correction is smaller than a tenth of a millimeter. Started 1000 km off instead, it reaches the same tolerance in four updates.

**Two roots, and how to tell them apart.** The closed-form route shows why the count of equations was not the whole story. Squaring each equation removes the square root and lets Bancroft’s method solve the system without iterating, and with exactly four satellites it returns two roots.[23] Here the first root lands on the receiver to numerical precision. The second has a clock term of 57 013 km, larger than every pseudorange, so it asks for a negative distance to all four satellites. It solves the squared equations but not the originals, and it sits 10 204 km from the Earth’s center, far off the surface. Either test discards it.

Sometimes both roots are genuine. Across 2000 random four-satellite skies seen from the same receiver, with elevations between 15 and 85 degrees, 4 skies had a second root that satisfies the original equations exactly. The nearest of those lay 26 352 km from the Earth’s center, out near the satellites’ own orbit. No residual can choose between two exact solutions; only the prior knowledge that the receiver is near the ground can.[159] A fifth satellite settles it: the wrong root would also have to satisfy a fifth, independent equation, which in general it does not, and that spare equation is the redundancy section 5.7.2 needs to check a fix at all.[2] Gauss-Newton carries the same dependence on where it starts: launched from beyond the satellites on the far side of the Earth, it runs away and never converges.

> **Code Pointer: Reproduce the worked solve**
>
> Running `book/code/05_pseudorange_solve.py` prints every update’s residual and error, and its noise switch lets you repeat the solve with ranging noise.

Four is the minimum, and the minimum is a fragile place to stand. How good the fix is depends heavily on where those satellites sit in the sky, and what happens when you have too few is a distinct failure mode rather than a gentle loss of accuracy. Both threads return, with numbers, in section 5.7.

## 5.2.4 Where the answer lives: the global frames

> **Key Idea**
>
> A fix is solved in an Earth-centered, Earth-fixed frame and read by people as latitude, longitude, and height on a reference ellipsoid. A non-rotating twin frame sits behind it, and the local North-East-Down frame is where GNSS meets the IMU.

Solving eq. (5.1) produces a position, but a position means nothing without a frame to state it in. Section 1.2 fixed two frames for this book: the body frame (FRD), glued to the device, and the navigation frame (NED), a local tangent plane that the reader’s answer lives in. GNSS needs more, because a satellite constellation spans the planet and its natural frame spans the planet too.

The frame eq. (5.1) is actually solved in is **ECEF**, Earth-Centered Earth-Fixed. Its origin is the Earth’s center of mass. Its $z$-axis runs along the Earth’s spin axis toward the North pole, its $x$-axis pierces the equator at the reference meridian near Greenwich, and its $y$-axis completes a right-handed set. The frame rotates with the Earth, so a rock on the ground keeps constant ECEF coordinates. Satellite positions from the navigation message arrive in ECEF, and the position that falls out of the fix is ECEF as well, a triple of meters measured from the planet’s center. We write a vector in this frame as $\boldsymbol{p}^{\mathrm{e}}$.[110]

ECEF coordinates are exact and unreadable. Nobody describes their location as four million meters along $x$. Maps and people use **geodetic** coordinates: latitude $\varphi$, longitude $\lambda$, and height $h$. Latitude and longitude are angles on a smooth mathematical model of the Earth’s shape, the World Geodetic System 1984 (WGS84) reference ellipsoid, which is the datum every GPS receiver reports in. Converting a point between ECEF and geodetic is a fixed geometric transformation, closed-form one way and a short iteration the other, with no loss of information.[110] Figure 5.1 draws all three global frames on one globe: the ECEF axes at the center, the same surface point read off as geodetic angles, and the non-rotating ECI frame behind them.

> **Definition: ECEF and geodetic coordinates**
>
> **ECEF** (Earth-Centered Earth-Fixed), written with the superscript $(\cdot)^{\mathrm{e}}$, is a right-handed Cartesian frame fixed to and rotating with the Earth: origin at the center of mass, $z$ toward the North pole, $x$ through the equator at the reference meridian. A GNSS fix is born here. **Geodetic** coordinates give the same point as latitude $\varphi$, longitude $\lambda$, and height $h$ on the WGS84 ellipsoid. ECEF and geodetic are two exact descriptions of one point; the local NED frame of section 1.2 is a third, valid near a chosen anchor.

![The three global frames a GNSS fix lives in. The ECEF frame sits at the Earth’s center and turns with it: z up the spin axis, x through the equator at the reference meridian, y completing the set.](../img/05_ecef_geodetic.svg)

**Figure 5.1.** The three global frames a GNSS fix lives in. The ECEF frame sits at the Earth’s center and turns with it: $z$ up the spin axis, $x$ through the equator at the reference meridian, $y$ completing the set. The same surface point is read off in geodetic coordinates as a latitude $\varphi$ and longitude $\lambda$ (angles), plus a height $h$ measured along the ellipsoid normal. Behind both sits the non-rotating ECI frame, which ECEF equals after turning through the Earth-rotation angle. A fix is one point; these are three exact ways to name it. Source: `book/figures/05_ecef_geodetic.py`.

> **Field Note: The height a receiver reports is not height above sea level**
>
> The geodetic $h$ is height above the WGS84 ellipsoid, a smooth mathematical surface, not above mean sea level. The two differ by the geoid undulation, several tens of meters in places, so a receiver reporting 40 m of ellipsoidal height can sit at 10 m on a topographic map. The gap is fixed, not noise, so no filtering averages it out: check which height you hold before you blame the receiver.

A third frame sits behind the scenes. **ECI**, Earth-Centered Inertial, shares ECEF’s origin but does not rotate with the Earth; it holds still relative to the stars, and it is this book’s working form of the inertial frame of section 1.3.1. Strictly, its origin accelerates as the Earth orbits the Sun, but the Sun pulls almost equally on the platform and on everything it is measured against, so that acceleration drops out of every measurement this book makes. It matters because the laws of motion, and therefore both satellite orbits and inertial sensors, take their simple form only in a non-rotating frame. ECEF is ECI turned by the Earth’s rotation since a reference epoch. The one place this surfaces in an ordinary fix is a small correction for the Earth turning underneath the signal during its roughly 70 ms flight, so that each satellite’s position is evaluated in the frame the receiver occupies at reception. We write an inertial vector as $\boldsymbol{p}^{\mathrm{i}}$ and otherwise stay in the rotating frames; section 10.2 is where that flight-time rotation is paid for, as the Sagnac correction a raw-measurement fix cannot skip.[110]

The reader now has a chain of frames running from global to local: ECI where orbits live, ECEF where the fix is solved, geodetic as the human-readable form of that same ECEF point, and finally the local NED tangent plane of section 1.2, where the IMU’s answer lives and where the two sensors must eventually meet. Figure 5.2 follows that chain down to the tangent plane and shows where its one subtlety hides: the Down axis is the ellipsoid normal, the direction gravity very nearly points, not a line to the Earth’s center. Getting a GNSS fix down into that NED frame, and back out to report a latitude and longitude, is a conversion that costs real precision when done carelessly. That conversion, and the design choice of which frame to fuse in, belongs to the outdoor-tracking chapter that follows (section 6.4). This chapter delivers the fix in its native ECEF and geodetic forms and hands the frame conventions forward.

![Lowering a global fix into the local frame.](../img/05_frame_chain.svg)

**Figure 5.2.** Lowering a global fix into the local frame. A GNSS position in geodetic coordinates converts in closed form to ECEF, then rotates and translates into a local North-East-Down tangent plane pinned at an anchor, the frame of section 1.2 where the inertial solution lives. The one trap is the Down axis: it runs along the ellipsoid normal, the direction gravity nearly points, not along a line to the Earth’s center. Reporting a latitude and longitude means running the chain back, which chapter 6 shows can quietly lose precision. The globe’s oblateness is exaggerated for clarity, as in fig. 5.1; true WGS84 flattening is about $1/298$. Source: `book/figures/05_frame_chain.py`.

## References

[2] J. S. Abel and J. W. Chaffee. Existence and uniqueness of GPS solutions. *IEEE Transactions on Aerospace and Electronic Systems*, 27(6):952–956, 1991. doi: [10.1109/7.104271](https://doi.org/10.1109/7.104271).

[23] Stephen Bancroft. An algebraic solution of the GPS equations. *IEEE Transactions on Aerospace and Electronic Systems*, AES-21(1):56–59, 1985. doi: [10.1109/TAES.1985.310538](https://doi.org/10.1109/TAES.1985.310538).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[153] Elliott D. Kaplan and Christopher J. Hegarty, editors. *Understanding GPS/GNSS: Principles and Applications*. Artech House, Boston, MA, 3rd edition, 2017. ISBN 978-1-63081-058-0.

[159] Alfred Kleusberg. Analytical GPS navigation solution. In Erik W. Grafarend, Friedrich W. Krumm, and Volker S. Schwarze, editors, *Geodesy – The Challenge of the 3rd Millennium*, pages 93–96. Springer, Berlin, Heidelberg, 2003. doi: [10.1007/978-3-662-05296-9_7](https://doi.org/10.1007/978-3-662-05296-9_7).

[219] Pratap Misra and Per Enge. *Global Positioning System: Signals, Measurements, and Performance*. Ganga-Jamuna Press, Lincoln, MA, revised 2nd edition, 2011. ISBN 978-0-9709544-2-8.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Signal Itself", Section 5.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/the-signal-itself/

```bibtex
@incollection{mohamed2026nvmt-5-2-the-signal-itself,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Signal Itself}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {182--188},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/the-signal-itself/}
}
```

## For AI agents

- What this is: Section 5.2 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/the-signal-itself/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/the-signal-itself/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
