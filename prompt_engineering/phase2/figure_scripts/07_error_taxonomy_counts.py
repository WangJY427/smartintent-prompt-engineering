from __future__ import annotations

import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from plot_common import DATASETS, METHODS, MODELS, configure_matplotlib, find_csv, prepare_out_dir, save_figure

ERRORS = [
    "format_error", "missing_clarification", "unnecessary_clarification",
    "wrong_action", "wrong_device_sensor", "wrong_outcome", "wrong_parameter",
]
ERROR_LABELS = [
    "Format", "Missing\nclarif.", "Unneeded\nclarif.", "Wrong\naction",
    "Wrong\ndevice", "Wrong\noutcome", "Wrong\nparameter",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot primary error counts by method, model and dataset.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out-dir", default="figures")
    args = parser.parse_args()

    configure_matplotlib()
    df = pd.read_csv(find_csv(args.data_dir, "figure_taxonomy.csv"))
    out_dir = prepare_out_dir(args.out_dir)

    matrices = {}
    vmax = 0.0
    for dataset, _ in DATASETS:
        for model in MODELS:
            table = (
                df[(df["dataset"] == dataset) & (df["model"] == model)]
                .pivot_table(index="method", columns="primary_error", values="count",
                             aggfunc="sum", fill_value=0)
                .reindex(METHODS)
                .reindex(columns=ERRORS, fill_value=0)
            )
            matrix = table.to_numpy(dtype=float)
            matrices[(dataset, model)] = matrix
            vmax = max(vmax, float(matrix.max()))

    cmap = LinearSegmentedColormap.from_list(
        "paper_teal_counts",
        ["#F8FBFC", "#E6F0F2", "#C8DDE0", "#93BABC", "#5E9497", "#356D72"],
    )

    fig, axes = plt.subplots(2, 4, figsize=(22.5, 10.0))
    for r, (dataset, dataset_label) in enumerate(DATASETS):
        for c, model in enumerate(MODELS):
            ax = axes[r, c]
            matrix = matrices[(dataset, model)]
            ax.imshow(matrix, cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
            ax.set_xticks(np.arange(-0.5, len(ERRORS), 1), minor=True)
            ax.set_yticks(np.arange(-0.5, len(METHODS), 1), minor=True)
            ax.grid(which="minor", color="white", linewidth=1.3)
            ax.tick_params(which="minor", bottom=False, left=False)
            for i in range(matrix.shape[0]):
                for j in range(matrix.shape[1]):
                    value = int(matrix[i, j])
                    ax.text(j, i, str(value), ha="center", va="center",
                            fontsize=11, fontweight="semibold",
                            color="white" if value > vmax*0.48 else "#263238")
            ax.set_title(model, fontsize=16, fontweight="semibold", pad=14)
            ax.set_yticks(np.arange(len(METHODS)))
            ax.set_yticklabels(METHODS if c == 0 else [], fontsize=11.5)
            ax.set_xticks(np.arange(len(ERRORS)))
            ax.set_xticklabels(ERROR_LABELS, fontsize=10)
            ax.tick_params(length=0)
            for spine in ax.spines.values():
                spine.set_visible(False)

    fig.text(0.015, 0.67, "Non-persistent", rotation=90,
             ha="center", va="center", fontsize=15, fontweight="semibold")
    fig.text(0.015, 0.275, "Rule", rotation=90,
             ha="center", va="center", fontsize=15, fontweight="semibold")
    fig.suptitle("Primary Error Counts Across Methods, Models, and Datasets",
                 fontsize=21, fontweight="bold", y=0.992)
    plt.subplots_adjust(left=0.105, right=0.995, top=0.90, bottom=0.11,
                        wspace=0.10, hspace=0.28)

    png, pdf = save_figure(fig, out_dir / "07_error_taxonomy_counts", dpi=400)
    plt.close(fig)
    print(png)
    print(pdf)


if __name__ == "__main__":
    main()
