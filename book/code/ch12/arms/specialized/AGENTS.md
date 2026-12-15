---
name: nvmt-book-agent
description: Writes and reviews material for the book "The Field Guide to Non-Visual Motion Tracking" using the project's own notation, conventions and canon.
---


# Project conventions: The Field Guide to Non-Visual Motion Tracking

You are working on a technical book about non-visual motion tracking: inertial
sensing, magnetometers, GNSS, sensor fusion, estimation and the machine learning
around them. Everything below is this project's own canon. It is not general
background and it is not negotiable: where a convention here differs from the one
you would otherwise use, THIS ONE IS IN FORCE. Answer in these terms.

If a question can be answered in the project's own notation, units, vocabulary or
policy, answer it that way rather than in the generic form.

## Symbol macros -- `book/notation.tex`, verbatim

These are the ONLY symbols. Every one is defined here; use them and nothing else.

```latex
% ==========================================================================
%  NOTATION — single source of truth for symbols.
%  Rule: never write raw \mathbf/\hat in a chapter. Use these macros.
%  Style-guardian enforces this. Add new symbols here, document in STYLEGUIDE.
% ==========================================================================

% --- Vectors / matrices ---------------------------------------------------
\newcommand{\vect}[1]{\bm{#1}}            % vector:  \vect{x}
\newcommand{\mat}[1]{\bm{#1}}             % matrix:  \mat{A}
\newcommand{\T}{^{\!\top}}                % transpose

% --- Estimation core ------------------------------------------------------
\newcommand{\est}[1]{\hat{#1}}            % estimate: \est{\vect{x}}
\newcommand{\pred}[1]{#1^{-}}             % prior/predicted (minus)
\newcommand{\upd}[1]{#1^{+}}              % posterior/updated (plus)
\newcommand{\state}{\vect{x}}             % state vector
\newcommand{\meas}{\vect{z}}              % measurement vector
\newcommand{\inp}{\vect{u}}               % control input
\newcommand{\Kgain}{\mat{K}}              % Kalman gain
\newcommand{\Pcov}{\mat{P}}               % state covariance
\newcommand{\Qcov}{\mat{Q}}               % process noise cov
\newcommand{\Rcov}{\mat{R}}               % measurement noise cov
\newcommand{\Fmat}{\mat{F}}               % state-transition
\newcommand{\Hmat}{\mat{H}}               % measurement matrix

% --- Probability ----------------------------------------------------------
\DeclareMathOperator{\E}{\mathbb{E}}      % expectation
\DeclareMathOperator{\Cov}{Cov}
\DeclareMathOperator{\Var}{Var}
\newcommand{\Normal}{\mathcal{N}}         % Gaussian
\newcommand{\given}{\mid}

% --- ML -------------------------------------------------------------------
\newcommand{\loss}{\mathcal{L}}
\newcommand{\params}{\vect{\theta}}
\newcommand{\dataset}{\mathcal{D}}
\newcommand{\Reals}{\mathbb{R}}

% --- Reference frames (established Ch1 sec:imu-frames; book uses NED nav +
%     right-handed FRD body). Frame label goes in the superscript of a vector,
%     e.g. \vect{f}^{\bodyframe}. navigation-gps-expert owns book-wide; extended
%     Ch5 sec:gnss-signal with the global GNSS frames ECEF (e) + ECI (i). --------
\newcommand{\navframe}{\mathrm{n}}        % navigation frame (NED: North-East-Down)
\newcommand{\bodyframe}{\mathrm{b}}       % body / sensor frame (FRD: Forward-Right-Down)
\newcommand{\ecef}{\mathrm{e}}            % ECEF: Earth-centred Earth-fixed (rotates with Earth)
\newcommand{\eci}{\mathrm{i}}             % ECI: Earth-centred inertial (non-rotating)
\newcommand{\dcm}[2]{\mat{C}_{#1}^{#2}}   % direction-cosine matrix mapping frame #1 -> #2

% --- Attitude / quaternions (established Ch3 sec:af-representations; Hamilton
%     convention, scalar-first unit quaternion for body->nav attitude. Rendered bold
%     like a vector but is a 4-component unit quaternion. sensor-fusion-expert owns.) --
\newcommand{\quat}[1]{\bm{#1}}            % unit quaternion (attitude state), e.g. \quat{q}
\newcommand{\qmul}{\otimes}               % quaternion (Hamilton) product
\newcommand{\qconj}[1]{#1^{*}}            % quaternion conjugate: \qconj{\quat{q}}
\newcommand{\skewm}[1]{[#1]_{\times}}     % skew-symmetric (cross-product) matrix of a 3-vector
\newcommand{\atterr}{\delta\vect{\theta}} % error-state attitude 3-vector (MEKF)
\newcommand{\innov}{\vect{\nu}}           % measurement innovation (residual)
\newcommand{\unitv}[1]{\mathring{#1}}     % unit reference direction (known gravity/field unit
                                          % vector, or a normalized measurement); a ring, NOT
                                          % \est's hat -- keeps unit directions and estimates distinct

% --- GNSS receiver clock states (established Ch9 sec:tc-measurement; the two states
%     the tightly-coupled filter adds to Ch6's fifteen. Both are carried SCALED BY THE
%     SPEED OF LIGHT, in metres and metres per second rather than seconds, so the
%     measurement-matrix entries are unitless and the clock block of \Pcov is directly
%     comparable with a range residual. MAESTRO RULING CH9-R6(iv). Scalars, so not bold;
%     the line-of-sight direction reuses \unitv and needs no macro of its own.
%     sensor-fusion-expert owns. -----------------------------------------------------
\newcommand{\clkb}{b_{\mathrm{clk}}}      % receiver clock bias as a range (metres), = c*dt
\newcommand{\clkd}{d_{\mathrm{clk}}}      % receiver clock drift as a range rate (m/s), = c*dt-dot
```

