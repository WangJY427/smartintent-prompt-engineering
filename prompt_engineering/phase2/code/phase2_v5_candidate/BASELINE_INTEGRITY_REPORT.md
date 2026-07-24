# Baseline Integrity Report — V5 Implementation Gate

Date: 2026-07-22  
Frozen baseline tag: `stage_aware_compact_context_v2-baseline`  
Resolved commit: `80766f025a7c7b859ac2835b1982ea9035f37f54`

## Required frozen-source comparison

The following comparison exited with status 0:

```text
git diff --exit-code stage_aware_compact_context_v2-baseline -- \
  prompt_engineering/run_prompt_experiment.py \
  prompt_engineering/experiment_utils.py \
  prompt_engineering/phase2/prompts frozen_protocol_v2.json
```

Therefore the implementation did not modify Frozen V2 runner, utilities,
prompts, or formal protocol. No baseline tag operation occurred.

## V5 implementation identities

- `v3_archive_loader.py`: `736560f9e6f082bbbf6beb8d76e08cab3c8eff76e2baebf03a935bfc674fe461`
- `v5_protocol_runner.py`: `e540acf77a8265029b94f2432f79bbdc0bb1f4dfd3be66a942d6b34c0fce1dc3`
- `formal_wrapper_v5.py`: `1450b6a35aac25f3647dd0bd6773372d30a3275b167456b8bc1990084e26ca3d`
- V3 archive expected SHA: `a195f0d543de0c2eeccf83f355e70c3e03120ee78d64879ad9259281b9737f98`

This is an implementation-only integrity gate, not a V5 formal-result claim.
