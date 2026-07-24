# Phase 2 V5：实现、结果与复现说明

## 一句话概览

本包冻结了 Phase 2 V5 的完整实验审计链：**数据集与提示词 → 四种方法的请求级输出 → 统一评分/汇总 CSV → 图和表**。实验在 4 个本地模型、2 个数据集上比较 Monolithic、TwoStageGeneric、LocalIntent 和 LocalIntent+Repair；指标为 IU、DI、CH、APC、OFC、LC。

## 代码如何实现

| 层次 | 实现与职责 | 对应文件/目录 |
| --- | --- | --- |
| 输入 | 固定 101 条 `non_persistent` 与 54 条 `rule` 请求 | `dataset/dataset_new_aligned.jsonl`；`dataset/dataset_rule_en.jsonl` |
| 方法 | TwoStageGeneric 先路由后生成；LocalIntent 使用任务特定提示；Repair 仅在 checker 失败时至多额外调用一次，并采用接受/回退策略 | `prompts/`；`code/phase2_v5_candidate/v5_protocol_runner.py`；`documentation/PHASE2_V5_PROTOCOL.md` |
| 统一执行与评分 | 统一调用模型、解析 JSON、检查上下文/规则可行性、计算六项指标、记录时延和主错误类型 | `code/formal_wrapper_v5/formal_wrapper_v5.py`；`code/experiment_utils.py` |
| V5 矩阵 | 4 模型 × 2 数据集 × 3 个 V5 方法 = 24 个单元格；每个单元格保留逐请求记录 | `code/phase2_v5_candidate/run_v5_full_matrix.py`；`raw_experiment_outputs/phase2_v5_full_matrix/cells/` |
| Monolithic 对照 | 以同一 V5 解析器、checker、scorer 运行单调用基线，共 8 个单元格 | `code/monolithic_compat_v5/`；`raw_experiment_outputs/monolithic_compat_v5_matrix/cells/` |

Repair 的关键约束是：初始输出 checker 通过则不调用 repair；失败时只允许一次 repair；repair 候选须通过 checker 与最小改动接受规则，否则最终结果回退为初始输出。完整定义见 `documentation/PHASE2_V5_PROTOCOL.md`。

## 结果如何得到

1. 原始逐请求证据：V5 的 24 个单元格（每个为 101 或 54 条）和 Monolithic 的 8 个单元格均保存 `per_request.jsonl`、时延、导出 CSV、单元格 manifest 及完成标记。
2. V5 汇总：`code/phase2_v5_candidate/postprocess_v5_full_matrix.py` 从 V5 请求级 JSONL 计算方法指标、Repair 初始/最终配对比较、时延统计和错误分类。
3. 四方法合并：`code/monolithic_compat_v5/merge_v5_monolithic.py` 将 V5 与 Monolithic 请求级输出合并；`configuration/MERGE_MANIFEST.json` 固定来源与 SHA。
4. 最终交付数据：`source_data/` 是成图成表的冻结 CSV；`configuration/DELIVERY_MANIFEST.json`、`MERGE_MANIFEST.sha256` 和各 reconciliation report 提供来源与一致性记录。

最终总体结论与限制见 `documentation/RESULTS_SUMMARY_FOR_SUPERVISOR.md`：LocalIntent 相比通用两阶段基线有明显语义指标优势；Repair 的配对改善存在但幅度有限且随模型/数据集而变；跨方法独立运行使用 `seed=null`，不可将其当作原始生成的一一配对比较。

## 图、表与数据的对应关系

| 产物 | 数据来源 | 生成脚本 |
| --- | --- | --- |
| `figures/01_method_comparison_six_metrics.*`；`tables/main_results_table.*` | `source_data/paper_ready_method_comparison.csv` | `figure_scripts/01_method_comparison_six_metrics_titled.py` |
| `figures/02_repair_initial_final_metrics.*` | `paper_ready_repair_analysis.csv`、`figure_repair_comparison.csv` | `02_repair_initial_vs_final.py` |
| `figures/03_repair_rates_redesigned.*` | `paper_ready_repair_analysis.csv`、`figure_repair_comparison.csv` | `03_repair_rates_redesigned.py` |
| `figures/04_repair_outcome_summary.*` | `figure_repair_transitions.csv` | `04_repair_outcome_summary.py` |
| `figures/05A_timing.*`、`05B_timing_mean_median_p95.*`、`06_stage_level_latency_combined.*`；`tables/timing_table.*` | `paper_ready_timing.csv`、`figure_timing_summary.csv` | `05_timing_mean_median_p95.py`、`06_stage_level_latency.py` |
| `figures/07_error_taxonomy_2x4.*`；`tables/error_taxonomy_table.*` | `paper_ready_error_taxonomy.csv`、`figure_taxonomy.csv` | `07_error_taxonomy_counts.py` |
| `tables/repair_results_table.*` | `paper_ready_repair_analysis.csv` | 由交付生成器写出；数据定义同上 |

