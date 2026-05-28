# V13a Micro-Module Decomposition

Date: 2026-05-04

## Goal

Decompose the `ordinary`-section changes from `v7.2` to `v13a` into a small set of independently testable micro-modules, then judge which module is most worth testing next.

Compared prompts:

- [improved_v7_2_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v7_2_prompt.txt)
- [improved_v13a_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v13a_prompt.txt)

Relevant later probes:

- [v15_five_way_review.md](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/experiment_outputs/comparison_tables/v15_five_way_review.md)

## Raw Difference Summary

Under fixed rule gate and fixed few-shot block, `v13a` changes only the `ordinary` policy presentation:

1. `Ordinary execution policy` becomes `Ordinary decision order`
2. `No-action` is moved earlier
3. The clarification condition is absorbed into the new decision order
4. The ambiguity wording itself is unchanged
5. The direct-action defaults are unchanged

So the remaining candidate “active ingredients” are all about **decision ordering**, not about new task knowledge.

## Proposed Micro-Modules

### Module A: No-Action Priority

Definition:

- explicitly decide `already satisfied / impossible / out of scope / serious health issue` before clarification

Minimal text shape:

- “Before deciding whether to clarify, first check whether the goal is already satisfied or the intended action is currently impossible.”

Evidence from later probes:

- partially tested by `v15`
- outcome:
  - preserves `qwen ordinary` relatively well
  - preserves `gemma2 rule` relatively well
  - does **not** recover the large `gemma2 ordinary` gain of `v13a`

Interpretation:

- safe
- useful, but not sufficient

### Module B: Direct-Act-Before-Clarify Framing

Definition:

- explicitly present ordinary-mode choice as:
  - no action first
  - then direct action if one dominant remedy is clear
  - only then clarification

What changes relative to `v7.2`:

- not just a reminder about no-action
- but a stronger overall priority order:
  - `no action -> direct action -> clarify`

Why this matters:

- `v7.2` currently says:
  - “Execute directly when one dominant supported remedy is clear.”
- `v13a` turns this into a three-step sequence

Interpretation:

- this is a broader structural framing than Module A
- it may be the real reason `gemma2 ordinary` improved so much in `v13a`
- but it may also be a major reason `qwen ordinary` dropped

Risk:

- medium-high

Potential reward:

- high

### Module C: Clarification Condition Absorbed into Decision Order

Definition:

- move
  - “Clarify only when ... two supported ordinary actions remain equally plausible”
  from the separate `Clarification policy` block into the main decision-order block

Why separate it from Module B:

- this changes where the “clarify threshold” is cognitively presented
- even if the wording stays nearly the same, making it part of the main decision flow may change how small models prioritize it

Interpretation:

- likely part of the broader `v13a` effect
- but probably weaker on its own than Module B

Risk:

- medium

Potential reward:

- medium

## Which Modules Have Already Been Indirectly Tested?

| Module | Already partly tested? | Best related version | Takeaway |
| --- | --- | --- | --- |
| A. No-action priority | yes | `v15` | safe but not sufficient |
| B. Direct-act-before-clarify framing | not cleanly isolated | `v13a` | likely high-value, still unisolated |
| C. Clarification condition inside decision order | not cleanly isolated | `v13a` | plausible secondary contributor |

## Most Likely Causal Reading

The current evidence suggests:

1. **Module A alone is not enough.**
   - `v15` preserved the strong slices well
   - but did not produce the `gemma2 ordinary` jump

2. **The main effective part of `v13a` is likely the broader priority framing, not just no-action priority.**
   - this points most strongly toward Module B

3. **Module C is probably supportive, but less likely to be the primary driver by itself.**
   - it is better viewed as a refinement to Module B than as the first standalone test

## Recommendation: What To Test Next

The next most worthwhile single-module test is:

### Test Module B next

Reason:

- it is the strongest remaining candidate for explaining the `gemma2 ordinary` gain in `v13a`
- it has not yet been cleanly isolated
- Module A has already been tested and shown to be insufficient

What this means in practice:

- keep `v7.2` as the base
- keep rule gate unchanged
- keep few-shot block unchanged
- keep ambiguity wording unchanged
- change only the top ordinary framing so that:
  - no action is considered first
  - direct action is explicitly the default second step when one dominant remedy exists
  - clarification is left as the last resort

### Do **not** test Module C alone first

Reason:

- lower likely payoff than Module B
- more likely to produce ambiguous interpretation

## Proposed Next Version Logic

If we make the next prompt version after `v15`, it should be:

- a **Module-B-focused** variant
- broader than `v15`
- narrower than full `v13a`

That is the cleanest next experiment if the research goal is still:

> identify the smallest ordinary decision-order change that recovers part of `v13a`'s `gemma2 ordinary` gain without sacrificing the overall unified-prompt balance.
