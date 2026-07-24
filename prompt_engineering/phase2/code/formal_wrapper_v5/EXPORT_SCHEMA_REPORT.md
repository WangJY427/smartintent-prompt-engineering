# V5 Export Schema Report

## Canonical source

`per_request.jsonl` is canonical. Every CSV is mechanically generated from it;
no figure input has an independent hand-entered value.

| Export | Purpose | Key source fields |
|---|---|---|
| `aggregated_metrics.csv` | final method metrics | `final_paper_metrics`, `final_checker` |
| `localintent_repair_comparison_metrics.csv` | paired initial/final analysis | LocalIntent+Repair `initial_*`, `final_*`, `repair_triggered` |
| `timing_results.csv` | stage/end-to-end timing | `timing_seconds`, request identity |
| `repair_transition.csv` | Repair outcomes | trigger/acceptance/transition fields |
| `error_taxonomy.csv` | registered error counts | initial/candidate/final primary error |
| `figure_baseline_comparison.csv` | method figure input | reconciled final aggregate |
| `figure_repair_comparison.csv` | paired Repair figure input | paired comparison CSV rows |
| `figure_timing_summary.csv` | timing figure input | timing CSV rows |
| `figure_taxonomy.csv` | taxonomy figure input | taxonomy CSV rows |
| `hardware_info.txt` | execution environment | wrapper observation |
| `formal_wrapper_v5_manifest.*` | provenance freeze | source/dataset/settings manifest |

## Field provenance

- Frozen V3/V4 behavior: stage route, raw response, normalized output, checker
  diagnostics, normalizer changes, call metadata and model latency.
- Frozen scorer: six metrics for initial/candidate/final payloads.
- Wrapper-only observation: run identity, source manifest, timing envelope,
  primary error label, transition, aggregate and figure projections.

No output listed here is generated until a separately authorized run.

## Primary-error precedence

The implementation registers exactly one final primary error using this fixed
order: `format_error → wrong_outcome → wrong_device_sensor → wrong_action →
wrong_parameter → missing_clarification → unnecessary_clarification →
rule_logic_error`. Initial and candidate labels use the same function, but do
not replace the final primary error in method-level reporting.
