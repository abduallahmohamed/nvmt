# 1.2 Reference Frames and Sign Conventions

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 7 to 9.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/reference-frames-and-sign-conventions/>

> **Key Idea**
>
> A reading means nothing until you name its axes. The book fixes two right-handed frames once and for all: North, East, Down for the world, and Forward, Right, Down for the device. A rotation links the two.

A sensor reading is a list of numbers on a set of axes, and the numbers mean nothing until you say what those axes are and which way they point. The same still device can report $+9.81$ or $-9.81$ on its vertical channel depending only on which way you decided “up” is. Before we read a single accelerometer number, we fix that decision once, for the whole book, and never move it.

Two frames carry everything that follows. The first is the *navigation frame*, fixed to the Earth under your feet. It is the frame your answer lives in: where am I, and which way am I heading. The second is the *body frame*, glued to the device. It is the frame every raw IMU number is born in. An accelerometer does not know north; it knows only its own three axes, etched into the silicon. The whole job of an inertial system is to carry a measurement born in the body frame into a statement about position and heading in the navigation frame. To do that you must pin down both frames precisely, so we start there.

**The navigation frame: North, East, Down.** Over the span of a walk or a drive, treat the Earth as locally flat and lay a *local tangent plane* at your start point. Its three axes point along the compass directions: North, East, and straight Down, into the ground along the local gravity direction. This is the North-East-Down (*NED*) frame, which we label $\mathrm{n}$ (fig. 1.1). It is right-handed: North crossed into East gives Down. The payoff of putting Down third and positive is that gravity takes the tidy form $\boldsymbol{g}^{\mathrm{n}}=(0,\,0,\,+g)$ with $g\approx 9.81\,\mathrm{m/s^2}$, purely along the third axis and nowhere else. Every position and heading result in this book is expressed in this frame [110].

![NED navigation frame on a local tangent plane (N, E, D axes, gravity along +D)](../img/01_ned_frame.svg)

**Figure 1.1.** The navigation frame is a local North-East-Down (NED) tangent plane pinned at the start point. It is right-handed (North crossed into East gives Down), and gravity points purely along $+$Down, so $\boldsymbol{g}^{\mathrm{n}}=(0,0,+g)$. Every position and heading in this book is reported in this frame. Source: `book/figures/01_ned_frame.py`.

**ENU, and why we commit to one.** There is a second popular convention, *ENU* (East, North, Up), used by many robotics stacks and by phone orientation APIs. NED and ENU describe the same physical world; they differ only in the order and sign of the axes. That sounds harmless and is not. A heading angle, a gyro sign, or the sign of gravity silently flips when the two are mixed, and the bug hides until a turn goes the wrong way or a filter diverges for no visible reason. This book uses NED everywhere. When you port code from an ENU stack, convert at the boundary and never let the two conventions meet inside your state.

> **Field Note: NED or ENU: pick one and label it**
>
> Mixing frame conventions is a classic silent bug: between NED (this book, aerospace) and ENU (robotics middleware, phone sensor APIs), gravity, heading sign, and the sense of a rotation all flip. Label every vector and rotation with its frame, convert once at each software boundary, and never carry a number whose frame you cannot name.

**The right-hand rule.** Both of this book’s frames are *right-handed*: the navigation frame just fixed, and the body frame coming next. It is worth being explicit about what that buys. Point the right hand’s fingers along the first axis, curl them toward the second, and the thumb points along the third: for NED, fingers North, curl to East, thumb Down. The same hand fixes the sign of every rotation. A *positive* rotation about an axis is the one your right-hand fingers curl through when the thumb points along that axis. This is not decoration. It is the convention that decides whether a gyroscope reports $+90^\circ/\mathrm{s}$ or $-90^\circ/\mathrm{s}$ when the device yaws left, and it must match the frame handedness or the signs will not compose.

**The body frame: forward, right, down.** Glue a second right-handed frame to the device itself: $x$ out the front (forward), $y$ out the right side, and $z$ through the bottom (down). This is the Forward-Right-Down (*FRD*) body frame, labelled $\mathrm{b}$ (fig. 1.2). The sensor’s datasheet axes, the $x$, $y$, $z$ printed on the chip, attach rigidly to this frame (fig. 1.3); mounting the part is partly the act of deciding how those printed axes line up with forward, right, and down. When the device lies flat and level with its front pointing North, the body frame coincides with the navigation frame and the rotation between them is the identity. In any other pose the two are related by a rotation, the direction-cosine matrix $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$, that maps a body-frame vector into the navigation frame,

$$
\boldsymbol{v}^{\mathrm{n}} = \boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\,\boldsymbol{v}^{\mathrm{b}}. \tag{1.1}
$$

Finding and tracking $\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}$ from the sensors is the attitude problem, and it is the subject of chapter 4. Here we only fix the convention in eq. (1.1) so that the sign of every reading is unambiguous from now on.

![FRD body frame (x forward, y right, z down) plus a right-hand-rule inset](../img/01_body_frame.svg)

**Figure 1.2.** The body frame is glued to the device as Forward-Right-Down (FRD): $x$ forward, $y$ right, $z$ down. It is right-handed, and the right-hand rule (fingers curl $x\!\to\!y$, thumb along $z$) fixes the sign of a positive rotation about each axis. Source: `book/figures/01_body_frame.py`.

![Datasheet x/y/z axes printed on an IMU package becoming the body axes once mounted](../img/01_sensor_axes.svg)

**Figure 1.3.** The $x$, $y$, $z$ axes printed on an IMU package attach rigidly to the device when it is mounted, becoming the body frame. Choosing how the chip’s printed axes line up with forward, right, and down is part of mounting the part. Source: `book/figures/01_sensor_axes.py`.

> **Definition: Navigation frame and body frame**
>
> The *navigation frame* $\mathrm{n}$ is the Earth-fixed frame your result lives in: here NED (North-East-Down), a right-handed local tangent plane with gravity $\boldsymbol{g}^{\mathrm{n}}=(0,0,+g)$. The *body frame* $\mathrm{b}$ is glued to the device: here FRD (Forward-Right-Down), right-handed, carrying the sensor’s printed axes. A body vector maps to the navigation frame through the direction-cosine matrix, $\boldsymbol{v}^{\mathrm{n}}=\boldsymbol{C}_{\mathrm{b}}^{\mathrm{n}}\,\boldsymbol{v}^{\mathrm{b}}$. Every sign in the book follows these two choices.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Reference Frames and Sign Conventions", Section 1.2 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/reference-frames-and-sign-conventions/

```bibtex
@incollection{mohamed2026nvmt-1-2-reference-frames-and-sign-conventions,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Reference Frames and Sign Conventions}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {7--9},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/reference-frames-and-sign-conventions/}
}
```

## For AI agents

- What this is: Section 1.2 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/reference-frames-and-sign-conventions/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/reference-frames-and-sign-conventions/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
