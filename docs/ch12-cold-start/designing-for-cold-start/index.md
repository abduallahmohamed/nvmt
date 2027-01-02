# 12.9 Designing for Cold Start

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 12, Cold Start: The Art of the First Estimate. Printed pages 517 to 518.  
Web page: <https://abduallahmohamed.com/nvmt/ch12-cold-start/designing-for-cold-start/>

> **Key Idea**
>
> How long a product may take to start is a product decision; spend it deliberately. Declare the tier you have plus a heading flag, degrade honestly rather than confidently, and budget both the always-on services and the boot-time compute peak.

Every method in this chapter costs time, and how much time is available is not an estimation decision. It is a product decision, usually taken before an estimation engineer is in the room: how long a user will watch a loading screen, how long a vehicle’s driver-assistance function may stay unavailable after the ignition, how long a wearable may take to answer after a wrist raise. The engineer’s job is to find out what that number actually is and then to spend it deliberately. This is what makes the boot window of section 12.4 an asset rather than a cost, because those seconds are being spent whether or not anything useful happens in them. It also sets the boundary of the chapter’s advice. A product with twenty seconds of boot can afford a batch solve over everything its sensors saw. A product that must answer in a fraction of a second cannot, and for that product every method in this chapter reduces to what was persisted before the last shutdown and what an external prior can deliver in one round trip.

Then declare the tier you have. The interface between a positioning stack and the rest of a system is four things, not one: the estimate, its covariance, the named tier being claimed (section 12.2), and a flag saying whether heading is absolute or merely relative. The last two carry more information for a consumer than another decimal place on the first, because they change what the consumer is permitted to do. A map view can render a coarse position honestly, as an area rather than a dot and with no direction arrow at all, but only if something tells it that the position is coarse; it cannot infer that from a pair of coordinates. This is the same pattern as the health flag of section 3.7 and it deliberately reuses that vocabulary rather than inventing a second one. A flag that no consumer reads is documentation, so the contract is only real when something downstream changes behaviour on it.

Degrading honestly is a design skill and it is undervalued. A system at city tier while it waits for street tier has plenty it can do: show the map at the zoom the tier supports, keep the search results that only need a neighbourhood, hold back the turn instruction rather than the whole screen, and say it is still locating rather than point an arrow in a direction nobody has estimated. The rule underneath all of those is the chapter’s thesis in product form. A confident wrong answer costs more than an honest coarse one, because a user acts on the first and merely waits through the second.

Some of the cost of a good cold start is paid in the previous session. The online calibrators (section 2.3.1, section 2.2.12), the cached assistance (section 12.5.1) and the persisted state (section 12.6) all run or occupy storage continuously in order to save seconds occasionally. That is a real trade and it should be made explicitly by someone who can see both sides, rather than silently by an engineer who only sees one. Where those services touch location they also carry a privacy price, and chapter 13 is where that is properly accounted.

The cold-start machinery is also the most expensive code the system runs, and it runs at the worst possible moment. A batch solve over a boot window allocates memory and burns cycles at exactly the instant the device is bringing up everything else it needs, so it should be budgeted as a peak rather than an average, and the peak should be measured on the slowest device the product supports rather than on a workstation.

Nearly every method in this chapter quietly assumes the device is roughly still at power-on. A vehicle starting while already rolling, or a phone powered on in a moving train, breaks that assumption everywhere at once: the accelerometer is not measuring gravity alone, a stillness-based bias estimate will absorb real motion, and a boot window full of unmodelled acceleration is worse than a short one. The book already has the detector this needs (section 2.3.1); the design move is to make the boot sequence branch on it rather than assume its way past it, and to have a documented path for the branch where the device is moving. Two more situations cost real field time. A boot that starts indoors gets no satellite fix and a magnetometer that should not be trusted (section 1.6.6), which is the pedestrian knot of section 12.7. And a start after long transport is where every stale prior in section 12.6 is at its most dangerous, since the device is confident and elsewhere.

> **Field Note: The developer’s desk**
>
> The trap that survives all the way to release: cold start is usually tested at the same desk, in the same building, on the same network, the single best-covered location in every database the product depends on. Beacon database coverage is uneven [129, 174], so a cold start that works at the desk was tested in the most favourable environment that exists for it.

None of this replaces the decision about what to do when the start turns out to have been wrong, which is a policy question with its own hysteresis and its own budget, and it has one home in section 12.8.

## References

[129] Jeffrey Hightower, Anthony LaMarca, and Ian E. Smith. Practical lessons from place lab. *IEEE Pervasive Computing*, 5(3):32–39, 2006. doi: [10.1109/MPRV.2006.55](https://doi.org/10.1109/MPRV.2006.55).

[174] Anthony LaMarca, Yatin Chawathe, Sunny Consolvo, Jeffrey Hightower, Ian E. Smith, James Scott, Timothy Sohn, James Howard, Jeff Hughes, Fred Potter, Jason Tabert, Pauline S. Powledge, Gaetano Borriello, and Bill N. Schilit. Place lab: Device positioning using radio beacons in the wild. In *Pervasive Computing (PERVASIVE 2005)*, volume 3468 of *Lecture Notes in Computer Science*, pages 116–133. Springer, 2005. doi: [10.1007/11428572_8](https://doi.org/10.1007/11428572_8).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Designing for Cold Start", Section 12.9 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch12-cold-start/designing-for-cold-start/

```bibtex
@incollection{mohamed2026nvmt-12-9-designing-for-cold-start,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Designing for Cold Start}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {12},
  pages     = {517--518},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch12-cold-start/designing-for-cold-start/}
}
```

## For AI agents

- What this is: Section 12.9 of Chapter 12, Cold Start: The Art of the First Estimate, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch12-cold-start/designing-for-cold-start/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch12-cold-start/designing-for-cold-start/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
