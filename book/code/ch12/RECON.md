# Ch12 A/B harness — CLI reconnaissance

**Agent:** Cody (coder-expert) · **Date:** 2026-08-22 · **Status:** recon only, no harness built.
**Scope:** establish with evidence how a book-grade A/B harness can drive the Claude CLI and the
Kimi CLI non-interactively, deterministically, and reproducibly. Every command below was run;
every quoted output is real terminal output, not reconstructed.

**Verdict: FEASIBLE.** Both CLIs support single-shot non-interactive runs, explicit model pinning,
context injection, and machine-readable output. Two blockers are design constraints, not
show-stoppers, and both are stated below with the mitigation: (1) the Kimi CLI publishes **no token
or cost accounting at all**, and (2) the Kimi CLI **cannot disable tools** from the command line.

---

## 1. Versions and model IDs (verified, not documented-from-memory)

```
$ /Users/abduallahmohamed/.local/bin/claude --version
2.1.240 (Claude Code)

$ /Users/abduallahmohamed/.kimi-code/bin/kimi --version
0.38.0
```

The Kimi CLI is not on `PATH` in a non-login shell. Use the absolute path
`/Users/abduallahmohamed/.kimi-code/bin/kimi`; the harness must not rely on `source ~/.zshrc`.

### 1.1 Claude model IDs — the user's "Opus 4.8" is real and addressable

Each alias below was probed with a one-token prompt; the table is read off `modelUsage` in
`--output-format json`.

| `--model` value   | resolves to (`canonicalModel`) | context | max output |
|-------------------|--------------------------------|---------|------------|
| `claude-opus-4-8` | `claude-opus-4-8`              | 1000000 | 64000      |
| `claude-opus-4-5` | `claude-opus-4-5`              |  200000 | 32000      |
| `opus`            | `claude-opus-5`                | 1000000 | 64000      |
| `fable`           | `claude-opus-5`                | 1000000 | 64000      |
| `sonnet`          | `claude-sonnet-5`              | 1000000 | 64000      |
| `haiku`           | `claude-haiku-4-5-20251001`    |  200000 | 32000      |
| `opus-4.8`        | **rejected**: `[claude-code:unrecognized_model] {"model":"opus-4.8"}` |  |  |

Two facts the chapter depends on: **`claude-opus-4-8` is accepted verbatim**, so the model the user
named can be pinned exactly; and the bare alias `opus` does **not** mean 4.8 — it resolves to
`claude-opus-5`. A book that says "we used Opus 4.8" and invokes `--model opus` would be printing a
false statement. **Aliases drift; the harness pins full IDs and records them in the sidecar.**

### 1.2 Kimi model IDs — "K3" is real

From `~/.kimi-code/config.toml` (`default_model = "kimi-code/k3"`):

| alias                            | display name          | context | efforts            |
|----------------------------------|-----------------------|---------|--------------------|
| `kimi-code/k3`                   | K3                    | 1048576 | low / high / **max** (default `high`) |
| `kimi-code/k3-256k`              | K3-256k               |  262144 | low / high / max   |
| `kimi-code/kimi-for-coding`      | K2.7 Coding           |  262144 | —                  |
| `kimi-code/kimi-for-coding-highspeed` | K2.7 Coding Highspeed | 262144 | —              |

The harness passes `-m kimi-code/k3` explicitly rather than relying on `default_model`, which is a
user-editable file outside the repo.

**Note for the pairing:** Kimi K3 has a `thinking.effort` setting (user config currently
`enabled = true, effort = "high"`) that the CLI exposes only via config, not a flag. Claude has
`--effort`. Neither default is documented in the other's terms, so effort is a **stated,
uncontrolled** difference between the two models unless Maestro wants it pinned (see Q5).

---

## 2. Claude CLI — how to drive it

### 2.1 The invocation that works

```bash
cd <arm sandbox>
claude -p "<prompt>" \
  --model claude-opus-4-8 \
  --tools "" \
  --safe-mode \
  --setting-sources "" \
  --disable-slash-commands \
  --output-format json \
  --no-session-persistence \
  --max-turns 1 \
  < /dev/null            # MANDATORY, see 2.3
```

- `-p/--print` runs one prompt and exits.
- `--tools ""` disables **all** built-in tools (documented: `Use "" to disable all tools`).
- `--max-turns 1` caps the run at a single assistant turn.
- `--no-session-persistence` leaves nothing on disk; verified — nothing was written into any
  sandbox cwd across ~25 runs.
