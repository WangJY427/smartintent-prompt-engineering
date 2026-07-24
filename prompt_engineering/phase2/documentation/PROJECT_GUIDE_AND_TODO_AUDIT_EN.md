# Phase 2 V5: Implementation, Results, and Reproduction Guide

## At a glance

This package freezes the complete Phase 2 V5 evidence chain: **datasets and prompts -> request-level outputs from four methods -> common scoring and aggregated CSV files -> figures and tables**. The study compares Monolithic, TwoStageGeneric, LocalIntent, and LocalIntent+Repair on four local models and two datasets, using IU, DI, CH, APC, OFC, and LC.

## How the code is organized

| Layer | Role | Files/directories |
| --- | --- | --- |
| Inputs | Fixed `non_persistent` dataset (101 requests) and `rule` dataset (54 requests) | `dataset/dataset_new_aligned.jsonl`; `dataset/dataset_rule_en.jsonl` |
| Methods | TwoStageGeneric routes then generates; LocalIntent uses task-specific prompts; Repair makes at most one checker-triggered repair call with acceptance/fallback | `prompts/`; `code/phase2_v5_candidate/v5_protocol_runner.py`; `documentation/PHASE2_V5_PROTOCOL.md` |
| Common runtime and scoring | Model calls, JSON parsing, context/rule checking, six metrics, timing, and primary-error assignment | `code/formal_wrapper_v5/formal_wrapper_v5.py`; `code/experiment_utils.py` |
| V5 matrix | 4 models x 2 datasets x 3 V5 methods = 24 cells, each retaining request-level records | `code/phase2_v5_candidate/run_v5_full_matrix.py`; `raw_experiment_outputs/phase2_v5_full_matrix/cells/` |
| Monolithic control | One-call baseline evaluated with the V5-compatible parser, checker, and scorer; 8 cells | `code/monolithic_compat_v5/`; `raw_experiment_outputs/monolithic_compat_v5_matrix/cells/` |

For LocalIntent+Repair, repair is not called when the initial output passes the checker. Otherwise only one repair call is allowed. A repair candidate must pass both the checker and the minimal-change acceptance policy; otherwise the initial output is retained as the final output. See `documentation/PHASE2_V5_PROTOCOL.md` for the full protocol.

## How the results were produced

1. **Request-level evidence.** The 24 V5 cells and 8 Monolithic cells retain `per_request.jsonl`, timing records, export CSV files, cell manifests, and completion markers.
2. **V5 aggregation.** `code/phase2_v5_candidate/postprocess_v5_full_matrix.py` derives method metrics, paired initial/final repair comparisons, timing summaries, and error taxonomy from V5 request-level JSONL.
3. **Four-method merge.** `code/monolithic_compat_v5/merge_v5_monolithic.py` merges V5 and Monolithic request-level results. `configuration/MERGE_MANIFEST.json` fixes their sources and SHA provenance.
4. **Paper-ready data.** The frozen CSV inputs for figures and tables are in `source_data/`; `configuration/DELIVERY_MANIFEST.json`, `MERGE_MANIFEST.sha256`, and reconciliation reports document their provenance and consistency.

The high-level findings and limitations are summarized in `documentation/RESULTS_SUMMARY_FOR_SUPERVISOR.md`: LocalIntent materially outperforms the generic two-stage baseline on semantic metrics; the paired repair effect is real but limited and model/dataset dependent; independent method runs use `seed=null` and are therefore not raw-generation paired.

## Figure, table, and source map

| Output | Frozen input CSV files | Generation script |
| --- | --- | --- |
| `figures/01_method_comparison_six_metrics.*`; `tables/main_results_table.*` | `source_data/paper_ready_method_comparison.csv` | `figure_scripts/01_method_comparison_six_metrics_titled.py` |
| `figures/02_repair_initial_final_metrics.*` | `paper_ready_repair_analysis.csv`; `figure_repair_comparison.csv` | `02_repair_initial_vs_final.py` |
| `figures/03_repair_rates_redesigned.*` | `paper_ready_repair_analysis.csv`; `figure_repair_comparison.csv` | `03_repair_rates_redesigned.py` |
| `figures/04_repair_outcome_summary.*` | `figure_repair_transitions.csv` | `04_repair_outcome_summary.py` |
| `figures/05A_timing.*`, `05B_timing_mean_median_p95.*`, `06_stage_level_latency_combined.*`; `tables/timing_table.*` | `paper_ready_timing.csv`; `figure_timing_summary.csv` | `05_timing_mean_median_p95.py`; `06_stage_level_latency.py` |
| `figures/07_error_taxonomy_2x4.*`; `tables/error_taxonomy_table.*` | `paper_ready_error_taxonomy.csv`; `figure_taxonomy.csv` | `07_error_taxonomy_counts.py` |
| `tables/repair_results_table.*` | `paper_ready_repair_analysis.csv` | Written by the paper-delivery generator |

