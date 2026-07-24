# 论文结果图脚本

本目录包含目前最终采用的 7 类结果图脚本。每个脚本同时输出高清 PNG 和矢量 PDF。

## 所需 CSV

把以下汇总 CSV 放在同一个数据目录中；脚本也会递归搜索子目录：

- `figure_baseline_comparison.csv`
- `figure_repair_comparison.csv`
- `figure_repair_transitions.csv`
- `figure_timing_summary.csv`
- `figure_taxonomy.csv`

建议直接把 `--data-dir` 指向项目中的 `v5_plus_monolithic_final_package` 或最终 paper delivery 目录。

## 安装

```bash
python -m pip install -r requirements.txt
```

## 一次生成全部图片

```bash
python run_all.py \
  --data-dir /path/to/v5_plus_monolithic_final_package \
  --out-dir ./paper_figures
```

## 单独生成

```bash
python 01_method_comparison_six_metrics_titled.py --data-dir /path/to/data --out-dir ./paper_figures
python 02_repair_initial_vs_final.py       --data-dir /path/to/data --out-dir ./paper_figures
python 03_repair_rates_redesigned.py        --data-dir /path/to/data --out-dir ./paper_figures
python 04_repair_outcome_summary.py         --summary-csv /path/to/figure_repair_transitions.csv --out-dir ./paper_figures
python 05_timing_mean_median_p95.py         --data-dir /path/to/data --out-dir ./paper_figures
python 06_stage_level_latency.py            --data-dir /path/to/data --out-dir ./paper_figures
python 07_error_taxonomy_counts.py          --data-dir /path/to/data --out-dir ./paper_figures
```

## 图与脚本对应关系

1. `01_method_comparison_six_metrics_titled.py`：四种方法 × 六个指标，2×4 模型/数据集布局。
2. `02_repair_initial_vs_final.py`：LocalIntent+Repair 的 initial 与 final 指标比较。
3. `03_repair_rates_redesigned.py`：Repair trigger rate 与 triggered-success rate；成功率只在触发 Repair 的请求中计算，零触发显示为 N/A。
4. `04_repair_outcome_summary.py`：跨模型与数据集汇总 Repair outcome；包含未触发、未改变、回退、改善四类请求。
5. `05_timing_mean_median_p95.py`：端到端 Mean / Median / P95 延迟。
6. `06_stage_level_latency.py`：TSG Stage 1/2 与 LI+R Initial/Repair 的阶段延迟；Repair 柱标注触发数 `n`。
7. `07_error_taxonomy_counts.py`：Primary error 的正式 count 图，不是百分比图。

## 缩写

- `Mono` = Monolithic
- `TSG` = TwoStageGeneric
- `LI` = LocalIntent
- `LI+R` = LocalIntent+Repair

脚本中的配色、字号、图间距都集中在代码顶部或 `plot_common.py` 中，可以直接修改。
