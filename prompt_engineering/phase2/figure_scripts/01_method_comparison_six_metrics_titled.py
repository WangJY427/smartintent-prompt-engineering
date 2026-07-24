from __future__ import annotations

import argparse

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from plot_common import (
    DATASETS,
    METHODS,
    METHOD_COLORS,
    MODELS,
    configure_matplotlib,
    prepare_out_dir,
    find_csv,
    save_figure,
)

METRICS = ["IU", "DI", "CH", "APC", "OFC", "LC"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Plot the four-method comparison across six metrics."
    )
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out-dir", default="./paper_figures")
    args = parser.parse_args()

    configure_matplotlib()

    csv_path = find_csv(args.data_dir, "paper_ready_method_comparison.csv")
    df = pd.read_csv(csv_path)
    out_dir = prepare_out_dir(args.out_dir)

    fig, axes = plt.subplots(
        2,
        4,
        figsize=(18, 9),
        sharex=True,
        sharey=True,
    )

    x = np.arange(len(METRICS))
    width = 0.18
    offsets = np.array([-1.5, -0.5, 0.5, 1.5]) * width

    for row_index, (dataset, dataset_label) in enumerate(DATASETS):
        for col_index, model in enumerate(MODELS):
            ax = axes[row_index, col_index]
            panel = df[
                (df["dataset"] == dataset)
                & (df["model"] == model)
            ]

            for method_index, method in enumerate(METHODS):
                method_row = panel[panel["method"] == method]
                if method_row.empty:
                    raise ValueError(
                        f"Missing row for dataset={dataset}, "
                        f"model={model}, method={method}"
                    )

                values = [
                    float(method_row[metric].iloc[0])
                    for metric in METRICS
                ]
                ax.bar(
                    x + offsets[method_index],
                    values,
                    width=width,
                    color=METHOD_COLORS[method],
                    label=method,
                    edgecolor="white",
                    linewidth=0.55,
                    zorder=3,
                )

            ax.set_ylim(0, 1.05)
            ax.set_xticks(x)
            ax.set_xticklabels(METRICS)
            ax.set_title(
                model,
                fontsize=15,
                fontweight="semibold",
                pad=8,
            )
            ax.grid(
                axis="y",
                linestyle="--",
                linewidth=0.6,
                alpha=0.22,
                zorder=0,
            )
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

            if col_index != 0:
                ax.tick_params(axis="y", labelleft=False)

    axes[0, 0].set_ylabel(
        "Non-persistent\nRate",
        fontsize=13,
        fontweight="semibold",
    )
    axes[1, 0].set_ylabel(
        "Rule\nRate",
        fontsize=13,
        fontweight="semibold",
    )

    fig.supxlabel("Evaluation metric", fontsize=13, y=0.035)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="upper center",
        ncol=4,
        frameon=False,
        fontsize=12,
        bbox_to_anchor=(0.5, 0.93),
        columnspacing=1.8,
    )

    fig.suptitle(
        "Method Comparison Across Models and Datasets",
        fontsize=20,
        fontweight="bold",
        y=0.99,
    )

    plt.subplots_adjust(
        left=0.065,
        right=0.995,
        top=0.80,
        bottom=0.10,
        wspace=0.08,
        hspace=0.20,
    )

    png, pdf = save_figure(
        fig,
        out_dir / "01_method_comparison_six_metrics_titled",
    )
    plt.close(fig)

    print(png)
    print(pdf)


if __name__ == "__main__":
    main()
