"""Observational formal wrapper for the Phase2 V5 candidate protocol.

This module deliberately owns no prompt, checker, normalizer, scorer, or model
policy.  It invokes the isolated V5 runner and exports evidence around its
unchanged decisions.  It is not a replacement for the frozen V2 wrapper.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[2]
V5_ROOT = PE_ROOT / "phase2/experiments/phase2_v5_candidate"
sys.path.insert(0, str(V5_ROOT))
from v3_archive_loader import ARCHIVE, ARCHIVE_SHA256, load_v3_runner, sha256_file  # noqa: E402
from v5_protocol_runner import (  # noqa: E402
    PROTOCOL_ID,
    V4_REPAIR_PROMPT,
    route_localintent,
    route_localintent_repair,
    route_twostage_generic,
)


WRAPPER_ID = "formal_wrapper_v5"
SCHEMA_VERSION = "formal-wrapper-v5.0"
TAXONOMY_VERSION = "todo-primary-error-v1"
METHODS = ("twostage_generic", "improved_v23", "localintent_repair")
METRIC_NAMES = ("IU", "DI", "CH", "APC", "OFC", "LC")


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def score_output(output: Any, record: dict) -> dict[str, int] | None:
    if output is None:
        return None
    base = load_v3_runner()
    reference = record.get("reference", record.get("reference_output"))
    if reference is None:
        raise KeyError("Dataset record has neither reference nor reference_output")
    return dict(base.compute_paper_scores(output, reference, record["input"]["userInstruction"]))


def normalize_dataset_record(record: dict, index: int) -> dict:
    """Adapt frozen JSONL field names without changing their content."""
    normalized = dict(record)
    normalized.setdefault("reference", normalized.get("reference_output"))
    normalized.setdefault("index", index)
    normalized.setdefault("id", f"request-{index + 1:04d}")
    return normalized


def checker_snapshot(check: dict | None) -> dict | None:
    if check is None:
        return None
    return {key: check.get(key) for key in (
        "parse_success", "checker_passed", "checker_errors", "checker_diagnostics",
        "checker_messages", "raw_parameter_audit", "normalization_changed_output",
        "normalization_changes", "output",
    )}


def score_total(scores: dict | None) -> int:
    return sum(int(scores.get(key, 0)) for key in METRIC_NAMES) if scores else 0


def classify_primary_error(check: dict | None, scores: dict | None, route_mode: str | None) -> str | None:
    """The ToDo taxonomy, in its registered precedence order."""
    if check is None:
        return "format_error"
    codes = {str(item.get("code", "")) for item in check.get("checker_diagnostics", []) if isinstance(item, dict)}
    errors = {str(value) for value in check.get("checker_errors", [])}
    merged = codes | errors
    if not check.get("parse_success", False) or any("parse" in value or "format" in value or "json" in value for value in merged):
        return "format_error"
    # Registered order after format is outcome -> device/sensor -> action ->
    # parameter -> clarification classes -> rule logic. Do not move rule
    # diagnostics earlier merely because a request is routed as a Rule.
    if scores and not scores.get("IU", 0) and not any("device" in value or "sensor" in value or "action" in value or "parameter" in value or "required" in value for value in merged):
        return "wrong_outcome"
    if any("device" in value or "sensor" in value or "ungrounded" in value for value in merged):
        return "wrong_device_sensor"
    if any("action" in value or "unsupported" in value for value in merged):
        return "wrong_action"
    if any("parameter" in value or "required" in value for value in merged):
        return "wrong_parameter"
    if scores:
        if not scores.get("CH", 0):
            output = check.get("output") if isinstance(check, dict) else None
            return "unnecessary_clarification" if isinstance(output, dict) and output.get("needsClarification") else "missing_clarification"
        # A clarification where an executable outcome was expected is a distinct error.
        output = check.get("output") if isinstance(check, dict) else None
        if isinstance(output, dict) and output.get("needsClarification") is True and not scores.get("IU", 0):
            return "unnecessary_clarification"
        if not scores.get("DI", 0) or not scores.get("APC", 0):
            return "wrong_parameter"
        if route_mode == "rule" and (any(value.startswith("rule_") for value in merged) or not scores.get("LC", 0)):
            return "rule_logic_error"
    return None


def repair_transition(initial: dict | None, candidate: dict | None, final: dict | None, triggered: bool, accepted: bool, reason: str) -> str:
    if not triggered:
        return "not_triggered_initial_valid" if initial and initial.get("checker_passed") else "repair_not_triggered_initial_invalid"
    if candidate is None or not candidate.get("parse_success"):
        return "triggered_repair_parse_failure"
    if not accepted:
        return "triggered_repair_rejected_fallback_initial"
    before = score_total(initial.get("paper_metrics") if initial else None)
    after = score_total(final.get("paper_metrics") if final else None)
    if after > before:
        return "triggered_repair_improved"
    if after < before:
        return "triggered_repair_degraded"
    if final and not final.get("checker_passed"):
        return "triggered_repair_still_invalid"
    return "triggered_repair_unchanged"


def _checked(raw: str | None, state: dict) -> dict | None:
    return None if raw is None else load_v3_runner().validate_model_output(raw, state)


def execute_request(record: dict, method: str, model: str, ollama_url: str, timeout: int) -> dict:
    """Run one V5 request while preserving its protocol decisions exactly."""
    state = record["input"]["current_state"]
    start = time.perf_counter_ns()
    if method == "twostage_generic":
        result = route_twostage_generic(record, model, ollama_url, timeout)
        final_check = _checked(result["final_raw_response"], state)
        initial = None
        candidate = None
        repair = {"triggered": False, "accepted": False, "reason": "not_applicable"}
        timing = {"stage1": result["stage1_latency_seconds"], "stage2": result["stage2_latency_seconds"]}
    elif method == "improved_v23":
        result = route_localintent(record, model, ollama_url, timeout)
        final_check = _checked(result["final_raw_response"], state)
        initial = None
        candidate = None
        repair = {"triggered": False, "accepted": False, "reason": "not_applicable"}
        timing = {"initial": result["latency_seconds"]}
    elif method == "localintent_repair":
        result = route_localintent_repair(record, model, ollama_url, timeout)
        initial_check = result["initial"]
        candidate_check = result["candidate"]
        final_check = result["final"]
        initial = checker_snapshot(initial_check)
        candidate = checker_snapshot(candidate_check)
        initial["paper_metrics"] = score_output(initial_check.get("output"), record)
        if candidate is not None:
            candidate["paper_metrics"] = score_output(candidate_check.get("output"), record)
        repair = {
            "triggered": result["repair_triggered"], "accepted": result["repair_accepted"],
            "succeeded": result["repair_succeeded"], "reason": result["acceptance_reason"],
            "fallback_to_initial": result["fallback_to_initial"], "prompt": result["repair_prompt"],
            "prompt_sha256": sha256_text(result["repair_prompt"]) if result["repair_prompt"] is not None else None,
            "raw_candidate_output": result["candidate_raw_output"],
        }
        timing = {"initial": result["localintent_latency_seconds"], "repair": result["repair_latency_seconds"]}
    else:
        raise ValueError(f"Unsupported method: {method}")
    final = checker_snapshot(final_check)
    final["paper_metrics"] = score_output(final_check.get("output"), record)
    final["primary_error"] = classify_primary_error(final_check, final["paper_metrics"], result.get("route_mode"))
    if initial is not None:
        initial["primary_error"] = classify_primary_error(initial_check, initial["paper_metrics"], result.get("route_mode"))
    if candidate is not None:
        candidate["primary_error"] = classify_primary_error(candidate_check, candidate["paper_metrics"], result.get("route_mode"))
    elapsed = (time.perf_counter_ns() - start) / 1_000_000_000
    timing["end_to_end"] = elapsed
    transition = repair_transition(initial, candidate, final, repair["triggered"], repair["accepted"], repair["reason"])
    return {
        "method": method, "route_mode": result.get("route_mode"), "stage1_outcome": result.get("stage1_outcome"),
        "stage1_response_valid": result.get("stage1_response_valid"), "stage1_error": result.get("stage1_error"),
        "gate_raw_response": result.get("gate_raw_response"), "initial": initial, "candidate": candidate,
        "final": final, "final_raw_output": result.get("final_raw_response"), "final_returned_output": final_check.get("output"),
        "repair": repair, "repair_outcome_category": transition,
        "repair_transition": f"{initial.get('primary_error') if initial else None}->{candidate.get('primary_error') if candidate else None}->{final.get('primary_error')}",
        "timing_seconds": timing, "ollama_calls": result.get("ollama_calls", []),
    }


def source_manifest() -> dict:
    files = {"v3_archive": ARCHIVE, "v4_repair_prompt": V4_REPAIR_PROMPT, "wrapper": Path(__file__)}
    return {
        "wrapper_id": WRAPPER_ID, "schema_version": SCHEMA_VERSION, "protocol": PROTOCOL_ID,
        "v3_archive_expected_sha256": ARCHIVE_SHA256,
        "source_sha256": {name: sha256_file(path) for name, path in files.items()},
        "taxonomy_version": TAXONOMY_VERSION,
    }


def make_row(run_id: str, manifest_sha: str, dataset_label: str, record: dict, execution: dict, model: str, settings: dict) -> dict:
    final = execution["final"]
    repair = execution["repair"]
    candidate = execution["candidate"]
    initial = execution["initial"]
    return {
        "run_id": run_id, "request_id": record.get("id"), "index": record.get("index"), "method": execution["method"],
        "model": model, "dataset": dataset_label, "manifest_sha256": manifest_sha, "source_manifest": source_manifest(),
        "generation_settings": settings, "raw_input": record.get("input"), "reference": record.get("reference", record.get("reference_output")),
        "route_mode": execution["route_mode"], "stage1_outcome": execution["stage1_outcome"],
        "stage1_response_valid": execution["stage1_response_valid"], "stage1_error": execution["stage1_error"],
        "gate_raw_response": execution["gate_raw_response"], "ollama_calls": execution["ollama_calls"],
        "initial_raw_output": execution["final_raw_output"] if initial is not None else None,
        "initial_normalized_output": initial.get("output") if initial else None,
        "initial_checker": initial, "initial_paper_metrics": initial.get("paper_metrics") if initial else None,
        "repair_triggered": repair["triggered"], "repair_prompt_sha256": repair.get("prompt_sha256"),
        "repair_diagnostics": initial.get("checker_diagnostics") if initial and repair["triggered"] else None,
        "candidate_raw_output": repair.get("raw_candidate_output"), "candidate_normalized_output": candidate.get("output") if candidate else None,
        "candidate_checker": candidate, "candidate_paper_metrics": candidate.get("paper_metrics") if candidate else None,
        "repair_accepted": repair.get("accepted"), "repair_succeeded": repair.get("succeeded", False),
        "accepted_rejected_reason": repair["reason"], "fallback_to_initial": repair.get("fallback_to_initial", False),
        "repaired_raw_output": repair.get("raw_candidate_output"), "repaired_normalized_output": candidate.get("output") if candidate else None,
        "repaired_checker": candidate, "repaired_paper_metrics": candidate.get("paper_metrics") if candidate else None,
        "final_raw_output": execution["final_raw_output"], "final_returned_output": execution["final_returned_output"],
        "final_normalized_output": final.get("output"), "final_checker": final, "final_paper_metrics": final["paper_metrics"],
        "primary_error": final["primary_error"], "initial_primary_error": initial.get("primary_error") if initial else None,
        "candidate_primary_error": candidate.get("primary_error") if candidate else None,
        "repaired_primary_error": candidate.get("primary_error") if candidate else None,
        "final_primary_error": final["primary_error"], "repair_outcome_category": execution["repair_outcome_category"],
        "repair_transition": execution["repair_transition"], "timing_seconds": execution["timing_seconds"],
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = sorted({key for row in rows for key in row}) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def aggregate(rows: list[dict], phase: str = "final", subset: str = "all_requests") -> list[dict]:
    selected = [row for row in rows if subset != "repair_attempted" or row["repair_triggered"]]
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in selected:
        grouped[(row["method"], row["model"], row["dataset"])].append(row)
    result = []
    for (method, model, dataset), items in grouped.items():
        metric_key = f"{phase}_paper_metrics"
        metrics = [item.get(metric_key) for item in items if item.get(metric_key) is not None]
        entry = {"method": method, "model": model, "dataset": dataset, "subset": subset, "phase": phase,
                 "denominator": len(metrics), "request_count": len(items)}
        for metric in METRIC_NAMES:
            numerator = sum(int(metric_row.get(metric, 0)) for metric_row in metrics)
            entry[f"{metric}_numerator"] = numerator
            entry[f"{metric}_rate"] = numerator / len(metrics) if metrics else None
        entry["parse_numerator"] = sum(bool(item.get(f"{phase}_checker", {}).get("parse_success")) for item in items if item.get(f"{phase}_checker"))
        entry["schema_numerator"] = sum(bool(item.get(f"{phase}_checker", {}).get("checker_passed")) for item in items if item.get(f"{phase}_checker"))
        result.append(entry)
    return result


def timing_rows(rows: list[dict]) -> list[dict]:
    exported = []
    for row in rows:
        for stage, elapsed in row["timing_seconds"].items():
            if stage == "repair" and not row["repair_triggered"]:
                continue
            exported.append({"run_id": row["run_id"], "request_id": row["request_id"], "method": row["method"],
                             "model": row["model"], "dataset": row["dataset"], "stage": stage,
                             "elapsed_time_sec": elapsed, "elapsed_time_ns": round(elapsed * 1_000_000_000),
                             "repair_used": row["repair_triggered"], "manifest_sha256": row["manifest_sha256"]})
    return exported


def export_all(output_dir: Path, rows: list[dict], manifest: dict) -> None:
    output_dir.mkdir(parents=True, exist_ok=False)
    manifest_sha = sha256_text(canonical_json(manifest))
    (output_dir / "formal_wrapper_v5_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "formal_wrapper_v5_manifest.sha256").write_text(f"{manifest_sha}  formal_wrapper_v5_manifest.json\n", encoding="utf-8")
    with (output_dir / "per_request.jsonl").open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(canonical_json(row) + "\n")
    write_csv(output_dir / "aggregated_metrics.csv", aggregate(rows))
    comparison = []
    lir_rows = [row for row in rows if row["method"] == "localintent_repair"]
    for subset in ("all_requests", "repair_attempted"):
        comparison.extend(aggregate(lir_rows, "initial", subset))
        comparison.extend(aggregate(lir_rows, "final", subset))
    write_csv(output_dir / "localintent_repair_comparison_metrics.csv", comparison)
    timing = timing_rows(rows)
    write_csv(output_dir / "timing_results.csv", timing)
    transitions = Counter((row["repair_outcome_category"], row["repair_transition"]) for row in lir_rows)
    write_csv(output_dir / "repair_transition.csv", [{"repair_outcome_category": k[0], "repair_transition": k[1], "count": v, "manifest_sha256": manifest_sha} for k, v in transitions.items()])
    errors = Counter((row["method"], row["initial_primary_error"], row["candidate_primary_error"], row["final_primary_error"]) for row in rows)
    write_csv(output_dir / "error_taxonomy.csv", [{"method": k[0], "initial_primary_error": k[1], "candidate_primary_error": k[2], "final_primary_error": k[3], "count": v, "taxonomy_version": TAXONOMY_VERSION, "manifest_sha256": manifest_sha} for k, v in errors.items()])
    write_csv(output_dir / "figure_baseline_comparison.csv", aggregate(rows))
    write_csv(output_dir / "figure_repair_comparison.csv", comparison)
    summary = []
    for (method, stage), group in defaultdict(list, {(row["method"], row["stage"]): [] for row in timing}).items():
        pass
    grouped: dict[tuple, list[float]] = defaultdict(list)
    for row in timing:
        grouped[(row["method"], row["stage"])].append(float(row["elapsed_time_sec"]))
    for (method, stage), values in grouped.items():
        summary.append({"method": method, "stage": stage, "n": len(values), "mean": statistics.mean(values), "median": statistics.median(values), "max": max(values)})
    write_csv(output_dir / "figure_timing_summary.csv", summary)
    write_csv(output_dir / "figure_taxonomy.csv", [{"method": k[0], "final_primary_error": k[3], "count": v} for k, v in errors.items()])
    (output_dir / "hardware_info.txt").write_text(hardware_info(), encoding="utf-8")
    (output_dir / "README.md").write_text(readme_text(manifest_sha), encoding="utf-8")


def reconcile_exports(output_dir: Path) -> dict:
    """Verify all formal projections can be regenerated from canonical JSONL."""
    rows = load_jsonl(output_dir / "per_request.jsonl")
    mismatches: list[str] = []
    expected = aggregate(rows)
    actual = list(csv.DictReader((output_dir / "aggregated_metrics.csv").open(encoding="utf-8")))
    if canonical_json(expected) != canonical_json(actual):
        # CSV values are strings, therefore compare a stable subset as text.
        if len(expected) != len(actual):
            mismatches.append("aggregated row count")
        for wanted in expected:
            found = next((row for row in actual if row["method"] == wanted["method"] and row["model"] == wanted["model"] and row["dataset"] == wanted["dataset"]), None)
            if found is None:
                mismatches.append(f"aggregate missing {wanted['method']}")
                continue
            for key, value in wanted.items():
                if key in {"IU_rate", "DI_rate", "CH_rate", "APC_rate", "OFC_rate", "LC_rate"}:
                    continue
                if str(value) != found.get(key):
                    mismatches.append(f"aggregate {wanted['method']}:{key}")
    for row in rows:
        if row["method"] == "localintent_repair" and not row["repair_triggered"]:
            if any(row.get(key) is not None for key in ("candidate_raw_output", "candidate_normalized_output", "candidate_checker", "candidate_paper_metrics")):
                mismatches.append(f"untriggered candidate fields {row['request_id']}")
        if row["repair_triggered"] and row.get("candidate_raw_output") is None:
            mismatches.append(f"triggered candidate missing {row['request_id']}")
        if row["final_paper_metrics"] != (row.get("final_checker") or {}).get("paper_metrics"):
            mismatches.append(f"final score mismatch {row['request_id']}")
    result = {"jsonl_rows": len(rows), "mismatch_count": len(mismatches), "mismatches": mismatches}
    (output_dir / "EXPORT_RECONCILIATION_REPORT.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def hardware_info() -> str:
    lines = [f"platform={platform.platform()}", f"python={sys.version}", f"cpu_count={os.cpu_count()}"]
    for command, label in ((["sysctl", "-n", "hw.memsize"], "memory_bytes"), (["ollama", "--version"], "ollama_version")):
        try:
            lines.append(f"{label}={subprocess.check_output(command, text=True, stderr=subprocess.STDOUT, timeout=5).strip()}")
        except Exception as exc:  # observational, not a protocol failure
            lines.append(f"{label}=unavailable ({type(exc).__name__})")
    return "\n".join(lines) + "\n"


def readme_text(manifest_sha: str) -> str:
    return f"""# Formal Wrapper V5 exports