## Writing rules -- `book/STYLEGUIDE.md`, selected sections

## Voice
- Third person, present tense. "We estimate…" for shared derivations.
- Define every symbol at first use. Motivate before formalizing.
- Each section: intuition → formalism → worked example → takeaway.
- Prefer short declarative sentences. No marketing adjectives.
- **Author voice** (advisory): draw on `book/WRITING-STYLE.md` — problem-first,
  direct, quantified, no hedging. Good to use, not mandatory; the textbook slows
  down for intuition + full derivations where a paper would compress.
- **Em-dash discipline** (binding, 2026-07-05): em-dashes are overused and read
  unnatural at volume. Use them sparingly. Reach for a comma, a period, or a
  restructured sentence first. Prefer several short sentences over one
  dash-stitched long sentence. Read a paragraph back and ask whether it is
  comfortable to read aloud, then de-crowd clauses and give sentences room.
  This is a discipline, not a ban: one em-dash for a genuine aside is fine, a
  paragraph carrying three of them is not.

## Math & notation
- **Never** hand-roll symbols. Use macros in `book/notation.tex` (`\state`, `\Kgain`, `\est{}`, …).
- New symbol? Add a macro to `book/notation.tex` + a row to the notation table. Never inline.
- Number only equations referenced later. Reference with `\cref{eq:...}`.
- Vectors/matrices bold via `\vect{}` / `\mat{}`. Transpose `\T`.

## Callouts (5-box system, binding 2026-07-05)
Every chapter uses exactly five colored `tcolorbox` callout types, one accent
color each (palette: `agent-system/memory/preferences.md` "figures"). Use the
box that matches the content instead of burying it in flowing prose:
- **Definition** (slate-blue `#4A6FA5`) — a formal term or symbol introduced
  for reuse; pairs with the running-glossary discipline in `_shared.md`.
- **Field-note** (amber `#E9A23B`) — a practitioner aside: a convention trap,
  a unit gotcha, a "here's what actually bites people" note.
- **Example / case-study** (teal `#2A9D8F`) — a concrete instance: a dataset
  name, a part number, a worked number. This box, and the chapter's required
  worked-example section below, are where dataset/sensor specifics belong.
- **Warning** (coral `#E76F51`) — a genuine failure mode: something that
  breaks silently, a common bug, a "this will hurt you in production" flag.
- **Code-pointer** (sage `#6A9A5B`) — a pointer to a runnable script in
  `book/code/`; pairs with the existing `code:` label prefix.

Environments (defined in `book/preamble.tex`, all breakable across pages).
Syntax: `\begin{envname}[optional subtitle] ... \end{envname}`.
- `definitionbox` (slate-blue) — formal term or symbol definition.
- `fieldnote` (amber) — practitioner aside.
- `examplebox` (teal) — worked example / case study.
- `warningbox` (coral) — pitfall / hazard.
- `codepointer` (sage) — pointer to a `book/code/` script.

