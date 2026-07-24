"""Small-scope V5 integration validation; intentionally not a pilot runner."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[2]
WRAPPER_ROOT = PE_ROOT / "phase2/experiments/formal_wrapper_v5"
sys.path.insert(0, str(WRAPPER_ROOT))
from formal_wrapper_v5 import (  # noqa: E402
    METHODS, canonical_json, execute_request, export_all, make_row, normalize_dataset_record, reconcile_exports,
    sha256_file, sha256_text, source_manifest,
)
from v3_archive_loader import load_v3_runner  # noqa: E402


RESULT_ROOT = PE_ROOT / "phase2/results/development/v5_integration_test_20260722_rerun2"
TRIGGER_SOURCE = PE_ROOT / "phase2/results/development/phase2_v4_development/full_matrix/gemma2_9b/rule/localintent_repair/localintent_repair_predictions.jsonl"


def read_record(path: Path, index: int, request_id: str) -> dict:
    record = normalize_dataset_record(json.loads(path.read_text(encoding="utf-8").splitlines()[index]), index)
    record["id"] = request_id
    return record


def triggered_source_record() -> dict:
    for line in TRIGGER_SOURCE.read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        if item.get("request_id") == "rule-0023":
            item["id"] = "v5int-replay-rule-0023"
            return item
    raise RuntimeError("Registered real V4 repair-triggered source record was not found")


def deterministic_repair_validation(output_dir: Path) -> dict:
    """Replay three unedited real responses to exercise the V5 Repair branch."""
    source = triggered_source_record()
    responses = iter([source["gate_raw_response"], source["raw_stage1_response"], source["raw_stage2_response"]])
    base = load_v3_runner()
    original = base.call_ollama
    count = 0

    def replay_call(model: str, prompt: str, ollama_url: str, timeout: int):
        nonlocal count
        try:
            raw = next(responses)
        except StopIteration as exc:
            raise AssertionError("Unexpected extra V5 model call during Repair replay") from exc
        count += 1
        return raw, 0.001, {"prompt_characters": len(prompt), "eval_count": 0, "done_reason": "replay", "num_ctx": 4096}

    base.call_ollama = replay_call
    try:
        execution = execute_request(source, "localintent_repair", "gemma2:9b", "replay://v4-record", 120)
    finally:
        base.call_ollama = original
    assert count == 3, count
    assert execution["repair"]["triggered"] is True
    assert execution["repair"]["accepted"] is True
    assert execution["repair"]["succeeded"] is True
    manifest = {**source_manifest(), "run_id": "v5_integration_repair_replay", "mode": "deterministic_real_response_replay",
                "source_record": str(TRIGGER_SOURCE), "source_sha256": sha256_file(TRIGGER_SOURCE), "model": "gemma2:9b"}
    manifest_sha = sha256_text(canonical_json(manifest))
    row = make_row(manifest["run_id"], manifest_sha, "rule", source, execution, "gemma2:9b", {"replay": True, "num_ctx": 4096})
    export_all(output_dir, [row], manifest)
    reconciliation = reconcile_exports(output_dir)
    assert reconciliation["mismatch_count"] == 0, reconciliation
    return {"source_request_id": source["request_id"], "calls": count, "repair_outcome": row["repair_outcome_category"], "reconciliation": reconciliation}


def live_three_method_validation(output_dir: Path) -> dict:
    """Run two fixed real dataset records across all V5 methods (not a pilot)."""
    records = [
        read_record(PE_ROOT / "dataset/dataset_new_aligned.jsonl", 0, "v5int-nonpersistent-0001"),
        read_record(PE_ROOT / "dataset/dataset_rule_en.jsonl", 0, "v5int-rule-0001"),
    ]
    run_id = "v5_integration_live_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    settings = {"temperature": None, "top_p": None, "top_k": None, "seed": None, "num_ctx": 4096, "timeout": 120}
    manifest = {**source_manifest(), "run_id": run_id, "mode": "live_fixed_small_integration", "records": [r["id"] for r in records],
                "model": "qwen2.5:3b", "methods": list(METHODS), "generation_settings": settings}
    manifest_sha = sha256_text(canonical_json(manifest))
    rows = []
    for method in METHODS:
        for record in records:
            execution = execute_request(record, method, "qwen2.5:3b", "http://127.0.0.1:11434/api/generate", 120)
            rows.append(make_row(run_id, manifest_sha, "v5_integration_mixed", record, execution, "qwen2.5:3b", settings))
    export_all(output_dir, rows, manifest)
    reconciliation = reconcile_exports(output_dir)
    assert reconciliation["mismatch_count"] == 0, reconciliation
    expected = len(records) * len(METHODS)
    assert len(rows) == expected
    return {"records": [r["id"] for r in records], "rows": len(rows), "expected_rows": expected,
            "repair_triggered_live": sum(bool(r["repair_triggered"]) for r in rows), "reconciliation": reconciliation}


def main() -> None:
    if RESULT_ROOT.exists():
        raise SystemExit(f"Refusing to reuse integration directory: {RESULT_ROOT}")
    RESULT_ROOT.mkdir(parents=True)
    try:
        live = live_three_method_validation(RESULT_ROOT / "live_three_methods")
        replay = deterministic_repair_validation(RESULT_ROOT / "deterministic_repair")
        summary = {"status": "PASS", "live": live, "deterministic_repair": replay}
        (RESULT_ROOT / "integration_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    except Exception:
        # Preserve partial artifacts for diagnosis but make failure unmistakable.
        raise


if __name__ == "__main__":
    main()
