# V13a Minimal Effective Diff Analysis

Date: 2026-05-04

## Goal

Identify the **smallest likely effective ordinary-text change** in `v13a` relative to `v7.2`, then extract only that part to design the next candidate.

Compared prompts:

- [improved_v7_2_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v7_2_prompt.txt)
- [improved_v13a_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v13a_prompt.txt)

## Actual Textual Differences in the Ordinary Section

Under fixed rule gate and fixed few-shot block, `v13a` differs from `v7.2` in only a few ways:

1. `Ordinary execution policy` becomes a 3-step `Ordinary decision order`
   - no-action first
   - direct action second
   - clarification third

2. The no-action block is moved **above** the ambiguity cases.

3. The sentence
   - `Clarify only when ... two supported ordinary actions remain equally plausible`
   is removed from `Clarification policy` and absorbed into the new decision-order block.

4. The ambiguity-family wording itself is unchanged.

5. The direct-action defaults are unchanged.

So the meaningful difference is **not** new device logic or new semantic examples.  
It is a change in **decision priority presentation**.

## Interpreting the Ablation Chain

### `v13a`

Observed outcome:

- `qwen ordinary`: down
- `gemma2 ordinary`: strongly up
- `gemma2 rule`: preserved

Interpretation:

- the weakest model likely benefited from the more explicit priority ordering
- especially from seeing no-action / impossible / already-satisfied conditions earlier

### `v13b`

Observed outcome:

- added only one short current-state reminder
- did not reproduce the `v13a` gain

Interpretation:

- a very light reminder is too weak
- merely mentioning `current_state` before clarification is not enough

### `v14`

Observed outcome:

- explicitly added a new state-constrained ordinary block
- did not materially improve `gemma2 ordinary`
- weakened `gemma2 rule`

Interpretation:

- adding a separate new semantic block is not the right move
- it likely adds new competition rather than borrowing the useful part of `v13a`

## Most Likely Effective Core in `v13a`

The most plausible “effective core” is:

> **front-loading no-action priority before ambiguity resolution**

More concretely:

- first decide whether the goal is already satisfied
- first decide whether the intended action is impossible
- only then consider whether clarification is needed

Why this is the strongest candidate:

- it is the most structurally salient new ordering signal in `v13a`
- it helps exactly the high-frequency weak boundary family:
  - already satisfied
  - impossible
  - state removes one option
- it does not require new examples
- it does not require new device-specific wording

By contrast, the following are **less likely** to be the true effective core:

- generic current-state reminders alone
- global ordinary compression alone
- adding new state-constrained ordinary bullets as a separate block

Those either underperformed (`v13b`) or hurt the trade-off (`v14`).

## Next Candidate Extracted from This Analysis

Based on this reasoning, the next version should:

- keep `v7.2` as the base
- keep rule gate unchanged
- keep few-shot block unchanged
- keep ambiguity wording unchanged
- keep direct-action defaults unchanged
- add only a **small no-action-priority signal** ahead of clarification

This is implemented as:

- [improved_v15_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v15_prompt.txt)

## V15 Design Logic

`v15` borrows only the smallest likely useful part of `v13a`:

1. before deciding whether to clarify, check whether:
   - the goal is already satisfied
   - the intended action is currently impossible
2. if either holds, return no action before clarification

This is intentionally narrower than `v13a` and avoids:

- full decision-order rewriting
- new state-constrained ordinary blocks
- any few-shot or rule-side changes

## Working Hypothesis for V15

If our causal interpretation is right, `v15` should ideally:

- preserve `gemma2:2b rule` close to `v7.2`
- preserve `qwen ordinary` better than `v13a`
- recover some fraction of the `gemma2 ordinary` gain that `v13a` achieved

If it fails, that will suggest the useful part of `v13a` is not just no-action prioritization, but a broader ordinary decision-order reformatting that may be harder to isolate without paying a `qwen` cost.
