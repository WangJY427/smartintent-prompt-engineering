# Unified Prompt Candidate Review

Date: 2026-05-03  
Scope: compare unified-prompt candidates `v5`, `v7.2`, `v8`, `v10` under the shared-prompt research goal.

## Method

To make the comparison more research-oriented, this review uses a compact task-effectiveness score:

`task_score = mean(IU, DI, CH, APC)`

Reason:

- `OFC` and `LC` are near ceiling for most runs, so they are weak discriminators.
- `IU`, `DI`, `CH`, and `APC` capture the core trade-off we kept observing: intent understanding, device inference, clarification behavior, and actionable parameter completion.

Two evidence levels are reported separately:

1. **Full 4-model evidence**: versions with complete evaluations on all four models and both datasets.
2. **Legacy common-subset probe evidence**: kept only to interpret older exploratory branches (`v8`, `v10`) that were never fully completed.

Important note:

- The label **`v7.2`** below now refers to the fully completed version generated from [improved_v7_2_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v7_2_prompt.txt), not just the earlier targeted probe branch.

## Table A: Full 4-Model Evidence

This is now the main decision table, because both `v5` and `v7.2` have complete 8-run evidence.

| Version | Coverage | 4-model ordinary avg | 4-model rule avg | 8-run overall avg | Worst ordinary run | Worst rule run | Collapse risk | Pareto status | Read |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| v5 | complete | 0.4845 | 0.5382 | 0.5114 | 0.4010 | 0.0556 | low-medium | frontier | Stable and balanced, but weak on `gemma2:2b rule` |
| v7.2 | complete | 0.4938 | 0.6933 | 0.5935 | 0.3539 | 0.5972 | low | frontier | Strongest overall unified candidate so far; only clear weakness is `gemma2:2b ordinary` |

Interpretation:

- `v7.2` is now stronger than `v5` on:
  - ordinary average
  - rule average
  - overall average
  - worst rule run
- `v5` remains stronger only on:
  - worst ordinary run

What this means in practice:

- `v5` is no longer the best complete-evidence candidate overall.
- `v7.2` is now the best complete-evidence candidate **if the goal is maximizing shared-prompt performance across the whole model set**.
- `v5` still matters because it shows a more conservative ordinary-mode regime, especially for the smallest model.

## Table B: Legacy Common-Subset Probe Evidence

These rows are still useful for interpreting older exploratory branches, but they are no longer the main decision basis.

Shared coverage:

- `qwen2.5:3b` ordinary
- `gemma2:2b` ordinary
- `gemma2:2b` rule

| Version | Coverage | qwen ordinary | gemma2:2b ordinary | gemma2:2b rule | Subset avg | Worst run | Collapse risk | Pareto status | Read |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| v5 | subset from full eval | 0.4678 | 0.4010 | 0.0556 | 0.3081 | 0.0556 | medium | frontier | Strong ordinary baseline, but almost unusable `gemma2:2b rule` |
| v7.2 | subset from full eval | 0.5322 | 0.3539 | 0.5972 | 0.4944 | 0.3539 | low | frontier | Best balance on the historically difficult subset |
| v8 | targeted probe | 0.4950 | 0.4381 | 0.1157 | 0.3496 | 0.1157 | high | frontier | Strong `gemma2:2b ordinary`, but rule collapses again |
| v10 | targeted probe | 0.4579 | 0.3019 | 0.5787 | 0.4462 | 0.3019 | medium | dominated | Recovers rule, but worse than `v7.2` on all shared runs |

Dominance note:

- `v10` is dominated by `v7.2` on the common subset.
- `v8` remains interesting only as evidence that ordinary-mode simplification can help `gemma2:2b ordinary`, but it is not a viable unified prompt candidate.

## Pareto Frontier

### Under full 4-model complete evidence

Current frontier:

- `v5`
- `v7.2`

Why both remain on the frontier:

- `v7.2` is better on averages and on rule robustness.
- `v5` is still better on the single worst ordinary run.

But the decision weight is no longer symmetric:

- If the research criterion is **average shared-prompt improvement without catastrophic failure**, `v7.2` is the stronger candidate.
- If the criterion overweights **small-model ordinary conservatism**, `v5` still provides a useful lower-risk reference point.

### Under the shared targeted subset

Current frontier:

- `v5`
- `v7.2`
- `v8`

Excluded:

- `v10` is not on the frontier because `v7.2` is better on all three shared probe runs.

Why the frontier still matters:

