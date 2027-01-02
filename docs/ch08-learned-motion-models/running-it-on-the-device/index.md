# 8.3 Running It on the Device

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 8, Learned Motion Models. Printed pages 298 to 300.  
Web page: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/running-it-on-the-device/>

> **Key Idea**
>
> On a device the question is whether the model fits and what it costs in energy, not how fast it runs. The weights usually fit; the activation working set is what fails. A lower input rate is a power decision before an accuracy one.

The first question about a learned motion model on a device is not how fast it runs. It is whether the model fits in memory, and whether it fits inside a power budget the rest of the product has already spent. Those are two different constraints on two different resources, and they fail in two different ways. Section 4.9 established how this book costs an estimator. The method carries over unchanged, and this section covers the part that is specific to a learned model.

**The budget that binds is energy per increment, not throughput.** A motion model does not need to run at the inertial rate. It needs to emit one increment per window, and the filter consumes those increments as a multi-rate measurement stream, as it consumes satellite fixes (section 4.8). So the model’s cost does not depend directly on the sensor’s rate.

The arithmetic is worth doing once. A model on a one-second window at twenty hertz sees twenty samples per channel. Run with a half-second stride, it performs two inferences per second. A model on a one-second window at two hundred hertz sees ten times as many samples. Run with a tenth-second stride, it performs five times as many inferences. Ten times the work per inference and five times the inferences is fifty times the energy, for a target whose useful content sits below a few hertz either way. This is arithmetic, not a measurement. It is why the input-rate argument of section 8.1 is a power decision before it is an accuracy one. Here power and accuracy point the same way, which is rare, so take advantage of it.

**The weights fit; the activations do not.** The parameter count is the number that gets quoted. The peak activation working set, the most scratch memory the network needs at any one instant, is the number that decides whether the model runs. Three quantities have to fit, in different memories. The weights are read-only and live in flash, at one byte per parameter once quantized. The activations are the network’s intermediate values. They are read-write scratch and live in static random-access memory (SRAM). What matters is not their total but the largest amount that has to be live at once, which for a feed-forward stack is roughly the input plus the output of the widest layer. The inference runtime itself has a fixed cost, tens of kilobytes of flash before a single weight is stored.

The memory demand is badly distributed across the network. In a convolutional stack, resolution falls by a factor of four per stage while the channel count only doubles. So the earliest blocks can demand on the order of eight times the working set of everything after them [187, 188]. A model whose average layer fits comfortably can still fail to load because of its first two blocks. The good news is that the fix is local. You can shorten the input window, trim the first block’s channel count, or restructure the first stage to process the window in pieces. Each attacks the peak directly and leaves the rest of the model untouched, and the last is the strategy the patch-based inference work above formalizes.

A recurrent model makes the opposite tradeoff. Its persistent state is one hidden vector, so the peak working set is small and constant however long the sequence is. That is attractive on a part with a few kilobytes of SRAM. The price is serialization: consuming a window of $n$ samples takes $n$ sequential steps that cannot be fused or vectorized. The same MAC count therefore costs more wall-clock time, and more energy in loop overhead, than it does in a convolutional stack.

**The same arithmetic on this chapter’s own model.** Take the three widths of the case-study model. At sixteen, thirty-two, and sixty-four channels it holds about $11{,}000$, $43{,}000$, and $168{,}000$ parameters. It costs roughly $0.5$, $2.1$, and $8.3$ million multiply-accumulates per inference on a one-second window at fifty hertz. Those two quantities grow together, fifteen-fold from end to end, which is why the parameter count feels like a proxy for cost.

The quantity that decides whether the model runs grows much more slowly. The peak activation working set is $6.3$, $12.5$, and $25$ kilobytes at four bytes per value, a factor of four across a fifteen-fold range of model size. For this architecture the working set is set by the channel count times the window length and nothing else.

Two consequences follow. Shortening the input window cuts the working set proportionally while a model of the same width keeps its capacity, which is the cheapest fix available on a part that is short of memory. And on a small part, the comparison between these three models is not the interesting one. At one byte per weight after quantization the middle model occupies about $43$ kilobytes of flash, the same order as the inference runtime that has to sit beside it. Below a certain size, the model is no longer the main thing you are paying for.

**The other levers, costed rather than surveyed.** Quantization to eight-bit integers is nearly free for a classifier and needs one extra thought for a regressor. A classifier only needs the ordering of its outputs preserved. A displacement regressor’s output value *is* the answer, so the quantization step size on the output tensor limits the resolution of the prediction. Calibrate that output range on training data, not on a default. Check the standing-still case specifically, because there the true displacement is nearly zero and a coarse output step limits how still the model is able to predict. A quantization choice can therefore create the standing-still drift that section 8.6 treats as the single most diagnostic number.

