# One-command Phase 2 V5 reproduction

This directory is a launcher only. It does not alter any frozen code, raw
outputs, CSV files, figures, or tables elsewhere in `phase2_final`.

## Before running

1. Install Python dependencies:

```bash
python3 -m pip install -r ../figure_scripts/requirements.txt
```

2. Install and start Ollama. Pull these exact model tags: `qwen2.5:3b`,
`gemma2:2b`, `gemma2:9b`, and `gemma3:4b`.

3. Confirm the endpoint is available at `http://127.0.0.1:11434/api/generate`.

## Commands

Preflight only (copies the frozen assets into a timestamped compatibility
runtime and makes **no** model calls):

```bash
python3 run_full_reproduction.py
```

Full live protocol reproduction (2,480 requests; substantial local compute
time):

```bash
./run_full_reproduction.sh
```

For another endpoint or timeout:

```bash
./run_full_reproduction.sh --ollama-url http://127.0.0.1:11434/api/generate --timeout 120
```

## Outputs and immutability

Every invocation creates a new timestamped directory below
`reproduced_outputs/`. It contains a copied compatibility runtime, V5 and
Monolithic raw outputs, merged paper-ready CSV files, and regenerated figures
and tables. Nothing in `../raw_experiment_outputs/`, `../source_data/`,
`../figures/`, or `../tables/` is modified.

The runner verifies the archived V3 source, V4 repair prompt, baseline prompt,
datasets, protocol, and formal wrapper SHA-256 values before a live call. A
new run follows the frozen protocol but may not reproduce byte-identical raw
outputs because the original configuration uses `seed=null`.
