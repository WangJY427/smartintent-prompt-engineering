"""Strict sequential executor for the already-authorized V5 full matrix.

The scheduler is observational orchestration only.  It calls the registered V5
Formal Wrapper functions unchanged, reconciles each cell before proceeding, and
stops on the first failure.
"""
from __future__ import annotations

import csv
import hashlib
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[2]
DOCS = PE_ROOT / "phase2/docs"
WRAPPER_ROOT = PE_ROOT / "phase2/experiments/formal_wrapper_v5"
sys.path.insert(0, str(WRAPPER_ROOT))
from formal_wrapper_v5 import (  # noqa: E402
    METRIC_NAMES, canonical_json, execute_request, export_all, make_row,
    normalize_dataset_record, reconcile_exports, sha256_file, sha256_text,
    source_manifest, write_csv,
)


SCHEDULE_PATH = DOCS / "V5_FULL_MATRIX_EXECUTION_MANIFEST.json"
PROTOCOL_PATH = DOCS / "PHASE2_V5_PROTOCOL.md"
RESULTS_ROOT = PE_ROOT / "phase2/results/formal"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"


def fail(root: Path, cell: dict | None, reason: str) -> None:
    payload = {"status": "FAIL", "failed_cell": cell, "reason": reason, "timestamp_utc": datetime.now(timezone.utc).isoformat()}
    (root / "FULL_MATRIX_STOPPED.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    raise RuntimeError(reason)


def load_dataset(entry: dict) -> list[dict]:
    path = PE_ROOT.parent / entry["path"] if not Path(entry["path"]).is_absolute() else Path(entry["path"])
    # The manifest paths are repository-relative beginning with prompt_engineering.
    if not path.exists():
        path = PE_ROOT.parent.parent / entry["path"]
    if sha256_file(path) != entry["sha256"]:
        raise RuntimeError(f"Dataset SHA mismatch: {path}")
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(records) != entry["sample_count"]:
        raise RuntimeError(f"Dataset count mismatch: {entry['label']}")
    normalized = []
    for index, record in enumerate(records):
        item = normalize_dataset_record(record, index)
        item["id"] = f"{entry['label']}-{index + 1:04d}"
        item["dataset_label"] = entry["label"]
        normalized.append(item)
    return normalized


def cell_directory(root: Path, cell: dict) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_model = cell["model"].replace(":", "_").replace(".", "_")
    return root / "cells" / f"{cell['ordinal']:02d}_{safe_model}_{cell['dataset']}_{cell['method']}_{stamp}"


def cell_manifest(schedule: dict, root_run_id: str, cell: dict, dataset: dict) -> dict:
    return {
        "matrix_run_id": root_run_id, "cell": cell, "dataset": dataset,
        "schedule_sha256": sha256_file(SCHEDULE_PATH), "protocol_sha256": sha256_file(PROTOCOL_PATH),
        "wrapper_source_manifest": source_manifest(), "ollama_url": OLLAMA_URL,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "request_order": "frozen_source_jsonl_index_ascending",
        "generation_settings": schedule["execution_policy"]["generation_settings"],
    }


def execute_cell(root: Path, schedule: dict, root_run_id: str, cell: dict, dataset_entry: dict, records: list[dict]) -> Path:
    output = cell_directory(root, cell)
    if output.exists():
        fail(root, cell, f"Cell output directory exists: {output}")
    output.mkdir(parents=True)
    manifest = cell_manifest(schedule, root_run_id, cell, dataset_entry)
    manifest_sha = sha256_text(canonical_json(manifest))
    (output / "CELL_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "CELL_MANIFEST.sha256").write_text(f"{manifest_sha}  CELL_MANIFEST.json\n", encoding="utf-8")
    rows = []
    checkpoint = output / "per_request_checkpoint.jsonl"
    settings = schedule["execution_policy"]["generation_settings"]
    with checkpoint.open("w", encoding="utf-8") as handle:
        for position, record in enumerate(records, 1):
            execution = execute_request(record, cell["method"], cell["model"], OLLAMA_URL, int(settings["timeout_seconds"]))
            row = make_row(root_run_id, manifest_sha, cell["dataset"], record, execution, cell["model"], settings)
            row["cell_ordinal"] = cell["ordinal"]
            row["cell_request_position"] = position
            row["temperature_state"] = "cold_or_unknown" if position == 1 else "warm_or_unknown"
            rows.append(row)
            handle.write(canonical_json(row) + "\n")
            handle.flush()
            print(f"cell={cell['ordinal']:02d}/24 request={position}/{len(records)} method={cell['method']} dataset={cell['dataset']} repair={row['repair_triggered']}", flush=True)
    exports = output / "exports"
    export_all(exports, rows, manifest)
    reconciliation = reconcile_exports(exports)
    if reconciliation["mismatch_count"] != 0:
        fail(root, cell, f"Export reconciliation mismatch: {reconciliation}")
    completion = {"status": "PASS", "row_count": len(rows), "reconciliation": reconciliation, "completed_utc": datetime.now(timezone.utc).isoformat()}
    (output / "CELL_COMPLETION.json").write_text(json.dumps(completion, ensure_ascii=False, indent=2), encoding="utf-8")
    return output


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def quantile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    return sorted(values)[min(len(values) - 1, max(0, round((len(values) - 1) * fraction)))]


def aggregate_matrix(root: Path, schedule: dict, cell_dirs: list[Path]) -> None:
    """Create final matrix projections only from reconciled cell JSONL evidence."""
    all_rows = []
    for directory in cell_dirs:
        completion = json.loads((directory / "CELL_COMPLETION.json").read_text(encoding="utf-8"))
        if completion.get("status") != "PASS" or completion.get("reconciliation", {}).get("mismatch_count") != 0:
            fail(root, None, f"Cannot aggregate unreconciled cell: {directory}")
        all_rows.extend(read_jsonl(directory / "exports/per_request.jsonl"))
    if len(all_rows) != schedule["planned_method_rows"]:
        fail(root, None, f"Matrix row count {len(all_rows)} != {schedule['planned_method_rows']}")
    matrix_dir = root / "final_matrix_aggregation"
    if matrix_dir.exists():
        fail(root, None, f"Final aggregation directory exists: {matrix_dir}")
    matrix_dir.mkdir()
    combined_manifest = {"matrix_schedule_sha256": sha256_file(SCHEDULE_PATH), "protocol_sha256": sha256_file(PROTOCOL_PATH),
                         "cell_directories": [str(path) for path in cell_dirs], "row_count": len(all_rows),
                         "created_utc": datetime.now(timezone.utc).isoformat()}
    export_all(matrix_dir / "exports", all_rows, combined_manifest)
    reconciliation = reconcile_exports(matrix_dir / "exports")
    if reconciliation["mismatch_count"] != 0:
        fail(root, None, f"Final export reconciliation mismatch: {reconciliation}")
    # Repair analysis: model × dataset, all and attempted paired six-metric counts.
    repair_rows = [row for row in all_rows if row["method"] == "localintent_repair"]
    repair_table = []
    keys = sorted({(row["model"], row["dataset"]) for row in repair_rows})
    for model, dataset in keys:
        group = [row for row in repair_rows if row["model"] == model and row["dataset"] == dataset]
        attempted = [row for row in group if row["repair_triggered"]]
        entry = {"model": model, "dataset": dataset, "all_requests": len(group), "repair_triggered": len(attempted),
                 "repair_succeeded": sum(bool(row["repair_succeeded"]) for row in attempted),
                 "repair_trigger_rate": len(attempted) / len(group) if group else None,
                 "repair_success_rate_triggered": sum(bool(row["repair_succeeded"]) for row in attempted) / len(attempted) if attempted else None}
        for metric in METRIC_NAMES:
            for subset_name, subset in (("all", group), ("attempted", attempted)):
                initial = sum((row.get("initial_paper_metrics") or {}).get(metric, 0) for row in subset)
                final = sum((row.get("final_paper_metrics") or {}).get(metric, 0) for row in subset)
                entry[f"{subset_name}_{metric}_initial"] = initial
                entry[f"{subset_name}_{metric}_final"] = final
                entry[f"{subset_name}_{metric}_delta"] = final - initial
        repair_table.append(entry)
    write_csv(matrix_dir / "repair_analysis_table.csv", repair_table)
    # Timing summary: distributions remain derived from canonical per-request rows.
    timing_groups: dict[tuple, list[float]] = {}
    for row in all_rows:
        for stage, seconds in row["timing_seconds"].items():
            if stage == "repair" and not row["repair_triggered"]:
                continue
            timing_groups.setdefault((row["model"], row["dataset"], row["method"], stage), []).append(float(seconds))
    timing_table = []
    for key, values in sorted(timing_groups.items()):
        timing_table.append({"model": key[0], "dataset": key[1], "method": key[2], "stage": key[3], "n": len(values),
                             "mean_sec": statistics.mean(values), "median_sec": statistics.median(values), "p95_sec": quantile(values, .95), "min_sec": min(values), "max_sec": max(values)})
    write_csv(matrix_dir / "timing_analysis.csv", timing_table)
    # Taxonomy overview with final errors by model/dataset/method.
    counts: dict[tuple, int] = {}
    for row in all_rows:
        key = (row["model"], row["dataset"], row["method"], row.get("final_primary_error"))
        counts[key] = counts.get(key, 0) + 1
    write_csv(matrix_dir / "error_taxonomy_summary.csv", [{"model": k[0], "dataset": k[1], "method": k[2], "final_primary_error": k[3], "count": v} for k, v in sorted(counts.items())])
    (matrix_dir / "FINAL_MATRIX_AGGREGATION.json").write_text(json.dumps({"status": "PASS", "rows": len(all_rows), "reconciliation": reconciliation, "cell_count": len(cell_dirs)}, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    schedule = json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))
    if schedule.get("status") != "planned_not_started" or schedule.get("execution_policy", {}).get("parallelism") != 1:
        raise SystemExit("Schedule integrity failure: expected planned sequential manifest")
    if sha256_file(PROTOCOL_PATH) != schedule["protocol"]["sha256"]:
        raise SystemExit("Protocol SHA mismatch before first model call")
    if source_manifest()["source_sha256"]["wrapper"] != schedule["protocol"]["wrapper_sha256"]:
        raise SystemExit("Wrapper SHA mismatch before first model call")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = RESULTS_ROOT / f"phase2_v5_full_matrix_{stamp}"
    if root.exists():
        raise SystemExit(f"Refusing existing matrix root: {root}")
    root.mkdir(parents=True)
    root_run_id = root.name
    (root / "MATRIX_EXECUTION_MANIFEST.json").write_text(json.dumps({"schedule": schedule, "matrix_run_id": root_run_id, "started_utc": datetime.now(timezone.utc).isoformat()}, ensure_ascii=False, indent=2), encoding="utf-8")
    dataset_entries = {entry["label"]: entry for entry in schedule["datasets"]}
    datasets = {label: load_dataset(entry) for label, entry in dataset_entries.items()}
    cell_dirs = []
    try:
        for cell in schedule["cells"]:
            print(f"START cell={cell['ordinal']:02d}/24 model={cell['model']} dataset={cell['dataset']} method={cell['method']}", flush=True)
            cell_dirs.append(execute_cell(root, schedule, root_run_id, cell, dataset_entries[cell["dataset"]], datasets[cell["dataset"]]))
        aggregate_matrix(root, schedule, cell_dirs)
        (root / "FULL_MATRIX_COMPLETION.json").write_text(json.dumps({"status": "PASS", "cell_count": 24, "completed_utc": datetime.now(timezone.utc).isoformat()}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"FULL_MATRIX_PASS root={root}", flush=True)
    except Exception as exc:
        fail(root, None, f"{type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