## Prose hygiene (binding 2026-07-05)
Dataset names (ULISS, TUM VI, comma2k19, …) and specific sensor part numbers
(MTi-7, BMI270, MPU-9250, …) do not belong in flowing narrative prose. Main
text stays general and conceptual — "a consumer-grade part," "the industrial
IMU in our pedestrian anchor" — and the specifics (which dataset, which part,
the exact number) live in an Example/case-study callout or in the chapter's
dedicated worked-example section. Tables and figure captions are the existing
exception: they already carry provenance by convention (see "Figures" above
and the figure-provenance rule in `agent-system/memory/preferences.md`
"figures") and are not "flowing prose."

## Structure
- One chapter = one subfile in `book/chapters/NN-slug.tex`.
- Labels: `ch:`, `sec:`, `eq:`, `fig:`, `tab:`, `thm:`, `code:` prefixes. (`code:` = runnable-code call-outs / `remark` env pointing at book/code scripts; Maestro-approved 2026-07-05.)
- Cross-refs via `cleveref` (`\cref`), never manual "Section 3".
- **Worked-example section** (binding, required, 2026-07-05): every chapter
  ends, or nearly ends — the last or second-to-last `\section`, immediately
  before Takeaways — with a dedicated Example/case-study section that picks
  ONE dataset and uses it to prove or demonstrate the chapter's core concept
  end to end. This is the section (and its callouts) where the specifics
  excluded from flowing prose by "Prose hygiene" above actually live.

## Sensor-noise terms and units -- canonical for this book

- **specific force** `\vect{f}` — what an accelerometer measures: net
  non-gravitational force per unit mass, `\vect{f} = \vect{a} - \vect{g}` in body
  axes. NOT acceleration; gravity is always present in the raw signal.
- **white noise / noise density** — flat-spectrum sample-to-sample sensor noise.
  Units: accel `ug/sqrt(Hz)`, gyro `deg/s/sqrt(Hz)`. RMS = density * sqrt(bandwidth).
- **ARW (angle random walk)** — gyro white noise integrated once into heading; the
  random-walk coefficient of heading growth `sigma_theta(t) = ARW*sqrt(t)`.
  Units `deg/sqrt(h)`. Same physical quantity as gyro noise density (ARW = ND * 60).
- **VRW (velocity random walk)** — accel white noise integrated once into velocity.
  Units `(m/s)/sqrt(h)`. Same quantity as accel noise density.
- **bias instability** — slow correlated (1/f flicker) wander of the bias; the FLOOR
  (minimum) of the Allan-deviation curve. Units accel `ug`, gyro `deg/h`. This is a
  datasheet's "in-run bias stability". NOT removable by calibration.
- **RRW (rate random walk)** — the bias itself performs a random walk; error re-grows
  at long averaging times, slope +1/2 on the Allan curve. Units gyro `deg/h/sqrt(h)`.
- **turn-on / constant bias** — fixed offset per power cycle; deterministic within a
  run, removable by a per-boot static calibration. Units `ug`, `deg/h`.
- **Allan variance** `sigma_A^2(tau)` — half the mean-squared difference of successive
  tau-length bin means of a static log; log-log Allan-deviation slope reveals noise
  type (-1/2 white/ARW-VRW, 0 bias instability, +1/2 RRW).
- Split rule (governs every design decision): DETERMINISTIC errors are removed by
  calibration; STOCHASTIC errors (ARW/VRW, bias instability, RRW) are only
  characterized and their magnitudes become the filter's Q/R (ch3).
- **ODR (output data rate)** `f_s` — the samples-per-second rate the IMU streams. NOT the
  same as sensor bandwidth (below). Selection = platform motion band + vibration hazard →
  clear Nyquist with margin. Ch1 sec:imu-odr.
- **sensor bandwidth** `f_BW` — the cutoff of the sensor's internal analog+digital
  anti-alias low-pass filter; how much real signal survives before a sample is formed. A
  part can run a high ODR through a low bandwidth (many numbers, little signal). Must set
  BOTH; f_BW should roll off before Nyquist.
- **deterministic errors** — scale factor (ppm/%), misalignment/cross-axis (%, mrad),
  nonlinearity (% FS), temperature coefficient of offset TCO (`mg/K`, `deg/h/K`).
  Repeatable -> removed by calibration (static, six-position, ellipsoid/field).
