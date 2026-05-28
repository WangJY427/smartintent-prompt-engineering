# Six-Way Review: `v7.2` current vs `v13a` vs `v13b` vs `v14` vs `v15` vs `v16`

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
| `v13b` | `0.5074` | `0.3391` | `0.5880` | too weak to capture useful `v13a` gain |
| `v14` | `0.5421` | `0.3317` | `0.5555` | state-constrained block alone is not enough |
| `v15` | `0.5495` | `0.3292` | `0.6158` | safest narrow refinement so far |
| `v16` | `0.4678` | `0.3440` | `0.5972` | Module-B framing hurts `qwen` too much |

## Key Read of `v16`

`v16` was the first clean **Module-B-focused** test:

- same rule gate as `v7.2`
- same few-shot block as `v7.2`
- same ambiguity wording as `v7.2`
- only the top ordinary framing changed to:
  - no action first
  - direct action second
  - clarify last

Result:

- `gemma2 ordinary` improves over `v7.2`
  - `0.3193 -> 0.3440`
- but the gain is much smaller than `v13a`
  - `0.3960`
- `qwen ordinary` drops sharply
  - `0.5644 -> 0.4678`
- `gemma2 rule` is not destroyed, but does not improve enough to offset the `qwen` loss

## Interpretation

This gives a clear answer about Module B:

- **Direct-act-before-clarify framing is not neutral.**
- It does seem to help the weakest ordinary slice somewhat.
- But when isolated cleanly, it causes too much damage to `qwen ordinary`.

So the current evidence now looks like this:

- Module A (`v15`-style no-action priority) is safe but weak.
- Module B (`v16`-style direct-act-before-clarify framing) has signal, but is too costly on `qwen`.
- Full `v13a` still gives the strongest `gemma2 ordinary` lift, but with the same general downside pattern.

This suggests that the `v13a` gain is probably distributed across a broader reordering effect, but the parts that help `gemma2 ordinary` are closely entangled with the parts that hurt `qwen ordinary`.

## Bottom Line

- `v7.2` current remains the best overall unified mainline.
- `v15` is still the safest narrow refinement explored so far.
- `v16` shows that Module B is a real driver of the `gemma2 ordinary` gain, but not one that can currently be adopted without unacceptable `qwen ordinary` regression.
