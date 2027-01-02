# Chapter 3. Conditioning the Signal

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 112 to 139.  
Web page: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/>

How to find and repair spikes, vibration, clipping and other damage in inertial signals before a filter sees them, and how to flag what cannot be repaired. Tested on real recordings with taps and vibration.

[PDF, 28 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch03-conditioning-the-signal.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code) | [All chapters](../#chapters) | [Paperback](../#buy)

Calibration removes the errors the sensor was born with. The attitude filter of the next chapter will trust the calibrated signal and turn it into a state estimate. Both steps assume something the field rarely delivers: a clean signal. A phone gets tapped, pocketed, and dropped. An automotive unit rides an engine and a rough road. A wearable is clamped, re-seated, and flexed on a moving body. By the time a sample reaches your calibration and your filter, it may already carry a spike from a knock, a hum from a motor, a flat top from a saturated axis, or a step from a chassis under stress.

This chapter is the recovery layer that sits between the raw sensor and everything downstream. Its job is narrow and practical: work out what corrupted the signal, recover what is recoverable, and be honest about what is gone. That last clause is the whole discipline. Some corruption is separable from the motion in time or in frequency, and you can strip it out with the right filter. Some corruption has been folded, rectified, or railed before the sample ever landed in memory, and no amount of downstream cleverness will bring it back. A conditioning stage that pretends otherwise does not save you. It launders destroyed information into a confident wrong number and hands it to a filter that has no way to know it was lied to.

We organize the chapter around that split. Section 3.1 places conditioning next to calibration and filtering and draws the map. The next sections take the disturbances one class at a time: impulsive taps (section 3.2) and continuous vibration (section 3.3), the two you meet most. Then section 3.4 states the recoverable-versus-destroyed line plainly, because the two sections that follow live on the wrong side of it as often as the right: saturation and clipping (section 3.5) and mechanical stress on the device (section 3.6). Section 3.7 ties the detectors together into one policy for operating after a disturbance, when you no longer trust either the signal or your calibration. Section 3.8 runs impulse repair and the notch on real corrupted recordings. The chapter ships a conditioning module in the book’s code package that the outdoor tracker of chapter 6 consumes as its front end.

## Sections

- [3.1 Why a Clean Signal Is a Field Fiction](why-a-clean-signal-is-a-field-fiction/index.md), p. 113
- [3.2 Transient Disturbances: Taps, Knocks, and Impacts](transient-disturbances/index.md), p. 114
- [3.3 Continuous Vibration: Motors, HVAC, and the Road](continuous-vibration/index.md), p. 119
- [3.4 The Limits of Recovery: What Filtering Cannot Undo](the-limits-of-recovery/index.md), p. 122
- [3.5 Saturation and Clipping: Detection and Partial Reconstruction](saturation-and-clipping/index.md), p. 126
- [3.6 Mechanical Stress and Strain: When the Mount Corrupts the Sensor](mechanical-stress-and-strain/index.md), p. 131
- [3.7 Recovering from an Unknown State](recovering-from-an-unknown-state/index.md), p. 133
- [3.8 Case Study: What Conditioning Buys on Real Data](case-study/index.md), p. 135
- [3.9 Takeaways](takeaways/index.md), p. 138

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Conditioning the Signal", Chapter 3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/

```bibtex
@incollection{mohamed2026nvmt-conditioning-the-signal,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Conditioning the Signal}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {3},
  pages     = {112--139},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/}
}
```

## For AI agents

- What this is: The opening page of Chapter 3, Conditioning the Signal, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch03-conditioning-the-signal/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
