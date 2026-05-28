# V13a Current-Dataset Probe Review

Date: 2026-05-04

Goal:

- evaluate a **true** `v13a` ablation
- keep `v7.2` rule gate unchanged
- keep the entire `v7.2` few-shot block unchanged
- modify only the ordinary-policy text above the few-shot block

## What Changed in `v13a`

Base:

- [improved_v7_2_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v7_2_prompt.txt)

Variant:

- [improved_v13a_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v13a_prompt.txt)

Guaranteed controls:

- rule prefix before `Ordinary output format:` is byte-identical to `v7.2`
- everything from `Few-shot examples:` onward is byte-identical to `v7.2`

So `v13a` is a clean test of:

- ordinary-policy compression / reordering only

## Evaluation Scope

Current local datasets:

- ordinary: `101` samples
- rule: `54` samples

Probe slices:

- `qwen2.5:3b ordinary`
- `gemma2:2b ordinary`
- `gemma2:2b rule`

## Results

Task score:

- `task_score = mean(IU, DI, CH, APC)`

| Version | qwen ordinary | gemma2 ordinary | gemma2 rule |
| --- | ---: | ---: | ---: |
| `v7.2` current | `0.5644` | `0.3193` | `0.6065` |
| `v13a` | `0.4981` | `0.4224` | `0.6111` |

Detailed metrics:

### `qwen2.5:3b ordinary`

- `v7.2`: `IU 0.5545 / DI 0.5743 / CH 0.7129 / APC 0.4158`
- `v13a`: `IU 0.4752 / DI 0.4950 / CH 0.7030 / APC 0.3762`

### `gemma2:2b ordinary`

- `v7.2`: `IU 0.3465 / DI 0.3663 / CH 0.3069 / APC 0.2574`
- `v13a`: `IU 0.4158 / DI 0.4158 / CH 0.4158 / APC 0.3366`

### `gemma2:2b rule`

- `v7.2`: `IU 0.6296 / DI 0.7407 / CH 0.9630 / APC 0.0926`
- `v13a`: `IU 0.6296 / DI 0.7407 / CH 0.9630 / APC 0.1111`

## Interpretation

This is the cleanest result so far for the `v13` line.

### What `v13a` shows clearly

1. **Compression alone does not break rule behavior.**
   - `gemma2:2b rule` is effectively preserved and slightly improved.
   - This strongly suggests that the `v13` rule decline was driven mainly by the changed few-shot balance, not by policy compression alone.

2. **Compression can materially help `gemma2:2b ordinary`.**
   - `gemma2:2b ordinary` rises from `0.3193` to `0.4224`.
   - This is a meaningful gain on the weakest ordinary slice.

3. **But the gain comes with a real `qwen ordinary` cost.**
   - `qwen ordinary` drops from `0.5644` to `0.4981`.
   - So this version still does not dominate `v7.2` as the main unified candidate.

### Main conclusion

`v13a` is **not** the new mainline prompt.

But it is very valuable experimentally because it isolates a cleaner fact:

> ordinary-policy compression can help the smallest model's ordinary-task handling without damaging rule behavior, but in the current shared-prompt setup it still weakens `qwen` ordinary performance too much.

## What This Means for the Next Iteration

The next version should not:

- add new ordinary few-shots
- change the rule few-shot balance
- change the rule gate

The next version should likely:

- start from `v7.2`
- borrow only the smallest useful part of `v13a`'s ordinary compression
- target `qwen ordinary` preservation as the primary constraint

In practical terms, the most promising next step is:

- a **`v13b`-style micro-edit**
- keep `v7.2` wording almost entirely
- import at most one compressed decision-order sentence from `v13a`
- do not move or weaken the richer ambiguity wording that seems to help `qwen`

## Bottom Line

- `v7.2` remains the better overall unified mainline.
- `v13a` proves that **policy-level ordinary compression is not inherently dangerous**.
- The current bottleneck is not rule safety anymore.
- The bottleneck is finding a way to preserve the `gemma2:2b ordinary` gain **without giving up `qwen ordinary`**.
