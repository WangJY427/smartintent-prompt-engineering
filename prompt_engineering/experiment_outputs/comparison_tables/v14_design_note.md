# V14 Design Note

Date: 2026-05-04

## Design Goal

`v14` is the next narrow unified-prompt candidate after `v7.2`, `v13a`, and `v13b`.

Its goal is **not** to compress ordinary mode globally.

Instead, it targets exactly one semantic boundary family:

- `already satisfied`
- `currently impossible`
- `current_state removes one of two otherwise plausible ordinary options`

## Base Prompt

- [improved_v7_2_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v7_2_prompt.txt)

## Candidate Prompt

- [improved_v14_prompt.txt](/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering/prompts/improved_v14_prompt.txt)

## What Changes

Relative to `v7.2`, `v14` adds one short block under ordinary mode:

- `State-constrained ordinary rule`

Content:

- check `current_state` before clarifying between ordinary options
- if the goal is already satisfied or the intended action is impossible, return no action
- if `current_state` removes one of two otherwise plausible ordinary options, do not clarify between them; choose the remaining feasible option

## What Does Not Change

To keep the experiment interpretable, `v14` keeps all of the following unchanged from `v7.2`:

- rule gate
- rule wording
- few-shot block
- ambiguity-family wording for:
  - stuffy / stale air
  - dim / hard to see
  - bright / glare

## Design Hypothesis

The hypothesis behind `v14` is:

1. `v7.2` already works well as a global unified prompt.
2. The remaining weak slice is concentrated in `gemma2:2b ordinary`.
3. The most repeated ordinary weakness with the lowest memorization risk is state-constrained decision narrowing.
4. Making that boundary explicit may improve the weakest ordinary slice without paying the broader `qwen ordinary` cost seen in `v13a`.

## Intended Evaluation

If `v14` is evaluated, the first probe set should remain:

- `qwen2.5:3b ordinary`
- `gemma2:2b ordinary`
- `gemma2:2b rule`

Primary acceptance logic:

- do not materially weaken `qwen ordinary`
- do not materially weaken `gemma2:2b rule`
- improve `gemma2:2b ordinary` over `v7.2`
