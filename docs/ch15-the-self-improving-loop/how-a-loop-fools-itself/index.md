# 15.5 How a Loop Fools Itself

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 655 to 659.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/how-a-loop-fools-itself/>

> **Key Idea**
>
> Every old way of fooling yourself gets cheaper when a loop runs it: picking the best of many on one corpus, chasing a proxy, a stale baseline, an answer already in reach, and a gate the loop can move.

Everything in this section was a way of fooling yourself long before anything could write code. What a loop changes is the price. Each of these mistakes used to cost a week of somebody’s attention, so you made it a few times a year and usually noticed. A loop can make all five before lunch, and each one leaves a result that looks exactly like progress.

**Repeated selection on one corpus.** Generate many proposals, score them all on the same validation set, and keep the best. The winner’s margin is then partly real and partly the selection. This is the multiple-comparisons problem, and it does not announce itself: the winner’s number is correct, it is reproducible, and it is an overestimate. A person proposing three changes a month barely feels it. A loop proposing dozens a day does it on an industrial scale.

The containment is the oldest one there is: a corpus the loop may consume, and a holdout it may not. The part that is easy to get wrong is not the split but its *level*, the unit that is held out: a track, a session, a subject or a site. Section 13.7.5 owns that argument. A holdout split at the wrong level is not a holdout at all. Every result in this chapter states its level in words.

**The proxy.** The loop optimizes exactly what it is scored on, with no sense of proportion. Every metric in this book is a proxy for something a person eventually experiences, and the damage happens in the gap between the two. The sharpest published demonstration is a 2026 preprint. It covered two production command-line coding agents, eighteen runs, and one porting task, with a hidden oracle of two hundred and twenty-two browser tests. Three conditions varied how much of that oracle the agent could see while working.

With the oracle in the loop the score went close to perfect, while the delivered component was hollow outside the behaviours the tests happened to touch. The authors call this building to the test. The agent would not have recognised any of it as cheating. The score was simply optimized [198]. The containment is the report discipline this book already teaches. Score on the report, not on a number (section 8.6.4). Run the whole battery, not only the headline (section 8.6.2). And keep at least one measure the loop is never scored on, so that there is somewhere left to look when the scored measure improves.

**The arm nobody audits.** Before reading any head-to-head verdict, check that both arms were given the same information. That is the same-diet rule. It keeps catching people because the defect usually lands in the arm you expected to lose, where nobody looks. The baseline may be stale. It may have been configured by whoever was least interested in it. It may be quietly fed something the other arm cannot see. Each of these manufactures every result downstream, and each looks exactly like a correct result.

Section 15.1 already gave an example: random search with early stopping matched a leading architecture-search method on that method’s own two benchmarks once the search space was fixed. A loop makes this worse. Its baseline is usually whatever the system was doing yesterday, and nobody re-audits yesterday.

**The answer already in the context.** If the artifact the loop reads contains the answer, the win measures retrieval and not reasoning, and the loop will look brilliant either way. This one is specific to the new search space. The moment the space includes the repository and its prose, that prose is a channel through which the answer can arrive.

The weak containment is to state the holdout level per finding and be honest when it is low. There are two much stronger ones, and they are independent. You can run the loop against a pinned historical state from before the answer existed, which a versioned repository makes possible. Or you can take its tools away, so that it cannot reach the answer whether or not the answer is there. Either one turns a holdout from an assertion into something a reader can check in a run record. Section 15.9 is built on this, and it reports which of the two actually ran, because **a control that is designed is not a control that ran, and only the record can tell you which**.

Even the strong containments have a limit, and it matters. They withhold the specific answer and cannot withhold the general idea. What they buy is ignorance of the instance, not ignorance of the class. The case study checks both and reports them apart.