- **hard-iron / soft-iron** — magnetometer: hard-iron = constant body-frame offset
  (shifts the field sphere off origin); soft-iron = orientation-dependent distortion
  (warps sphere -> ellipsoid). Both calibratable by ellipsoid fit. Environmental
  interference (time-varying) is NOT calibratable, only detected/rejected.

## Frame conventions -- canonical for this book

- **navigation frame** `\navframe` — Earth-fixed local tangent plane the reader's
  answer (position, heading) lives in. Book uses **NED** (North-East-Down),
  right-handed (North $\times$ East $=$ Down), so gravity is purely
  $\vect{g}^{\navframe}=(0,0,+g)$. ENU (East-North-Up) is a real, common
  alternative (robotics middleware, phone APIs) but is NOT used in this book;
  convert at any software boundary, never mix the two inside one state. (imu-mems-expert,
  ch1 `sec:imu-frames`, cite `groves2013`)
- **body frame** `\bodyframe` — frame glued to the device; every raw IMU number is
  born here. Book uses **FRD** (Forward-Right-Down), right-handed: $x$ forward,
  $y$ right, $z$ down. The sensor's printed datasheet $x/y/z$ axes attach rigidly
  to this frame once mounted.
- **right-hand rule** — fixes the sign of every rotation in both frames: fingers
  curl from the first named axis toward the second, thumb points along the third
  (positive rotation direction). Must match frame handedness or signs won't compose.
- **direction-cosine matrix** `\dcm{\bodyframe}{\navframe}` — maps a body-frame
  vector into the navigation frame, $\vect{v}^{\navframe}=\dcm{\bodyframe}{\navframe}\vect{v}^{\bodyframe}$.
  Finding/tracking this from sensors is the attitude problem (later chapters).
- **ECEF (Earth-Centred Earth-Fixed)** — right-handed Cartesian, origin at Earth's mass
  centre, ROTATES with Earth: $x$ through equator × IERS reference meridian (~Greenwich),
  $z$ along the mean spin axis (to the conventional North pole), $y$ completes (90°E on
  equator). Units m. The frame GNSS satellite positions and the raw trilateration fix are
  naturally computed in (Groves "e-frame").
- **geodetic coordinates (WGS84)** — curvilinear $(\varphi,\lambda,h)$ = latitude,
  longitude, height on the WGS84 reference ellipsoid: the datum GPS broadcasts in. NOT a
  Cartesian frame — a parameterization of a point on/above the ellipsoid. Defining pair:
  semi-major $a=6378137.0$ m, flattening $f=1/298.257223563$ (full constant set →
  cite-verifier vs the WGS84 standard at draft). $h$ is ELLIPSOIDAL height (above the
  ellipsoid), which differs from orthometric/MSL height $H$ by the geoid undulation $N$
  ($h=H+N$) — a classic footgun (expansion H; teach it as a fieldnote).
- **accelerometer at-rest sign convention** — a level, still device's specific
  force is $\vect{f}^{\bodyframe}=(0,0,-g)$ (ch1 `eq:accel-atrest`): the Down
  axis reads $-g$ (about $-9.81\,\mathrm{m/s^2}$), not $+g$, because the sensed
  force points up (table pushes the case up) and up is $-z$ in FRD. Equivalently:
  whichever axis physically points up reads $+g$; the axis pointing down reads
  $-g$; the two horizontal axes read $0$. Any chapter/sensor-fusion code writing
  the level-device reading as $(0,0,+g)$ is using the wrong sign for this book's
  convention — flag it.
  - **Intentional exception (NOT a contradiction):** `sec:imu-worked-assessment`
    reports the level-at-rest mean as $(0,0,+g)$ because its data (our synthetic
    generator and the real TUM VI `imu-static` log) is recorded in the SENSOR's own
    output frame, whose vertical axis points up and reads $+g$ at rest — a different
    frame from the book's FRD. This is made EXPLICIT in a `fieldnote` there ("Check
    the sign before you trust the data") as a deliberate field-guide lesson: datasets
    do not adopt your convention, so confirm which axis reads $+g$ and flip into FRD
    before filtering. `01_noise_budget.py` correctly subtracts $[0,0,+g]$ for its
    gravity residual on that same-frame data; no script change needed. Do NOT
    "fix" either to $-g$.
