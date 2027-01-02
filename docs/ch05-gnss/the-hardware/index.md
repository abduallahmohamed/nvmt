# 5.3 The Hardware: Frequencies and Antennas

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed page 189.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/the-hardware/>

> **Key Idea**
>
> Hardware sets the error floor before the environment adds to it. A second civil frequency cancels the ionosphere and resists multipath; the antenna, and where it sits, matters as much as the receiver behind it.

The pseudorange model of eq. (5.1) left the error term $\varepsilon_k$ as a lump. The hardware is what sets how big that lump starts out, before any environment makes it worse. Two hardware choices dominate the signal a receiver has to work with: how many frequencies it listens on, and what antenna feeds it.

## 5.3.1 One frequency or two

The ionosphere is the largest error a receiver can remove on its own, and it is removable because it is dispersive: the delay it adds depends on the signal’s frequency, scaling as $1/f^2$. A receiver that measures the same satellite on two well-separated frequencies can combine the two into a signal with the ionospheric delay almost entirely cancelled, the ionosphere-free combination. A single-frequency receiver cannot do this. It can only subtract a broadcast model that removes roughly half the delay on a good day.[219]

The two civil frequencies in wide use are L1 at 1575.42 MHz and L5 at 1176.45 MHz, and their separation of nearly 400 MHz is what makes the ionosphere-free combination effective. L5 helps a second way, against multipath: its ranging code runs about ten times faster than the legacy L1 civil code, which sharpens the correlation the receiver uses to measure time and makes a delayed reflection harder to confuse with the direct signal.[219] The effect is measurable: in a controlled test against low-elevation obstacles, the multipath on L1 fell from about 3.4 m RMS to 1.4 m on L5, and combining the two frequencies cut the 95th-percentile horizontal error of a differential fix from 8.6 m to 2.7 m.[361]

Dual-frequency therefore buys three things: it removes the ionospheric error instead of modeling it, it resists multipath, and it recovers a fix faster after an outage. The costs are a pricier receiver and antenna, more power, and the fact that not every satellite broadcasts a second civil signal yet, so the benefit grows with the number of dual-frequency satellites in view. Table 5.2 summarizes the trade.

**Table 5.2.** Single- versus dual-frequency civil GNSS, at the signal level. The dual-frequency column assumes enough L5-capable satellites are in view to form the combination.

|  | Single-frequency (L1) | Dual-frequency (L1 + L5) |
| --- | --- | --- |
| Ionospheric delay | Modeled, about half removed | Cancelled by combination |
| Multipath | Full | Often lower on L5, not cancelled |
| Reacquisition | Slower after an outage | Faster |
| Cost and power | Lower | Higher |

## 5.3.2 The antenna is half the receiver

GNSS signals arrive right-hand circularly polarized. How well an antenna captures that polarization, and how well it rejects reflections, is as decisive as the receiver behind it. Four antenna styles span most of the range. A patch (microstrip) antenna is compact and low-profile and rides on a ground plane; it is the workhorse for vehicles and embedded modules. A helical antenna trades size for better gain toward the horizon, where low-elevation satellites live. A choke-ring or geodetic antenna is survey-grade, built to reject signals bouncing up off the ground and to hold a phase center stable to the millimeter. And then there is the phone, which cannot fit a proper circularly-polarized element, so it uses a small linearly-polarized antenna that mismatches the circular signal and gives up around 3 dB before anything else happens.[153] That polarization loss is one physical reason phone GNSS starts a step behind a dedicated receiver.

> **Field Note: The antenna is half your GNSS quality**
>
> Before you reach for a better receiver or a real-time kinematic subscription, look at the antenna and where it sits. It needs a clear sky view and, for a patch, a ground plane under it (a metal roof or a dedicated disc), which improves the pattern and shields against reflections from below. An antenna behind a windshield pillar, or with no ground plane, throws away quality no downstream filtering recovers.

## References

[153] Elliott D. Kaplan and Christopher J. Hegarty, editors. *Understanding GPS/GNSS: Principles and Applications*. Artech House, Boston, MA, 3rd edition, 2017. ISBN 978-1-63081-058-0.

[219] Pratap Misra and Per Enge. *Global Positioning System: Signals, Measurements, and Performance*. Ganga-Jamuna Press, Lincoln, MA, revised 2nd edition, 2011. ISBN 978-0-9709544-2-8.

[361] Jeonghyeon Yun, Cheolsoon Lim, and Byungwoon Park. Inherent limitations of smartphone GNSS positioning and effective methods to increase the accuracy utilizing dual-frequency measurements. *Sensors*, 22(24):9879, 2022. doi: [10.3390/s22249879](https://doi.org/10.3390/s22249879).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Hardware: Frequencies and Antennas", Section 5.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/the-hardware/

```bibtex
@incollection{mohamed2026nvmt-5-3-the-hardware,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Hardware: Frequencies and Antennas}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {189},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/the-hardware/}
}
```

## For AI agents

- What this is: Section 5.3 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/the-hardware/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/the-hardware/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
