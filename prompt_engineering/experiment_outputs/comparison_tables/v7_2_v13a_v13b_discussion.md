# Discussion: `v7.2` vs `v13a` vs `v13b`

Date: 2026-05-04

## Result Discussion

Across the current local evaluation setting, `v7.2` remains the strongest overall unified-prompt candidate, while `v13a` and `v13b` help clarify the remaining optimization trade-off rather than replacing the mainline prompt.

Using the current datasets (`101` ordinary samples and `54` rule samples), `v7.2` achieves the best `qwen2.5:3b` ordinary performance (`task_score = 0.5644`) and a strong `gemma2:2b` rule score (`0.6065`), but still leaves a concentrated weakness on `gemma2:2b` ordinary handling (`0.3193`). The clean ablation `v13a`, which keeps the `v7.2` rule gate and few-shot block unchanged and only compresses/reorders the ordinary-policy text, improves `gemma2:2b` ordinary performance substantially (`0.4224`) while preserving rule performance (`0.6111`). This shows that policy-level ordinary compression is not inherently harmful to rule behavior when exemplar balance is frozen. However, the same change reduces `qwen2.5:3b` ordinary performance to `0.4981`, indicating that the more compressed ordinary regime benefits the smallest model but weakens a stronger model's ordinary-task consistency.

The micro-edit `v13b` further sharpens this interpretation. Relative to `v7.2`, it adds only a single current-state reminder before clarification, while still freezing the rule gate and few-shot block. This version neither preserves `qwen2.5:3b` ordinary performance well enough (`0.5074`) nor reproduces the `gemma2:2b` ordinary gain seen in `v13a` (`0.3391` vs `0.4224`). Its `gemma2:2b` rule score also drops slightly to `0.5880`. Taken together, `v13b` suggests that extremely small ordinary-side reminders are too weak to meaningfully move the weakest ordinary slice, while the stronger compression in `v13a` improves that slice only by accepting a noticeable cost on `qwen` ordinary behavior.

These results support a more precise interpretation of the unified-prompt trade-off. The main bottleneck is no longer rule safety itself: once the few-shot balance and rule gate are kept fixed, rule behavior remains comparatively stable. The harder problem is that ordinary-policy simplification appears to redistribute gains unevenly across models. In this setting, shorter and more compressed ordinary guidance helps `gemma2:2b`, but the richer and slightly more explicit `v7.2` ordinary wording remains better for `qwen2.5:3b`. Therefore, the present evidence does not justify replacing `v7.2` as the main unified prompt. Instead, it suggests that future optimization should target a narrower question: whether a selectively compressed ordinary policy can recover part of the `gemma2:2b` gain without giving up the `qwen` ordinary advantage that currently makes `v7.2` the strongest overall candidate.

## Next Optimization Directions

The most promising next-step directions are:

1. **Selective rather than global compression.**  
   Instead of compressing the whole ordinary section, only compress one local sub-boundary at a time, especially the current-state-constrained no-op / impossible-action logic.

2. **Hold `qwen ordinary` as the primary guardrail.**  
   Any new unified candidate should be rejected immediately if it materially drops below the current `v7.2` `qwen` ordinary regime, because this is where `v13a` paid its largest cost.

3. **Treat `v13a` as an ablation, not a replacement candidate.**  
   `v13a` is valuable because it proves a causal point about policy compression under frozen exemplars; it should guide hypothesis formation, not be promoted directly to the mainline.

4. **Focus on one semantic boundary family per iteration.**  
   The best target remains the state-constrained ordinary boundary:
   - already satisfied
   - currently impossible
   - one remedy removed by current state  
   This boundary has high generality and lower memorization risk than phrase-shaped ordinary rewrites.

5. **Avoid touching the few-shot ratio unless the experiment is explicitly about exemplar balance.**  
   The earlier `v13` result already showed that changing ordinary/rule exemplar balance confounds interpretation and can destabilize small-model rule behavior.

## Working Recommendation

For the next iteration, the best research-driven strategy is:

- keep `v7.2` as the main unified baseline-improvement prompt
- design the next candidate as a **single-boundary, selective ordinary refinement**
- preserve the full `v7.2` rule gate and few-shot structure
- evaluate first on:
  - `qwen2.5:3b ordinary`
  - `gemma2:2b ordinary`
  - `gemma2:2b rule`

In other words, the next question should not be “can we compress ordinary mode in general,” but rather:

> Can we improve the weakest ordinary boundary in `v7.2` without disturbing the richer ordinary guidance that currently benefits `qwen2.5:3b`?