Manifest SHA: `{manifest_sha}`. All aggregate, timing, transition, taxonomy and
figure CSVs are mechanically derived from `per_request.jsonl`. V5 preserves the
V3 archive for TwoStageGeneric/LocalIntent and uses only the registered V4 Repair
policy bundle. This directory is a run artifact; do not edit it by hand.
"""


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-label", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise SystemExit("Output directory already exists; refusing overwrite")
    records = [normalize_dataset_record(record, index) for index, record in enumerate(load_jsonl(args.dataset))]
    run_id = f"v5_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    settings = {"temperature": None, "top_p": None, "top_k": None, "seed": None, "num_ctx": 4096, "timeout": args.timeout}
    manifest = {**source_manifest(), "run_id": run_id, "dataset": str(args.dataset), "dataset_sha256": sha256_file(args.dataset),
                "dataset_label": args.dataset_label, "sample_count": len(records), "model": args.model, "methods": list(METHODS),
                "generation_settings": settings, "created_utc": datetime.now(timezone.utc).isoformat()}
    manifest_sha = sha256_text(canonical_json(manifest))
    rows = []
    for method in METHODS:
        for index, record in enumerate(records):
            execution = execute_request(record, method, args.model, args.ollama_url, args.timeout)
            rows.append(make_row(run_id, manifest_sha, args.dataset_label, record, execution, args.model, settings))
    export_all(args.output_dir, rows, manifest)
    reconciliation = reconcile_exports(args.output_dir)
    if reconciliation["mismatch_count"]:
        raise SystemExit(f"Export reconciliation failed: {reconciliation['mismatches']}")


if __name__ == "__main__":
    main()
