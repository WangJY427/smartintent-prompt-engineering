# V7.2 vs V12a vs V13 Ordinary-Section Diff Analysis

Date: 2026-05-04  
Goal: isolate which changes in the `ordinary` region most plausibly explain:

- `gemma2:2b ordinary` improvement
- `qwen2.5:3b ordinary` decline
- `gemma2:2b rule` decline

## Scope

Compared prompt files:

- [improved_v7_2_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v7_2_prompt.txt)
- [improved_v12a_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v12a_prompt.txt)
- [improved_v13_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v13_prompt.txt)

Compared metric slices:

- `qwen2.5:3b ordinary`
- `gemma2:2b ordinary`
- `gemma2:2b rule`

Task score used below:

- `task_score = mean(IU, DI, CH, APC)`

## Metrics Snapshot

| Version | qwen ordinary | gemma2 ordinary | gemma2 rule |
| --- | ---: | ---: | ---: |
| `v7.2` | `0.5322` | `0.3539` | `0.5972` |
| `v12a` | `0.5000` | `0.3119` | `0.6111` |
| `v13` | `0.5111` | `0.2935` | `0.5213` |

Secondary output-stability signals:

- `v7.2 gemma2 ordinary`: `OFC 1.0000`, `LC 1.0000`
- `v12a gemma2 ordinary`: `OFC 1.0000`, `LC 1.0000`
- `v13 gemma2 ordinary`: `OFC 0.9130`, `LC 0.9130`

## Structural Comparison

### 1. `v7.2`

Ordinary section shape:

- one short execution rule:
  - direct act when one dominant remedy is clear
- one direct-action defaults block
- one ambiguity block with three device families
- separate clarification policy
- separate no-action policy
- no extra ordinary boundary bullets

Few-shot balance:

- ordinary examples: 6
- rule examples: 6

Interpretation:

- strongest balance between ordinary and rule signaling
- ordinary policy is not especially compressed, but the prompt keeps a stable exemplar ratio

### 2. `v12a`

Change relative to `v7.2`:

- adds two short abstract boundary bullets ahead of ambiguity cases:
  - immediate insufficiency + dominant remedy -> direct act
  - impossible/already satisfied option -> do not clarify between options
- keeps the few-shot structure unchanged

Few-shot balance:

- ordinary examples: 6
- rule examples: 6

Interpretation:

- pure policy-layer addition
- no exemplar-ratio shift
- safest test of “can abstract bullets alone help”

Observed result:

- `gemma2:2b rule` slightly improved
- both ordinary slices declined

Most plausible reading:

- these extra bullets did not give enough actionable simplification for ordinary tasks
- but they also did not materially steal attention from rule behavior

### 3. `v13`

Intended change:

- no new capability rules
- compress and reorder ordinary policy

Actual change set:

- replaces `Ordinary execution policy` with a three-step `Ordinary decision order`
- rewrites ambiguity bullets into shorter “clarify only when both options still reasonable” form
- moves no-action before clarification
- adds “do not keep an impossible or already-satisfied option alive in clarification”

But `v13` also changed the few-shot mix:

- ordinary examples: `6 -> 7`
- rule examples: `6 -> 3`

Specific few-shot shifts:

- removed no-action ordinary example:
  - `"I will be using hot water soon," but the water heater is already on and ready.`
- added direct-action ordinary examples:
  - `"I will be using hot water soon."`
  - `"The floor looks a bit dirty."`
  - `"The air feels dry today."`
- removed rule examples:
  - `"Don't ever let the room get this cold again."`
  - `"Whenever the air isn't fresh, just turn on the cleaner."`
  - `"Keep the house sealed if it's like this."`
- removed health/no-action example:
  - `"My chest feels tight and I am not feeling well."`

## Key Finding: `v13` Is Not a Pure Compression Test

This is the most important conclusion from the comparison.

Although `v13` was intended as an `ordinary compression / deconfliction` variant, it also changed the prompt's exemplar distribution substantially:

