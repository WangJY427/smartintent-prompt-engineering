"""Registered V5 Mini Pilot runner (gemma2:9b; 50+50 fixed random samples).

This is deliberately a bounded pilot: it is not the full formal matrix and it
does not change the V5 protocol, frozen source, prompts, checker, or scorer.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[2]
WRAPPER_ROOT = PE_ROOT / "phase2/experiments/formal_wrapper_v5"
sys.path.insert(0, str(WRAPPER_ROOT))
from formal_wrapper_v5 import (  # noqa: E402
    METHODS, canonical_json, execute_request, export_all, make_row,
    normalize_dataset_record, reconcile_exports, sha256_file, sha256_text,
    source_manifest,
)


PILOT_ID = "phase2_v5_mini_pilot_gemma2_9b_20260722"
RANDOM_SEED = 20260722
MODEL = "gemma2:9b"
TIMEOUT = 120
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
RUN_ROOT = PE_ROOT / "phase2/results/development" / PILOT_ID
DATASETS = (
    ("non_persistent", PE_ROOT / "dataset/dataset_new_aligned.jsonl"),
    ("rule", PE_ROOT / "dataset/dataset_rule_en.jsonl"),
)


def load_fixed_sample(label: str, path: Path, rng: random.Random) -> tuple[list[dict], list[int]]:
    source = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(source) < 50:
        raise ValueError(f"{label} has only {len(source)} records; cannot select 50")
    selected_indices = rng.sample(range(len(source)), 50)
    records = []
    for selected_order, source_index in enumerate(selected_indices, 1):
        record = normalize_dataset_record(source[source_index], source_index)
        record["id"] = f"{label}-{source_index + 1:04d}"
        record["dataset_label"] = label
        record["sample_order"] = selected_order
        records.append(record)
    return records, selected_indices


def write_report(run_root: Path, rows: list[dict], reconciliation: dict, manifest: dict) -> None:
    exports = run_root / "exports"
    aggregates = list(csv.DictReader((exports / "aggregated_metrics.csv").open(encoding="utf-8")))
    paired = list(csv.DictReader((exports / "localintent_repair_comparison_metrics.csv").open(encoding="utf-8")))
    repair_rows = [row for row in rows if row["method"] == "localintent_repair"]
    triggered = [row for row in repair_rows if row["repair_triggered"]]
    succeeded = [row for row in triggered if row["repair_succeeded"]]
    metric_lines = []
    for row in aggregates:
        metric_lines.append("| {method} | {dataset} | {denominator} | {IU_numerator} | {DI_numerator} | {CH_numerator} | {APC_numerator} | {OFC_numerator} | {LC_numerator} |".format(**row))
    paired_lines = []
    for row in paired:
        paired_lines.append("| {subset} | {phase} | {denominator} | {IU_numerator} | {DI_numerator} | {CH_numerator} | {APC_numerator} | {OFC_numerator} | {LC_numerator} |".format(**row))
    report = f"""# V5 Mini Pilot Report

Status: PASS  
Pilot ID: `{PILOT_ID}`  
Model: `{MODEL}`  
Scope: 100 fixed randomly selected records (50 non-persistent + 50 rule), all
three V5 methods. This is not a full formal matrix.

## Registered sampling and protocol

- PRNG seed: `{RANDOM_SEED}`; sampling is without replacement and source-order
  indices are frozen in `PILOT_RUN_MANIFEST.json`.
- Dataset source SHA and exact selected index lists are in the manifest.
- Methods: `{', '.join(METHODS)}`.
- Generation settings are frozen: `num_ctx=4096`, temperature/top-p/top-k/seed
  null, timeout={TIMEOUT} seconds.
- Expected and completed per-request method rows: **300 / {len(rows)}**.

## Repair audit

- LocalIntent+Repair requests: {len(repair_rows)}
- Repair triggered: {len(triggered)}
- Repair succeeded/accepted: {len(succeeded)}
- Trigger rate: {len(triggered) / len(repair_rows):.3%}
- Acceptance among triggered: {(len(succeeded) / len(triggered)) if triggered else 0:.3%}

