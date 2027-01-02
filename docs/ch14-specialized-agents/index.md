# Chapter 14. Specialized Agents: Teaching a Model Your Field

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026). Printed pages 590 to 639.  
Web page: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/>

How to give an AI agent knowledge of a technical field, and how to measure whether that helped. Covers role files, memory, tools and gates, with a controlled comparison of briefed and unbriefed models on tracking tasks.

[PDF, 50 pages](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-ch14-specialized-agents.pdf) | [Code](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12) | [All chapters](../#chapters) | [Paperback](../#buy)

**Field checks · 2 January 2027 · nvmt 0.6.1** · The reproducibility check scored 300 archived answers again. This checks grading and does not imply that live agents would return identical answers. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

You ask a general-purpose assistant a question from this field. You are adding an altimeter to a filter, and you want the measurement row for the vertical channel. The answer comes back in seconds. It is well organized, it sets up the update correctly, and it explains the algebra. It also puts a positive one on the vertical position state. In this book the navigation frame is north, east, *down* (section 1.2), so height above a reference is the negative of that coordinate. The entry should be minus one, which is the row section 6.8 prints. Everything after that sign in the answer is now inverted, and it is stated just as confidently as everything before it, which was right.

The model did not lack knowledge. Both frame conventions are real and widely used, and the model can explain exactly why the sign depends on which one you picked. Nobody told it which one applies here, so it took the more common default. What it lacks is your briefing: which of two conventions applies, which symbol is already taken, which direction word your team uses for which error.

The generic assistant is not ignorant. It is unbriefed, and the difference decides what you do about it. If you think knowledge is missing, you look for a model trained on more navigation. If you think context is missing, you look for the hundred tokens, the small units of text a model reads, that say which convention this project uses.

The wrong answer is not the expensive part. You caught that one because you already knew the answer. The expensive part is the repetition. You type the correction, the assistant accepts it, and the two of you finish the task. Tomorrow you open a new session and type it again. Every session starts from zero. The conventions, the notation, the licence policy, and the reason the third dataset in your list is disqualified must all be explained again, by you, every time. That recurring cost, not the individual mistake, is what drives teams to stop prompting and start building.

What they build is a specialized agent. It is not a longer prompt. It is a set of named, versioned files wrapped around the same general model. Instructions say who the agent is and what it may touch. A pointer leads to the field’s own authoritative documents. Tools are also permission boundaries. Memory survives the session. Checks run on the output whether the agent agrees with them or not.

Every major vendor now publishes guidance on how to assemble those parts, and the guidance converges. That convergence is itself evidence that this is engineering practice rather than folklore.

This chapter has unusual evidence and an unusual conflict of interest. A team of specialized agents wrote the book you are reading. They worked in one repository, under written conventions, and scripts checked their output. So the artifacts in this chapter are real files. The tasks in its comparison have reference answers owned by chapters you have already read. The graders are checks this project already runs on itself.

The same facts create the conflict. The system under test wrote the book, so it was tuned on this material by construction. You should distrust a comparison arranged by the people who built both sides. The chapter answers that with the design of the comparison, not with assurances. Section 14.4 states the design in full, and you are entitled to hold the chapter to it.

What follows is an experience report that contains one measurement and one warning. It measures an assistant answering bounded questions with known answers. Whether an agent can be trusted to run the pipeline itself is a different question that needs different evidence. It is the subject of chapter 15.

## Sections

- [14.1 The Assistant That Has Not Read Your Field](the-assistant-that-has-not-read-your-field/index.md), p. 591
- [14.2 What a Specialized Agent Actually Is](what-a-specialized-agent-actually-is/index.md), p. 593
- [14.3 The Construction, Shown](the-construction-shown/index.md), p. 598
- [14.4 Designing an A/B You Can Believe](designing-an-a-b-you-can-believe/index.md), p. 602
- [14.5 What the Comparison Showed](what-the-comparison-showed/index.md), p. 608
- [14.6 Personas: A Development History as a Consultant](personas/index.md), p. 619
- [14.7 What Specialization Does Not Fix](what-specialization-does-not-fix/index.md), p. 622
- [14.8 Case Study: A Failure in This Book’s Own Filter](case-study/index.md), p. 625
- [14.9 Takeaways](takeaways/index.md), p. 632

## Cite this chapter

Mohamed, A. and Claudel, C. (2026). "Specialized Agents: Teaching a Model Your Field", Chapter 14 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch14-specialized-agents/

```bibtex
@incollection{mohamed2026nvmt-specialized-agents,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Specialized Agents: Teaching a Model Your Field}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {14},
  pages     = {590--639},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch14-specialized-agents/}
}
```

## For AI agents

- What this is: The opening page of Chapter 14, Specialized Agents: Teaching a Model Your Field, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch14-specialized-agents/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch14-specialized-agents/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this chapter” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch12](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch12), [book/code/ch12/12_ab_stats.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/12_ab_stats.py), [book/code/ch12/case/adjudication.md](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/ch12/case/adjudication.md). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
