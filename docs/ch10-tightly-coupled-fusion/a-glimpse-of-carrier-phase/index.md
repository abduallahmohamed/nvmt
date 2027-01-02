# 10.8 A Glimpse of Carrier Phase

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 10, Tightly-Coupled Fusion: One Filter, All the States. Printed pages 434 to 435.  
Web page: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/a-glimpse-of-carrier-phase/>

> **Key Idea**
>
> Carrier phase is far more precise than code but ambiguous by whole cycles. Between code fusion and full ambiguity resolution sit two usable rungs, carrier smoothing and time-differenced carrier phase. Both are fragile to any loss of lock.

Everything this chapter has fused so far is a code measurement, and code measurements are coarse. The ranging code is a pattern the receiver aligns in time. How precisely it can be aligned is set by how sharp the pattern is (section 5.3). The carrier underneath it oscillates far faster, so a receiver that tracks the carrier’s phase can measure a change in range with enormously more precision than the code allows. Carrier-phase positioning is built on that precision. It is why the survey-grade and real-time kinematic techniques section 5.4 positioned reach centimeters where this chapter’s fusion reaches meters.

There is a catch. A carrier-phase measurement tells you the fractional part of a cycle plus however many whole cycles have elapsed since lock. It does not tell you how many whole wavelengths lie between the antenna and the satellite. That unknown integer, one per satellite, is the ambiguity. Resolving ambiguities correctly is what separates centimeter positioning from meter positioning. It is a genuinely hard estimation problem in its own right, and this book does not develop it.

But the choice is not binary. Between the code fusion this chapter built and full ambiguity resolution there are two intermediate rungs, and both are reachable without any integer machinery at all. Table 10.5 sets the four rungs out together, with what each one buys, what it costs, and what it needs the receiver to hand you. The two paragraphs below take the middle two in turn.

The first is carrier smoothing. The carrier is precise but ambiguous; the code is coarse but unambiguous. Because the ambiguity is constant while lock holds, the *change* in carrier phase is an excellent measurement of the *change* in range. So a filter can use the carrier to smooth the noise out of the code without ever learning the integer. This is old, cheap, and widely implemented.

The second is more directly useful to a filter, and most readers will not have met it. Difference a satellite’s carrier phase against its own value one epoch earlier and the ambiguity, being constant, cancels exactly. What survives is a very precise measurement of how much the range changed over that interval. That is a very precise measurement of velocity along that line of sight. Time-differenced carrier phase reaches roughly millimeters per second where the Doppler measurement of section 10.2 reaches centimeters per second [89].

The price is availability and fragility. The observable needs the same satellite tracked continuously across both epochs, so any loss of lock destroys it. An undetected cycle slip, a jump in the whole-cycle count, corrupts it silently. So a slip detector is a hard requirement of the technique rather than a refinement.

**Table 10.5.** The precision ladder above code-only fusion. The two middle rungs need no integer ambiguity resolution, so you can use them even though this chapter does not build ambiguity resolution. Real-time kinematic positioning is named here and developed nowhere in this book.

| **Rung** | **What it buys** | **What it costs** | **What the receiver must give you** |
| --- | --- | --- | --- |
| Code pseudorange | The fusion of section 10.2; meter-level ranging | Nothing beyond raw access | Pseudorange |
| Carrier-smoothed code | Much of the carrier’s precision applied to the code, no integer solved | Fails quietly through a cycle slip | Pseudorange and carrier phase |
| Time-differenced carrier phase | Velocity along each line of sight, roughly millimeters per second against the Doppler measurement’s centimeters | Needs continuous lock across both epochs and a slip detector; lower availability than Doppler | Carrier phase, continuously |
| Resolved ambiguities (real-time kinematic) | Centimeter positioning | A hard estimation problem, plus a correction stream and a short baseline | Carrier phase, plus corrections (section 5.4) |

Two practical notes remain. First, carrier-phase availability varies by device. Whether the middle rungs are reachable at all is a question to settle about your specific hardware rather than to assume either way (section 10.9). Second, carrier tracking depends on continuity, which makes it unusually sensitive to anything that interrupts the receiver. On a handset this is a real problem. Section 5.6.8 described a warm phone falling into duty cycling. Duty cycling is reported to produce cycle slips between consecutive measurements, and that alone is enough to severely limit the precise carrier-phase techniques [102]. That is the specific reason the cheap carrier rung is hard on exactly the platform that would most benefit from it. The technique assumes that the ambiguity is constant between two consecutive epochs, so it cannot survive a receiver that keeps stopping and restarting.

## References

[89] Pierluigi Freda, Antonio Angrisano, Salvatore Gaglione, and Salvatore Troisi. Time-differenced carrier phases technique for precise GNSS velocity estimation. *GPS Solutions*, 19(2):335–341, 2015. doi: [10.1007/s10291-014-0425-1](https://doi.org/10.1007/s10291-014-0425-1).

[102] GNSS Raw Measurements Task Force. Using GNSS raw measurements on Android devices: Towards better location performance in mass market applications. White paper, European GNSS Agency (GSA), Luxembourg, 2017. Publications Office of the European Union. ISBN 978-92-9206-033-6, catalogue number TS-07-17-174-EN-N. <https://doi.org/10.2878/449581>

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "A Glimpse of Carrier Phase", Section 10.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/a-glimpse-of-carrier-phase/

```bibtex
@incollection{mohamed2026nvmt-10-8-a-glimpse-of-carrier-phase,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{A Glimpse of Carrier Phase}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {10},
  pages     = {434--435},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/a-glimpse-of-carrier-phase/}
}
```

## For AI agents

- What this is: Section 10.8 of Chapter 10, Tightly-Coupled Fusion: One Filter, All the States, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/a-glimpse-of-carrier-phase/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch10-tightly-coupled-fusion/a-glimpse-of-carrier-phase/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/tight.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/tight.py), [book/code/sim/smoother.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/smoother.py), [book/code/09_methods.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09_methods.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
