from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPTS = [
    "01_method_comparison_six_metrics_titled.py",
    "02_repair_initial_vs_final.py",
    "03_repair_rates_redesigned.py",
    "04_repair_outcome_summary.py",
    "05_timing_mean_median_p95.py",
    "06_stage_level_latency.py",
    "07_error_taxonomy_counts.py",
]


def find_summary_csv(data_dir: Path, filename: str) -> Path:
    direct = data_dir / filename
    if direct.exists():
        return direct
    matches = sorted(data_dir.rglob(filename))
    if not matches:
        raise FileNotFoundError(f"Could not find {filename} under {data_dir}")
    return matches[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate all paper figures.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out-dir", default="figures")
    args = parser.parse_args()
    data_dir = Path(args.data_dir).expanduser().resolve()

    base = Path(__file__).resolve().parent
    for script in SCRIPTS:
        command = [
            sys.executable,
            str(base / script),
            "--data-dir",
            str(data_dir),
            "--out-dir",
            args.out_dir,
        ]
        if script == "04_repair_outcome_summary.py":
            command = [
                sys.executable,
                str(base / script),
                "--summary-csv",
                str(find_summary_csv(data_dir, "figure_repair_transitions.csv")),
                "--out-dir",
                args.out_dir,
            ]
        print("Running:", " ".join(command))
        subprocess.check_call(command)


if __name__ == "__main__":
    main()
