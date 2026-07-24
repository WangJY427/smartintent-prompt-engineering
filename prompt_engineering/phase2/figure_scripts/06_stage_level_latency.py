from __future__ import annotations

import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from plot_common import DATASETS, MODELS, configure_matplotlib, find_csv, prepare_out_dir, save_figure

STAGES = [
    ("TwoStageGeneric", "stage1", "TSG Stage 1", "#7FA6C9"),
    ("TwoStageGeneric", "stage2", "TSG Stage 2", "#4D789E"),
    ("LocalIntent+Repair", "initial", "LI+R Initial", "#7FAE95"),
    ("LocalIntent+Repair", "repair", "LI+R Repair", "#D9866B"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot stage-level latency for TSG and LI+R.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out-dir", default="figures")
    args = parser.parse_args()

    configure_matplotlib()
    df = pd.read_csv(find_csv(args.data_dir, "figure_timing_summary.csv"))
    out_dir = prepare_out_dir(args.out_dir)

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.8), sharey=True)
    x = np.arange(len(MODELS))
    width = 0.19
    offsets = np.array([-1.5, -0.5, 0.5, 1.5]) * width

    for ax, (dataset, dataset_label) in zip(axes, DATASETS):
        panel = df[df["dataset"] == dataset]
        for i, (method, stage, label, color) in enumerate(STAGES):
            values, ns = [], []
            for model in MODELS:
                row = panel[(panel["model"] == model) &
                            (panel["method"] == method) &
                            (panel["stage"] == stage)]
                values.append(float(row["mean_sec"].iloc[0]) if not row.empty else 0.0)
                ns.append(int(row["n"].iloc[0]) if not row.empty else 0)
            bars = ax.bar(x + offsets[i], values, width=width, label=label,
                          color=color, edgecolor="white", linewidth=0.7, zorder=3)
            if stage == "repair":
                for bar, n in zip(bars, ns):
                    h = bar.get_height()
                    ax.text(bar.get_x() + bar.get_width()/2,
                            h + max(0.25, h*0.02), f"n={n}",
                            ha="center", va="bottom", fontsize=9,
                            fontweight="semibold", color="#6D4A3B")
        ax.set_xticks(x)
        ax.set_xticklabels(MODELS)
        ax.set_title(dataset_label, fontsize=15, fontweight="semibold", pad=10)
        ax.grid(axis="y", linestyle="--", linewidth=0.6, alpha=0.24, zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0].set_ylabel("Mean stage latency (s)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.91),
               ncol=4, frameon=False, fontsize=11, columnspacing=1.8)
    fig.suptitle("Stage-Level Latency Across Models and Datasets",
                 fontsize=19, fontweight="bold", y=0.98)
    fig.text(0.5, 0.025,
             "Repair latency is computed on triggered requests only; n denotes the number of triggered requests.",
             ha="center", fontsize=10.5, color="#666666")
    plt.tight_layout(rect=[0.035, 0.075, 0.995, 0.82], w_pad=2.2)

    png, pdf = save_figure(fig, out_dir / "06_stage_level_latency")
    plt.close(fig)
    print(png)
    print(pdf)


if __name__ == "__main__":
    main()