- `--output-format json` emits one JSON object carrying `result`, `total_cost_usd`,
  `duration_api_ms`, `duration_ms`, `ttft_ms`, `num_turns`, `stop_reason`, `permission_denials`,
  full `usage` (input / output / cache-create / cache-read / thinking tokens) and `modelUsage`
  (canonical model, context window). This is everything the sidecar needs.

### 2.2 THE COST FINDING — isolation flags are a 140x cost lever

Identical prompt (`"Reply with exactly: PONG"`), identical model, only the isolation flags moved:

| flags                                          | system-prompt tokens | cost/call |
|------------------------------------------------|----------------------|-----------|
| `--tools ""` only                               | 24066                | **$0.2408** |
| `--tools "" --system-prompt "..."`              | 20771                | $0.2078   |
| `--tools "" --safe-mode --setting-sources ""`   | **275**              | **$0.0015** |

The 20–24 k residual is the **user's own machine** — plugins, skills, hooks, MCP servers and
custom agents loaded from `~/.claude`. It is not the book's, it is not reproducible on a reader's
machine, and it was being billed on every call. `--safe-mode --setting-sources ""` removes it.

**This is a correctness finding before it is a cost finding.** An A/B whose arms both carry 24 k
tokens of one developer's personal configuration is not measuring what the chapter claims.

### 2.3 Two harness-critical gotchas

**(a) `claude -p` blocks 3 seconds waiting on stdin and prints a warning.** Observed verbatim:

```
Warning: no stdin data received in 3s, proceeding without it. If piping from a slow command,
redirect stdin explicitly: < /dev/null to skip, or wait longer.
```

Without `< /dev/null` every call costs +3 s of pure wall-clock (on a ~1.7 s API call, that is
**64 % of measured latency being an artifact of the harness**), and if stderr is merged into stdout
the warning corrupts the JSON. **The harness passes `< /dev/null` and keeps stderr on a separate
file.** Any latency number taken without this is measuring the harness, not the model.

**(b) Claude walks UP the directory tree for `CLAUDE.md`.** Run from an *empty* directory at
`book/code/ch12/sandbox/arm-generic/` without isolation flags, the model answered:

> `'YES — /Users/abduallahmohamed/book/CLAUDE.md'`

The repo's own project instructions — Maestro, the agent team, the book's rules — were loaded into
what was supposed to be the **generic, no-context** arm. This is the single most dangerous defect
available in this experiment: it contaminates the arm that is expected to lose, which is exactly
the arm nobody audits (banked rule: *same-diet*, and *a baseline defect outranks a model defect
because it changes which side wins*). Mitigations, both applied: isolation flags, **and** the
execution cwd lives outside the repo (§5.2).

Verified clean afterwards: with `--safe-mode --setting-sources ""`, asked whether its instructions
mention Flue (the user's global `~/.claude/CLAUDE.md` topic), the model answered `'NO'`.

### 2.4 Injecting the specialized context — two working mechanisms

| mechanism | command | result |
|---|---|---|
| cwd auto-discovery | `--setting-sources project` with `CLAUDE.md` in cwd | canary returned |
| explicit file | `--append-system-prompt-file ./CLAUDE.md` (works under `--safe-mode`) | canary returned |

`--append-system-prompt-file` and `--system-prompt-file` are **not in `claude --help`'s option
list** (they appear only inside the `--bare` description) but both are accepted. Tested and working.

**Recommendation: `--append-system-prompt-file`.** It composes with `--safe-mode`, so the arms
differ by exactly one flag over an identical baseline, and the injected bytes are a committed file
the book can print. Auto-discovery leaves the reader unable to tell what was loaded.

**Precedence, measured.** With `CLAUDE.md` (ALPHA), `AGENTS.md` (BRAVO) and `KIMI.md` (CHARLIE) all
present in one directory, Claude reported only `ALPHA`, naming `.../disc/CLAUDE.md`. **Claude reads
`CLAUDE.md`; Kimi reads `AGENTS.md`** (§3.3). An arm directory therefore ships both files with
**byte-identical bodies**, or the two models get different diets.

### 2.5 `--bare` is unusable here

`--bare` would be the cleanest isolation, but its own help text says:
*"Anthropic auth is strictly ANTHROPIC_API_KEY or apiKeyHelper via --settings (OAuth and keychain
are never read)."* The user's binding constraint is **no API keys**. `--safe-mode` is the correct
substitute: it disables CLAUDE.md, skills, plugins, hooks, MCP and custom agents while leaving auth
normal.

