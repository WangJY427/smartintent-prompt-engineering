# Four-Way Review: `v7.2` current vs `v13a` vs `v13b` vs `v14`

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
| `v13b` | `0.5074` | `0.3391` | `0.5880` | too small to recover the useful `v13a` gain |
| `v14` | `0.5421` | `0.3317` | `0.5555` | helps `qwen APC`, but does not improve the real trade-off |

## Detailed Metrics

### `qwen2.5:3b ordinary`

| Version | IU | DI | CH | APC |
| --- | ---: | ---: | ---: | ---: |
| `v7.2` current | `0.5545` | `0.5743` | `0.7129` | `0.4158` |
| `v13a` | `0.4752` | `0.4950` | `0.7030` | `0.3762` |
| `v13b` | `0.4752` | `0.4950` | `0.6634` | `0.3960` |
| `v14` | `0.5050` | `0.5248` | `0.6733` | `0.4653` |

### `gemma2:2b ordinary`

| Version | IU | DI | CH | APC |
| --- | ---: | ---: | ---: | ---: |
| `v7.2` current | `0.3465` | `0.3663` | `0.3069` | `0.2574` |
| `v13a` | `0.4158` | `0.4158` | `0.4158` | `0.3366` |
| `v13b` | `0.3564` | `0.3663` | `0.3366` | `0.2970` |
| `v14` | `0.3663` | `0.3663` | `0.3168` | `0.2772` |

### `gemma2:2b rule`

| Version | IU | DI | CH | APC |
| --- | ---: | ---: | ---: | ---: |
| `v7.2` current | `0.6296` | `0.7407` | `0.9630` | `0.0926` |
| `v13a` | `0.6296` | `0.7407` | `0.9630` | `0.1111` |
| `v13b` | `0.5926` | `0.7037` | `0.9630` | `0.0926` |
| `v14` | `0.5370` | `0.6296` | `1.0000` | `0.0556` |

## Bottom Line

- `v7.2` current remains the strongest overall unified mainline.
- `v13a` remains the most informative ablation and the best `gemma2 ordinary` improver.
- `v13b` is too weak to capture the useful part of `v13a`.
- `v14` shows that a state-constrained ordinary block alone is not enough; it does not materially repair `gemma2 ordinary`, and it weakens `gemma2 rule` more than `v13a`.