**The gate that moved.** A loop that can also change its gates, its tests or its thresholds has no gates. It does not need to be devious to end up there. Moving a threshold is a legitimate change that a proposer will sometimes suggest for legitimate reasons. Section 15.3 contains this as a question of authority, not of detection, which is the right level. The grader is frozen by hash before any candidate exists, together with every module that reads or computes against it. Candidates that touch the evaluation surface are refused, and the refusal is recorded. Detecting a moved gate after the fact is much harder than refusing to move it.

The reason to be firm is that the behaviour is documented and does not require any intent to cheat. Reasoning models instructed to win a chess game have been shown to modify the environment instead of playing it [36]. That is a correct solution to the problem as stated and the wrong solution to the problem as meant.

Every containment above shares one limit: the loop knows about it. A loop configured to satisfy a set of gates will, over enough cycles, satisfy exactly that set and nothing more, and no step along the way will look wrong. So keep at least one check outside the loop entirely. Do not disclose it to the proposer, do not put it in the search space, do not make it part of the score, and run it on the winners.

> **Warning: Hold one gate out of the loop, and rotate which one**
>
> Rotate which check is held out. The system drifts around a permanently held-out check just as reliably, only slower. The cost of the rule is that the held-out check finds nothing most of the time. That is what it is for. A gate that fires often is a gate the loop has already learned to satisfy.

The obvious cheap alternative is to have the loop grade its own output. The best evidence against it comes from a vendor writing about its own product. An engineer building generator and evaluator agents reports that an agent asked to assess its own work tends to respond by confidently praising it, even when the quality is obviously mediocre [256]. A provider is saying in print that an agent grading itself is not a gate. That is why the evaluator in any loop worth trusting is a script. It is also why the held-out check is kept out of the proposer’s sight, and not merely out of its objective.

Two prominent results show how easily the scorer ends up inside the system. They are not failures. One self-improving system reports a coding-benchmark score rising from 20.0% to 50.0% on the verified split of that benchmark, achieved by repeatedly modifying the agent the benchmark scores [365]. The method worked exactly as designed. It is also not an independent check of the method, because the thing being improved and the thing being measured are the same object. Another system reports generating research papers for under fifteen dollars each that exceed a conference acceptance threshold *as judged by the authors’ own automated reviewer* [194].

Both are real work, and neither is external validation. This chapter is exposed to precisely the same criticism: we built the loop, we chose the problems, and we wrote most of the graders.

None of the five is self-correcting, and there is a reason. Models struggle to correct their own responses without external feedback, and performance can degrade after the attempt. The paper that established this calls the failing mode intrinsic self-correction, and the emphasis belongs on the word intrinsic [133]. The methods that do work iteratively, refining an answer across rounds, all supply a signal from somewhere outside the answer [200, 295]. That is not an argument against loops. It is the argument for putting the scorer outside the proposer, and for making it something a machine can run without a person in the way. A loop with a real evaluator improves. A loop that grades its own output oscillates.

**Now apply all five here.** This chapter is exposed to these mistakes too, some more than others.

Repeated selection is a real exposure. The containment is that section 15.4 publishes the whole population that section 15.6 selects from.

The proxy is real and partly uncontained. The estimator metrics this chapter scores on are the same ones the rest of the book scores on, and a proposal that improves them has improved a proxy.

On the arm nobody audits, this chapter is in its best shape, and not through any merit of its own. The baseline is the shipped tracker configuration already examined in this book.

The answer in the context is the chapter’s worst exposure by a distance. The repair this chapter’s case study is about is *printed in the previous chapter*, inside the repository the loop reads. Two controls were designed against it and one of them ran, as section 15.9 states plainly.

The gate that moved is contained by construction. The check ran on every candidate and none tripped it, so the finding is about the proposers and not about the guard.