- more ordinary direct-action exemplars
- fewer rule exemplars
- fewer no-action exemplars

So the `v13` outcome should not be interpreted as:

- “compression alone hurts rule”

Instead, the safer interpretation is:

- `v13` combines compression **plus** a strong exemplar-ratio shift toward ordinary direct action

That makes `v13` partially confounded.

## Most Plausible Causal Links

### A. Why did `gemma2:2b rule` fall from `0.5972` to `0.5213`?

Most plausible drivers:

1. Rule exemplar coverage was cut from 6 to 3.
2. Several distinct future-rule patterns disappeared:
   - future cold
   - future stale-air automation
   - future “keep sealed” / outdoor pollution logic
3. Ordinary exemplars became more direct-action heavy.

Interpretation:

- the small model likely relies heavily on exemplar balance
- reducing rule examples while increasing ordinary action examples weakens rule selection even if the textual rule gate is unchanged

This is consistent with the broader project finding:

- `gemma2:2b` is highly sensitive to prompt-internal signal balance between ordinary and rule

### B. Why did `qwen ordinary` decline from `0.5322` to `0.5111`?

Most plausible drivers:

1. The ambiguity guidance was compressed into shorter “clarify only when both still reasonable” bullets.
2. The no-action example for already-satisfied hot water was removed.
3. The ordinary policy became structurally cleaner, but less semantically specific than `v7.2`.

Interpretation:

- `qwen` seems to benefit from the slightly richer explicitness in `v7.2`
- compression reduced some disambiguation detail that was helping ordinary-task consistency

This fits the pattern seen earlier:

- stronger models often tolerate or benefit from more explicit boundary wording
- smaller models more often benefit from shorter prompts, but not if exemplar balance shifts too far

### C. Why did `gemma2:2b ordinary` also decline, instead of improve?

Important correction:

- based on the final saved summaries, `gemma2:2b ordinary` did **not** improve in `v13`
- it dropped from `0.3539` to `0.2935`

Most plausible drivers:

1. compression reduced some helpful local specificity from `v7.2`
2. the changed few-shot set increased direct-action bias, but not in a way that translated into cleaner execution
3. output-format stability also fell:
   - `OFC/LC` dropped below 1.0

Interpretation:

- for `gemma2:2b`, `v13` was not simply “shorter and therefore easier”
- the changed wording and changed exemplar mix likely made the model less stable overall

## What This Means for `v13a`

If we do a `v13a`, the safe lesson is:

- do **not** use `v13` as-is as evidence that compression is bad
- do **not** use `v13` as a basis for more ordinary-side direct-action examples

Instead, the clean next-step design should preserve:

- the `v7.2` few-shot count
- the `v7.2` rule-example variety
- the `v7.2` no-action example coverage

If we want to test compression again, it should be a stricter ablation:

1. keep the few-shot block byte-for-byte identical to `v7.2`
2. only edit the ordinary policy text above it
3. avoid changing example semantics, counts, or ordinary/rule ratio

## Most Actionable Bottom Line

The comparison does **not** support the conclusion:

- “ordinary compression itself caused rule decline”

The stronger conclusion is:

- `v13` changed both policy wording and exemplar balance
- the exemplar-balance shift is a highly plausible reason for:
  - `gemma2:2b rule` decline
  - `qwen ordinary` decline
  - `gemma2:2b` output-format instability

Therefore, if the next step is `v13a`, the right target is:

- a **true** `v7.2 ordinary compression / deconfliction` ablation
- with **no few-shot changes at all**

## Recommendation

Before writing `v13a`, keep these constraints:

1. Start from `v7.2`, not from `v13`.
2. Freeze the entire few-shot block exactly.
3. Freeze the rule gate exactly.
4. Only compress or reorder the ordinary policy text.
5. Keep no-action and clarification semantics intact unless explicitly testing one line.

That will let the next experiment answer the right research question:

> Can policy-level ordinary compression help a unified prompt, without the result being confounded by exemplar-ratio changes?