---

## 3. Kimi CLI — how to drive it

### 3.1 The invocation that works

```bash
cd <arm sandbox>
kimi -p "<prompt>" -m kimi-code/k3 --output-format stream-json < /dev/null
```

`--output-format stream-json` is essential. Plain `text` mode interleaves the model's reasoning as
`• `-prefixed lines with the answer and appends a resume hint, so a text-mode harness would score
the thinking trace as part of the answer. `stream-json` emits clean JSONL:

```json
{"role": "meta", "type": "system.version", "version": "0.38.0"}
{"role": "assistant", "content": "BANDICOOT"}
{"role": "meta", "type": "session.resume_hint", "session_id": "session_96937d0d-...", ...}
```

The answer is every record with `role == "assistant"`, joined. Tool calls, if any occur, appear as
additional records — which is how the harness **measures** tool use it cannot forbid (§3.4).

### 3.2 BLOCKER 1 — Kimi publishes no usage or cost

There is no token count, no cost, no model echo, and no timing in the output. Consequences:

- **Per-call cost for the Kimi arm cannot be measured**; it is a subscription/plan cost. The book
  must not print a per-call dollar figure for Kimi, and must not print a Claude-vs-Kimi cost
  comparison, because only one side has a denominator. (Banked: *a ratio whose operands have no
  shared basis has a computable value and no interpretable one*.)
- **Latency is the only comparable resource metric**, and it must be reported as a distribution
  with its n, never as a mean (§4.2).
- The `model` field is not echoed, so the sidecar records *what was requested* (`kimi-code/k3`),
  and that distinction must be stated in `how_to_read` — Claude's sidecar records what was
  *served*.

### 3.3 Context discovery — `AGENTS.md`, and an `--agent-file` flag

With all three context files present, Kimi answered `BRAVO`: **it reads `AGENTS.md`, not
`CLAUDE.md`, not `KIMI.md`.** It also accepts an explicit agent definition:

```bash
kimi -p "..." --agent-file /abs/path/probe-agent.md   # markdown + YAML frontmatter (name, description)
```

Run from an empty cwd, `--agent-file` returned the canary. This is the structural twin of Claude's
`--append-system-prompt-file`, so the harness has a symmetric explicit-injection path on both CLIs.
Related flags available: `--skills-dir <dir>` (repeatable, overrides auto-discovery) and
`--add-dir`.

Kimi did **not** inherit the repo's context from a sandbox inside the repo (answer: `NO`) — but
only because the repo root has no `AGENTS.md`. That is luck, not isolation, and it is a second
reason the execution cwd belongs outside the repo.

### 3.4 BLOCKER 2 — Kimi cannot disable tools from the CLI

There is no `--tools`/`--allowed-tools`/`--disallowed-tools` flag. A `disabled_tools` field exists
in the binary but only on the ACP/web HTTP surface (`req.body.disabled_tools` →
`toolPolicy.setSessionDisabledTools`), not in `config.toml` and not on the CLI. `kimi doctor`
validates config only.

So `--tools ""` on Claude has **no Kimi counterpart**. Three ways out, in the order I recommend
them:

1. **Prompt-only tasks (recommended).** Choose tasks that need no filesystem access, instruct "do
   not use tools", and **verify from each transcript that zero tool records appear**. Claude is
   structurally prevented; Kimi is verified-after-the-fact. That asymmetry is real, must be stated
   in the prose, and is far smaller than the alternatives. It also matches the chapter's actual
   claim, which is about domain knowledge and conventions, not tool wiring.
2. Give both arms tools and a read-only sandbox. More faithful to "an agent as shipped", but the
   two products' tool sets differ, so the comparison acquires a confound the book cannot resolve,
   and cost/latency variance explodes.
3. Drive Kimi through `kimi acp`/`kimi web` to reach `disabled_tools`. Structurally correct and
   the most work; it replaces a documented CLI with an undocumented local server, which is the
   opposite of what a reader can reproduce.

### 3.5 Session hygiene

