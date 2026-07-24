"""Read-only paper-data merge for V5 and Monolithic Compatibility results."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[2]
V5_JSONL = PE_ROOT / "phase2/results/formal/phase2_v5_full_matrix_20260722T133749Z/final_matrix_aggregation/exports/per_request.jsonl"
METRICS = ("IU", "DI", "CH", "APC", "OFC", "LC")
DISPLAY = {"monolithic_compat_v5": "Monolithic", "twostage_generic": "TwoStageGeneric", "improved_v23": "LocalIntent", "localintent_repair": "LocalIntent+Repair"}


def canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = sorted({key for row in rows for key in row}) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def method_metrics(rows: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["method"], row["model"], row["dataset"])].append(row)
    output = []
    for (method, model, dataset), group in sorted(groups.items()):
        values = [row.get("final_paper_metrics") for row in group if row.get("final_paper_metrics") is not None]
        entry = {"method": DISPLAY[method], "method_id": method, "model": model, "dataset": dataset,
                 "request_count": len(group), "denominator": len(values)}
        for metric in METRICS:
            numerator = sum(int(value.get(metric, 0)) for value in values)
            entry[metric] = numerator / len(values) if values else None
            entry[f"{metric}_numerator"] = numerator
        entry["parse_success"] = sum(bool((row.get("final_checker") or {}).get("parse_success")) for row in group)
        entry["schema_success"] = sum(bool((row.get("final_checker") or {}).get("checker_passed")) for row in group)
        output.append(entry)
    return output


def timing_rows(rows: list[dict]) -> list[dict]:
    out = []
    for row in rows:
        final = row.get("final_checker") or {}
        metrics = row.get("final_paper_metrics") or {}
        method = row["method"]
        allowed = {
            "twostage_generic": ("stage1", "stage2", "end_to_end"),
            "improved_v23": ("initial", "end_to_end"),
            "localintent_repair": ("initial", "repair", "end_to_end"),
            "monolithic_compat_v5": ("initial", "end_to_end"),
        }[method]
        for stage in allowed:
            if stage == "repair" and not row.get("repair_triggered"):
                continue
            seconds = (row.get("timing_seconds") or {}).get(stage)
            if seconds is None:
                raise ValueError(f"missing timing {method}/{row.get('request_id')}/{stage}")
            out.append({"method": DISPLAY[method], "method_id": method, "model": row["model"], "dataset": row["dataset"],
                        "request_id": row["request_id"], "stage": stage, "elapsed_time_sec": seconds,
                        "parse_success": bool(final.get("parse_success")), "ofc_success": int(metrics.get("OFC", 0)),
                        "repair_used": bool(row.get("repair_triggered"))})
    return out


def timing_summary(rows: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str, str, str], list[float]] = defaultdict(list)
    for row in rows:
        groups[(row["method"], row["method_id"], row["model"], row["dataset"], row["stage"])].append(float(row["elapsed_time_sec"]))
    out = []
    for (method, method_id, model, dataset, stage), vals in sorted(groups.items()):
        vals = sorted(vals)
        out.append({"method": method, "method_id": method_id, "model": model, "dataset": dataset, "stage": stage,
                    "n": len(vals), "mean_sec": statistics.mean(vals), "median_sec": statistics.median(vals),
                    "p95_sec": vals[round((len(vals)-1)*.95)], "min_sec": min(vals), "max_sec": max(vals)})
    return out


def request_taxonomy(rows: list[dict]) -> list[dict]:
    return [{"method": DISPLAY[row["method"]], "method_id": row["method"], "model": row["model"],
             "dataset": row["dataset"], "request_id": row["request_id"], "primary_error": row["final_primary_error"]}
            for row in rows if row.get("final_primary_error") is not None]


def taxonomy_summary(rows: list[dict]) -> list[dict]:
    counts = Counter((row["method"], row["method_id"], row["model"], row["dataset"], row["primary_error"]) for row in rows)
    return [{"method": k[0], "method_id": k[1], "model": k[2], "dataset": k[3], "primary_error": k[4], "count": v}
            for k, v in sorted(counts.items())]


def repair_analysis(rows: list[dict]) -> list[dict]:
    """V5-only paired Repair evidence; never attribute it to Monolithic."""
    repairs = [row for row in rows if row["method"] == "localintent_repair"]
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in repairs:
        grouped[(row["model"], row["dataset"])].append(row)
    output = []
    for (model, dataset), group in sorted(grouped.items()):
        attempted = [row for row in group if row.get("repair_triggered")]
        for subset, items in (("all_requests", group), ("repair_attempted", attempted)):
            entry = {
                "method": "LocalIntent+Repair", "method_id": "localintent_repair", "model": model,
                "dataset": dataset, "subset": subset, "all_requests": len(group),
                "repair_triggered": len(attempted), "repair_succeeded": sum(bool(row.get("repair_succeeded")) for row in attempted),
                "trigger_rate": len(attempted) / len(group) if group else None,
                "success_rate_triggered": sum(bool(row.get("repair_succeeded")) for row in attempted) / len(attempted) if attempted else None,
            }
            for metric in METRICS:
                initial = sum(int((row.get("initial_paper_metrics") or {}).get(metric, 0)) for row in items)
                final = sum(int((row.get("final_paper_metrics") or {}).get(metric, 0)) for row in items)
                denominator = len(items)
                entry[f"{metric}_initial_numerator"] = initial
                entry[f"{metric}_final_numerator"] = final
                entry[f"{metric}_initial_rate"] = initial / denominator if denominator else None
                entry[f"{metric}_final_rate"] = final / denominator if denominator else None
                entry[f"{metric}_delta"] = final - initial
            output.append(entry)
    return output


def repair_transitions(rows: list[dict]) -> list[dict]:
    counts = Counter((row["model"], row["dataset"], row.get("repair_outcome_category"), row.get("repair_transition"))
                     for row in rows if row["method"] == "localintent_repair")
    return [{"method": "LocalIntent+Repair", "method_id": "localintent_repair", "model": key[0],
             "dataset": key[1], "repair_outcome_category": key[2], "repair_transition": key[3], "count": value}
            for key, value in sorted(counts.items())]


def reconcile(v5_rows: list[dict], mono_rows: list[dict], metrics: list[dict], timing: list[dict], taxonomy: list[dict], repairs: list[dict], partial: bool) -> dict:
    problems = []
    if len(v5_rows) != 1860:
        problems.append(f"v5 rows={len(v5_rows)} expected=1860")
    if not partial:
        if len(mono_rows) != 620:
            problems.append(f"monolithic rows={len(mono_rows)} expected=620")
        expected = {(model, dataset, n) for model in ("qwen2.5:3b", "gemma2:2b", "gemma2:9b", "gemma3:4b") for dataset, n in (("non_persistent", 101), ("rule", 54))}
        got = {(r["model"], r["dataset"], sum(1 for x in mono_rows if x["model"] == r["model"] and x["dataset"] == r["dataset"])) for r in mono_rows}
        if got != expected:
            problems.append("Monolithic matrix coverage mismatch")
    combined = v5_rows + mono_rows
    identities = {(r["method"], r["model"], r["dataset"], r["request_id"]) for r in combined}
    if len(identities) != len(combined):
        problems.append("duplicate combined request identity")
    if sum(row["request_count"] for row in metrics) != len(combined):
        problems.append("metric denominator mismatch")
    if any(row["method_id"] == "monolithic_compat_v5" and row["stage"] not in {"initial", "end_to_end"} for row in timing):
        problems.append("invalid Monolithic timing stage")
    allowed_errors = {"wrong_outcome", "wrong_device_sensor", "wrong_action", "wrong_parameter", "format_error", "missing_clarification", "unnecessary_clarification", "rule_logic_error"}
    if any(row["primary_error"] not in allowed_errors for row in taxonomy):
        problems.append("invalid primary taxonomy label")
    for row in repairs:
        if row["repair_succeeded"] > row["repair_triggered"] or row["repair_triggered"] > row["all_requests"]:
            problems.append(f"invalid Repair counts {row['model']}/{row['dataset']}")
    return {"v5_rows": len(v5_rows), "monolithic_rows": len(mono_rows), "combined_rows": len(combined),
            "metric_rows": len(metrics), "timing_rows": len(timing), "taxonomy_rows": len(taxonomy),
            "repair_analysis_rows": len(repairs), "mismatch_count": len(problems), "mismatches": problems}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--monolithic-root", type=Path, required=True, help="Matrix root containing cells/*/per_request.jsonl")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--allow-partial-for-test", action="store_true")
    args = parser.parse_args()
    if args.output_dir.exists():
        raise SystemExit("Output directory already exists; refusing overwrite")
    monolithic_jsonls = sorted(args.monolithic_root.glob("cells/*/per_request.jsonl"))
    if not monolithic_jsonls and (args.monolithic_root / "per_request.jsonl").exists() and args.allow_partial_for_test:
        monolithic_jsonls = [args.monolithic_root / "per_request.jsonl"]
    if not monolithic_jsonls:
        raise SystemExit("No Monolithic per_request.jsonl inputs found")
    v5_rows = read_jsonl(V5_JSONL)
    mono_rows = [row for path in monolithic_jsonls for row in read_jsonl(path)]
    if any(row.get("method") != "monolithic_compat_v5" for row in mono_rows):
        raise SystemExit("Invalid Monolithic method ID")
    all_rows = v5_rows + mono_rows
    metrics = method_metrics(all_rows)
    timing = timing_rows(all_rows)
    taxonomy = request_taxonomy(all_rows)
    repairs = repair_analysis(v5_rows)
    transitions = repair_transitions(v5_rows)
    report = reconcile(v5_rows, mono_rows, metrics, timing, taxonomy, repairs, args.allow_partial_for_test)
    if report["mismatch_count"]:
        raise SystemExit(f"Merge reconciliation failed: {report}")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    manifest = {"kind": "v5_plus_monolithic_read_only_merge", "created_utc": datetime.now(timezone.utc).isoformat(),
                "model_calls": 0, "v5_source_jsonl": str(V5_JSONL), "v5_source_sha256": sha(V5_JSONL),
                "monolithic_sources": [{"path": str(p), "sha256": sha(p)} for p in monolithic_jsonls],
                "source_request_jsonl_modified": False, "partial_test_mode": args.allow_partial_for_test}
    write_csv(args.output_dir / "paper_ready_method_comparison.csv", metrics)
    write_csv(args.output_dir / "paper_ready_timing.csv", timing)
    write_csv(args.output_dir / "paper_ready_error_taxonomy.csv", taxonomy)
    write_csv(args.output_dir / "paper_ready_repair_analysis.csv", repairs)
    write_csv(args.output_dir / "figure_baseline_comparison.csv", [r for r in metrics if r["method_id"] in {"monolithic_compat_v5", "twostage_generic", "improved_v23"}])
    write_csv(args.output_dir / "figure_repair_comparison.csv", repairs)
    write_csv(args.output_dir / "figure_repair_transitions.csv", transitions)
    write_csv(args.output_dir / "figure_timing_summary.csv", timing_summary(timing))
    write_csv(args.output_dir / "figure_taxonomy.csv", taxonomy_summary(taxonomy))
    (args.output_dir / "MERGE_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output_dir / "MERGE_MANIFEST.sha256").write_text(f"{sha(args.output_dir / 'MERGE_MANIFEST.json')}  MERGE_MANIFEST.json\n", encoding="utf-8")
    (args.output_dir / "MERGE_RECONCILIATION_REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