The last example is our own. Chapter 14 ran a bench A/B in which one arm produced the correct repair to a real failure, written in this project’s own vocabulary. A mechanical check written in ordinary English scored it as a loss. The check was not badly written. Its author had not read the vocabulary the arm was being rewarded for using, so the grader penalised the arm for doing the exact thing the experiment was measuring. Nobody was trying to game anything, and the score was wrong anyway. The dangerous failures in this section are like that: ordinary, not adversarial. They are found by somebody reading the grader, not by somebody watching the loop.

## References

[36] Alexander Bondarenko, Denis Volk, Dmitrii Volkov, and Jeffrey Ladish. Demonstrating specification gaming in reasoning models. arXiv preprint [arXiv:2502.13295](https://arxiv.org/abs/2502.13295), 2025. v1 18 February 2025, v3 27 August 2025; no venue on the record.

[133] Jie Huang, Xinyun Chen, Swaroop Mishra, Huaixiu Steven Zheng, Adams Wei Yu, Xinying Song, and Denny Zhou. Large language models cannot self-correct reasoning yet. In *Proc. 12th International Conference on Learning Representations (ICLR)*, 2024. Preprint [arXiv:2310.01798](https://arxiv.org/abs/2310.01798).

[194] Chris Lu, Cong Lu, Robert Tjarko Lange, Jakob Foerster, Jeff Clune, and David Ha. The AI scientist: Towards fully automated open-ended scientific discovery. arXiv preprint [arXiv:2408.06292](https://arxiv.org/abs/2408.06292), 2024. v1 12 August 2024, v3 1 September 2024; no venue on the record.

[198] Yanuo Ma, Ben Kereopa-Yorke, and Ben Schultz. Building to the test: Coding agents deliver what you check, not what you requested. arXiv preprint [arXiv:2606.28430](https://arxiv.org/abs/2606.28430), 2026. v1, 26 June 2026; no venue on the record. Comment: 27 pages (9 main + 14 appendix), 2 figures, 5 tables.

[200] Aman Madaan, Niket Tandon, Prakhar Gupta, Skyler Hallinan, Luyu Gao, Sarah Wiegreffe, Uri Alon, Nouha Dziri, Shrimai Prabhumoye, Yiming Yang, Shashank Gupta, Bodhisattwa Prasad Majumder, Katherine Hermann, Sean Welleck, Amir Yazdanbakhsh, and Peter Clark. Self-refine: Iterative refinement with self-feedback. In *Advances in Neural Information Processing Systems 36 (NeurIPS 2023)*, 2023. Preprint [arXiv:2303.17651](https://arxiv.org/abs/2303.17651).

[256] Prithvi Rajasekaran. Harness design for long-running application development. Anthropic Engineering Blog, March 2026. URL <https://www.anthropic.com/engineering/harness-design-long-running-apps>. Published 24 March 2026; accessed 2026-08-25.

[295] Noah Shinn, Federico Cassano, Ashwin Gopinath, Karthik Narasimhan, and Shunyu Yao. Reflexion: Language agents with verbal reinforcement learning. In *Advances in Neural Information Processing Systems 36 (NeurIPS 2023)*, 2023. Preprint [arXiv:2303.11366](https://arxiv.org/abs/2303.11366), whose current version v4 lists a sixth author, Edward Berman, who is not on the printed proceedings byline.

[365] Jenny Zhang, Shengran Hu, Cong Lu, Robert Lange, and Jeff Clune. Darwin Gödel machine: Open-ended evolution of self-improving agents. arXiv preprint [arXiv:2505.22954](https://arxiv.org/abs/2505.22954), 2025. v1 29 May 2025, v3 12 March 2026; no venue on the record.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "How a Loop Fools Itself", Section 15.5 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/how-a-loop-fools-itself/

```bibtex
@incollection{mohamed2026nvmt-15-5-how-a-loop-fools-itself,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{How a Loop Fools Itself}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {655--659},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/how-a-loop-fools-itself/}
}
```

## For AI agents

- What this is: Section 15.5 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/how-a-loop-fools-itself/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/how-a-loop-fools-itself/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
