# 11.10 Takeaways

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 11, Multirate Fusion and Delayed Measurements. Printed pages 473 to 474.  
Web page: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/takeaways/>

- Sampling rate, delivery latency and state output age are different quantities. Preserve acquisition and arrival timestamps and put them on a common clock.
- An innovation compares a measurement with a state at the same physical epoch. A current-time approximation needs a motion-dependent error budget; noise inflation does not remove a deterministic time shift.
- A multirate loop propagates to event epochs and uses each observation once. Interpolation and held samples do not create independent evidence.
- Rewind before the inserted event, then replay every intervening propagation and correction. Reconstruct covariance, linearizations and state-dependent decisions too. Preintegration reduces repeated motion computation while preserving its interval meaning.
- A historical clone can correct the present through the cross-covariance. Its epoch stays fixed while its estimate remains uncertain and correctable.
- A smoothing window keeps recent history editable. Covariance-form marginalization retains the correct sub-block; information-form marginalization uses a Schur complement. A current provisional estimate and a delayed finalized estimate are separate outputs.
- Size history from the intended age tail and bound replay work as well as memory. Dropped, duplicate, future and reset events need distinct recorded policies.
- Choose the method by accepted information, output age and resource budget. Compare algorithms with the same observations available at the same time.

The case study in section 11.9 keeps one walk fixed and varies delivery, while its separate Gaussian fixture makes the mean and covariance bookkeeping testable against an exact chronological calculation. The delivery schedule is injected; the recording is not evidence of a measured hardware-latency distribution. The 3 s real-data replay agrees with the available-now chronological reference throughout this run, yet on this walk it improves only the median route error against wrong-current; mean and tail errors are worse. A car moves far enough during the same delay for the difference to show, and there replay is better on all 22 drives tried. Keeping the timestamps correct and demonstrating a route-accuracy improvement are different claims. The experiment supports the former. For the latter, the faster the platform, the more correct timing is worth.

Correct temporal handling ensures that the filter uses evidence at the time it describes. It does not provide a good state before enough evidence has arrived. That is the cold-start problem of chapter 12. Once the system is operating, its age and rejection records become part of the production assessment in chapter 13.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Takeaways", Section 11.10 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/takeaways/

```bibtex
@incollection{mohamed2026nvmt-11-10-takeaways,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Takeaways}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {11},
  pages     = {473--474},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/takeaways/}
}
```

## For AI agents

- What this is: Section 11.10 of Chapter 11, Multirate Fusion and Delayed Measurements, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/takeaways/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch11-multirate-fusion-and-delayed-measurements/takeaways/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/timing](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/timing), [book/code/tests/test_timing.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_timing.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
