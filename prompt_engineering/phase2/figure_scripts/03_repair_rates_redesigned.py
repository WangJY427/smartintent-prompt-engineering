from __future__ import annotations

import argparse

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from plot_common import (
    DATASETS,
    MODELS,
    configure_matplotlib,
    prepare_out_dir,
    find_csv,
    save_figure,
)

TRIGGER_COLOR = "#789ACE"
SUCCESS_COLOR = "#69A973"


def add_value_labels(ax, bars, labels) -> None:
    for bar, label in zip(bars, labels):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            max(bar.get_height(), 0) + 0.018,
            label,
            ha="center",
            va="bottom",
            fontsize=11,
            color="#111111",
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Plot repair trigger and success rates by model and dataset."
    )
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out-dir", default="./paper_figures")
    args = parser.parse_args()

    configure_matplotlib()

    csv_path = find_csv(args.data_dir, "figure_repair_comparison.csv")
    df = pd.read_csv(csv_path)
    df = df[df["subset"] == "all_requests"].copy()
    out_dir = prepare_out_dir(args.out_dir)

    fig, axes = plt.subplots(
        1,
        2,
        figsize=(13.5, 6.2),
        sharey=True,
    )

    x = np.arange(len(MODELS))
    width = 0.34

    for ax, (dataset, dataset_label) in zip(axes, DATASETS):
        panel = (
            df[df["dataset"] == dataset]
            .set_index("model")
            .reindex(MODELS)
        )

        trigger_values = (
            pd.to_numeric(panel["trigger_rate"], errors="coerce")
            .fillna(0.0)
            .to_numpy()
        )
        success_raw = (
            pd.to_numeric(
                panel["success_rate_triggered"],
                errors="coerce",
            )
            .to_numpy()
        )
        triggered_counts = (
            pd.to_numeric(panel["repair_triggered"], errors="coerce")
            .fillna(0)
            .astype(int)
            .to_numpy()
        )
        success_values = np.nan_to_num(success_raw, nan=0.0)

        trigger_bars = ax.bar(
            x - width / 2,
            trigger_values,
            width=width,
            label="Trigger rate",
            color=TRIGGER_COLOR,
            edgecolor="white",
            linewidth=0.6,
            zorder=3,
        )
        success_bars = ax.bar(
            x + width / 2,
            success_values,
            width=width,
            label="Success rate (given trigger)",
            color=SUCCESS_COLOR,
            edgecolor="white",
            linewidth=0.6,
            zorder=3,
        )

        add_value_labels(
            ax,
            trigger_bars,
            [f"{value:.2f}" for value in trigger_values],
        )
        add_value_labels(
            ax,
            success_bars,
            [
                f"{value:.2f}" if n > 0 else "N/A"
                for value, n in zip(success_raw, triggered_counts)
            ],
        )

        ax.set_xticks(x)
        ax.set_xticklabels(MODELS, fontsize=11)
        ax.set_ylim(0, 1.05)
        ax.set_title(
            dataset_label,
            fontsize=15,
            fontweight="semibold",
            pad=10,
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

    axes[0].set_ylabel("Rate", fontsize=13)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="upper center",
        ncol=2,
        frameon=False,
        fontsize=12,
        bbox_to_anchor=(0.5, 0.92),
        columnspacing=2.0,
    )

    fig.suptitle(
        "Repair Trigger and Success Rates",
        fontsize=20,
        fontweight="bold",
        y=0.99,
    )
    fig.text(
        0.5,
        0.025,
        "Success rate is conditional on triggered repairs; N/A denotes zero triggered requests.",
        ha="center",
        fontsize=10.5,
        color="#666666",
    )

    plt.subplots_adjust(
        left=0.07,
        right=0.995,
        top=0.77,
        bottom=0.16,
        wspace=0.04,
    )

    png, pdf = save_figure(
        fig,
        out_dir / "03_repair_rates_redesigned",
    )
    plt.close(fig)

    print(png)
    print(pdf)


if __name__ == "__main__":
    main()
