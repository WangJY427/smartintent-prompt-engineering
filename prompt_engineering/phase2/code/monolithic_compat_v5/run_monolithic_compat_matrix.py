"""Fail-fast sequential scheduler for the authorized Monolithic supplement.

Default mode is a no-model dry run. Live execution requires the explicit
``--execute`` flag and is intentionally not invoked by this module on import.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[2]
ADAPTER = HERE / "monolithic_compat_v5.py"
MODELS = ("qwen2.5:3b", "gemma2:2b", "gemma2:9b", "gemma3:4b")
DATASETS = (
    ("non_persistent", PE_ROOT / "dataset/dataset_new_aligned.jsonl", 101),
    ("rule", PE_ROOT / "dataset/dataset_rule_en.jsonl", 54),
)


def canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--execute", action="store_true", help="Run live model calls. Omit for dry-run only.")
    args = parser.parse_args()
    if args.output_root.exists():
        raise SystemExit("Output root already exists; refusing overwrite")
    cells = []
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ordinal = 0
    for model in MODELS:
        for label, dataset, expected_count in DATASETS:
            ordinal += 1
            cell_id = f"{ordinal:02d}_{model.replace(':', '_')}_{label}_{stamp}"
            cells.append({"ordinal": ordinal, "cell_id": cell_id, "model": model, "dataset_label": label,
                          "dataset": str(dataset), "dataset_sha256": sha(dataset), "expected_requests": expected_count,
                          "output_dir": str(args.output_root / "cells" / cell_id)})
    manifest = {
        "kind": "monolithic_compat_v5_matrix", "created_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "execute" if args.execute else "dry_run", "adapter": str(ADAPTER), "adapter_sha256": sha(ADAPTER),
        "timeout": args.timeout, "ollama_url": args.ollama_url, "models": list(MODELS), "cells": cells,
        "expected_cells": len(cells), "expected_calls": sum(cell["expected_requests"] for cell in cells),
        "sequential": True, "stop_on_failure": True,
    }
    args.output_root.mkdir(parents=True, exist_ok=False)
    write_json(args.output_root / "MONOLITHIC_MATRIX_MANIFEST.json", manifest)
    manifest_sha = hashlib.sha256(canonical_json(manifest).encode()).hexdigest()
    (args.output_root / "MONOLITHIC_MATRIX_MANIFEST.sha256").write_text(
        f"{manifest_sha}  MONOLITHIC_MATRIX_MANIFEST.json\n", encoding="utf-8"
    )
    if not args.execute:
        for cell in cells:
            cell_dir = Path(cell["output_dir"])
            cell_dir.mkdir(parents=True, exist_ok=False)
            write_json(cell_dir / "CELL_PLAN.json", {**cell, "status": "PLANNED_NO_MODEL_CALL"})
        write_json(args.output_root / "SCHEDULER_DRY_RUN_REPORT.json", {
            "status": "PASS", "model_calls": 0, "planned_cells": len(cells),
            "planned_calls": manifest["expected_calls"], "manifest_sha256": manifest_sha,
        })
        return
    completed = []
    for cell in cells:
        cell_dir = Path(cell["output_dir"])
        command = [sys.executable, str(ADAPTER), "--dataset", cell["dataset"], "--dataset-label", cell["dataset_label"],
                   "--model", cell["model"], "--output-dir", str(cell_dir), "--timeout", str(args.timeout),
                   "--ollama-url", args.ollama_url]
        process = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cell_dir.mkdir(parents=True, exist_ok=True)
        (cell_dir / "execution.log").write_text(process.stdout, encoding="utf-8")
        reconciliation_path = cell_dir / "EXPORT_RECONCILIATION_REPORT.json"
        recon = json.loads(reconciliation_path.read_text()) if reconciliation_path.exists() else None
        if process.returncode != 0 or not recon or recon.get("mismatch_count") != 0:
            write_json(args.output_root / "MONOLITHIC_MATRIX_STOPPED.json", {
                "status": "STOPPED", "failed_cell": cell, "returncode": process.returncode,
                "reconciliation": recon, "completed_cells": len(completed), "manifest_sha256": manifest_sha,
            })
            raise SystemExit("Monolithic matrix stopped; no later cell was started")
        completed.append(cell["cell_id"])
    write_json(args.output_root / "MONOLITHIC_MATRIX_COMPLETED.json", {
        "status": "PASS", "completed_cells": len(completed), "completed_calls": manifest["expected_calls"],
        "manifest_sha256": manifest_sha,
    })


if __name__ == "__main__":
    main()