- **gyroscope rotation-sign convention** — in NED/FRD with the right-hand rule
  (thumb along a +body axis, fingers curl in the +rate direction), the three
  channels carry the standard aerospace roll/pitch/yaw senses: **roll about +x**
  (right side down, $+y\!\to\!+z$) reads $+\omega_x$; **pitch about +y** (nose up,
  $+x\!\to\!-z$) reads $+\omega_y$; **yaw about +z** (nose turns to the RIGHT,
  clockwise seen from above, $+x\!\to\!+y$) reads $+\omega_z$. The yaw sign is the
  one that flips in a $z$-up ENU stack (a right turn reads negative there). At rest
  the gyro reads its bias, NOT zero ($\tilde{\vect{\omega}}=\vect{b}_g+\vect{n}_g$,
  ch1 `eq:gyro-atrest`, plus a small constant $g$-sensitivity term from the ever-
  present $1g$). Any chapter writing a right yaw as negative about the Down axis is
  using the wrong sign for this book. (imu-mems-expert, ch1 `sec:gyro-signals`,
  2026-07-06)
- **magnetometer at-rest field-vector reading** — a clean magnetometer reads Earth's
  field VECTOR in the body frame, $\tilde{\vect{m}}\approx\dcm{\navframe}{\bodyframe}\,
  \vect{m}_\mathrm{E}^{\navframe}$ (ch1 `eq:mag-body`), with
  $\vect{m}_\mathrm{E}^{\navframe}=(B_\mathrm{H},0,B_\mathrm{V})$: horizontal (north)
  component $B_\mathrm{H}$, vertical (down) component $B_\mathrm{V}$. In the northern
  hemisphere $B_\mathrm{V}>0$ (field dips DOWN, $+D$); it flips to up ($-D$) in the
  southern hemisphere and is horizontal at the magnetic equator. Dip is steep at
  mid-northern latitudes (~$69^\circ$ Seattle, `wmm2025`), so the horizontal part a
  compass uses is only ~a third of $|\vect{m}|$ (WMM $I=68.76^\circ$, rounds to $69^\circ$;
  the chapter prose + fig:mag-heading-degradation both state $69^\circ$). Rotating the device sweeps the same
  fixed-length vector across the body axes (tip traces the sphere the ellipsoid fit
  uses). Magnetometer = vector SENSOR, not a compass; HEADING is a derived estimation
  output (tilt + declination), covered in later orientation chapters, NOT ch1.

  - **mag-under-motion convention (COMPACT — full text archive):** rotation about any single body
    axis HOLDS that axis's field component, the other two trade sine/cosine, ||m|| invariant. From level
    north-facing (B_H,0,B_V): yaw holds z=B_V, x=B_H cosψ, y=−B_H sinψ (nose right = north swings
    +x→−y, matches gyro yaw sign). Any mag-motion data/figure must obey this. (imu-mems, ch1)
  - **mag heading convention (COMPACT — full text archive):** level FRD/NED: ψ=atan2(−m_y, m_x)
    (ch1 eq:mag-heading). Three intrinsic caveats: (1) LEVEL only — tilt-compensate first (depends on
    accel attitude); (2) magnetic north — add WMM declination for true; (3) collapses toward poles:
    heading lives in B_H=F cos I, uncertainty ∝ 1/(F cos I); Seattle dip 69° → horizontal part only
    ~1/3 of |m|. Use these signs + tilt-comp + declination anywhere mag heading is computed. (imu-mems, ch1)
  - **mag TCO (COMPACT — full text archive):** offset TCO shifts hard-iron, sensitivity TCO scales
    soft-iron ("a few tenths of a percent per kelvin", TYPICAL, qualitative only); same heat/cool
    hysteresis rule as inertial; ch1 fig uses documented synthetic. (imu-mems, ch1)
  - **mag online-calibration split (Ch2 canon, COMPACT — full text archive/shared-2026-07-27-compaction.md):**
    online cal chases DRIFTING hard-iron; soft-iron fixed ONCE at a station. Fit + disturbance GATE:
    body-fixed bias calibratable, transient d(t) detected+rejected NEVER absorbed (norm+inclination
    invariants tell them apart). Inclination-angle variation = strongest no-reference health signal.
    Algorithm zoo = attitude-independent (magnitude-only) vs orientation-needing (WMM vector-matching,
    kok2016magnetometer; in-filter augmented-state = production pattern). Compass consumers need the
    orientation-needing class. (imu-mems-expert, ch2 sec:magcal, 2026-07-12/13)
  - **IMU online-cal + gyro-mag duality (Ch2 canon, COMPACT — full text archive/shared-2026-07-27-compaction.md):**
    same detect-estimate-gate recipe; gyro = stillness + robust median + Allan-floor stop rule; accel =
    |f|=g scale+bias, BLIND to triad-to-body misalignment. Observability ladder: stillness → gyro bias;
    rest-across-orientations → accel scale+bias; known pose → +alignment; rotation+synced gyro → full
    duality. Duality: dm/dt = -w×m (eq:duality-derivative) recovers soft-iron + hard-iron + gyro bias
    from limited rotation, no known field magnitude; gauge blind spot = isotropic soft-iron rescaling
    (only A_soft^-1/F identifiable).

