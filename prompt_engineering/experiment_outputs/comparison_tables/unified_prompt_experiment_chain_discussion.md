# Unified Prompt Experiment Chain Discussion

Date: 2026-05-04

## Research Context

This project studies the effect of **prompt engineering under a unified-prompt constraint**.  
The target is not to find a separate best prompt for each local LLM, but to identify a **single shared prompt** that improves performance across multiple local models as much as possible.

The models in the current study are:

- `qwen2.5:3b`
- `gemma2:2b`
- `gemma3:4b`
- `gemma2:9b`

The main evaluation focus in the later prompt-iteration chain was narrowed to the most sensitive shared slices:

- `qwen2.5:3b ordinary`
- `gemma2:2b ordinary`
- `gemma2:2b rule`

This narrowing was deliberate. Earlier full evaluations showed that:

- `v7.2` was already the strongest overall full-evidence unified candidate
- the main remaining weakness was concentrated in `gemma2:2b ordinary`
- the largest risk during later optimization was accidentally damaging:
  - `qwen ordinary`
  - `gemma2:2b rule`

## Why `v7.2` Became the Mainline

After full evaluation, `v7.2` outperformed the earlier stable baseline family in overall unified-prompt quality. It was strong on:

- average ordinary performance across models
- average rule performance across models
- rule robustness on smaller models

At the same time, `v7.2` still left one concentrated weakness:

- `gemma2:2b ordinary`

This made `v7.2` the natural mainline prompt for the later refinement chain:

- not because it was perfect
- but because it was the strongest complete shared prompt already validated end-to-end

## Main Experimental Question in the Later Chain

Once `v7.2` was established as the mainline, the later experiments were no longer asking:

- “Can we find a better prompt for one model?”

Instead, they asked:

- “Can we repair the weakest ordinary slice of the current unified prompt without sacrificing the stronger slices that make `v7.2` the best shared prompt overall?”

That question led to a sequence of increasingly controlled ablations:

- `v13a`
- `v13b`
- `v14`
- `v15`
- `v16`

## What `v13a` Established

`v13a` was the first clean ordinary-side ablation built under strict controls:

- same rule gate as `v7.2`
- same few-shot block as `v7.2`
- only the ordinary-policy text was compressed/reordered

This made `v13a` especially valuable because it isolated a causal point that earlier variants could not cleanly answer.

Its result pattern was:

- `qwen ordinary`: lower than `v7.2`
- `gemma2 ordinary`: substantially higher than `v7.2`
- `gemma2 rule`: preserved

This showed three important things.

First, ordinary-policy compression itself is **not inherently dangerous to rule behavior**, provided the rule gate and few-shot balance are frozen.

Second, the weakest ordinary slice (`gemma2:2b ordinary`) can indeed be improved by changing only the prompt’s ordinary-mode decision presentation.

Third, that improvement is not free. The same change that helps the smallest model can reduce ordinary-task quality for a stronger model (`qwen2.5:3b`).

So `v13a` did not become the new mainline prompt, but it became the most important **ablation result** in the chain.

## Why `v13a` Could Not Replace `v7.2`

Although `v13a` gave the strongest improvement on `gemma2:2b ordinary`, it incurred too much cost on `qwen ordinary`.

Under the unified-prompt objective, this matters critically.  
The project is not evaluating whether one prompt can maximize one model’s performance, but whether one prompt can improve the **group of selected local models** without unacceptable regression on some members.

So the result had to be interpreted as a **trade-off discovery**, not as a new best prompt:

- `v13a` improves the weakest ordinary slice
- but it does so by shifting the ordinary-mode regime in a way that stronger models do not prefer

This became the central tension of the later experiments.

## What the Intermediate Controlled Variants Showed

### `v13b`

`v13b` tried a very small ordinary-side reminder based on `v13a`’s apparent useful direction.

Result:

- too weak to reproduce the `gemma2 ordinary` gain
- not good enough to preserve the full `qwen ordinary` advantage of `v7.2`

Interpretation:

- a tiny local reminder is not enough to capture the effective part of `v13a`

### `v14`

`v14` focused more directly on the state-constrained ordinary boundary:

- already satisfied
- impossible action
- one ordinary option removed by current state

Result:

- some local signal, but not enough gain on `gemma2 ordinary`
- more damage to `gemma2 rule` than desired

Interpretation:

- the state-constrained boundary is relevant, but making it explicit as a separate new block is not the right form

### `v15`

`v15` narrowed further and only front-loaded no-action priority before clarification.

Result:

