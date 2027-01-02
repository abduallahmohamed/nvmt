# 15.1 Self-Improving Systems Predate Agents

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 15, The Self-Improving Loop. Printed pages 642 to 643.  
Web page: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/self-improving-systems-predate-agents/>

> **Key Idea**
>
> Systems that propose a change to themselves, score it automatically and keep it if it helps are decades old, in filtering and in machine learning. That literature’s warnings still apply in full. What is new is only the search space: the repository and its prose.

Without the vocabulary, every system in this chapter has the same three parts. An outer loop proposes a change. An inner loop evaluates the changed system against something that can be computed without asking a person. A selection rule keeps the change or throws it away. This book’s own field has used that structure for more than half a century. So the interesting question is not whether it works, but what it has already taught the people who built it.

Start with filtering. Mehra’s 1972 survey of adaptive filtering is the standing reference for a filter that adjusts its own noise parameters online. The problem already had a survey more than fifty years ago [216]. The model bank of section 7.3.2 is the same idea moved inside the filter. It selects online among motion models instead of tuning one [35]. The modern form is uncomfortably close to this chapter’s subject. It takes the consistency statistics of section 6.6 and turns them into a cost function. Then it runs a black-box optimizer over the filter’s noise parameters until the cost is minimized [57].

That line of work also carries a correction that this book should have been the one to deliver. Its own later paper reports that the chi-square tests those statistics rest on are inadequate as a tuning criterion. The reason is that they do not accurately model the distribution of innovations, the differences between measurements and predictions, when the estimator is incorrectly tuned [58]. This limits something section 6.6 teaches. A consistency test is a good instrument for noticing that a filter is wrong, and a poor objective for making it right.

More recent work drops the search entirely and treats the parameters as a policy to be learned. Its argument is that a parameter choice affects not only the current estimate but every estimate after it. It reports improvements in estimate quality and in consistency together [307].

The phrase self-improving usually points at the machine-learning branch of the idea, which is younger. Its outer loops search over different things. Some search over hyperparameters, with Bayesian optimization [301]. Some search over configurations, with bandit-style early stopping that kills weak candidates before they finish training [182]. Others search over whole pipelines [85], or over a population of models that copy and perturb each other as they train [142]. Others search over network architectures themselves, which is **neural architecture search** (NAS) [191, 246, 379]. This literature made **automated machine learning** (AutoML) a field.

Two of these matter here. The first, Bayesian optimization, is the direct ancestor of the filter auto-tuning above. The machinery is the same, and only the thing being tuned changed. The population search keeps candidates that copy, perturb and are selected against a score. Later loops used the same structure to search over programs and algorithms instead of weights, which is how this lineage arrived at systems that write code [105, 267]. The proposer changed from a mutation operator to a language model. The population, the scorer and the selection rule did not change at all. Three things that literature established apply here without modification. First, the outer loop is the contribution, and it is the easy part to describe. Second, the search space is a design decision that carries most of the result, so two loops with the same algorithm and different spaces are not comparable. Third, for years the binding constraint was not cleverness but the cost of one evaluation. That is why so much of the work is about evaluating candidates more cheaply, not proposing them better.

The cautionary half of that literature is the more useful half, and it is why this section comes first. Once the search space was fixed, random search with early stopping [182] turned out to be a competitive baseline. It performed at least as well as a leading architecture-search method on the two standard benchmarks that method reported. The paper showing this was explicitly about the field’s difficulty reproducing its own published comparisons [181]. That result carries three separate warnings. A weak baseline manufactures every result downstream of it. A comparison nobody can reproduce is not a comparison. And a score optimized hard enough stops measuring what it stood in for. All three still apply when the search moves from architectures to agents, and all three get cheaper to commit as the loop gets faster. Section 15.5 returns to them. This book already holds that a well-tuned classical method is often the thing to beat, not the thing to replace. Section 8.2 reached that position on a different question, and it points the same way here.

What is genuinely new is narrow. The shape, the discipline and the failure modes have not changed. The search space has. It is no longer a vector of hyperparameters or a graph of layers. It is the repository, the pipeline, the configuration and the prose that describes them, because the proposer can now read all four and write a change against them.

That widening is the whole of the difference, and it is enough to matter. Take a parameter that was never estimated because nobody wrote it down as a parameter. It was outside the old space and is inside the new one. The rest of this chapter is about what that costs, and what it takes to believe a result that comes out of it.

## References

