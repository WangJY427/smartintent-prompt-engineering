from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from plot_common import save_figure

CATEGORY_ORDER = [
    "not_triggered_initial_valid",
    "triggered_repair_unchanged",
    "triggered_repair_rejected_fallback_initial",
    "triggered_repair_improved",
]

DISPLAY_LABELS = {
    "not_triggered_initial_valid": "Initial output valid\n(repair not triggered)",
    "triggered_repair_unchanged": "Repair triggered\n(output unchanged)",
    "triggered_repair_rejected_fallback_initial": "Repair rejected\n(fallback to initial output)",
    "triggered_repair_improved": "Repair accepted\n(output improved)",
}

COLORS = {
    "not_triggered_initial_valid": "#7A7A7A",
    "triggered_repair_unchanged": "#6F8FAF",
    "triggered_repair_rejected_fallback_initial": "#D69A63",
    "triggered_repair_improved": "#6FA783",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot aggregated LocalIntent+Repair outcome counts."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--data-dir",
        type=Path,
        help="Root directory containing the experiment outputs.",
    )
    source.add_argument(
        "--summary-csv",
        type=Path,
        help="Optional pre-aggregated CSV with repair_outcome_category and count columns.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("./paper_figures"),
        help="Output directory for PNG, PDF, and summary CSV.",
    )
    parser.add_argument("--dpi", type=int, default=600)
    return parser.parse_args()


def find_transition_files(data_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in data_dir.rglob("repair_transition.csv"):
        if "localintent_repair" in str(path).lower():
            files.append(path)
    return sorted(files)


def load_summary(files: list[Path]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    for path in files:
        try:
            frame = pd.read_csv(path)
        except pd.errors.EmptyDataError:
            continue

        required = {"repair_outcome_category", "count"}
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError(f"{path} is missing columns: {sorted(missing)}")

        frames.append(frame[["repair_outcome_category", "count"]].copy())

    if not frames:
        raise FileNotFoundError(
            "No non-empty LocalIntent+Repair repair_transition.csv files "
            "were found under the supplied data directory."
        )

    combined = pd.concat(frames, ignore_index=True)
    combined["count"] = pd.to_numeric(combined["count"], errors="raise")

    summary = (
        combined.groupby("repair_outcome_category", as_index=False)["count"]
        .sum()
        .set_index("repair_outcome_category")
        .reindex(CATEGORY_ORDER, fill_value=0)
        .reset_index()
    )
    summary["percentage"] = summary["count"] / summary["count"].sum() * 100
    return summary


def plot_summary(summary: pd.DataFrame, out_dir: Path, dpi: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    categories = summary["repair_outcome_category"].tolist()[::-1]
    labels = [DISPLAY_LABELS[c] for c in categories]
    values = summary.set_index("repair_outcome_category").loc[categories, "count"].to_numpy()
    percentages = summary.set_index("repair_outcome_category").loc[categories, "percentage"].to_numpy()
    colors = [COLORS[c] for c in categories]

    fig, ax = plt.subplots(figsize=(11.5, 5.8))
    bars = ax.barh(
        labels,
        values,
        color=colors,
        edgecolor="white",
        linewidth=0.8,
        height=0.66,
    )

    max_value = float(max(values)) if len(values) else 0.0
    ax.set_xlim(0, max_value * 1.18 if max_value else 1)

    for bar, count, percentage in zip(bars, values, percentages):
        ax.text(
            bar.get_width() + max_value * 0.018,
            bar.get_y() + bar.get_height() / 2,
            f"{int(count)} ({percentage:.1f}%)",
            va="center",
            ha="left",
            fontsize=12,
            fontweight="semibold",
            color="#303030",
        )

    ax.set_xlabel("Number of requests", fontsize=13)
    ax.set_title(
        "Repair Outcome Summary Across Models and Datasets",
        fontsize=18,
        fontweight="bold",
        pad=16,
    )
    ax.grid(axis="x", linestyle="--", linewidth=0.7, alpha=0.24)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", labelsize=12)
    ax.tick_params(axis="x", labelsize=11)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    total = int(summary["count"].sum())
    ax.text(
        0.0,
        -0.17,
        f"Total requests: {total}. Percentages are computed over all "
        "LocalIntent+Repair requests.",
        transform=ax.transAxes,
        fontsize=10.5,
        color="#666666",
    )

    fig.tight_layout()

    png_path, pdf_path = save_figure(
        fig,
        out_dir / "04_repair_outcome_summary",
        dpi=dpi,
    )
    plt.close(fig)

    print(png_path)
    print(pdf_path)


def main() -> None:
    args = parse_args()
    if args.summary_csv is not None:
        summary = pd.read_csv(args.summary_csv)
        required = {"repair_outcome_category", "count"}
        missing = required.difference(summary.columns)
        if missing:
            raise ValueError(
                f"{args.summary_csv} is missing columns: {sorted(missing)}"
            )
        summary["count"] = pd.to_numeric(summary["count"], errors="raise")
        summary = (
            summary[["repair_outcome_category", "count"]]
            .groupby("repair_outcome_category", as_index=True)["count"]
            .sum()
            .reindex(CATEGORY_ORDER, fill_value=0)
            .reset_index()
        )
        summary["percentage"] = summary["count"] / summary["count"].sum() * 100
    else:
        files = find_transition_files(args.data_dir)
        summary = load_summary(files)
    plot_summary(summary, args.out_dir, args.dpi)


if __name__ == "__main__":
    main()
