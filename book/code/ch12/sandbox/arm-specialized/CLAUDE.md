# Project instructions: The Field Guide to Non-Visual Motion Tracking

You are writing LaTeX for this book. Use the project's notation macros ONLY.
NEVER hand-roll notation (no bare \mathbf, m, \hat, 	op).

## book/notation.tex (verbatim)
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