## Final six-metric audit

| Method | Dataset | n | IU | DI | CH | APC | OFC | LC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(metric_lines)}

## LocalIntent+Repair paired initial/final audit

Rows are numerator/denominator evidence, not a claim of statistical finality.

| Subset | Phase | n | IU | DI | CH | APC | OFC | LC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(paired_lines)}

## Export reconciliation

- Canonical JSONL rows: {reconciliation['jsonl_rows']}
- Reconciliation mismatches: {reconciliation['mismatch_count']}
- Required exports: per-request JSONL, aggregated metrics, paired Repair
  metrics, timing, transitions, taxonomy, figure-data CSVs, manifest/SHA,
  hardware information, and README.

## Integrity

Manifest SHA: `{sha256_text(canonical_json(manifest))}`. No V5 prompt or
protocol behavior was changed during this run. Frozen V2 integrity must be
checked separately after execution.
"""
    (run_root / "V5_MINI_PILOT_REPORT.md").write_text(report, encoding="utf-8")


def main() -> None:
    if RUN_ROOT.exists():
        raise SystemExit(f"Refusing to overwrite existing Mini Pilot directory: {RUN_ROOT}")
    RUN_ROOT.mkdir(parents=True)
    rng = random.Random(RANDOM_SEED)
    records: list[dict] = []
    sampling = {}
    for label, path in DATASETS:
        selected, indices = load_fixed_sample(label, path, rng)
        records.extend(selected)
        sampling[label] = {"path": str(path), "sha256": sha256_file(path), "source_count": sum(1 for _ in path.open(encoding="utf-8")), "selected_zero_based_indices": indices}
    settings = {"temperature": None, "top_p": None, "top_k": None, "seed": None, "num_ctx": 4096, "timeout": TIMEOUT}
    manifest = {**source_manifest(), "pilot_id": PILOT_ID, "created_utc": datetime.now(timezone.utc).isoformat(),
                "scope": "mini_pilot_not_full_formal_matrix", "model": MODEL, "methods": list(METHODS),
                "sampling": sampling, "sample_count": len(records), "generation_settings": settings,
                "ollama_url": OLLAMA_URL, "request_order": [record["id"] for record in records],
                "exact_command": "python3 phase2/experiments/phase2_v5_candidate/run_v5_mini_pilot.py"}
    manifest_sha = sha256_text(canonical_json(manifest))
    (RUN_ROOT / "PILOT_RUN_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (RUN_ROOT / "PILOT_RUN_MANIFEST.sha256").write_text(f"{manifest_sha}  PILOT_RUN_MANIFEST.json\n", encoding="utf-8")
    rows: list[dict] = []
    checkpoint = RUN_ROOT / "per_request_checkpoint.jsonl"
    total = len(records) * len(METHODS)
    completed = 0
    with checkpoint.open("w", encoding="utf-8") as handle:
        for method in METHODS:
            for record in records:
                execution = execute_request(record, method, MODEL, OLLAMA_URL, TIMEOUT)
                row = make_row(PILOT_ID, manifest_sha, record["dataset_label"], record, execution, MODEL, settings)
                rows.append(row)
                handle.write(canonical_json(row) + "\n")
                handle.flush()
                completed += 1
                print(f"[{completed}/{total}] {method} {record['id']} repair={row['repair_triggered']}", flush=True)
    export_all(RUN_ROOT / "exports", rows, manifest)
    reconciliation = reconcile_exports(RUN_ROOT / "exports")
    if reconciliation["mismatch_count"]:
        raise SystemExit(f"Export reconciliation failed: {reconciliation['mismatches']}")
    write_report(RUN_ROOT, rows, reconciliation, manifest)
    print(json.dumps({"status": "PASS", "rows": len(rows), "reconciliation": reconciliation, "run_root": str(RUN_ROOT)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
