# Final V5 Full Matrix Aggregation Report

## Execution validity

All 24 sequential cells completed with PASS reconciliation. The matrix contains
1,860 method-level request records (4 models × 2 datasets × 3 methods). The
former matrix FAIL status was limited to the nullable taxonomy-label sorting
defect; post-processing reconstruction from the immutable canonical JSONL
passes reconciliation with 0 mismatches.

## Method-level findings

Across every model, LocalIntent materially exceeds TwoStageGeneric on IU, DI,
and APC, particularly on the Rule dataset. TwoStageGeneric therefore remains a
weaker explanatory comparative baseline rather than an alternative explanation
for LocalIntent's gains.

LocalIntent+Repair versus LocalIntent, aggregated across both datasets (155
requests/model):

| Model | IU Δ | DI Δ | CH Δ | APC Δ | OFC Δ | LC Δ |
|---|---:|---:|---:|---:|---:|---:|
| qwen2.5:3b | +7 | +8 | -2 | -1 | +7 | 0 |
| gemma2:2b | -5 | -4 | 0 | -1 | -1 | 0 |
| gemma2:9b | +1 | +1 | -3 | 0 | 0 | 0 |
| gemma3:4b | -1 | -2 | -1 | -1 | 0 | 0 |

Thus Repair's paper-metric effect is model-dependent. qwen2.5:3b improves IU,
DI, and OFC overall (with its Rule subset providing the clearest gains); the
three Gemma models show neutral to negative net semantic change under the same
registered policy.

## Repair coverage

Repair exposure is not uniform and must be reported with denominators:

- qwen2.5:3b: 61 triggered / 155; 43 accepted.
- gemma2:2b: 21 triggered / 155; 10 accepted.
- gemma2:9b: 22 triggered / 155; 13 accepted.
- gemma3:4b: 3 triggered / 155; 2 accepted.

No cell was rebalanced or rerun to change these trigger counts. The paired
tables distinguish all requests from repair-attempted requests.

## Deliverables

Use `paper_ready_method_comparison.csv`, `paper_ready_repair_analysis.csv`,
`paper_ready_timing.csv`, and `paper_ready_error_taxonomy.csv` for paper tables
and plots. Each is derived only from the same canonical source JSONL identified
in the post-processing manifest.
