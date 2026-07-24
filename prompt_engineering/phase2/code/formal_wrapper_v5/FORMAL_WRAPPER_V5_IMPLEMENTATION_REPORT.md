# Formal Wrapper V5 Implementation Report

## Boundary

`formal_wrapper_v5.py` is a new observational runner. It only invokes V5,
records data, derives scores/taxonomy from frozen V3 functions, and exports
artifacts. It does not alter model prompts, routing, checker control flow,
normalization, scoring semantics, or final selection.

## Instrumentation points

- Around each request: end-to-end `perf_counter_ns`.
- Frozen/V3 model-call metadata is retained verbatim in `ollama_calls`.
- Stage timing uses the exact V3 call latencies: TwoStageGeneric `stage1` and
  `stage2`; LocalIntent `initial`; LocalIntent+Repair `initial` plus the one
  `repair` call when triggered.
- All timing stages have a derived end-to-end row. No missing Repair stage is
  fabricated.

## Repair fields

The JSONL captures raw/normalized/checker/six-score fields separately for
initial, candidate, repaired alias, and final. Candidate raw output remains a
response string. It also records trigger, prompt SHA, diagnostics, acceptance
reason, fallback, success, outcome category, and transition.

## Static validation

`test_export_contract.py` validates registered primary-taxonomy precedence and
repair transition behavior without calling a model. No live run occurred.