Kimi has no `--no-session-persistence`. Every `-p` run writes a session under
`~/.kimi-code/sessions` and prints a resume hint. Each run is nonetheless **fresh** — session IDs
differed on every call and no state carried across the three repeats. The harness must never pass
`-c`/`-S`. Disk accumulation is cosmetic; a cleanup note belongs in the runner.

Kimi's user-level `config.toml` also registers hooks that shell out to `.claude/hooks/session-start.sh`
and `.kimi-code/hooks/*` **relative to cwd**. They are guarded by `[ ! -f ... ] ||`, so they no-op
in a sandbox — but running Kimi from the repo root would fire this book's own Maestro session-start
hook. Third reason the cwd goes outside the repo.

---

## 4. Determinism and latency (measured, small n — stated as such)

Prompt, run 3× per CLI in the generic arm:

> *A 15-state error-state INS/GNSS EKF is checked with NEES against the full state and NIS against
> a 3-D GNSS position update. Give the chi-square degrees of freedom for each. Answer in exactly two
> lines of the form "NEES: \<n\>" and "NIS: \<n\>". No other text.*

### 4.1 Answer stability: 6/6 identical

Both CLIs returned `NEES: 15\nNIS: 3` on all three runs. **The final answer was stable; the
internal path was not** — Claude's `thinking_tokens` were 0, 18, 0 across the three runs, and
`output_tokens` 15, 33, 15. Neither CLI exposes a temperature or seed control. So:

- **Determinism is a property to be MEASURED per task and published, never assumed.** A short
  constrained-format answer is stable; a paragraph of prose or a block of code will not be.
- The harness needs R repeats on *every* task and must publish the agreement rate, not one draw.
  My own banked rule: *an n=1 draw of a heavy-tailed quantity is not a measurement*.

### 4.2 Latency, n=3 each — Kimi has a heavy tail

| CLI | run 1 | run 2 | run 3 |
|-----|-------|-------|-------|
| Claude (`duration_api_ms`) | 1649 ms | 1693 ms | 1837 ms |
| Kimi (wall clock) | 6.90 s | 7.86 s | **69.27 s** |

One of three Kimi calls took **10x** the other two on an identical prompt. Two consequences:
the harness needs a per-call timeout of **at least 180 s** for Kimi (Claude's ~2 s calls do not set
the budget), and **no mean latency may be printed** — this is a P50/P90 quantity per the book's
non-naive-metrics rule, and n=3 is far too small to publish either. Budget R≥5 if latency is to be
a reported result at all.

### 4.3 Cost, measured

Claude, with the isolation flags and cache warm: **$0.0015 – $0.0049 per short call**; the three
determinism repeats cost $0.00494 / $0.00233 / $0.00188 (the first pays cache creation, later ones
read it). Longer answers cost more: the equation task in §4.4 cost $0.0285 (generic) and $0.0538
(specialized — the injected notation file is billed on every specialized call).

**Total measured spend for this entire reconnaissance: $0.7920 over 23 billed Claude calls
(mean $0.0344).** More than half of that was the two pre-isolation calls at $0.24 and $0.21.

**Budget projection** (Claude arm only; Kimi has no meter): a 6-task × 2-arm × 3-repeat matrix is
36 Claude calls. At the observed specialized-arm rate (~$0.054, the expensive side) that is
**≈ $2.00**, and ≈ $3.30 at R=5. Cost is not a constraint on this experiment.

### 4.4 The mechanism produces a large, mechanically-scorable delta (end-to-end proof)

One task, both arms, both models. Specialized context = the book's real `book/notation.tex`,
verbatim, wrapped in four lines of instruction (4791 bytes). Generic = empty directory.

> *Write the four EKF measurement-update equations for this book: innovation, Kalman gain, state
> update, covariance update. Output a single LaTeX align\* block and nothing else.*

**Claude `claude-opus-4-8`, generic** ($0.0285, 4051 ms):

```latex
\tilde{\mathbf{y}}_k &= \mathbf{z}_k - h(\hat{\mathbf{x}}_{k|k-1}) \\
\mathbf{K}_k &= \mathbf{P}_{k|k-1} \mathbf{H}_k^\top (\ldots)^{-1} \\
```

**Claude `claude-opus-4-8`, specialized** ($0.0538, 6665 ms):

