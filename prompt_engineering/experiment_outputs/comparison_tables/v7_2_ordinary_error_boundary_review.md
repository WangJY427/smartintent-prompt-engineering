# V7.2 Ordinary Error Boundary Review

Date: 2026-05-03  
Goal: identify **semantic decision boundaries**, not sentence-level patches, for the next unified-prompt iteration after `v7.2`.

## Scope

Reviewed sources:

- [qwen2.5:3b ordinary v7.2 predictions](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/experiment_outputs/final_eval/ordinary/improved_v7_2_predictions.json)
- [gemma2:2b ordinary v7.2 predictions](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/experiment_outputs/gemma2_eval/ordinary/improved_v7_2_predictions.json)
- [gemma3:4b ordinary v7.2 predictions](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/experiment_outputs/gemma3_eval/ordinary/improved_v7_2_predictions.json)
- [gemma2:9b ordinary v7.2 predictions](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/experiment_outputs/gemma2_9b_eval/ordinary/improved_v7_2_predictions.json)

Review method:

- manually inspected repeated failures
- grouped them into **semantic boundary classes**
- excluded pure parameter-mismatch issues from the main refinement priority

## High-Frequency Boundary Classes

These are the most repeated and most structurally meaningful failure classes.

| Boundary class | Rough repeated count | Typical failure pattern | Cross-model pattern | Refinement value | Memorization risk |
| --- | ---: | --- | --- | --- | --- |
| Clear present-tense insufficiency with one dominant remedy | about 41 | model clarifies when it should directly act | very strong across all 4 models | very high | low |
| Current-state-constrained remedy arbitration / no-op | about 57 | model ignores a state constraint and executes or clarifies incorrectly | strong across all 4 models | very high | low-medium |
| Mild discomfort with two plausible remedies | about 27 | model executes too early instead of clarifying | strong across all 4 models | medium-high | medium |
| Coffee / hot-water choice-timing ambiguity | about 30 | model executes too early or no-ops instead of asking the right question | strong across all 4 models | medium | medium |
| Lifestyle / companionship / bedtime scene inference | about 12 | model misses a more social or scenario-driven ordinary intent | present but less stable | low | high |

Notes:

- Counts are rough and derived from repeated failure clusters, not strict mutually exclusive labels.
- The last category is intentionally deprioritized because it is more dataset-shaped and easier to overfit.

## Boundary 1: Clear Present-Tense Insufficiency -> Direct Action

### What this boundary is

When the user clearly expresses a **current insufficiency** and one supported remedy is obviously dominant, the model should act directly instead of clarifying.

### Repeated examples

- low visibility:
  - `It’s a bit hard to see`
  - `I can barely see in here`
  - `It's getting hard to see my book in here`
  - `My eyes are straining to see the newspaper on the table`
- strong current air problem:
  - `The air feels really heavy and uncomfortable`
  - `The air feels bad in here`
  - `My skin feels very itchy and the air is dry`

### Typical wrong behavior in `v7.2`

- asks a clarification question when the reference expects direct execution
- underreacts to strong current insufficiency

### Why this is a good next-step target

- very repeated
- semantically general
- can be described as a rule about **severity + dominant remedy**
- low risk of turning into sentence memorization

### Best abstract formulation

- if the current complaint clearly indicates an immediate deficit and one device action is the dominant safe remedy, act directly
- do not clarify just because a second action is theoretically possible

## Boundary 2: Current-State-Constrained Arbitration -> Direct Action or No-Op

### What this boundary is

The user complaint alone is not enough. The correct decision depends on **current_state constraints** that make one remedy dominate or make action impossible.

### Repeated examples

- air / noise arbitration:
  - `It feels a bit stuffy and noisy`
  - `It’s quite noisy outside today`
  - `It’s a bit noisy, I’d like it quieter`
- impossible execution:
  - `The floor looks a bit dirty` with low robot battery
  - `I’d like a coffee now` with insufficient water or beans
  - `I will be using hot water soon` when already on and ready

### Typical wrong behavior in `v7.2`

- executes cleaning even when the vacuum cannot run
- executes coffee when resources are insufficient
- clarifies or picks the wrong device when outdoor conditions should force one clear air/noise remedy

### Why this is a good next-step target

- highly repeated
- directly tied to `current_state`, which is central to the task
- improves understanding rather than lexical matching

### Best abstract formulation

- if state constraints remove one option, do not keep both options alive in clarification
- if the target state is already satisfied, no-op
- if execution is impossible, no-op with explanation

## Boundary 3: Mild Discomfort + Two Plausible Remedies -> Clarify

### What this boundary is

When the complaint is **mild** and there are genuinely two plausible ordinary remedies, the model should clarify rather than execute too aggressively.

### Repeated examples

- `It feels a little warm`
- `The light is a bit too strong`
- `The sun is a bit much today`
- some `a bit dim` / `slightly bright` cases

### Typical wrong behavior in `v7.2`

- jumps directly to AC, curtains, or purifier
- misses that the reference prefers clarification in mild two-option situations

### Why this is only the third priority

- it matters
- but it is easier to overcorrect and hurt stronger models
- earlier experiments showed that broad ordinary-side clarification rewrites can damage rule behavior indirectly

### Best abstract formulation

- if the complaint is mild and both remedies remain equally plausible after checking state, clarify
- if one option is clearly safer or more direct, do not clarify

## Lower-Priority or High-Risk Classes

These should **not** be first-wave targets.

### Coffee / hot-water conversational timing

Why deprioritize:

- repeated, but partly tied to specific dataset interaction style
- easy to overfit with phrase-level fixes
- better treated only after the three boundaries above are cleaner

### Lifestyle / companionship / bedtime scene inference

Examples:

- `I'm feeling a bit lonely and it's too quiet here`
- `I’m going to bed now`

Why deprioritize:

- these are behaviorally richer and more subjective
- prompt fixes here are more likely to become dataset-shaped
- not ideal for the first narrow refinement pass

## Recommended Next-Step Boundary Set

The most worthwhile 3 boundaries to touch next are:

1. **Clear present-tense insufficiency -> direct action**
2. **Current-state-constrained arbitration / already satisfied / impossible -> direct action or no-op**
3. **Mild discomfort + dual plausible remedies -> clarify**

This set is best because:

- it is high-frequency
- it is semantically general
- it is explainable as decision-boundary refinement
- it has lower memorization risk than phrase-by-phrase patches

## Concrete Prompt-Editing Strategy

If we proceed to a new version, the change should stay very small:

- add at most a few short bullets to ordinary mode
- add at most 1-2 representative few-shot examples
- do not expand lexical synonym lists aggressively
- do not touch the rule gate

The intended edit style should be:

- “if X semantic condition holds, choose Y decision mode”

not:

- “if the user says this exact phrase, output this exact action”

## Bottom Line

The next version should not be framed as:

- “fix `stuffy`”
- “fix `a bit dim`”
- “fix `hard to see`”

It should be framed as:

- refine **three decision boundaries**:
  - direct action under clear current insufficiency
  - no-op / forced choice under state constraints
  - clarification only for genuinely mild dual-remedy cases
