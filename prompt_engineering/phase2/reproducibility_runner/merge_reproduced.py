#!/usr/bin/env python3
"""Run the frozen merge code against a newly reproduced V5 matrix."""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--v5-root", type=Path, required=True)
    parser.add_argument("--monolithic-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source = args.runtime_root / "phase2/experiments/monolithic_compat_v5/merge_v5_monolithic.py"
    spec = importlib.util.spec_from_file_location("frozen_merge", source)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load frozen merge script: {source}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.V5_JSONL = args.v5_root / "final_matrix_aggregation/exports/per_request.jsonl"
    sys.argv = [str(source), "--monolithic-root", str(args.monolithic_root), "--output-dir", str(args.output_dir)]
    module.main()


if __name__ == "__main__":
    main()
