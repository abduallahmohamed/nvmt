# 9.1 Three Things Called Prediction, and Why You Want the Third

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 9, Motion Prediction. Printed pages 351 to 352.  
Web page: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/three-things-called-prediction/>

> **Key Idea**
>
> One word names three jobs: stepping a filter forward, reporting a finished stretch of motion, and forecasting a future no data has seen. This chapter is about the third, and about who needs a forecast and by when.

Which of the things called prediction does this chapter mean, and who needs one? Three different objects in this book carry the name, and two of them have already appeared. Figure 9.1 draws them as three intervals on one trajectory, and the box names them.

![Three questions, three intervals, one word. The increment reports the displacement over a closed past window that the data already covers. The shading marks everything later than the present. Both the propagation step and the forecast lie in it.](../img/09p_taxonomy.svg)

**Figure 9.1.** Three questions, three intervals, one word. The increment reports the displacement over a closed past window that the data already covers. The shading marks everything later than the present. Both the propagation step and the forecast lie in it. A measurement corrects the propagation almost at once, while nothing corrects the forecast until its horizon has passed. Schematic, not measured data. Source: `book/figures/09p_taxonomy.py`.

> **Definition: Propagation, retrodiction, forecasting**
>
> All three advance a motion model in time. They differ in *which interval* they describe and in *what data has seen that interval*. **Propagation** advances the state one filter step under an assumed dynamics, to be corrected immediately. **Retrodiction** reports a quantity over an interval already finished and observed; this book calls its output an *increment*. **Forecasting** reports a trajectory over a horizon from the present into a future no data has covered; this book calls it a *forecast* or *prediction*.

Propagation is the predict half of the filter recursion in section 4.2.1, and its interval is one sampling period long. Retrodiction is what the learned motion model of section 8.1 does: it reads a window of inertial samples and reports the displacement *during that window*. Forecasting is this chapter’s subject. Nothing observes its interval, so an honest uncertainty must grow with how far ahead the question reaches.

A forecast is not a new kind of model. It is a motion model asked about a time that has not happened, so this chapter inherits the catalogue of chapter 7. The new work is to decide what the answer is worth, and how to let it into a filter safely.

Four consumers want a forecast, each with its own deadline:

- **Covering a measurement gap.** The satellite fixes stop and the filter coasts. A forecast may give it something better to rely on. The deadline is the length of the gap, unknown when it begins.
- **Gating and association.** A gate is a prediction with a covariance around it, and its centre decides what is accepted (section 6.7). The deadline is the next measurement.
- **Saving power.** If the next second is confidently uneventful, work can be skipped and a receiver can stay off longer.
- **Warning or acting.** Examples are a collision warning, a haptic cue and a motor. The deadline is the actuator’s and usually the tightest of the four.

> **Pitfall**
>
> Extrapolating a delayed measurement to *now* looks like a short forecast and is not one. It is a timing problem, and chapter 11 owns it.

All four need the forecast in a usable form. The next section says what that means.

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Three Things Called Prediction, and Why You Want the Third", Section 9.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch09-motion-prediction/three-things-called-prediction/

```bibtex
@incollection{mohamed2026nvmt-9-1-three-things-called-prediction,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Three Things Called Prediction, and Why You Want the Third}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {9},
  pages     = {351--352},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch09-motion-prediction/three-things-called-prediction/}
}
```

## For AI agents

- What this is: Section 9.1 of Chapter 9, Motion Prediction, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch09-motion-prediction/three-things-called-prediction/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch09-motion-prediction/three-things-called-prediction/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_system_outage.py), [book/code/tests/test_09p_system_outage.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/tests/test_09p_system_outage.py), [book/code/prediction](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/prediction), [book/code/09p_case_study.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/09p_case_study.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
