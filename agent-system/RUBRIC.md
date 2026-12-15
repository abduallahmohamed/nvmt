# RUBRIC.md — chapter quality bar (assessor scores against this)

The `assessor` agent scores every chapter on these dimensions BEFORE the user
reviews it. Score each 1–5. Any dimension < 4, or any blocking issue, sends the
chapter back to the owning agent via Maestro. This is a gate, not advice.

| # | Dimension | 5 = excellent | Fails (<4) when |
|---|-----------|---------------|-----------------|
| 1 | **Correctness** | math/claims right, assumptions stated | any wrong derivation, unstated assumption, hand-wave |
| 2 | **Rigor** | definitions precise, steps justified | gaps in reasoning, undefined symbols |
| 3 | **Clarity / pedagogy** | intuition→formalism→example→takeaway; motivated | jumps to formalism, no worked example, no takeaway |
| 4 | **Consistency** | notation macros + `_shared.md` terms obeyed | raw symbols, term drift, manual cross-refs |
| 5 | **Reproducibility** | every figure/result ← committed script + seed | hardcoded numbers, untraceable figure, no seed |
| 6 | **Citation integrity** | every claim of prior work sourced + verified | unsourced claim, unverified `\cite` |
| 7 | **Print-safety** | no overfull, fits text block, ≥300ppi | overfull box, oversized figure, low-res raster |

## Assessor output (to Maestro)
```
RUBRIC <chapter>
1 Correctness      : N/5  — <one line>
2 Rigor            : N/5  — <one line>
3 Clarity          : N/5  — <one line>
4 Consistency      : N/5  — <one line>
5 Reproducibility  : N/5  — <one line>
6 Citations        : N/5  — <one line>
7 Print-safety     : N/5  — <one line>
VERDICT: PASS | BLOCK
BLOCKING: <bullet list of must-fixes, each tagged with the owning agent>
```
Judge adversarially — assume there IS a flaw and try to find it. PASS only when
every dimension ≥ 4 and BLOCKING is empty.
