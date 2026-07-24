#!/usr/bin/env python3
"""Build an isolated compatibility runtime and optionally rerun Phase 2 V5.

This script never edits the frozen package.  It copies the verified source
assets into a timestamped compatibility tree, where the original runners see
the historical prompt_engineering/phase2 layout they require.  Live outputs
are written only below reproducibility_runner/reproduced_outputs/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = Path(__file__).resolve().parent
OUTPUTS_ROOT = RUNNER_ROOT / "reproduced_outputs"
V3_ARCHIVE_SHA256 = "a195f0d543de0c2eeccf83f355e70c3e03120ee78d64879ad9259281b9737f98"
REPAIR_PROMPT_SHA256 = "dfcc536021ba9296332de234fee633e0526aaddd459607f265cf3e5bff24eae0"
BASELINE_PROMPT_SHA256 = "ffabb41cca579697db25399b341afcfefba0d87f80ae5a5ba8edfee77c3a122c"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def copy_tree(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination, symlinks=False)


def preflight() -> dict:
    """Validate the copied frozen inputs before any model call can occur."""
    schedule = json.loads((PACKAGE_ROOT / "configuration/MATRIX_EXECUTION_MANIFEST.json").read_text(encoding="utf-8"))["schedule"]
    checks = {
        "v3_archive": (PACKAGE_ROOT / "prompts/phase2_v3_frozen_20260719.tar.gz", V3_ARCHIVE_SHA256),
        "repair_prompt": (PACKAGE_ROOT / "prompts/localintent_repair_v4_prompt.txt", REPAIR_PROMPT_SHA256),
        "baseline_prompt": (PACKAGE_ROOT / "prompts/baseline_prompt.txt", BASELINE_PROMPT_SHA256),
        "protocol": (PACKAGE_ROOT / "documentation/PHASE2_V5_PROTOCOL.md", schedule["protocol"]["sha256"]),
        "formal_wrapper": (PACKAGE_ROOT / "code/formal_wrapper_v5/formal_wrapper_v5.py", schedule["protocol"]["wrapper_sha256"]),
        "non_persistent_dataset": (PACKAGE_ROOT / "dataset/dataset_new_aligned.jsonl", schedule["datasets"][0]["sha256"]),
        "rule_dataset": (PACKAGE_ROOT / "dataset/dataset_rule_en.jsonl", schedule["datasets"][1]["sha256"]),
    }
    report = {name: {"path": str(path), "expected_sha256": expected, "actual_sha256": sha256(path)} for name, (path, expected) in checks.items()}
    mismatches = [name for name, item in report.items() if item["actual_sha256"] != item["expected_sha256"]]
    if mismatches:
        raise RuntimeError(f"Frozen-input SHA mismatch: {', '.join(mismatches)}")
    return {"status": "PASS", "checks": report}


def build_runtime(run_root: Path) -> Path:
    """Create the old project layout from copies; never alter PACKAGE_ROOT."""
    runtime_root = run_root / "runtime" / "prompt_engineering"
    phase2 = runtime_root / "phase2"
    experiments = phase2 / "experiments"

    copy_tree(PACKAGE_ROOT / "code/phase2_v5_candidate", experiments / "phase2_v5_candidate")
    copy_tree(PACKAGE_ROOT / "code/formal_wrapper_v5", experiments / "formal_wrapper_v5")
    copy_tree(PACKAGE_ROOT / "code/monolithic_compat_v5", experiments / "monolithic_compat_v5")
    copy_tree(PACKAGE_ROOT / "dataset", runtime_root / "dataset")
    copy_tree(PACKAGE_ROOT / "prompts", runtime_root / "prompts")
    copy_file(PACKAGE_ROOT / "documentation/PHASE2_V5_PROTOCOL.md", phase2 / "docs/PHASE2_V5_PROTOCOL.md")
    copy_file(PACKAGE_ROOT / "configuration/MATRIX_EXECUTION_MANIFEST.json", phase2 / "docs/V5_FULL_MATRIX_EXECUTION_MANIFEST.json")
    copy_file(PACKAGE_ROOT / "prompts/phase2_v3_frozen_20260719.tar.gz", phase2 / "archive/phase2_v3_frozen_20260719/phase2_v3_frozen_20260719.tar.gz")
    copy_file(PACKAGE_ROOT / "prompts/localintent_repair_v4_prompt.txt", phase2 / "experiments/phase2_v4_development/prompts/localintent_repair_prompt.txt")
    return runtime_root


def run(command: list[str], cwd: Path) -> None:
    print("Running:", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def newest_matrix(runtime_root: Path) -> Path:
    candidates = sorted((runtime_root / "phase2/results/formal").glob("phase2_v5_full_matrix_*"))
    if len(candidates) != 1:
        raise RuntimeError(f"Expected exactly one reproduced V5 matrix, found {len(candidates)}")
    return candidates[0]


def execute(run_root: Path, ollama_url: str, timeout: int) -> None:
    runtime_root = run_root / "runtime" / "prompt_engineering"
    v5_runner = runtime_root / "phase2/experiments/phase2_v5_candidate/run_v5_full_matrix.py"
    postprocessor = runtime_root / "phase2/experiments/phase2_v5_candidate/postprocess_v5_full_matrix.py"
    mono_runner = runtime_root / "phase2/experiments/monolithic_compat_v5/run_monolithic_compat_matrix.py"
    monolithic_root = run_root / "monolithic_matrix"
    merged_root = run_root / "paper_ready_data"
    delivery_root = run_root / "paper_delivery"

    run([sys.executable, str(v5_runner)], runtime_root)
    run([sys.executable, str(postprocessor)], runtime_root)
    run([sys.executable, str(mono_runner), "--output-root", str(monolithic_root), "--ollama-url", ollama_url, "--timeout", str(timeout), "--execute"], runtime_root)
    run([sys.executable, str(RUNNER_ROOT / "merge_reproduced.py"), "--runtime-root", str(runtime_root), "--v5-root", str(newest_matrix(runtime_root)), "--monolithic-root", str(monolithic_root), "--output-dir", str(merged_root)], RUNNER_ROOT)
    run([sys.executable, str(PACKAGE_ROOT / "code/generate_paper_delivery.py"), "--input-dir", str(merged_root), "--output-dir", str(delivery_root)], PACKAGE_ROOT)
    run([sys.executable, str(PACKAGE_ROOT / "figure_scripts/run_all.py"), "--data-dir", str(merged_root), "--out-dir", str(run_root / "figures_from_original_scripts")], PACKAGE_ROOT)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Run all live Ollama calls after preflight and runtime construction.")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()

    report = preflight()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_root = OUTPUTS_ROOT / f"phase2_v5_reproduction_{stamp}"
    run_root.mkdir(parents=True, exist_ok=False)
    (run_root / "PREFLIGHT_REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    runtime_root = build_runtime(run_root)
    (run_root / "README.md").write_text(
        "# Phase 2 V5 reproduced run\n\n"
        "This directory was created by reproducibility_runner. It is separate from frozen evidence.\n"
        f"Live execution requested: {args.execute}\n"
        f"Runtime root: {runtime_root}\n",
        encoding="utf-8",
    )
    print(f"Preflight PASS. Isolated runtime created at: {run_root}")
    if not args.execute:
        print("No model was called. Re-run with --execute to start the full 2,480-request live matrix.")
        return
    execute(run_root, args.ollama_url, args.timeout)
    print(f"FULL_REPRODUCTION_PASS output={run_root}")


if __name__ == "__main__":
    main()
