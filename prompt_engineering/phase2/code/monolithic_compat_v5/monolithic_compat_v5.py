"""Independent V5-compatible adapter for the historical one-call Monolithic prompt.

This module is intentionally outside the frozen V5 protocol and Formal Wrapper.
It reads the approved wrapper/frozen V3 functions but never patches them.  Its
only model policy is one baseline-prompt generation per request.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[2]
EXPERIMENTS_ROOT = HERE.parent
WRAPPER_ROOT = EXPERIMENTS_ROOT / "formal_wrapper_v5"
sys.path.insert(0, str(WRAPPER_ROOT))

from formal_wrapper_v5 import (  # noqa: E402
    METRIC_NAMES,
    TAXONOMY_VERSION,
    canonical_json,
    checker_snapshot,
    classify_primary_error,
    hardware_info,
    normalize_dataset_record,
    score_output,
    sha256_text,
)
from v3_archive_loader import ARCHIVE, ARCHIVE_SHA256, load_v3_runner, sha256_file  # noqa: E402


METHOD = "monolithic_compat_v5"
ADAPTER_ID = "monolithic_compat_v5_adapter"
SCHEMA_VERSION = "monolithic-compat-v5.1"
BASELINE_PROMPT = PE_ROOT / "prompts/baseline_prompt.txt"
BASELINE_PROMPT_SHA256 = "ffabb41cca579697db25399b341afcfefba0d87f80ae5a5ba8edfee77c3a122c"
V5_PROTOCOL = PE_ROOT / "phase2/docs/PHASE2_V5_PROTOCOL.md"
APPROVED_WRAPPER = WRAPPER_ROOT / "formal_wrapper_v5.py"


def hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources() -> dict[str, str]:
    actual_prompt_sha = hash_file(BASELINE_PROMPT)
    if actual_prompt_sha != BASELINE_PROMPT_SHA256:
        raise RuntimeError(
            f"Baseline prompt SHA mismatch: {actual_prompt_sha} != {BASELINE_PROMPT_SHA256}"
        )
    archive_sha = sha256_file(ARCHIVE)
    if archive_sha != ARCHIVE_SHA256:
        raise RuntimeError(f"V3 archive SHA mismatch: {archive_sha} != {ARCHIVE_SHA256}")
    return {
        "baseline_prompt": actual_prompt_sha,
        "v3_archive": archive_sha,
        "v5_protocol": hash_file(V5_PROTOCOL),
        "approved_formal_wrapper": hash_file(APPROVED_WRAPPER),
        "adapter": hash_file(Path(__file__)),
    }


def source_manifest() -> dict[str, Any]:
    return {
        "adapter_id": ADAPTER_ID,
        "schema_version": SCHEMA_VERSION,
        "method": METHOD,
        "baseline_prompt_path": str(BASELINE_PROMPT),
        "baseline_prompt_sha256": BASELINE_PROMPT_SHA256,
        "v3_archive_path": str(ARCHIVE),
        "v3_archive_expected_sha256": ARCHIVE_SHA256,
        "v5_protocol_path": str(V5_PROTOCOL),
        "approved_wrapper_path": str(APPROVED_WRAPPER),
        "taxonomy_version": TAXONOMY_VERSION,
        "source_sha256": verify_sources(),
    }


def generation_settings(timeout: int) -> dict[str, Any]:
    return {
        "num_ctx": 4096,
        "temperature": None,
        "top_p": None,
        "top_k": None,
        "seed": None,
        "keep_alive": -1,
        "timeout": timeout,
    }


def assert_frozen_generation_settings(base: Any, timeout: int) -> dict[str, Any]:
    expected = generation_settings(timeout)
    observed = dict(base.GENERATION_SETTINGS)
    frozen_options = {key: expected[key] for key in ("num_ctx", "temperature", "top_p", "top_k", "seed")}
    if observed != frozen_options:
        raise RuntimeError(f"Frozen V3 generation settings differ: {observed!r} != {frozen_options!r}")
    return expected


def execute_request(record: dict, model: str, ollama_url: str, timeout: int) -> dict[str, Any]:
    """Run exactly one V3 transport call, then use frozen V3 validation/scoring."""
    base = load_v3_runner()
    settings = assert_frozen_generation_settings(base, timeout)
    prompt_text = BASELINE_PROMPT.read_text(encoding="utf-8")
    start_ns = time.perf_counter_ns()
    prompt_start_ns = time.perf_counter_ns()
    rendered_prompt = base.build_prompt(prompt_text, record, context_kind="generation")
    prompt_build_ns = time.perf_counter_ns() - prompt_start_ns
    raw_output, generation_seconds, call = base.call_ollama(model, rendered_prompt, ollama_url, timeout)
    call = dict(call)
    call["stage"] = "monolithic_generation"
    call["call_index"] = 1
    call["request_settings"] = settings
    current_state = record["input"]["current_state"]
    check = base.validate_model_output(raw_output, current_state)
    final = checker_snapshot(check)
    final["paper_metrics"] = score_output(check.get("output"), record)
    final["primary_error"] = classify_primary_error(check, final["paper_metrics"], "monolithic")
    elapsed_ns = time.perf_counter_ns() - start_ns
    return {
        "rendered_prompt": rendered_prompt,
        "rendered_prompt_sha256": sha256_text(rendered_prompt),
        "raw_output": raw_output,
        "final": final,
        "ollama_calls": [call],
        "timing_seconds": {
            "prompt_build": prompt_build_ns / 1_000_000_000,
            "initial": generation_seconds,
            "monolithic_generation": generation_seconds,
            "end_to_end": elapsed_ns / 1_000_000_000,
        },
        "generation_settings": settings,
    }


def make_row(
    run_id: str,
    manifest_sha: str,
    dataset_label: str,
    record: dict,
    execution: dict,
    model: str,
) -> dict[str, Any]:
    final = execution["final"]
    return {
        "run_id": run_id,
        "request_id": record.get("id"),
        "index": record.get("index"),
        "method": METHOD,
        "model": model,
        "dataset": dataset_label,
        "manifest_sha256": manifest_sha,
        "source_manifest": source_manifest(),
        "generation_settings": execution["generation_settings"],
        "raw_input": record.get("input"),
        "reference": record.get("reference", record.get("reference_output")),
        "route_mode": "monolithic",
        "stage1_outcome": None,
        "stage1_response_valid": None,
        "stage1_error": None,
        "gate_raw_response": None,
        "rendered_prompt_sha256": execution["rendered_prompt_sha256"],
        "rendered_prompt": execution["rendered_prompt"],
        "ollama_calls": execution["ollama_calls"],
        "initial_raw_output": execution["raw_output"],
        "initial_normalized_output": final.get("output"),
        "initial_checker": final,
        "initial_paper_metrics": final.get("paper_metrics"),
        "repair_triggered": False,
        "repair_prompt_sha256": None,
        "repair_diagnostics": None,
        "candidate_raw_output": None,
        "candidate_normalized_output": None,
        "candidate_checker": None,
        "candidate_paper_metrics": None,
        "repair_accepted": False,
        "repair_succeeded": False,
        "accepted_rejected_reason": "not_applicable_monolithic",
        "fallback_to_initial": False,
        "repaired_raw_output": None,
        "repaired_normalized_output": None,
        "repaired_checker": None,
        "repaired_paper_metrics": None,
        "final_selection": "single_generation",
        "final_raw_output": execution["raw_output"],
        "final_returned_output": final.get("output"),
        "final_normalized_output": final.get("output"),
        "final_checker": final,
        "final_paper_metrics": final.get("paper_metrics"),
        "primary_error": final["primary_error"],
        "initial_primary_error": final["primary_error"],
        "candidate_primary_error": None,
        "repaired_primary_error": None,
        "final_primary_error": final["primary_error"],
        "repair_outcome_category": "not_applicable_monolithic",
        "repair_transition": "not_applicable_monolithic",
        "timing_seconds": execution["timing_seconds"],
    }


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(canonical_json(row) + "\n")


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = sorted({key for row in rows for key in row}) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def aggregate(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        grouped[(row["model"], row["dataset"])].append(row)
    result = []
    for (model, dataset), items in sorted(grouped.items()):
        metrics = [item["final_paper_metrics"] for item in items if item["final_paper_metrics"] is not None]
        item = {
            "method": METHOD,
            "model": model,
            "dataset": dataset,
            "phase": "final",
            "subset": "all_requests",
            "request_count": len(items),
            "denominator": len(metrics),
            "parse_numerator": sum(bool(row["final_checker"].get("parse_success")) for row in items),
            "schema_numerator": sum(bool(row["final_checker"].get("checker_passed")) for row in items),
        }
        for metric in METRIC_NAMES:
            numerator = sum(int(metric_row.get(metric, 0)) for metric_row in metrics)
            item[f"{metric}_numerator"] = numerator
            item[f"{metric}_rate"] = numerator / len(metrics) if metrics else None
        result.append(item)
    return result


def make_diagnostic_timing_rows(rows: list[dict]) -> list[dict]:
    output = []
    for row in rows:
        for stage, seconds in row["timing_seconds"].items():
            output.append({
                "run_id": row["run_id"], "request_id": row["request_id"], "method": METHOD,
                "model": row["model"], "dataset": row["dataset"], "stage": stage,
                "elapsed_time_sec": seconds, "elapsed_time_ns": round(seconds * 1_000_000_000),
                "repair_used": False, "manifest_sha256": row["manifest_sha256"],
            })
    return output


def make_todo_timing_rows(rows: list[dict]) -> list[dict]:
    """Exact ToDo timing fields for the one-call Monolithic method."""
    output = []
    for row in rows:
        final = row.get("final_checker") or {}
        metrics = row.get("final_paper_metrics") or {}
        for stage in ("initial", "end_to_end"):
            output.append({
                "method": "Monolithic", "model": row["model"], "dataset": row["dataset"],
                "request_id": row["request_id"], "stage": stage,
                "elapsed_time_sec": row["timing_seconds"][stage],
                "parse_success": bool(final.get("parse_success")),
                "ofc_success": int(metrics.get("OFC", 0)),
                "repair_used": False,
            })
    return output


def make_request_taxonomy_rows(rows: list[dict]) -> list[dict]:
    """ToDo taxonomy: one row per failed final output only."""
    return [{
        "method": "Monolithic", "model": row["model"], "dataset": row["dataset"],
        "request_id": row["request_id"], "primary_error": row["final_primary_error"],
    } for row in rows if row.get("final_primary_error") is not None]


def make_error_summary(rows: list[dict], manifest_sha: str) -> list[dict]:
    counts = Counter(row["final_primary_error"] if row["final_primary_error"] is not None else "NO_ERROR" for row in rows)
    return [{
        "method": METHOD, "initial_primary_error": error, "candidate_primary_error": None,
        "final_primary_error": error, "count": count, "taxonomy_version": TAXONOMY_VERSION,
        "manifest_sha256": manifest_sha,
    } for error, count in sorted(counts.items())]


def timing_summary(timing: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for item in timing:
        grouped[(item["model"], item["dataset"], item["stage"])].append(float(item["elapsed_time_sec"]))
    output = []
    for (model, dataset, stage), values in sorted(grouped.items()):
        output.append({
            "method": METHOD, "model": model, "dataset": dataset, "stage": stage,
            "n": len(values), "mean": statistics.mean(values), "median": statistics.median(values),
            "p95": sorted(values)[max(0, min(len(values) - 1, int((len(values) - 1) * .95)))],
            "min": min(values), "max": max(values),
        })
    return output


def write_status(output_dir: Path, status: str, **extra: Any) -> None:
    payload = {"status": status, "updated_utc": datetime.now(timezone.utc).isoformat(), **extra}
    (output_dir / "RUN_STATUS.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def prepare_run_directory(output_dir: Path, manifest: dict) -> str:
    """Persist manifest before any live call; output directories are immutable."""
    output_dir.mkdir(parents=True, exist_ok=False)
    manifest_sha = sha256_text(canonical_json(manifest))
    (output_dir / "MONOLITHIC_RUN_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "MONOLITHIC_RUN_MANIFEST.sha256").write_text(
        f"{manifest_sha}  MONOLITHIC_RUN_MANIFEST.json\n", encoding="utf-8"
    )
    (output_dir / "per_request.jsonl").write_text("", encoding="utf-8")
    write_status(output_dir, "RUNNING", manifest_sha256=manifest_sha, completed_requests=0)
    return manifest_sha


def append_row(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(canonical_json(row) + "\n")


def export_all(output_dir: Path, rows: list[dict], manifest: dict) -> None:
    """Write deterministic projections only; manifest/JSONL already persisted."""
    if not output_dir.exists():
        raise RuntimeError("Run directory was not prepared before export")
    manifest_sha = sha256_text(canonical_json(manifest))
    aggregates = aggregate(rows)
    diagnostic_timing = make_diagnostic_timing_rows(rows)
    todo_timing = make_todo_timing_rows(rows)
    request_taxonomy = make_request_taxonomy_rows(rows)
    errors = make_error_summary(rows, manifest_sha)
    write_csv(output_dir / "aggregated_metrics.csv", aggregates)
    write_csv(output_dir / "monolithic_metrics.csv", [{
        "method": "Monolithic", "model": row["model"], "dataset": row["dataset"],
        **{metric: row[f"{metric}_rate"] for metric in METRIC_NAMES},
    } for row in aggregates])
    write_csv(output_dir / "timing_results.csv", todo_timing)
    write_csv(output_dir / "timing_diagnostics.csv", diagnostic_timing)
    write_csv(output_dir / "error_taxonomy.csv", request_taxonomy)
    write_csv(output_dir / "error_taxonomy_summary.csv", errors)
    write_csv(output_dir / "figure_baseline_comparison.csv", aggregates)
    write_csv(output_dir / "figure_timing_summary.csv", timing_summary(todo_timing))
    write_csv(output_dir / "figure_taxonomy.csv", errors)
    (output_dir / "hardware_info.txt").write_text(hardware_info(), encoding="utf-8")
    (output_dir / "README.md").write_text(
        "# Monolithic Compatibility V5 export\n\n"
        "All CSV and figure-data files are projections of `per_request.jsonl`. "
        "This run is independent from the frozen V5 Full Matrix.\n",
        encoding="utf-8",
    )


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def reconcile_exports(output_dir: Path, expected_request_ids: list[str]) -> dict[str, Any]:
    rows = load_jsonl(output_dir / "per_request.jsonl")
    mismatches: list[str] = []
    ids = [str(row.get("request_id")) for row in rows]
    if ids != expected_request_ids:
        mismatches.append("request order or identity differs from input")
    if len(set(ids)) != len(ids):
        mismatches.append("duplicate request IDs")
    for row in rows:
        if row.get("method") != METHOD or row.get("route_mode") != "monolithic":
            mismatches.append(f"method/control-flow mismatch {row.get('request_id')}")
        calls = row.get("ollama_calls", [])
        if len(calls) != 1 or calls[0].get("stage") != "monolithic_generation" or calls[0].get("call_index") != 1:
            mismatches.append(f"one-call policy mismatch {row.get('request_id')}")
        if row.get("repair_triggered") or any(row.get(key) is not None for key in (
            "candidate_raw_output", "candidate_normalized_output", "candidate_checker", "candidate_paper_metrics",
            "repaired_raw_output", "repaired_normalized_output", "repaired_checker", "repaired_paper_metrics",
        )):
            mismatches.append(f"repair fields not not-applicable {row.get('request_id')}")
        if row.get("final_raw_output") != row.get("initial_raw_output"):
            mismatches.append(f"single-generation final output mismatch {row.get('request_id')}")
        if row.get("final_paper_metrics") != (row.get("final_checker") or {}).get("paper_metrics"):
            mismatches.append(f"final scorer mismatch {row.get('request_id')}")
        if row.get("rendered_prompt_sha256") != sha256_text(row.get("rendered_prompt", "")):
            mismatches.append(f"rendered prompt SHA mismatch {row.get('request_id')}")
        if not {"prompt_build", "initial", "monolithic_generation", "end_to_end"}.issubset(row.get("timing_seconds", {})):
            mismatches.append(f"missing timing field {row.get('request_id')}")
    wanted_aggregate = aggregate(rows)
    actual_aggregate = list(csv.DictReader((output_dir / "aggregated_metrics.csv").open(encoding="utf-8")))
    if len(wanted_aggregate) != len(actual_aggregate):
        mismatches.append("aggregate row count")
    else:
        for wanted, actual in zip(wanted_aggregate, actual_aggregate):
            for key, value in wanted.items():
                if key.endswith("_rate"):
                    continue
                if str(value) != actual.get(key):
                    mismatches.append(f"aggregate mismatch {key}")
                    break
    timing = make_todo_timing_rows(rows)
    actual_timing = list(csv.DictReader((output_dir / "timing_results.csv").open(encoding="utf-8")))
    if len(timing) != len(actual_timing):
        mismatches.append("timing row count")
    for entry in actual_timing:
        if set(entry) != {"method", "model", "dataset", "request_id", "stage", "elapsed_time_sec", "parse_success", "ofc_success", "repair_used"}:
            mismatches.append("ToDo timing columns mismatch")
            break
    expected_taxonomy = make_request_taxonomy_rows(rows)
    actual_taxonomy = list(csv.DictReader((output_dir / "error_taxonomy.csv").open(encoding="utf-8")))
    if canonical_json(expected_taxonomy) != canonical_json(actual_taxonomy):
        mismatches.append("request-level taxonomy mismatch")
    manifest = json.loads((output_dir / "MONOLITHIC_RUN_MANIFEST.json").read_text(encoding="utf-8"))
    manifest_sha = sha256_text(canonical_json(manifest))
    manifest_file = (output_dir / "MONOLITHIC_RUN_MANIFEST.sha256").read_text(encoding="utf-8").split()[0]
    if manifest_sha != manifest_file or any(row.get("manifest_sha256") != manifest_sha for row in rows):
        mismatches.append("manifest SHA mismatch")
    result = {"jsonl_rows": len(rows), "mismatch_count": len(mismatches), "mismatches": mismatches}
    (output_dir / "EXPORT_RECONCILIATION_REPORT.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-label", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise SystemExit("Output directory already exists; refusing overwrite")
    verify_sources()
    records = [normalize_dataset_record(record, index) for index, record in enumerate(load_jsonl(args.dataset))]
    if args.limit is not None:
        records = records[:args.limit]
    if not records:
        raise SystemExit("No dataset records selected")
    run_id = f"monolithic_compat_v5_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    settings = generation_settings(args.timeout)
    manifest = {
        **source_manifest(), "run_id": run_id, "dataset": str(args.dataset),
        "dataset_sha256": sha256_file(args.dataset), "dataset_label": args.dataset_label,
        "sample_count": len(records), "model": args.model, "methods": [METHOD],
        "generation_settings": settings, "request_order": [record.get("id") for record in records],
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "exact_command": " ".join(sys.argv),
    }
    manifest_sha = sha256_text(canonical_json(manifest))
    prepare_run_directory(args.output_dir, manifest)
    rows = []
    try:
        for record in records:
            execution = execute_request(record, args.model, args.ollama_url, args.timeout)
            row = make_row(run_id, manifest_sha, args.dataset_label, record, execution, args.model)
            append_row(args.output_dir / "per_request.jsonl", row)
            rows.append(row)
            write_status(args.output_dir, "RUNNING", manifest_sha256=manifest_sha, completed_requests=len(rows))
        export_all(args.output_dir, rows, manifest)
        reconciliation = reconcile_exports(args.output_dir, [str(record.get("id")) for record in records])
        if reconciliation["mismatch_count"]:
            raise RuntimeError(f"Export reconciliation failed: {reconciliation['mismatches']}")
        write_status(args.output_dir, "COMPLETED", manifest_sha256=manifest_sha, completed_requests=len(rows), reconciliation=reconciliation)
    except Exception as exc:
        write_status(args.output_dir, "STOPPED", manifest_sha256=manifest_sha, completed_requests=len(rows), error=f"{type(exc).__name__}: {exc}")
        raise


if __name__ == "__main__":
    main()
