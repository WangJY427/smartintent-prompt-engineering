"""Regenerate Monolithic projections from existing raw JSONL without model calls."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import monolithic_compat_v5 as mono


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-jsonl", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source_rows = mono.load_jsonl(args.source_jsonl)
    if not source_rows:
        raise SystemExit("Validation source JSONL is empty")
    mono.verify_sources()
    run_id = f"monolithic_no_model_export_validation_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    manifest = {**mono.source_manifest(), "run_id": run_id, "kind": "no_model_export_validation",
                "model_calls": 0, "source_jsonl": str(args.source_jsonl), "source_jsonl_sha256": mono.hash_file(args.source_jsonl),
                "sample_count": len(source_rows), "created_utc": datetime.now(timezone.utc).isoformat()}
    manifest_sha = mono.prepare_run_directory(args.output_dir, manifest)
    rows = []
    for source in source_rows:
        row = dict(source)
        row["run_id"] = run_id
        row["manifest_sha256"] = manifest_sha
        row["source_manifest"] = mono.source_manifest()
        mono.append_row(args.output_dir / "per_request.jsonl", row)
        rows.append(row)
    mono.export_all(args.output_dir, rows, manifest)
    reconciliation = mono.reconcile_exports(args.output_dir, [str(row["request_id"]) for row in rows])
    mono.write_status(args.output_dir, "COMPLETED" if not reconciliation["mismatch_count"] else "STOPPED",
                      manifest_sha256=manifest_sha, completed_requests=len(rows), reconciliation=reconciliation)
    (args.output_dir / "NO_MODEL_EXPORT_VALIDATION.json").write_text(
        json.dumps({"status": "PASS" if not reconciliation["mismatch_count"] else "FAIL", "model_calls": 0,
                    "reconciliation": reconciliation}, ensure_ascii=False, indent=2), encoding="utf-8")
    if reconciliation["mismatch_count"]:
        raise SystemExit(f"No-model export validation failed: {reconciliation}")


if __name__ == "__main__":
    main()