- preserved `qwen ordinary` relatively well
- preserved `gemma2 rule` very well
- but still did not recover the main `gemma2 ordinary` gain of `v13a`

Interpretation:

- no-action priority is a **safe borrowed component**
- but it is not the principal driver of the `v13a` ordinary improvement

### `v16`

`v16` was the first clean test of a stronger **direct-act-before-clarify framing**:

- no action first
- direct action second
- clarify last

Result:

- `gemma2 ordinary` improved relative to `v7.2`
- but `qwen ordinary` dropped sharply
- `gemma2 rule` stayed acceptable but did not compensate for the `qwen` loss

Interpretation:

- this framing is a real contributor to the `v13a` gain
- but it is also one of the main sources of the `qwen ordinary` regression

## What the Whole Chain Tells Us

Taken together, the chain from `v7.2` through `v16` produces a fairly strong research conclusion.

The remaining unified-prompt bottleneck is **not** primarily rule safety anymore.  
Once few-shot balance and rule gating are kept fixed, later variants generally keep rule behavior within a relatively stable band.

Instead, the harder problem is **ordinary-mode regime preference divergence across models**:

- smaller model (`gemma2:2b`) benefits from a more compressed and more strongly ordered ordinary policy
- stronger model (`qwen2.5:3b`) benefits from the richer and more explicit ordinary wording already present in `v7.2`

In other words, later prompt engineering does not simply reveal “better vs worse” prompts.  
It reveals a **stable cross-model trade-off** in how ordinary-task decision structure should be presented.

This is why repeated attempts to extract a “small safe piece” from `v13a` only partially succeeded:

- some borrowed components were safe but too weak (`v15`)
- some were effective but too costly (`v16`)
- none dominated `v7.2`

## Main Empirical Takeaways

The chain supports the following takeaways.

1. A unified prompt can produce substantial cross-model gains.
   - This is already established by the strength of `v7.2` relative to earlier prompt families.

2. The hardest remaining weakness under a unified prompt is not uniformly distributed.
   - It concentrates in the smallest model’s ordinary-task behavior.

3. Ordinary-policy compression is not inherently bad.
   - `v13a` proves it can help the weakest ordinary slice without automatically destroying rule behavior.

4. But the same ordinary-policy changes do not benefit all models equally.
   - This is the key reason `v13a` cannot replace `v7.2`.

5. The most informative later variants are those that clarify *why* a change helps or hurts, even if they do not become the new mainline.
   - `v13a` is the most important example of this.

## Current Best Interpretation for Reporting

If this experiment chain is described in a paper or report, the most defensible interpretation is:

> `v7.2` remains the strongest overall unified prompt because it offers the best balance across models and task types. Later controlled variants demonstrate that the main remaining weakness lies in the smallest model’s ordinary-task handling, and that this weakness can be improved by compressing or reordering ordinary-mode decision structure. However, these same changes also reduce ordinary-task performance for a stronger model, revealing a stable trade-off in unified prompt design rather than a simple monotonic path to further improvement.

## Recommendation for What to Do Next

At this stage, the evidence is already strong enough that continuing to generate new prompt versions is no longer automatically the best next step.

There are two reasonable paths:

### Path 1: Stop prompt iteration and consolidate the research finding

This path is appropriate if the project priority is:

- a clearer experimental narrative
- a stronger report or paper
- avoiding diminishing-return prompt search

In that case, the right conclusion is:

- `v7.2` is the final shared prompt candidate
- `v13a` is the most important ablation demonstrating the remaining trade-off
- later narrow variants (`v13b`–`v16`) support the interpretation rather than overturn it

### Path 2: Continue prompt iteration, but only under a stricter research question

This path is appropriate only if the project still wants one more prompt round.

In that case, the question should no longer be:

- “Can we find a better prompt in general?”

It should be:

- “Can we find a hybrid ordinary regime that preserves the richer `qwen`-friendly wording of `v7.2` while selectively importing the `gemma2`-helpful ordering effect discovered in `v13a`?”

That is a much narrower and more theory-driven question than the earlier broad iterations.

## Bottom Line

The later unified-prompt chain did not simply search for a better version number.  
It progressively isolated the structure of the remaining trade-off.

The strongest practical outcome remains:

- **use `v7.2` as the main unified prompt**

The strongest scientific outcome is:

- **the later ablations reveal that unified prompt optimization on local LLMs is constrained by a stable cross-model trade-off in ordinary-task decision-order preference**

That conclusion is already substantial enough to stand on its own as a meaningful result of the project.