For the complete map, see `FIGURE_SOURCE_MAP.md`. Shared plot colours and layout rules are defined in `figure_scripts/plot_common.py`.

## Reproduction

### A. Recreate the submitted figures and tables without model calls

This reads frozen CSV files only and does not modify raw results. Install the dependencies listed in `figure_scripts/requirements.txt`.

```bash
cd /Users/lty/Desktop/phase2_final
python3 -m pip install -r figure_scripts/requirements.txt
python3 figure_scripts/run_all.py \
  --data-dir source_data \
  --out-dir regenerated_figures
```

This produces seven figure types, each in PNG and PDF. To regenerate the paper-delivery figures and the four CSV/Markdown/LaTeX tables from the final CSV files:

```bash
python3 code/generate_paper_delivery.py \
  --input-dir source_data \
  --output-dir regenerated_delivery
```

### Optional: rerun the complete live protocol

`reproducibility_runner/` is an independent launcher included in this package. It does not modify frozen code, results, figures, or tables. Instead, it creates a copied compatibility runtime and writes entirely new artifacts below its own `reproduced_outputs/` directory. After installing the dependencies in `figure_scripts/requirements.txt`, starting Ollama, and pulling the four required model tags, run:

```bash
cd /Users/lty/Desktop/phase2_final/reproducibility_runner
./run_full_reproduction.sh
```

To validate paths and frozen SHA-256 inputs without making a model call, run `python3 run_full_reproduction.py`. See `reproducibility_runner/README.md` for prerequisites and output locations.

### Technical note

The frozen source scripts still contain their historical `prompt_engineering/phase2/...` paths. `reproducibility_runner/` automatically builds that compatible layout inside a new output directory, so a live rerun does not require the original `smartintent-main` folder and cannot overwrite frozen package contents. Use the model tags, endpoint, timeout, and generation settings recorded in `configuration/MATRIX_EXECUTION_MANIFEST.json`. Because `seed=null`, a new run is a protocol reproduction rather than a byte-identical replay.

## Audit against `ToDo list.pdf` (2026-07-24)

| Supervisor requirement | Audit result | Direct evidence in this package |
| --- | --- | --- |
| Two new variants, four models, two datasets, six metrics, common checker/scorer | Satisfied | 24 V5 cells; `PHASE2_V5_PROTOCOL.md`; `source_data/paper_ready_method_comparison.csv` (32 rows = 4 methods x 4 models x 2 datasets) |
| TwoStageGeneric uses two internal calls and records Stage 1 | Satisfied | `prompts/twostage_generic_v3_exact/`; V5-cell `per_request.jsonl` |
| LocalIntent+Repair is checker-triggered, one-attempt, and records initial/final paired results | Satisfied | `v5_protocol_runner.py`; `paper_ready_repair_analysis.csv`; `figure_repair_transitions.csv` |
| API-call and end-to-end timing, hardware/settings | Satisfied | `source_data/paper_ready_timing.csv` (5,687 rows); `figure_timing_summary.csv`; exported `hardware_info.txt`; manifests |
| Primary error taxonomy for failed final outputs | Satisfied | `source_data/paper_ready_error_taxonomy.csv` (1,827 rows); `figure_taxonomy.csv`; `tables/error_taxonomy_table.*` |
| Four required analytical figure/table families | Satisfied | Method comparison, repair, timing, and taxonomy are all in `figures/` and `tables/`, with source CSV files and scripts |
| PNG, PDF, script, input data, and regeneration instructions for every figure | Satisfied | `figures/`; `figure_scripts/`; `source_data/`; `figure_scripts/README_CN.md`; all seven plotting scripts were successfully rerun from frozen `source_data` |
| Full live rerun from this package alone | Satisfied (with local dependencies and models installed) | `reproducibility_runner/run_full_reproduction.sh` builds an isolated compatibility runtime; all new artifacts are written to `reproduced_outputs/` |

## Review conclusion

The package is ready for supervisor review with respect to experimental data, derived analyses, figures, tables, and audit material: raw outputs, CSV files, scripts, PDF/PNG figures, README files, and provenance manifests are present, and all seven plotting scripts have been successfully rerun from the frozen `source_data`.

`reproducibility_runner/` additionally provides a complete live-rerun entry point without the original project directory. 