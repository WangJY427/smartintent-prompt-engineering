"""Load the immutable V3 source snapshot into a process-local temporary root.

V5 must call V3 exact implementations without copying or editing the V3 archive.
The temporary extraction is process-local and never writes into the repository.
"""
from __future__ import annotations

import hashlib
import importlib.util
import sys
import tarfile
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "phase2/archive/phase2_v3_frozen_20260719/phase2_v3_frozen_20260719.tar.gz"
ARCHIVE_SHA256 = "a195f0d543de0c2eeccf83f355e70c3e03120ee78d64879ad9259281b9737f98"
_TEMP_ROOT: tempfile.TemporaryDirectory[str] | None = None
_RUNNER = None


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_v3_runner():
    """Return a process-local import of the V3 frozen runner after SHA preflight."""
    global _TEMP_ROOT, _RUNNER
    if _RUNNER is not None:
        return _RUNNER
    actual = sha256_file(ARCHIVE)
    if actual != ARCHIVE_SHA256:
        raise RuntimeError(f"V3 archive SHA mismatch: {actual} != {ARCHIVE_SHA256}")
    _TEMP_ROOT = tempfile.TemporaryDirectory(prefix="phase2_v5_v3_")
    destination = Path(_TEMP_ROOT.name)
    required = {
        "prompt_engineering/run_prompt_experiment.py",
        "prompt_engineering/experiment_utils.py",
        "prompt_engineering/dataset/dataset_new_aligned.jsonl",
        "prompt_engineering/dataset/dataset_rule_en.jsonl",
    }
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        for member in archive.getmembers():
            name = member.name
            if (
                name in required
                or name.startswith("prompt_engineering/prompts/")
                or name.startswith("prompt_engineering/phase2/prompts/")
            ):
                if member.isfile():
                    archive.extract(member, destination, filter="data")
    package_root = destination / "prompt_engineering"
    util_path = package_root / "experiment_utils.py"
    runner_path = package_root / "run_prompt_experiment.py"
    util_spec = importlib.util.spec_from_file_location("experiment_utils", util_path)
    if util_spec is None or util_spec.loader is None:
        raise RuntimeError("Unable to import V3 experiment_utils")
    util_module = importlib.util.module_from_spec(util_spec)
    sys.modules["experiment_utils"] = util_module
    util_spec.loader.exec_module(util_module)
    runner_spec = importlib.util.spec_from_file_location("phase2_v5_v3_runner", runner_path)
    if runner_spec is None or runner_spec.loader is None:
        raise RuntimeError("Unable to import V3 runner")
    runner = importlib.util.module_from_spec(runner_spec)
    sys.path.insert(0, str(package_root))
    runner_spec.loader.exec_module(runner)
    _RUNNER = runner
    return runner
