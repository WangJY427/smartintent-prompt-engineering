"""Regenerate V5 full-matrix aggregations from immutable existing JSONL only.

No model client is imported or called.  The source request-level JSONL remains
read-only; this script writes a new timestamped post-processing directory.
"""
from __future__ import annotations

import csv
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
MATRIX_ROOT = sorted((ROOT / "phase2/results/formal").glob("phase2_v5_full_matrix_*"))[-1]
SOURCE_EXPORTS = MATRIX_ROOT / "final_matrix_aggregation/exports"
SOURCE_JSONL = SOURCE_EXPORTS / "per_request.jsonl"
OUT_ROOT = MATRIX_ROOT / f"postprocessing_repair_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
METRICS = ("IU", "DI", "CH", "APC", "OFC", "LC")
NO_ERROR = "NO_ERROR"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canon(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = sorted({key for row in rows for key in row}) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def rows_from_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def metric_aggregate(rows: list[dict], phase: str, subset: str) -> list[dict]:
    selected = [row for row in rows if subset != "repair_attempted" or row.get("repair_triggered")]
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in selected:
        groups[(row["model"], row["dataset"], row["method"])].append(row)
    output = []
    for (model, dataset, method), group in sorted(groups.items()):
        observed = [row for row in group if row.get(f"{phase}_paper_metrics") is not None]
        entry = {"model": model, "dataset": dataset, "method": method, "subset": subset, "phase": phase,
                 "request_count": len(group), "denominator": len(observed)}
        for metric in METRICS:
            numerator = sum((row.get(f"{phase}_paper_metrics") or {}).get(metric, 0) for row in observed)
            entry[f"{metric}_numerator"] = numerator
            entry[f"{metric}_rate"] = numerator / len(observed) if observed else None
        entry["parse_numerator"] = sum(bool((row.get(f"{phase}_checker") or {}).get("parse_success")) for row in observed)
        entry["schema_numerator"] = sum(bool((row.get(f"{phase}_checker") or {}).get("checker_passed")) for row in observed)
        output.append(entry)
    return output


def repair_table(rows: list[dict]) -> list[dict]:
    repair = [row for row in rows if row["method"] == "localintent_repair"]
    result = []
    for key in sorted({(row["model"], row["dataset"]) for row in repair}):
        group = [row for row in repair if (row["model"], row["dataset"]) == key]
        attempted = [row for row in group if row["repair_triggered"]]
        entry = {"model": key[0], "dataset": key[1], "all_requests": len(group), "repair_triggered": len(attempted),
                 "repair_succeeded": sum(bool(row["repair_succeeded"]) for row in attempted),
                 "trigger_rate": len(attempted) / len(group) if group else None,
                 "success_rate_triggered": sum(bool(row["repair_succeeded"]) for row in attempted) / len(attempted) if attempted else None}
        for label, subset in (("all", group), ("repair_attempted", attempted)):
            for metric in METRICS:
                initial = sum((row.get("initial_paper_metrics") or {}).get(metric, 0) for row in subset)
                final = sum((row.get("final_paper_metrics") or {}).get(metric, 0) for row in subset)
                entry[f"{label}_{metric}_initial"] = initial
                entry[f"{label}_{metric}_final"] = final
                entry[f"{label}_{metric}_delta"] = final - initial
        result.append(entry)
    return result


def timing_table(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[float]] = defaultdict(list)
    for row in rows:
        for stage, seconds in row["timing_seconds"].items():
            if stage == "repair" and not row["repair_triggered"]:
                continue
            groups[(row["model"], row["dataset"], row["method"], stage)].append(float(seconds))
    result = []
    for key, values in sorted(groups.items()):
        ordered = sorted(values)
        result.append({"model": key[0], "dataset": key[1], "method": key[2], "stage": key[3], "n": len(values),
                       "mean_sec": statistics.mean(values), "median_sec": statistics.median(values),
                       "p95_sec": ordered[round((len(ordered)-1)*.95)], "min_sec": min(values), "max_sec": max(values)})
    return result


def taxonomy_table(rows: list[dict]) -> list[dict]:
    """Map only the aggregation label; leave every source JSONL value intact."""
    counts: Counter = Counter()
    for row in rows:
        raw = row.get("final_primary_error")
        label = NO_ERROR if raw is None else str(raw)
        counts[(row["model"], row["dataset"], row["method"], label)] += 1
    return [{"model": key[0], "dataset": key[1], "method": key[2], "primary_error_label": key[3], "count": count}
            for key, count in sorted(counts.items(), key=lambda item: item[0])]


def reconcile(rows: list[dict], method_rows: list[dict], taxonomy_rows: list[dict], repair_rows: list[dict]) -> dict:
    expected = 1860
    problems = []
    if len(rows) != expected:
        problems.append(f"row_count={len(rows)} expected={expected}")
    if len({(r["model"], r["dataset"], r["method"], r["request_id"]) for r in rows}) != len(rows):
        problems.append("duplicate request identity")
    if sum(row["count"] for row in taxonomy_rows) != len(rows):
        problems.append("taxonomy denominator mismatch")
    final_cells = [row for row in method_rows if row["phase"] == "final" and row["subset"] == "all_requests"]
    if sum(row["request_count"] for row in final_cells) != len(rows):
        problems.append("method aggregate request_count mismatch")
    for row in repair_rows:
        if row["repair_succeeded"] > row["repair_triggered"] or row["repair_triggered"] > row["all_requests"]:
            problems.append(f"repair count mismatch: {row['model']}/{row['dataset']}")
    return {"source_jsonl_sha256": sha(SOURCE_JSONL), "jsonl_rows": len(rows), "method_rows": len(method_rows),
            "taxonomy_rows": len(taxonomy_rows), "repair_rows": len(repair_rows), "mismatch_count": len(problems), "mismatches": problems}


def main() -> None:
    if not SOURCE_JSONL.exists():
        raise SystemExit(f"Missing canonical source JSONL: {SOURCE_JSONL}")
    if OUT_ROOT.exists():
        raise SystemExit(f"Refusing to overwrite post-processing directory: {OUT_ROOT}")
    OUT_ROOT.mkdir()
    rows = rows_from_jsonl(SOURCE_JSONL)
    method_final = metric_aggregate(rows, "final", "all_requests")
    paired = metric_aggregate([row for row in rows if row["method"] == "localintent_repair"], "initial", "all_requests")
    paired += metric_aggregate([row for row in rows if row["method"] == "localintent_repair"], "final", "all_requests")
    paired += metric_aggregate([row for row in rows if row["method"] == "localintent_repair"], "initial", "repair_attempted")
    paired += metric_aggregate([row for row in rows if row["method"] == "localintent_repair"], "final", "repair_attempted")
    repairs = repair_table(rows)
    timings = timing_table(rows)
    taxonomy = taxonomy_table(rows)
    report = reconcile(rows, method_final, taxonomy, repairs)
    if report["mismatch_count"]:
        raise SystemExit(f"Post-processing reconciliation failed: {report}")
    manifest = {"kind": "v5_full_matrix_postprocessing_repair", "source_jsonl": str(SOURCE_JSONL),
                "source_jsonl_sha256": sha(SOURCE_JSONL), "source_request_jsonl_modified": False,
                "normalization": {"final_primary_error": {"source_null_preserved": True, "aggregation_label": NO_ERROR}},
                "created_utc": datetime.now(timezone.utc).isoformat(), "model_calls": 0}
    (OUT_ROOT / "POSTPROCESSING_REPAIR_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_ROOT / "POSTPROCESSING_REPAIR_MANIFEST.sha256").write_text(f"{sha(OUT_ROOT / 'POSTPROCESSING_REPAIR_MANIFEST.json')}  POSTPROCESSING_REPAIR_MANIFEST.json\n", encoding="utf-8")
    write_csv(OUT_ROOT / "method_comparison_table.csv", method_final)
    write_csv(OUT_ROOT / "localintent_repair_paired_comparison.csv", paired)
    write_csv(OUT_ROOT / "repair_analysis_table.csv", repairs)
    write_csv(OUT_ROOT / "timing_analysis.csv", timings)
    write_csv(OUT_ROOT / "error_taxonomy_summary.csv", taxonomy)
    # Stable paper/figure inputs are aliases generated from the same tables.
    write_csv(OUT_ROOT / "figure_method_comparison.csv", method_final)
    write_csv(OUT_ROOT / "figure_repair_comparison.csv", paired)
    write_csv(OUT_ROOT / "figure_timing.csv", timings)
    write_csv(OUT_ROOT / "figure_taxonomy.csv", taxonomy)
    write_csv(OUT_ROOT / "paper_ready_method_comparison.csv", method_final)
    write_csv(OUT_ROOT / "paper_ready_repair_analysis.csv", repairs)
    write_csv(OUT_ROOT / "paper_ready_timing.csv", timings)
    write_csv(OUT_ROOT / "paper_ready_error_taxonomy.csv", taxonomy)
    (OUT_ROOT / "POSTPROCESSING_RECONCILIATION_REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": "PASS", "output": str(OUT_ROOT), "reconciliation": report}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