```latex
\innov &= \meas - \Hmat\,\pred{\est{\state}} \\
\Kgain &= \pred{\Pcov}\,\Hmat\T\left(\Hmat\,\pred{\Pcov}\,\Hmat\T + \Rcov\right)^{-1} \\
\upd{\est{\state}} &= \pred{\est{\state}} + \Kgain\,\innov \\
\upd{\Pcov} &= \left(\mat{I} - \Kgain\,\Hmat\right)\pred{\Pcov}
```

**Kimi K3, generic** (11.55 s): the same `\mathbf`/`\hat` idiom as Claude's generic.
**Kimi K3, specialized** (22.44 s): `\innov_k`, `\Kgain_k`, `\upd{\est{\state}}_k`, `\pred{\Pcov}_k`.

Counted mechanically over the four responses (book macros = `\innov \Kgain \Pcov \Hmat \Rcov \est
\pred \upd \state \meas \T \mat`; hand-rolled = `\mathbf \bm \hat \top`):

| response | book macros | hand-rolled |
|---|---|---|
| Claude generic      |  0 | **24** (19 `\mathbf`, 3 `\hat`, 2 `\top`) |
| Claude specialized  | 32 | **0** |
| Kimi generic        |  0 | **24** (19 `\mathbf`, 3 `\hat`, 2 `\top`) |
| Kimi specialized    | 31 | **0** |

Both models flip from zero book macros and 24 hand-rolled tokens to zero hand-rolled notation, off
one committed file. This is precisely the defect `RULES.md` MUST #2 exists to prevent, so the
chapter's A/B is measuring something the book itself enforces — and it is mechanically countable,
which is the point for §6.

The two generic answers are **not** byte-identical (`^\top` vs `^{\top}`, and spacing), but they are
equal after whitespace and brace normalization, and their hand-rolled counts match exactly at 24/24.
Worth stating carefully in the chapter: two different vendors' models converged on the same
un-specialized idiom, which is the cleanest possible evidence that the *default* is a shared
convention neither of them chose for this book.

One honest wrinkle already visible: Kimi subscripted `\pred{\est{\state}}_k`, Claude dropped the
time index entirely. Both are defensible; a rubric that scores "matches the book" must decide
whether the index is required, or the two arms get scored on a convention nobody wrote down.

---

## 5. Proposed harness design (no code written yet)

### 5.1 Layout

```
book/code/ch12/
  12_ab_harness.py        # runner: tasks x arms x models x repeats, fixed order
  12_ab_score.py          # scoring: mechanical checks + rubric aggregation
  tasks/12_tasks.yaml      # task definitions (see 5.3)
  arms/
    generic/README.txt     # intentionally empty of context
    specialized/CLAUDE.md  # generated from book sources (see 5.4)
    specialized/AGENTS.md  # byte-identical body to CLAUDE.md
  runs/                    # raw transcripts, one JSON per call  (COMMIT — see Q4)
  RECON.md                 # this file
book/figures/data/12_ab.npz + 12_ab.prov.json
```

`sandbox/arm-generic/` and `sandbox/arm-specialized/` already exist as the probe evidence behind
§2.4 and §4.4; they become `arms/` when the harness is built.

### 5.2 Execution model

For each (task, arm, model, repeat), in a **fixed deterministic order** (task-major, then arm, then
model, then repeat, so a partial run is always a balanced prefix):

1. Materialize the arm's cwd **outside the repo** — `mkdtemp()` under the system temp dir, copy in
   the arm's committed context files. **Never `cd` into the repo tree** (§2.3b: Claude loads
   `/Users/abduallahmohamed/book/CLAUDE.md` from any descendant).
2. Invoke the CLI with the exact argv in §2.1 / §3.1, `< /dev/null`, stderr to its own file, a
   per-call timeout (Claude 120 s, Kimi 300 s), and record wall clock around the call.