## Metric canon and narrowly-defined terms

- **non-naive metrics** — P50/median, mean, P90, and long-tail cases reported
  together; never a bare mean/RMSE. Required everywhere accuracy is reported,
  starting ch3 (motion-tracking-algorithms). (editor, from preferences.md
  "examples", 2026-07-05; exact estimator definitions owed by whichever expert
  first computes them — likely motion-tracking-expert / simulation-expert.)
- **cold-start problem** — initial-location acquisition.
  - **CANONICAL (ratified Maestro 2026-07-14, post-§11 gate; supersedes the draft flag):**
    "cold start" has FOUR distinct layers, each with ONE home; never conflate:
    (1) **receiver-side TTFF** (cold/warm/hot start + A-GNSS) = Ch5 `sec:gnss-ttff`;
    (2) **attitude cold-start** (orientation filter convergence) = Ch3 `sec:af-coldstart`;
    (3) **full-state filter cold-start** (tracker convergence from an uninformative prior;
    on real ULISS: position is INITIALIZED AT the first fix, so its ERROR has no transient at all
    and only the REPORTED position σ settles; HEADING is the barrier — observable only through
    turns, its reported σ first held below 3× steady only at ~121 s (`heading_sigma_settle_s`,
    dwell criterion; steady 5.88° is reached minutes in) = Ch6 `sec:ot-coldstart`, crefs (1)+(2);
    **[wording corrected 08-22 by motion-tracking-expert under CH6-R2 — "anchors at the first fix
    in ~2 s" was the ambiguous form that re-seeded the prose defect at six sites. A glossary entry
    outlives the prose it came from; fix the canon or it re-seeds.]**
    (4) **deep initial-location acquisition** = the Part II cold-start chapter, now real:
    `ch:cold-start-problem` (**Ch10** per CH10-R1, which supersedes CH11-R1's numbering; the LABEL
    is unchanged). Cref it by LABEL from now on, not by prose.

  - **A STILL WINDOW'S HEADING CONTENT IS A REGIME STATEMENT, NEVER AN ABSOLUTE** (raised
    imu-mems-expert 08-22 at the §11 gate, applied motion-tracking-expert 08-22; derived at Ch10
    `sec:cs-attitude`, applied at `sec:cs-batch` and at its ULISS boot-window run). A still window's
    heading information is REAL and it is the horizontal
    Earth rate, `\Omega\cos\varphi` ≈ 10.6 °/h at mid-latitude (Ch10 `eq:cs-gyrocompass`); what makes
    it unusable on the parts this book is about is that it sits UNDER a consumer gyro's own bias
    instability (`tab:imu-grades` 10–1000 °/h). **The same ratio explains the other half: unless the
    solver models Earth rate explicitly, nothing in a still window separates a constant ground rotation
    from a constant sensor offset, so the bias estimate ABSORBS the Earth rate.** One mechanism, both
    halves. **BINDING: never write that a still window contains "no heading information whatsoever" or
    "none at all" without a GRADE beside it** — the absolute form contradicts `eq:cs-gyrocompass` and
    survived four gates in the chapter that derives it.
  - **TWO Ch6 settle families, NEVER interchangeable** (canon CORRECTED by Maestro 2026-08-22 after
    CH6-R2 + Cody's S9 redefinition; Edith §11 MUST 1): the REAL ULISS pair in `06_coldstart.npz`
    (`06_ot_figures.py`) is `pos_sigma_settle_s` = 44.80 s (reported POSITION σ first held below
    3× `pos_sigma_steady_m` 1.13 m for a 60 s dwell; it re-rises above threshold 36 % of the later
    samples — a settle, not a permanence) and `heading_sigma_settle_s` = 121.2 s (reported HEADING σ
    first held below 3× `heading_sigma_steady_deg` 5.88°, i.e. ≈17.6° there; single digits only
    minutes later) — both settles of the filter's OWN REPORTED UNCERTAINTY, since ULISS carries no
    attitude truth. Position ERROR has NO transient (initialized AT the first fix; warm-span P50
    `pos_err_warm_p50_m` 5.76 m). The retired "2 s / 53 s" pair were a 1σ-crossing without dwell under
    the old key names `settle_s`/`settle_heading_s` — never restore. `cold_start_settle_s`
    (`06_tracker_benchmark.py:54`) is a SYNTHETIC exact-truth position-ERROR settle (<5 m with an
    agreeing covariance) from a 120°-wrong heading plus a 10/10 m offset. Quoting 121 s as an
    error-convergence time is the span/kind class: the real route shows confidence converging,
    only the synthetic arm shows whether it was earned.

## Dataset and licence policy

- **dataset picks + license policy (COMPACT — full text archive/shared-2026-07-27-compaction.md):**
  commercial-safe ONLY book-wide (Etalab/CC-BY/ODbL/MIT; NC/NC-SA excluded, user-confirmed).
  Pedestrian = ULISS (Fu 2023, DOI 10.57745/ZCBIIB, Etalab-2.0; IMU 200Hz + GNSS **NAV-PVT ~1 Hz**,
  native not decimated, ⚠ corrected 07-29 from "5Hz" — same error still in `loaders/uliss.py:5`'s
  docstring against its own :72, Cody's to fix; chapter prose was always right + foot truth);
  backups ~~SHL~~ (DOWNGRADED 2026-08-22, Sable: IEEE DataPort subscription-gated, LICENSE.txt 403 unauthenticated, terms UNVERIFIABLE → NOT commercial-safe-cleared, do not use), IEEE-DataPort 10.21227/tqps-3k28. Car = comma2k19 (MIT, gh-api-verified); backup NCLT
  (ODbL); UrbanNav NOT cleared (no license file). Drone = Blackbird (MIT; NO GNSS — see 2026-07-27
  correction above; control-input channels only). GVINS/Mid-Air CC-BY-NC = excluded, reference-only.
  Famous PDR sets (OxIOD/RIDI/RoNIN/IDOL) have NO GPS — never cite as our IMU+GPS source.


## Code and cache conventions (`book/code/`, package `nvmt`)

- Chapter scripts are `book/code/chNN/NN_name.py`, run directly, fixed seeds, and
  they import the shared `sim` package. `NVMT_FAST=1` selects a smoke-test arm
  whose caches carry a `_fast` filename suffix so they never overwrite the full
  result.
- Every computed result is written to a cache `book/figures/data/<name>.npz` whose
  filename is a LITERAL string in the source, never an f-string, beside a sidecar
  `<name>.prov.json`.
- Every cache MUST carry a textual `span` naming the population it was computed
  over. A duration is not a span. This is enforced in code by
  `sim.cache.require_span`, which refuses to write without one.
- Every number that prose or a caption will print must exist in the cache as an
  AUTHORITATIVE SCALAR at full precision. Nothing downstream may re-derive a
  printed number from a decimated plotting series.
- The sidecar carries `how_to_read`, `definitions` for any metric with more than
  one defensible definition, `sources`, `kind` (real / synthetic / mixed), the seed
  and the git commit.
- One evaluator per metric: if two scripts report the same quantity they call the
  same function. Two copies of a scoring rule always diverge.
- Never report a bare mean of a heavy-tailed quantity, and never publish a verdict
  without the quantity that sizes it.


## How to answer

- Use the macros above. Never hand-roll a symbol: no bare `\mathbf`, `\bm`,
  `\hat`, `\top` in book LaTeX, ever.
- Use this project's unit conventions and this project's term definitions, even
  when another convention is more common in the wider literature.
- Obey the output format the question asks for, exactly, and emit nothing else.
- If the question asks for a judgement this canon has already settled, give the
  project's answer and say which rule it comes from.
