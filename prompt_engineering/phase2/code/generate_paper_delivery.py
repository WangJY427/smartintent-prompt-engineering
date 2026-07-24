"""Generate paper figures and tables from the immutable merge CSV package only."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


METRICS = ["IU", "DI", "CH", "APC", "OFC", "LC"]
MODELS = ["gemma2:2b", "qwen2.5:3b", "gemma3:4b", "gemma2:9b"]
DATASETS = ["non_persistent", "rule"]
METHODS = ["Monolithic", "TwoStageGeneric", "LocalIntent", "LocalIntent+Repair"]
COLORS = {"Monolithic": "#6c757d", "TwoStageGeneric": "#d95f02", "LocalIntent": "#1b9e77", "LocalIntent+Repair": "#7570b3"}


def mkdirs(root: Path) -> tuple[Path, Path, Path]:
    figs, tables, scripts = root / "figures", root / "tables", root / "scripts"
    figs.mkdir(parents=True, exist_ok=False)
    tables.mkdir(parents=True, exist_ok=False)
    scripts.mkdir(parents=True, exist_ok=False)
    return figs, tables, scripts


def save(fig, target: Path, rect=None) -> None:
    fig.tight_layout(rect=rect)
    fig.savefig(target.with_suffix(".png"), dpi=220, bbox_inches="tight")
    fig.savefig(target.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def markdown_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(lines) + "\n"


def save_table(df: pd.DataFrame, path: Path, index: bool = False) -> None:
    df.to_csv(path.with_suffix(".csv"), index=index)
    shown = df.copy()
    for col in shown.select_dtypes(include="number").columns:
        shown[col] = shown[col].map(lambda x: f"{x:.3f}" if isinstance(x, float) else x)
    path.with_suffix(".md").write_text(markdown_table(shown), encoding="utf-8")
    path.with_suffix(".tex").write_text(shown.to_latex(index=index, escape=True), encoding="utf-8")


def method_figure(method: pd.DataFrame, figs: Path) -> None:
    fig, axes = plt.subplots(2, 4, figsize=(17, 7.4), sharey=True)
    width = .19
    x = np.arange(len(METRICS))
    for r, dataset in enumerate(DATASETS):
        for c, model in enumerate(MODELS):
            ax = axes[r, c]
            subset = method[(method.dataset == dataset) & (method.model == model)].set_index("method")
            for j, name in enumerate(METHODS):
                vals = [subset.loc[name, metric] if name in subset.index else np.nan for metric in METRICS]
                ax.bar(x + (j - 1.5) * width, vals, width, color=COLORS[name], label=name)
            ax.set_title(f"{model}\n{dataset}", fontsize=10)
            ax.set_xticks(x, METRICS, rotation=35, ha="right")
            ax.set_ylim(0, 1.05)
            if c == 0: ax.set_ylabel("Metric rate")
            ax.grid(axis="y", alpha=.18)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.945), ncol=4, frameon=False)
    fig.suptitle("Method comparison across six metrics", y=0.995)
    save(fig, figs / "fig_method_comparison_six_metrics", rect=[0, 0, 1, 0.84])


def baseline_figure(method: pd.DataFrame, figs: Path) -> None:
    baseline_methods = ["Monolithic", "TwoStageGeneric", "LocalIntent"]
    focus_metrics = ["IU", "APC", "OFC", "LC"]
    fig, axes = plt.subplots(2, 4, figsize=(17, 7.4), sharey=True)
    width = .24
    x = np.arange(len(focus_metrics))
    for r, dataset in enumerate(DATASETS):
        for c, model in enumerate(MODELS):
            ax = axes[r, c]
            subset = method[(method.dataset == dataset) & (method.model == model)].set_index("method")
            for j, name in enumerate(baseline_methods):
                vals = [subset.loc[name, metric] if name in subset.index else np.nan for metric in focus_metrics]
                ax.bar(x + (j - 1) * width, vals, width, color=COLORS[name], label=name)
            ax.set_title(f"{model}\n{dataset}", fontsize=10)
            ax.set_xticks(x, focus_metrics, rotation=35, ha="right")
            ax.set_ylim(0, 1.05)
            if c == 0: ax.set_ylabel("Metric rate")
            ax.grid(axis="y", alpha=.18)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.945), ncol=3, frameon=False)
    fig.suptitle("Baseline comparison: Monolithic, TwoStageGeneric, and LocalIntent", y=0.995)
    save(fig, figs / "fig_baseline_comparison", rect=[0, 0, 1, 0.84])


def repair_figures(repair: pd.DataFrame, transitions: pd.DataFrame, figs: Path) -> None:
    all_rows = repair[repair.subset == "all_requests"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, dataset in zip(axes, DATASETS):
        s = all_rows[all_rows.dataset == dataset].set_index("model").reindex(MODELS)
        x = np.arange(len(MODELS))
        ax.bar(x - .18, s.trigger_rate, .36, label="Trigger rate", color="#d95f02")
        ax.bar(x + .18, s.success_rate_triggered, .36, label="Success rate (triggered)", color="#1b9e77")
        ax.set_xticks(x, MODELS, rotation=30, ha="right")
        ax.set_ylim(0, 1.05); ax.set_title(dataset); ax.grid(axis="y", alpha=.18)
    axes[0].set_ylabel("Rate"); axes[0].legend(frameon=False)
    fig.suptitle("Repair trigger and accepted-repair rates", y=0.995)
    save(fig, figs / "fig_repair_rates")

    fig, axes = plt.subplots(2, 4, figsize=(17, 7.4), sharey=True)
    x = np.arange(len(METRICS)); width = .36
    for r, dataset in enumerate(DATASETS):
        for c, model in enumerate(MODELS):
            ax = axes[r, c]
            row = all_rows[(all_rows.dataset == dataset) & (all_rows.model == model)].iloc[0]
            initial = [row[f"{m}_initial_rate"] for m in METRICS]
            final = [row[f"{m}_final_rate"] for m in METRICS]
            ax.bar(x - width/2, initial, width, label="Initial", color="#6c757d")
            ax.bar(x + width/2, final, width, label="Final", color="#7570b3")
            ax.set_title(f"{model}\n{dataset}", fontsize=10); ax.set_xticks(x, METRICS, rotation=35, ha="right")
            ax.set_ylim(0, 1.05); ax.grid(axis="y", alpha=.18)
            if c == 0: ax.set_ylabel("Metric rate")
    handles, labels = axes[0, 0].get_legend_handles_labels(); fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.945), ncol=2, frameon=False)
    fig.suptitle("LocalIntent+Repair: initial versus final metrics (all requests)", y=0.995)
    save(fig, figs / "fig_repair_initial_final_metrics", rect=[0, 0, 1, 0.84])

    total = transitions.groupby("repair_outcome_category", as_index=False)["count"].sum().sort_values("count")
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    ax.barh(total.repair_outcome_category, total["count"], color="#7570b3")
    ax.set_xlabel("Requests"); ax.set_title("Repair outcome transitions across models and datasets")
    ax.grid(axis="x", alpha=.18)
    save(fig, figs / "fig_repair_transitions")


def timing_figures(summary: pd.DataFrame, figs: Path) -> None:
    fig, axes = plt.subplots(2, 4, figsize=(17, 7.2), sharey=False)
    stats = [("mean_sec", "Mean"), ("median_sec", "Median"), ("p95_sec", "P95")]
    stat_colors = ["#4c78a8", "#72b7b2", "#f58518"]
    width = 0.24
    for r, dataset in enumerate(DATASETS):
        for c, model in enumerate(MODELS):
            ax = axes[r, c]
            s = summary[(summary.dataset == dataset) & (summary.model == model) & (summary.stage == "end_to_end")].set_index("method")
            x = np.arange(len(METHODS))
            for j, (column, label) in enumerate(stats):
                vals = [s.loc[m, column] if m in s.index else np.nan for m in METHODS]
                ax.bar(x + (j - 1) * width, vals, width, color=stat_colors[j], label=label)
            ax.set_xticks(np.arange(4), ["Mono", "TSG", "LI", "LI+R"], rotation=25, ha="right")
            ax.set_title(f"{model}\n{dataset}", fontsize=10); ax.set_ylabel("Seconds")
            ax.grid(axis="y", alpha=.18)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=3, frameon=False)
    fig.suptitle("End-to-end latency: mean, median, and p95", y=0.995)
    save(fig, figs / "fig_timing_end_to_end", rect=[0, 0, 1, 0.88])

    stages = ["stage1", "stage2", "initial", "repair"]
    stage_rows = summary[summary.stage.isin(stages)]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), sharey=False)
    for ax, dataset in zip(axes, DATASETS):
        s = stage_rows[stage_rows.dataset == dataset].groupby(["method", "stage"], as_index=False)["mean_sec"].mean()
        labels = [f"{m}\n{st}" for m, st in zip(s.method, s.stage)]
        ax.bar(np.arange(len(s)), s.mean_sec, color=[COLORS[m] for m in s.method])
        ax.set_xticks(np.arange(len(s)), labels, rotation=40, ha="right")
        ax.set_title(dataset); ax.set_ylabel("Mean generation seconds"); ax.grid(axis="y", alpha=.18)
    fig.suptitle("Stage-level latency (mean across models)", y=0.995)
    save(fig, figs / "fig_timing_stage_level")


def taxonomy_figure(taxonomy: pd.DataFrame, figs: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(16, 5.5), sharey=True)
    for ax, dataset in zip(axes, DATASETS):
        s = taxonomy[taxonomy.dataset == dataset].copy()
        s["label"] = s.model + "\n" + s.method
        pivot = s.pivot_table(index="label", columns="primary_error", values="count", aggfunc="sum", fill_value=0)
        pivot = pivot.sort_index()
        bottom = np.zeros(len(pivot))
        for error in pivot.columns:
            ax.bar(np.arange(len(pivot)), pivot[error], bottom=bottom, label=error)
            bottom += pivot[error].to_numpy()
        ax.set_title(dataset); ax.set_xticks(np.arange(len(pivot)), pivot.index, rotation=48, ha="right", fontsize=8)
        ax.set_ylabel("Failed outputs"); ax.grid(axis="y", alpha=.18)
    handles, labels = axes[0].get_legend_handles_labels(); fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.945), ncol=4, frameon=False)
    fig.suptitle("Primary error taxonomy by method, model and dataset", y=0.995)
    save(fig, figs / "fig_error_taxonomy", rect=[0, 0, 1, 0.84])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists(): raise SystemExit("Refusing to overwrite output directory")
    args.output_dir.mkdir(parents=True)
    figs, tables, scripts = mkdirs(args.output_dir)
    shutil.copy2(Path(__file__), scripts / Path(__file__).name)
    method = pd.read_csv(args.input_dir / "paper_ready_method_comparison.csv")
    timing = pd.read_csv(args.input_dir / "paper_ready_timing.csv")
    taxonomy = pd.read_csv(args.input_dir / "paper_ready_error_taxonomy.csv")
    repair = pd.read_csv(args.input_dir / "paper_ready_repair_analysis.csv")
    transitions = pd.read_csv(args.input_dir / "figure_repair_transitions.csv")
    summary = pd.read_csv(args.input_dir / "figure_timing_summary.csv")
    tax_summary = pd.read_csv(args.input_dir / "figure_taxonomy.csv")
    method_figure(method, figs); baseline_figure(method, figs); repair_figures(repair, transitions, figs); timing_figures(summary, figs); taxonomy_figure(tax_summary, figs)
    save_table(method, tables / "main_results_table")
    save_table(repair, tables / "repair_results_table")
    save_table(summary, tables / "timing_table")
    save_table(tax_summary, tables / "error_taxonomy_table")
    (args.output_dir / "README.md").write_text(
        "# Paper delivery figures and tables\n\n"
        "Regenerate with:\n\n```bash\n"
        f"python3 scripts/generate_paper_delivery.py --input-dir {args.input_dir} --output-dir <new-output-dir>\n```\n"
        "\nAll figure/table values are read only from the merge-package CSV files.\n", encoding="utf-8")


if __name__ == "__main__": main()
