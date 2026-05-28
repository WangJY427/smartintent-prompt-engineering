# V13b Current-Dataset Probe Review

Date: 2026-05-04

Compared versions on the current local datasets:

- ordinary: `101` samples
- rule: `54` samples

Scope:

- `qwen2.5:3b ordinary`
- `gemma2:2b ordinary`
- `gemma2:2b rule`

Prompt files:

- [improved_v7_2_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v7_2_prompt.txt)
- [improved_v13a_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v13a_prompt.txt)
- [improved_v13b_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v13b_prompt.txt)

`v13b` change relative to `v7.2`:

- keep rule gate identical
- keep few-shot block identical
- add one short sentence before direct execution:
  - use `current_state` to rule out already-satisfied or impossible actions before clarifying

Task score:

- `task_score = mean(IU, DI, CH, APC)`

| Version | qwen ordinary | gemma2 ordinary | gemma2 rule |
| --- | ---: | ---: | ---: |
| `v7.2` current | `0.5644` | `0.3193` | `0.6065` |
| `v13a` | `0.4981` | `0.4224` | `0.6111` |
| `v13b` | `0.5074` | `0.3391` | `0.5880` |

Detailed metrics:

## `qwen2.5:3b ordinary`

- `v7.2`: `IU 0.5545 / DI 0.5743 / CH 0.7129 / APC 0.4158`
- `v13a`: `IU 0.4752 / DI 0.4950 / CH 0.7030 / APC 0.3762`
- `v13b`: `IU 0.4752 / DI 0.4950 / CH 0.6634 / APC 0.3960`

## `gemma2:2b ordinary`

- `v7.2`: `IU 0.3465 / DI 0.3663 / CH 0.3069 / APC 0.2574`
- `v13a`: `IU 0.4158 / DI 0.4158 / CH 0.4158 / APC 0.3366`
- `v13b`: `IU 0.3564 / DI 0.3663 / CH 0.3366 / APC 0.2970`

## `gemma2:2b rule`

- `v7.2`: `IU 0.6296 / DI 0.7407 / CH 0.9630 / APC 0.0926`
- `v13a`: `IU 0.6296 / DI 0.7407 / CH 0.9630 / APC 0.1111`
- `v13b`: `IU 0.5926 / DI 0.7037 / CH 0.9630 / APC 0.0926`

## Interpretation

`v13b` did not become the preferred next mainline.

What it did show:

- the one-line current-state reminder is safe enough to keep output stability high
- but it does not reproduce the `gemma2:2b ordinary` gain seen in `v13a`
- and it still does not preserve `qwen ordinary` well enough to challenge `v7.2`

Compared with `v13a`:

- `v13b` is less effective on `gemma2:2b ordinary`
- `v13b` is also not better on `qwen ordinary`
- `v13b` slightly weakens `gemma2:2b rule`

So the `v13b` micro-edit is too small to capture the useful part of `v13a`, but still not neutral enough to outperform `v7.2`.

## Bottom Line

- `v7.2` remains the strongest overall unified mainline candidate.
- `v13a` remains the most informative clean ablation for policy-level ordinary compression.
- `v13b` does not beat either one on the key trade-off.