[35] H. A. P. Blom and Y. Bar-Shalom. The interacting multiple model algorithm for systems with Markovian switching coefficients. *IEEE Transactions on Automatic Control*, 33(8):780–783, 1988. doi: [10.1109/9.1299](https://doi.org/10.1109/9.1299).

[57] Zhaozhong Chen, Christoffer Heckman, Simon Julier, and Nisar Ahmed. Weak in the NEES?: Auto-tuning Kalman filters with Bayesian optimization. In *Proc. 21st International Conference on Information Fusion (FUSION)*, pages 1072–1079, 2018. doi: [10.23919/ICIF.2018.8454982](https://doi.org/10.23919/ICIF.2018.8454982). Preprint [arXiv:1807.08855](https://arxiv.org/abs/1807.08855).

[58] Zhaozhong Chen, Harel Biggie, Nisar Ahmed, Simon Julier, and Christoffer Heckman. Kalman filter auto-tuning with consistent and robust Bayesian optimization. *IEEE Transactions on Aerospace and Electronic Systems*, 60(2):2236–2250, 2024. doi: [10.1109/TAES.2024.3350587](https://doi.org/10.1109/TAES.2024.3350587). Preprint [arXiv:2306.07225](https://arxiv.org/abs/2306.07225) circulated under the earlier title "Kalman Filter Auto-tuning through Enforcing Chi-Squared Normalized Error Distributions with Bayesian Optimization".

[85] Matthias Feurer, Aaron Klein, Katharina Eggensperger, Jost Tobias Springenberg, Manuel Blum, and Frank Hutter. Efficient and robust automated machine learning. In *Advances in Neural Information Processing Systems 28 (NIPS 2015)*, 2015. URL <https://papers.nips.cc/paper_files/paper/2015/hash/11d0e6287202fced83f79975ec59a3a6-Abstract.html>.

[105] Google DeepMind. AlphaEvolve: A Gemini-powered coding agent for designing advanced algorithms. Google DeepMind blog, May 2025. URL <https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/>. Published 14 May 2025; accessed 2026-08-25. Companion white paper linked from the post.

[142] Max Jaderberg, Valentin Dalibard, Simon Osindero, Wojciech M. Czarnecki, Jeff Donahue, Ali Razavi, Oriol Vinyals, Tim Green, Iain Dunning, Karen Simonyan, Chrisantha Fernando, and Koray Kavukcuoglu. Population based training of neural networks. arXiv preprint [arXiv:1711.09846](https://arxiv.org/abs/1711.09846), 2017. v2, 28 November 2017; no venue on the record.

[181] Liam Li and Ameet Talwalkar. Random search and reproducibility for neural architecture search. In *Proc. 35th Conference on Uncertainty in Artificial Intelligence (UAI)*, volume 115 of *PMLR*, pages 367–377, 2020. Conference held July 2019; proceedings published 2020. Preprint [arXiv:1902.07638](https://arxiv.org/abs/1902.07638).

[182] Lisha Li, Kevin Jamieson, Giulia DeSalvo, Afshin Rostamizadeh, and Ameet Talwalkar. Hyperband: A novel bandit-based approach to hyperparameter optimization. *Journal of Machine Learning Research*, 18(185):1–52, 2018. Preprint [arXiv:1603.06560](https://arxiv.org/abs/1603.06560).

[191] Hanxiao Liu, Karen Simonyan, and Yiming Yang. DARTS: Differentiable architecture search. In *Proc. 7th International Conference on Learning Representations (ICLR)*, 2019. Preprint [arXiv:1806.09055](https://arxiv.org/abs/1806.09055).

[216] Raman K. Mehra. Approaches to adaptive filtering. *IEEE Transactions on Automatic Control*, 17(5):693–698, October 1972. doi: [10.1109/TAC.1972.1100100](https://doi.org/10.1109/TAC.1972.1100100).

[246] Hieu Pham, Melody Y. Guan, Barret Zoph, Quoc V. Le, and Jeff Dean. Efficient neural architecture search via parameter sharing. In *Proc. 35th International Conference on Machine Learning (ICML)*, volume 80 of *PMLR*, pages 4095–4104, 2018. Preprint [arXiv:1802.03268](https://arxiv.org/abs/1802.03268).

[267] Bernardino Romera-Paredes, Mohammadamin Barekatain, Alexander Novikov, Matej Balog, M. Pawan Kumar, Emilien Dupont, Francisco J. R. Ruiz, Jordan S. Ellenberg, Pengming Wang, Omar Fawzi, Pushmeet Kohli, and Alhussein Fawzi. Mathematical discoveries from program search with large language models. *Nature*, 625(7995):468–475, 2024. doi: [10.1038/s41586-023-06924-6](https://doi.org/10.1038/s41586-023-06924-6).

[301] Jasper Snoek, Hugo Larochelle, and Ryan P. Adams. Practical bayesian optimization of machine learning algorithms. In *Advances in Neural Information Processing Systems 25 (NIPS 2012)*, 2012. URL <https://papers.nips.cc/paper_files/paper/2012/hash/05311655a15b75fab86956663e1819cd-Abstract.html>. Preprint [arXiv:1206.2944](https://arxiv.org/abs/1206.2944).

[307] Ondřej Straka, Felipe Giraldo-Grueso, and Renato Zanetti. Learning adaptive parameter policies for nonlinear Bayesian filtering. In *Proc. 29th International Conference on Information Fusion (FUSION)*, 2026. Accepted; no pages or DOI at time of writing. Preprint [arXiv:2603.19910](https://arxiv.org/abs/2603.19910).

[379] Barret Zoph and Quoc V. Le. Neural architecture search with reinforcement learning. In *Proc. 5th International Conference on Learning Representations (ICLR)*, 2017. Preprint [arXiv:1611.01578](https://arxiv.org/abs/1611.01578); OpenReview r1Ue8Hcxg.

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Self-Improving Systems Predate Agents", Section 15.1 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/self-improving-systems-predate-agents/

```bibtex
@incollection{mohamed2026nvmt-15-1-self-improving-systems-predate-agents,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Self-Improving Systems Predate Agents}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {15},
  pages     = {642--643},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/self-improving-systems-predate-agents/}
}
```

## For AI agents

- What this is: Section 15.1 of Chapter 15, The Self-Improving Loop, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/self-improving-systems-predate-agents/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch15-the-self-improving-loop/self-improving-systems-predate-agents/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/ch13/loop](https://github.com/abduallahmohamed/nvmt/tree/main/book/code/ch13/loop). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