- `v5` represents the older stable ordinary-heavy regime.
- `v7.2` represents the best current full-evidence compromise.
- `v8` shows the upper bound of what ordinary-side simplification can do for `gemma2:2b ordinary`, but also demonstrates the danger of touching rule behavior too aggressively.

## What the Results Now Say

With `v7.2` fully completed, the core picture is clearer than before:

- The earlier claim that `v5` was the best complete-evidence candidate is no longer true.
- `v7.2` now has the strongest complete-evidence average performance among all unified prompts we fully ran.
- The remaining bottleneck is highly localized:
  - `gemma2:2b ordinary`

This is important, because it changes the optimization story from:

- “We need to decide whether to stay with `v5` or gamble on `v7.2`”

to:

- “`v7.2` is already the leading full-evidence candidate; now we need to repair one narrow ordinary-mode weakness without damaging its rule gains.”

The trade-off still exists, but it is now much better bounded:

- strong rule gating helps small-model rule behavior
- too much ordinary-mode directness can undo those gains
- but `v7.2` shows that a high-performing shared compromise is achievable

## Recommendation for Next Prompt Iteration

### Recommendation 1: use `v7.2` as the sole optimization base

This is now the clearest conclusion from the full evidence.

Why:

- It has the best full ordinary average: `0.4938`
- It has the best full rule average: `0.6933`
- It has the best full overall average: `0.5935`
- It removes the disastrous `gemma2:2b rule` weakness that made `v5` structurally limited

So the next unified prompt should not be framed as:

- “choose between `v5` and `v7.2`”

It should now be framed as:

- **“improve `v7.2` without disturbing its rule-side gains”**

### Recommendation 2: target only `gemma2:2b ordinary`

The next safe optimization target is now very specific:

- raise `gemma2:2b ordinary task_score` from `0.3539`
- ideally toward or above `v5`’s `0.4010`

What should not be changed first:

- the future-cue gate
- the hard prohibition against entering rule without explicit future intent
- the current rule formatting constraints

Reason:

- once `v7.2` was fully validated, it became clear that its main value is rule-side robustness across all four models
- breaking that to chase ordinary gains would be strategically backwards

### Recommendation 3: ordinary-side edits should be small, local, and subtractive

The data argues against another major architecture rewrite.

What to try next:

1. Shorten ordinary-mode decision rules for current-state complaints.
2. Reduce unnecessary clarification for mild but still actionable discomfort.
3. Separate a tiny `no-op / already satisfied / impossible` block from the main ordinary action logic.
4. Use concrete device-action defaults earlier, with less explanatory prose.

What not to try next:

- more routing logic
- more multi-stage gating
- longer conceptual framing
- adding many more examples

Why:

- `v8`, `v9`, and `v10` already showed that extra architecture tends to increase fragility rather than improve unified performance.

### Recommendation 4: adopt a strict acceptance rule for the next version

Before accepting any `v11`-style candidate:

- `gemma2:2b rule` must stay at or above `0.55` task_score
- `qwen ordinary` must stay at or above `0.50` task_score
- `gemma2:2b ordinary` must improve relative to `0.3539`
- if rule robustness drops materially, reject the version immediately

This keeps the optimization aligned with the actual bottleneck instead of reopening solved problems.

## Suggested Next-Version Strategy

The clearest next-step strategy is:

> Build the next version as a narrow ordinary-only refinement of `v7.2`, explicitly borrowing only the minimum useful ordinary-side simplification signals that helped `v8`, while freezing the current `v7.2` rule gate and rule output discipline.

In plainer terms:

- keep `v7.2` rule behavior
- borrow a little ordinary directness from the `v8` family
- do not reopen the gate design

## Suggested Research Framing

A stronger report conclusion now would be:

> Unified prompt engineering can produce substantial cross-model gains with a single shared prompt. In our local-model setting, the best overall candidate (`v7.2`) improves both ordinary and rule-task averages over the earlier stable baseline (`v5`), while leaving one concentrated weakness in small-model ordinary-task handling.

That is stronger than the earlier trade-off-only story, because now you can say:

- the unified-prompt objective is achievable
- the gains are substantial, not marginal
- the remaining limitation is localized rather than global

## Bottom Line

- **Best complete-evidence candidate today:** `v7.2`
- **Best optimization base today:** `v7.2`
- **Main remaining weakness:** `gemma2:2b ordinary`
- **Most likely next profitable direction:** ordinary-only simplification on top of `v7.2`, while freezing the current rule gate