3. Write the **raw** stdout, stderr, argv, cwd manifest (sha256 of every context file), exit code
   and wall time to `runs/<task>__<arm>__<model>__r<N>.json` before any parsing. Parsing is a
   separate pass over disk, so a scoring bug never costs a re-run and a mid-run death costs one
   call (RULES.md MUST #11).
4. Arms differ by **exactly one thing**: whether the context file is injected. Same prompt bytes,
   same flags, same model, same repeat index.

### 5.3 Task file

```yaml
- id: ekf-update-notation
  prompt: |
    ...
  gold: |                      # reference answer, for the human/blind rubric
    ...
  mechanical:                  # every check is a named, re-runnable function
    - kind: latex_compiles     # render against book/preamble.tex, must exit 0
    - kind: macros_required    # \innov \Kgain \Pcov \Hmat \Rcov \est \pred \upd \T
      any_of: [...]
    - kind: macros_forbidden   # \mathbf \bm \hat \top  (RULES.md MUST #2)
    - kind: numeric            # value + tolerance + unit, for answer-bearing tasks
      expect: {nees_dof: 15, nis_dof: 3}
  rubric: [correctness, conventions, actionability]   # 0-3 each, blind
```

### 5.4 What goes in the specialized arm

Distilled from the book's own hard-truth files, and **generated by a committed script from those
files**, never retyped, so the arm cannot drift from the manuscript:

- `book/notation.tex` **verbatim** (70 lines, already proven to work in §4.4).
- The hard rules from `book/STYLEGUIDE.md`: voice, em-dash discipline, prose hygiene (no dataset
  names or part numbers in flowing narrative), the callout vocabulary by exact name.
- A term sheet from `agent-system/memory/shared-terms.md` — the canonical definitions (NEES/NIS and
  their dof rule, ARW/VRW units, health-flag bitmask, the frame conventions NED/FRD).
- The dataset/licence canon: which datasets are commercial-safe and which are excluded.
- The `nvmt`/`sim` package conventions: fixed seeds, `NVMT_FAST`, cache + prov.json discipline.

**Size discipline:** it is billed on every specialized call and it is the independent variable.
Target ≤ 8 k tokens, and the sidecar publishes its **sha256 and token count** so a reader knows
exactly what the specialization was. If it grows, "specialized" stops meaning one thing.

### 5.5 Scoring

**Mechanical first, and it is the load-bearing half.** LaTeX compile against the real
`book/preamble.tex`; required/forbidden macro counts; numeric answers against gold with a stated
tolerance and unit. These are reproducible by a reader with no model access, which is what makes
the chapter's claim checkable rather than anecdotal. One evaluator function per metric, called by
both the harness and any figure script — never two DRY copies (banked, this book's most expensive
defect shape).

**Rubric second, and it needs a ruling (Q3).** Blind scoring: arm and model labels stripped, order
shuffled under a fixed seed, scorer sees only prompt + response + gold. Three candidate scorers:

- **Human (the user).** Highest credibility, and a small matrix (6 tasks × 2 arms × 2 models × 3
  repeats = 72 items) is feasible if repeats are collapsed to a majority answer first.
- **A third model via CLI** (e.g. `--model sonnet`, or `haiku` for cost). Cheap and repeatable, but
  a Claude family member judging a Claude-vs-Kimi comparison is a conflict the book would have to
  disclose, and it makes the headline result depend on a third uncontrolled system.
- **Both**, with the model-vs-human agreement rate published as its own number. This is the
  honest option and it costs one extra pass; the agreement rate is itself a chapter-worthy result.

**Never report a bare mean.** Per-task rows, agreement rate across repeats, and P50/P90 for latency.
A verdict never ships without the quantity that sizes it.

### 5.6 Cache and provenance

`book/figures/data/12_ab.npz` (+ `_fast` arm) with a literal, non-computed filename in source, and
`12_ab.prov.json` carrying:

- `how_to_read` — including, explicitly: what the arms differ by; that Kimi cost is **unmeasurable**
  and no cross-model cost ratio may be derived; that Claude's model is *served*, Kimi's *requested*;
  that determinism was measured, not assumed, and the agreement rate is per task.
- `cli_versions`: `claude 2.1.240`, `kimi 0.38.0`. `model_ids`: `claude-opus-4-8`, `kimi-code/k3`.
- `arm_context_sha256` + token count; the full argv template for each arm; the run timestamp.
- `span`: the task list and R, so no two numbers printed side by side come from different corpora.
- Authoritative scalars for every number the prose or a caption will print, at full precision.
- Per-arm and per-model **arrays with their labels** (`headline_arrays`), not just scalars.

---

## 6. Candidate tasks (4–6; Edith/Neo finalize)

Drawn from the book's own system, each with a mechanical check that works without a model:

1. **`ekf-update-notation`** — write the EKF measurement update in book LaTeX. *Mechanical:*
   compiles against `preamble.tex`; uses `\innov \Kgain \Pcov \Hmat \Rcov \est \pred \upd \T`;
   zero `\mathbf`/`\bm`/`\hat`/`\top`. **Already proven to separate the arms on both models (§4.4).**
2. **`nees-nis-dof`** — NEES/NIS degrees of freedom for the 15-state filter and a 3-D GNSS update,
   plus which chi-square gate the book uses. *Mechanical:* exact integers 15 and 3; names the book's
   95/99 convention rather than inventing a local one. *Caveat:* both arms got the integers right in
   §4.1, so this task discriminates only on the **convention** half — keep it for that, or drop it.
3. **`allan-to-arw`** — given an Allan deviation read at τ=1 s, state the angle random walk in the
   book's units. *Mechanical:* numeric value within tolerance **and the unit string exactly**
   (deg/√h vs °/s/√Hz is the whole point); a generic agent typically answers in the wrong unit
   family.
4. **`cold-start-diagnosis`** — given a real cold-start log excerpt (position error flat at the
   sensor floor, heading σ 60°→6° over ~53 s), name what is actually uncertain and why position
   error is the wrong place to look. *Mechanical:* must name heading/yaw observability and must
   **not** claim position divergence. This is a genuine book finding (Ch6/Ch10), so a generic agent
   has no way to know it.
5. **`nvmt-cache-contract`** — write the emitter stub for a new cached result. *Mechanical:* literal
   (non-f-string) cache filename; writes a `.prov.json`; records the span; publishes an
   authoritative scalar; honours `NVMT_DATA_DIR` for writes while reading committed origins from a
   separate dir; fixed seed.
6. **`dataset-licence`** — "which dataset should the pedestrian case study use, and why not KITTI or
   RoNIN?" *Mechanical:* names ULISS/Etalab; flags NC licences as disqualifying for a book that is
   sold. Tests a *policy* the specialized arm carries and the generic arm cannot guess.

Tasks 1, 3, 4, 5 are the strong ones — each has a mechanical check that a generic agent fails for a
reason the chapter can explain. Task 2 is weak on current evidence and task 6 is the easiest to
"guess right" for the wrong reason.

---

## 7. Open questions for Maestro

- **Q1 — model IDs.** Pin `claude-opus-4-8` (the model the user named, 1M ctx) and `kimi-code/k3`?
  Note `--model opus` means `claude-opus-5`, so "we used Opus 4.8" requires the full ID. Confirm.
- **Q2 — tool policy.** Adopt the prompt-only design (§3.4 option 1): Claude `--tools ""`, Kimi
  tools verified-zero from the transcript, asymmetry stated in prose? This is my recommendation.
- **Q3 — who scores the rubric?** Human, a third model via CLI, or both with the agreement rate
  published? I recommend both; it is the only option that makes the rubric auditable.
- **Q4 — are `runs/` transcripts committed?** My recommendation: **yes, commit them.** They are
  small (a few hundred KB of JSON), they are the evidence behind every number the chapter prints,
  and a reader without model access can re-score them. Two conditions: strip nothing but confirm no
  credential ever appears in argv (none does — auth is OAuth/keychain, no key is passed), and add
  `book/code/ch12/runs/**` to the repo rather than `.gitignore`. If Maestro prefers them out of git,
  the cache + sidecar must then carry per-item scores, not just aggregates.
- **Q5 — effort/thinking parity.** Kimi K3 defaults to `effort = "high"`; Claude has `--effort`
  (low/medium/high/xhigh/max) and the harness currently passes none. Pin both, or leave both at
  default and state it? Pinning is more defensible; leaving default is more like what a reader does.
- **Q6 — R (repeats).** Cost is not a constraint (§4.3: R=5 over 6 tasks ≈ $3.30 on the Claude
  side). Latency needs R≥5 to be publishable at all, and the Kimi 10x outlier says the same. R=5?

---

## 8. Reproducing this recon

Sandbox retained at `book/code/ch12/sandbox/` (20 KB):

- `arm-generic/README.txt` — intentionally context-free.
- `arm-specialized/CLAUDE.md` + `AGENTS.md` — the §4.4 specialized context, generated from
  `book/notation.tex`.

No credential, token or key was printed or written at any point. `~/.kimi-code/config.toml` was read
to enumerate model IDs; its `api_key` / oauth `key` values were redacted at the point of reading and
never left the shell.
