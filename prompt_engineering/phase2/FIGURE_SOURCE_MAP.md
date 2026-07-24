# Figure Source Map

All numerical values in the figures come from CSV files in `source_data/`.
The final plotting scripts are in `figure_scripts/`; the frozen source CSV
files and the run/merge manifests are included so that all plots and tables can
be checked without rerunning any model.

| Figure | Purpose | Primary source CSV |
| --- | --- | --- |
| `01_method_comparison_six_metrics` | Four methods, four models, two datasets, six metrics | `paper_ready_method_comparison.csv` |
| `02_repair_initial_final_metrics` | Paired Initial versus Final metrics for LocalIntent+Repair | `paper_ready_repair_analysis.csv`, `figure_repair_comparison.csv` |
| `03_repair_rates_redesigned` | Repair trigger rate and conditional success rate | `paper_ready_repair_analysis.csv`, `figure_repair_comparison.csv` |
| `04_repair_transitions` | Request-level checker-state transitions | `figure_repair_transitions.csv` |
| `05A_timing` | End-to-end mean latency by method/model/dataset | `paper_ready_timing.csv`, `figure_timing_summary.csv` |
| `05B_timing_mean_median_p95` | End-to-end mean, median, and p95 latency | `paper_ready_timing.csv` |
| `06_stage_level_latency_combined` | TwoStage Stage 1/2 and Repair Initial/Repair-call latency | `paper_ready_timing.csv`, `figure_timing_summary.csv` |
| `07_error_taxonomy_2x4` | Annotated absolute primary error counts by method/model/dataset | `paper_ready_error_taxonomy.csv`, `figure_taxonomy.csv` |

## Table Map

| Table | Teacher requirement addressed |
| --- | --- |
| `tables/main_results_table.*` | Method comparison across the six metrics |
| `tables/repair_results_table.*` | Repair Initial/Final scores, trigger rate, and success rate |
| `tables/timing_table.*` | Mean, median, and p95 latency at end-to-end and stage level |
| `tables/error_taxonomy_table.*` | Primary error-type counts by method, model, and dataset |

## Reproduction

From this directory, use the included plotting entry point with the copied CSV
sources. The manifests in `configuration/` record the frozen sources, model
settings, and execution environment. Regeneration is a post-processing step;
it does not change the frozen model outputs.

```bash
python3 figure_scripts/run_all.py --data-dir source_data --out-dir regenerated_figures
```
