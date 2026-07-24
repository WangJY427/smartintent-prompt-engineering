# SmartIntent Prompt Engineering Phase 2: Supervisor Delivery Package

This folder is the self-contained package to send for Phase 2 review. It is a
copy of the frozen experimental evidence and does not alter the original runs.

## What is included

| Folder | Contents |
| --- | --- |
| `figures/` | Paper figures and two focused companion panels. Each figure is supplied in both PDF and PNG. |
| `tables/` | Main, Repair, timing, and error-taxonomy tables in CSV, Markdown, and LaTex. |
| `dataset/` | Frozen `non_persistent` (101 requests) and `rule` (54 requests) datasets. |
| `source_data/` | Frozen CSV inputs used for the figures and tables. |
| `figure_scripts/` | The final 01--07 figure scripts, shared plotting helpers, one-command runner, requirements, and Chinese usage notes. |
| `configuration/` | Run manifest, hardware declaration, model/settings record, and merge provenance. |
| `prompts/` | Monolithic, LocalIntent, LocalIntent+Repair, and exact TwoStageGeneric prompts. |
| `code/` | Experiment runners, scoring utilities, and figure-generation code. |
| `raw_experiment_outputs/` | Frozen V5 and Monolithic request-level outputs for audit and re-scoring. |
| `documentation/` | Advisor requirements, protocol, results analysis, limitations, and submission checklist. |

## Experimental coverage

- Models: `gemma2:2b`, `qwen2.5:3b`, `gemma3:4b`, `gemma2:9b`
- Datasets: `non_persistent` (101 requests) and `rule` (54 requests)
- Methods: Monolithic, TwoStageGeneric, LocalIntent, and LocalIntent+Repair
- Metrics: IU, DI, CH, APC, OFC, and LC

## How to read the results

1. Start with `figures/01_method_comparison_six_metrics.*` for the four-method comparison, including the teacher's required Monolithic vs TwoStageGeneric vs LocalIntent baseline comparison.
2. Use `figures/02_*`, `03_*`, and `04_*` together for Repair: quality change, trigger/success rates, and request-level transitions.
3. Use `figures/05A_*`, `05B_*`, and `06_*` with `tables/timing_table.*` for end-to-end and per-stage latency. `05B` supplies mean, median, and p95.
4. Use `figures/07_error_taxonomy_2x4.*` for annotated absolute error counts, alongside `tables/error_taxonomy_table.*`.

## Important reporting limits

- Repair is a one-attempt, checker-triggered mechanism. Its effect should be reported from its paired Initial-to-Final records, not as a universal improvement claim.
- Independent methods used `seed=null`; they are comparable under the same protocol but are not raw-generation paired.
- Timing is sequential local-runtime timing on the recorded hardware, rather than a hardware-independent benchmark.

See `FIGURE_SOURCE_MAP.md` for the source CSV of every figure and the exact regeneration entry point.
