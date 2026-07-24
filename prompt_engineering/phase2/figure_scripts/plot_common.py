from __future__ import annotations

from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt

MODELS = ["gemma2:2b", "qwen2.5:3b", "gemma3:4b", "gemma2:9b"]
METHODS = ["Monolithic", "TwoStageGeneric", "LocalIntent", "LocalIntent+Repair"]
DATASETS = [("non_persistent", "Non-persistent"), ("rule", "Rule")]

METHOD_COLORS = {
    "Monolithic": "#454545",
    "TwoStageGeneric": "#6C8FBE",
    "LocalIntent": "#5D9888",
    "LocalIntent+Repair": "#C75B49",
}


def configure_matplotlib() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.titlesize": 15,
            "axes.labelsize": 13,
            "xtick.labelsize": 11,
            "ytick.labelsize": 11,
            "legend.fontsize": 12,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def find_csv(data_dir: str | Path, filename: str) -> Path:
    root = Path(data_dir).expanduser().resolve()
    if root.is_file():
        if root.name != filename:
            raise FileNotFoundError(f"Expected {filename}, got {root.name}")
        return root

    direct = root / filename
    if direct.exists():
        return direct

    candidates = [p for p in root.rglob(filename) if "__MACOSX" not in str(p)]
    if not candidates:
        raise FileNotFoundError(f"Could not find {filename} under {root}")

    preferences: Iterable[str] = (
        "v5_plus_monolithic_final_package",
        "final_matrix_aggregation",
        "paper_delivery",
    )
    for token in preferences:
        for candidate in candidates:
            if token in str(candidate):
                return candidate
    return candidates[0]


def prepare_out_dir(out_dir: str | Path) -> Path:
    path = Path(out_dir).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_figure(fig, out_base: Path, dpi: int = 600) -> tuple[Path, Path]:
    png = out_base.with_suffix(".png")
    pdf = out_base.with_suffix(".pdf")
    fig.savefig(png, dpi=dpi, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    return png, pdf