完整映射见 `FIGURE_SOURCE_MAP.md`；绘图脚本共用配色和版式定义在 `figure_scripts/plot_common.py`。

## 如何复现

### A. 无需模型，复现已提交的图和表（推荐给审阅者）

这会只读取冻结 CSV，不改动原始结果。需要 Python 及 `figure_scripts/requirements.txt` 中的依赖。

```bash
cd /Users/lty/Desktop/phase2_final
python3 -m pip install -r figure_scripts/requirements.txt
python3 figure_scripts/run_all.py \
  --data-dir source_data \
  --out-dir regenerated_figures
```

预期得到 7 类、各含 PNG 与 PDF 的图。若需从最终交付 CSV 一次重新生成图和四张 CSV/Markdown/LaTeX 表：

```bash
python3 code/generate_paper_delivery.py \
  --input-dir source_data \
  --output-dir regenerated_delivery
```

### 可选：从零调用模型重跑完整协议

本包已包含独立的 `reproducibility_runner/`。它不会修改本包已完成的冻结代码、结果、图或表，而是在自己的 `reproduced_outputs/` 下复制兼容运行时并写入全新的结果。安装 `figure_scripts/requirements.txt` 中的 Python 依赖、启动 Ollama 并准备四个指定模型后，在该目录运行：

```bash
cd /Users/lty/Desktop/phase2_final/reproducibility_runner
./run_full_reproduction.sh
```

运行前如只想检查资产和路径、且不调用模型：`python3 run_full_reproduction.py`。完整说明见 `reproducibility_runner/README.md`；新结果、合并 CSV、图和表均位于该目录的 `reproduced_outputs/`。

### 技术说明

冻结的原始脚本仍保留历史 `prompt_engineering/phase2/...` 路径；`reproducibility_runner/` 会在新输出目录中自动构建这一兼容布局，因此运行时不需要原始 `smartintent-main` 文件夹，也不会改写本包中的冻结内容。

## 对导师 ToDo list.pdf 的核验（2026-07-24）

| 导师要求 | 核验结论 | 本包中的直接证据 |
| --- | --- | --- |
| 两个新变体、4 模型、2 数据集、6 指标、统一 checker/scorer | 满足 | 24 个 V5 单元格；`PHASE2_V5_PROTOCOL.md`；`source_data/paper_ready_method_comparison.csv`（32 行 = 4 方法 × 4 模型 × 2 数据集） |
| TwoStageGeneric 两次内部调用与 Stage-1 记录 | 满足 | `prompts/twostage_generic_v3_exact/`；各 V5 单元格 `per_request.jsonl` |
| LocalIntent+Repair：checker 触发、仅一次、记录初始/最终及配对指标 | 满足 | `v5_protocol_runner.py`；`paper_ready_repair_analysis.csv`；`figure_repair_transitions.csv` |
| 每次 API 调用与端到端时延，含硬件/设置 | 满足 | `source_data/paper_ready_timing.csv`（5,687 行）；`figure_timing_summary.csv`；各导出目录 `hardware_info.txt`；manifest |
| 最终失败输出的主错误分类 | 满足 | `source_data/paper_ready_error_taxonomy.csv`（1,827 行）；`figure_taxonomy.csv`；`tables/error_taxonomy_table.*` |
| 四类指定分析图/表 | 满足 | 方法比较、Repair、时延、错误分类均在 `figures/`、`tables/`，并有对应 source CSV 与脚本 |
| 每图 PNG、PDF、脚本、输入数据、再生成说明 | 满足 | `figures/`、`figure_scripts/`、`source_data/`、`figure_scripts/README_CN.md`；本次也已在临时目录成功重跑 7 个脚本 |
| 结果可完整从本包独立重新跑模型 | 满足（需本地安装依赖和模型） | `reproducibility_runner/run_full_reproduction.sh` 构建隔离兼容运行时；全部新输出位于 `reproduced_outputs/` |

### 审阅结论

就导师要求的**实验数据、后续分析数据、图、表和审计材料**而言，包已满足提交条件：原始输出、CSV、脚本、PDF/PNG、README 与追溯 manifest 均存在，且 7 个绘图脚本已实际从冻结 `source_data` 成功重跑。`reproducibility_runner/` 另外提供不依赖原工程目录的完整模型重跑入口。