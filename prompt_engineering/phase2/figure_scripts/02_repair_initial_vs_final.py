from __future__ import annotations

import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from plot_common import DATASETS, MODELS, configure_matplotlib, find_csv, prepare_out_dir, save_figure

METRICS = ["IU", "DI", "CH", "APC", "OFC", "LC"]
COLORS = {"Initial": "#6E8FBE", "Final": "#C85D4B"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot LocalIntent+Repair initial vs final metrics.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out-dir", default="figures")
    args = parser.parse_args()

    configure_matplotlib()
    df = pd.read_csv(find_csv(args.data_dir, "figure_repair_comparison.csv"))
    df = df[df["subset"] == "all_requests"].copy()
    out_dir = prepare_out_dir(args.out_dir)

    fig, axes = plt.subplots(2, 4, figsize=(18, 8.5), sharey=True)
    x = np.arange(len(METRICS))
    width = 0.34

    for r, (dataset, dataset_label) in enumerate(DATASETS):
        for c, model in enumerate(MODELS):
            ax = axes[r, c]
            row = df[(df["dataset"] == dataset) & (df["model"] == model)]
            initial = [float(row[f"{m}_initial_rate"].iloc[0]) if not row.empty else np.nan for m in METRICS]
            final = [float(row[f"{m}_final_rate"].iloc[0]) if not row.empty else np.nan for m in METRICS]
            ax.bar(x - width/2, initial, width=width, color=COLORS["Initial"],
                   label="Initial", edgecolor="white", linewidth=0.5)
            ax.bar(x + width/2, final, width=width, color=COLORS["Final"],
                   label="Final", edgecolor="white", linewidth=0.5)
            ax.set_ylim(0, 1.05)
            ax.set_xticks(x)
            ax.set_xticklabels(METRICS if r == 1 else [])
            ax.set_title(model, fontweight="semibold", pad=8)
            ax.grid(axis="y", linestyle="--", linewidth=0.6, alpha=0.22)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            if c != 0:
                ax.tick_params(axis="y", labelleft=False)

    axes[0, 0].set_ylabel("Non-persistent\nRate", fontweight="semibold")
    axes[1, 0].set_ylabel("Rule\nRate", fontweight="semibold")
    fig.supxlabel("Evaluation metric", fontsize=13, y=0.03)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False,
               fontsize=12, bbox_to_anchor=(0.5, 0.94))
    fig.suptitle("Repair Initial vs Final Metrics", fontsize=20,
                 fontweight="bold", y=0.99)
    plt.subplots_adjust(left=0.07, right=0.995, top=0.83, bottom=0.10,
                        wspace=0.08, hspace=0.18)

    png, pdf = save_figure(fig, out_dir / "02_repair_initial_vs_final")
    plt.close(fig)
    print(png)
    print(pdf)


if __name__ == "__main__":
    main()