One more constraint matters just as much: the target runtime supports a finite set of operators. An architecture using anything exotic either converts to a slow fallback path or fails to convert at all. It is cheaper to design within that constraint than to discover it after training.

**What has actually been fitted.** Published numbers exist for this exact problem on microcontroller-class hardware, and they are the right reference because they were measured on parts, not estimated from operation counts. A temporal convolutional inertial-odometry model has been fitted into tens to low hundreds of kilobytes of flash, with a peak working set from a few kilobytes to a few hundred. It runs on several widely available microcontrollers, at one to two orders of magnitude smaller than the full-size models it is compared against [276].

The accuracy cost is real and uneven. On the benchmarks that paper reports, the compressed model lands within roughly a factor of two of a full-size baseline on one of them, and the gap widens to several times on a harder one. Those are its published results on its own evaluation sets; nothing was measured here. The unevenness is the pattern of section 8.2 again: shrinking a model costs little where the motion is benign and a great deal where it is not. A compression result reported as a single aggregate is therefore as misleading as any other aggregate on this problem.

**Energy, honestly.** This section prints no joules-per-inference figure, on purpose. A credible number has to be measured on the target part with its actual runtime and its actual duty cycle, and the per-operation energy figures that circulate as rules of thumb did not survive a check against their sources. Borrow the methodology instead. The tiny-machine-learning benchmark suite specifies how to measure latency and energy per inference on microcontroller-class hardware in a way that is comparable across submissions [22]. Its workloads are keyword spotting and small-image classification, not inertial odometry, so use the method and measure your own model.

Some things can be said without measuring. Energy per inference tracks the MAC count and the memory traffic. The duty cycle is set by the increment rate, not by the model. On a wearable the always-on cost of streaming the inertial sensor at all is frequently the larger term, and when the sensor dominates the budget, a model that is ten times cheaper saves almost nothing.

> **Field Note: Quote the parameter count, ship on the working set**
>
> The parameter count is in every abstract and decides almost nothing. Ask for the peak activation working set, the flash footprint including the runtime, and the achievable increment rate on the actual part. A model with fewer parameters can still fail to fit where a rival runs, purely from the shape of its first two blocks.

Where the model runs is a separate question, and it belongs to the system, not the model. Many platforms carry both a low-power always-on processor and a higher-power application processor. The choice of which one hosts the motion model interacts with the whole fusion architecture: what the interfaces cost, what has to stay awake, and how much of the estimator has to move with the model. Section 10.1 takes up that argument, where the deployment split across processors is one of the reasons loose coupling survives in products. This chapter costs the model and stops there.

## References

[22] Colby Banbury, Vijay Janapa Reddi, Peter Torelli, Jeremy Holleman, Nat Jeffries, Csaba Kiraly, et al. MLPerf Tiny benchmark. In *Advances in Neural Information Processing Systems (NeurIPS), Datasets and Benchmarks Track*, 2021. Preprint [arXiv:2106.07597](https://arxiv.org/abs/2106.07597).

[187] Ji Lin, Wei-Ming Chen, Yujun Lin, John Cohn, Chuang Gan, and Song Han. MCUNet: Tiny deep learning on IoT devices. In *Advances in Neural Information Processing Systems (NeurIPS)*, volume 33, 2020. Preprint [arXiv:2007.10319](https://arxiv.org/abs/2007.10319).

[188] Ji Lin, Wei-Ming Chen, Han Cai, Chuang Gan, and Song Han. MCUNetV2: Memory-efficient patch-based inference for tiny deep learning. In *Advances in Neural Information Processing Systems (NeurIPS)*, volume 34, 2021. Preprint [arXiv:2110.15352](https://arxiv.org/abs/2110.15352).

[276] Swapnil Sayan Saha, Sandeep Singh Sandha, Luis Antonio Garcia, and Mani Srivastava. TinyOdom: Hardware-aware efficient neural inertial navigation. *Proceedings of the ACM on Interactive, Mobile, Wearable and Ubiquitous Technologies*, 6(2):1–32, 2022. doi: [10.1145/3534594](https://doi.org/10.1145/3534594). Article 71.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Running It on the Device", Section 8.3 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/running-it-on-the-device/

```bibtex
@incollection{mohamed2026nvmt-8-3-running-it-on-the-device,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Running It on the Device}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {8},
  pages     = {298--300},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/running-it-on-the-device/}
}
```

## For AI agents

- What this is: Section 8.3 of Chapter 8, Learned Motion Models, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/running-it-on-the-device/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch08-learned-motion-models/running-it-on-the-device/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/07_learned_model.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/07_learned_model.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
