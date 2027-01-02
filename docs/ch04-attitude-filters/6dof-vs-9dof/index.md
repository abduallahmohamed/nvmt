# 4.3 6DOF vs 9DOF: What the Magnetometer Buys and Costs

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 4, Attitude Filters. Printed page 156.  
Web page: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/6dof-vs-9dof/>

> **Key Idea**
>
> Without a magnetometer, nothing tells the filter which way is north, so heading drifts while tilt stays sound. The magnetometer stops that drift but is often wrong indoors. The best systems use it when the field is clean and ignore it when it is not.

Every filter above runs in one of two configurations, and choosing between them is the first real design decision. A *6DOF* filter fuses the gyroscope and accelerometer only, three axes each. A *9DOF* filter adds the three-axis magnetometer. The difference is exactly one degree of freedom of the orientation, and which one.

The argument is one of observability. Gravity gives the accelerometer an absolute vertical reference, which pins roll and pitch: tilt the device and the gravity direction moves in the body frame, so the filter can always recover it. But rotating about the vertical axis leaves gravity unchanged, so the accelerometer sees nothing when you yaw. In a 6DOF filter, heading is *unobservable* [110]. Nothing bounds it, and it drifts with the gyroscope exactly as section 1.5 described, roll and pitch rock-steady while heading slowly walks away. Adding the magnetometer closes that gap. Its horizontal component points at magnetic north (section 1.6.3, where heading lives in $B_\mathrm{H} = F\cos I$), which observes the one degree of freedom gravity left free, so a 9DOF filter’s heading is bounded.

That is what the magnetometer buys: absolute heading, no yaw drift, and fig. 4.3 is that difference on a real trial. What it costs is exposure. The magnetometer is the one reference that is routinely wrong indoors (section 1.6.6), so a 9DOF filter is only as trustworthy as the field it is standing in. The practitioner’s rule follows directly: use the magnetometer for heading where the field is trustworthy, and gate it out where it is not, coasting on the gyroscope through the disturbance. Building that gate is section 4.6. The choice is therefore not 6DOF-versus-9DOF once and for all; the best systems are 9DOF when the field is clean and fall back to 6DOF behavior, heading held by the gyroscope, exactly when a disturbance makes the magnetometer a liability.

![Heading error over time on a real trial: the 6DOF (gyro plus accelerometer) estimate drifts without bound while the 9DOF estimate, with the magnetometer, stays bounded against optical ground truth](../img/03_6dof_9dof.svg)

**Figure 4.3.** What the magnetometer buys. On a real combined rotation-and-translation trial against optical ground truth, the 6DOF filter’s roll and pitch stay accurate but its heading drifts without bound, while the 9DOF filter’s heading is held bounded by the magnetometer. The magnetometer is what stops heading from walking away, which is also why a disturbance to it (section 4.6) is so damaging. Real BROAD data [172]; heading error against OptiTrack truth. Source: `book/figures/03_6dof_9dof.py`.

## References

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[172] Daniel Laidig, Marco Caruso, Andrea Cereatti, and Thomas Seel. BROAD—a benchmark for robust inertial orientation estimation. *Data*, 6(7):72, 2021. doi: [10.3390/data6070072](https://doi.org/10.3390/data6070072).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "6DOF vs 9DOF: What the Magnetometer Buys and Costs", Section 4.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch04-attitude-filters/6dof-vs-9dof/

```bibtex
@incollection{mohamed2026nvmt-4-3-6dof-vs-9dof,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{6DOF vs 9DOF: What the Magnetometer Buys and Costs}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {4},
  pages     = {156},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch04-attitude-filters/6dof-vs-9dof/}
}
```

## For AI agents

- What this is: Section 4.3 of Chapter 4, Attitude Filters, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch04-attitude-filters/6dof-vs-9dof/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch04-attitude-filters/6dof-vs-9dof/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/03_attitude_pipeline.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_pipeline.py), [book/code/03_attitude_benchmark.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/03_attitude_benchmark.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
