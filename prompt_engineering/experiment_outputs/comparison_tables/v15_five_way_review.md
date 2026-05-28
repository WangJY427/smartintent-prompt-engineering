# Five-Way Review: `v7.2` current vs `v13a` vs `v13b` vs `v14` vs `v15`

Date: 2026-05-04

Current dataset sizes:

- ordinary: `101`
- rule: `54`

Probe slices:

- `qwen2.5:3b ordinary`
- `gemma2:2b ordinary`
- `gemma2:2b rule`

Task score:

- `task_score = mean(IU, DI, CH, APC)`

| Version | qwen ordinary | gemma2 ordinary | gemma2 rule | Read |
| --- | ---: | ---: | ---: | --- |
| `v7.2` current | `0.5644` | `0.3193` | `0.6065` | strongest overall balance |
| `v13a` | `0.5123` | `0.3960` | `0.6111` | best `gemma2 ordinary`, but too much `qwen` loss |
| `v13b` | `0.5074` | `0.3391` | `0.5880` | too weak to capture the useful `v13a` gain |
| `v14` | `0.5421` | `0.3317` | `0.5555` | state-constrained block alone is not enough |
| `v15` | `0.5495` | `0.3292` | `0.6158` | preserves `qwen` and rule well, but barely improves weak ordinary slice |

## Detailed Metrics

### `qwen2.5:3b ordinary`

| Version | IU | DI | CH | APC |
| --- | ---: | ---: | ---: | ---: |
| `v7.2` current | `0.5545` | `0.5743` | `0.7129` | `0.4158` |
| `v13a` | `0.4752` | `0.4950` | `0.7030` | `0.3762` |
| `v13b` | `0.4752` | `0.4950` | `0.6634` | `0.3960` |
| `v14` | `0.5050` | `0.5248` | `0.6733` | `0.4653` |
| `v15` | `0.5149` | `0.5446` | `0.7030` | `0.4356` |

### `gemma2:2b ordinary`

| Version | IU | DI | CH | APC |
| --- | ---: | ---: | ---: | ---: |
| `v7.2` current | `0.3465` | `0.3663` | `0.3069` | `0.2574` |
| `v13a` | `0.4158` | `0.4158` | `0.4158` | `0.3366` |
| `v13b` | `0.3564` | `0.3663` | `0.3366` | `0.2970` |
| `v14` | `0.3663` | `0.3663` | `0.3168` | `0.2772` |
| `v15` | `0.3663` | `0.3663` | `0.3168` | `0.2673` |

### `gemma2:2b rule`

| Version | IU | DI | CH | APC |
| --- | ---: | ---: | ---: | ---: |
| `v7.2` current | `0.6296` | `0.7407` | `0.9630` | `0.0926` |
| `v13a` | `0.6296` | `0.7407` | `0.9630` | `0.1111` |
| `v13b` | `0.5926` | `0.7037` | `0.9630` | `0.0926` |
| `v14` | `0.5370` | `0.6296` | `1.0000` | `0.0556` |
| `v15` | `0.5926` | `0.7778` | `0.9815` | `0.1111` |

## Interpretation

`v15` is the first post-`v13a` narrow refinement that clearly preserves most of the mainline strengths:

- `qwen ordinary` remains much closer to `v7.2` than `v13a` does
- `gemma2:2b rule` is preserved and even slightly stronger than `v7.2` on the task score

However, it still does **not** solve the main remaining problem:

- `gemma2:2b ordinary` rises only marginally above `v7.2`
- and remains far below the `v13a` gain

This means the “minimal effective core” extracted from `v13a` was only partially correct.

More specifically:

- front-loading no-action priority is safe
- it helps preserve the unified prompt's rule-side and `qwen` strengths
- but it is not sufficient to reproduce the `gemma2 ordinary` improvement that `v13a` achieved

## Bottom Line

- `v7.2` current remains the strongest overall unified mainline.
- `v13a` remains the best-performing `gemma2 ordinary` ablation, but still too costly on `qwen ordinary`.
- `v15` is a cleaner and safer local refinement than `v13b` and `v14`, but it does not yet justify replacing `v7.2`.

## Practical Reading

If the project goal is:

- **best overall shared prompt across models**

then `v7.2` still wins.

If the goal is:

- **understand what part of `v13a` was safe to borrow**

then `v15` gives a useful answer:

- no-action-priority borrowing is safe
- but it is not the main driver of the `gemma2 ordinary` jump

So the remaining useful part of `v13a` is likely not just no-action prioritization, but some broader ordinary decision-order simplification that still has to be isolated more carefully.
