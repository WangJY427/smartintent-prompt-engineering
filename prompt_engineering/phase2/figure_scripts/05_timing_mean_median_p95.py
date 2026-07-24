from __future__ import annotations

import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from plot_common import DATASETS, METHODS, MODELS, configure_matplotlib, find_csv, prepare_out_dir, save_figure

METHOD_SHORT = ["Mono", "TSG", "LI", "LI+R"]
STATS = [
    ("mean_sec", "Mean (average)", "#3F6C8E"),
    ("median_sec", "Median (50th percentile)", "#78A7A3"),
    ("p95_sec", "P95 (95th percentile)", "#D78368"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot end-to-end mean, median and P95 latency.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out-dir", default="figures")
    args = parser.parse_args()

    configure_matplotlib()
    df = pd.read_csv(find_csv(args.data_dir, "figure_timing_summary.csv"))
    df = df[df["stage"] == "end_to_end"].copy()
    out_dir = prepare_out_dir(args.out_dir)

    fig, axes = plt.subplots(2, 4, figsize=(21, 9.6), sharey=True)
    ymax = float(df["p95_sec"].max()) * 1.08
    x = np.arange(len(METHODS))
    width = 0.23

    for r, (dataset, dataset_label) in enumerate(DATASETS):
        for c, model in enumerate(MODELS):
            ax = axes[r, c]
            panel = df[(df["dataset"] == dataset) & (df["model"] == model)]
            for i, (column, label, color) in enumerate(STATS):
                values = []
                for method in METHODS:
                    row = panel[panel["method"] == method]
                    values.append(float(row[column].iloc[0]) if not row.empty else np.nan)
                ax.bar(x + (i - 1) * width, values, width=width,
                       color=color, label=label, edgecolor="white",
                       linewidth=0.8, zorder=3)
            ax.set_ylim(0, ymax)
            ax.set_xticks(x)
            ax.set_xticklabels(METHOD_SHORT)
            ax.set_title(model, fontsize=16, fontweight="semibold", pad=12)
            ax.grid(axis="y", linestyle="--", linewidth=0.7, alpha=0.24, zorder=0)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            if c == 0:
                ax.set_ylabel("Latency (s)")
            else:
                ax.tick_params(axis="y", labelleft=False)

    fig.text(0.015, 0.67, "Non-persistent", rotation=90,
             ha="center", va="center", fontsize=15, fontweight="semibold")
    fig.text(0.015, 0.275, "Rule", rotation=90,
             ha="center", va="center", fontsize=15, fontweight="semibold")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.945),
               ncol=3, frameon=False, fontsize=13, columnspacing=2.2,
               handlelength=1.6)
    fig.suptitle("End-to-End Latency Across Methods and Models",
                 fontsize=21, fontweight="bold", y=0.992)
    plt.subplots_adjust(left=0.06, right=0.995, top=0.86, bottom=0.09,
                        wspace=0.13, hspace=0.26)

    png, pdf = save_figure(fig, out_dir / "05_timing_mean_median_p95")
    plt.close(fig)
    print(png)
    print(pdf)


if __name__ == "__main__":
    main()
