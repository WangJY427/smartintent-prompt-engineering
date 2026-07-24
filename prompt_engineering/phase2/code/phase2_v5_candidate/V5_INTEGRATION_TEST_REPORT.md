# V5 Integration Test Report

Date: 2026-07-22  
Status: **PASS**  
Scope: development validation only; no Mini Pilot and no formal matrix.

## Protocol integrity

- `twostage_generic` and `improved_v23` were called through the immutable V3
  archive loader. The live run used the registered fixed two-record corpus:
  `v5int-nonpersistent-0001` and `v5int-rule-0001`.
- `localintent_repair` used the V5 route with its V3 initial path and V4
  acceptance/fallback policy.
- The live component executed all three methods for both records: **6/6 rows**.
- Frozen V2 source preflight passed after the test. No frozen prompt, source,
  formal protocol, result artifact, or baseline tag was changed.

## Wrapper and export integrity

The live test generated `per_request.jsonl`, formal manifest/SHA, aggregate,
paired Repair comparison, timing, transition, taxonomy, four figure-data CSVs,
hardware information, and README in a new development-only directory.

All CSV projections were generated from canonical JSONL by the Wrapper. The
live reconciliation result is **0 mismatches across 6 JSONL rows**.

## Repair-path validation

The two live records did not naturally trigger Repair (`0` triggers). Therefore
the required triggered branch was covered by deterministic replay of an
unedited, real V4 live record:

- source: `phase2_v4_development/full_matrix/gemma2_9b/rule`, `rule-0023`;
- source artifact SHA:
  `2fea82f599425b9f73d55f088d94b01c5ef3ff1d49093169f69a547b644c99a4`;
- genuine raw responses replayed exactly: routing, invalid initial generation,
  and Repair generation;
- V5 made exactly **3** calls, triggered Repair, accepted the checker-passing
  candidate under its minimal-change guard, marked `repair_succeeded=true`,
  and produced `triggered_repair_unchanged`.

This deterministic branch test validates V5 control flow and exports; it is
not a V5 performance result and does not claim that the V4 raw response was
generated under the V5 Repair prompt.

## Reconciliation

| Artifact set | JSONL rows | Mismatches |
|---|---:|---:|
| Live three-method integration | 6 | 0 |
| Deterministic real-response Repair replay | 1 | 0 |

The summaries and full exports are at:

- `phase2/results/development/v5_integration_test_20260722_rerun2/live_three_methods/`
- `phase2/results/development/v5_integration_test_20260722_rerun2/deterministic_repair/`

## Validation fixes found before the passing run

Two development-only Wrapper integration defects were found and corrected
before the PASS run: the live URL now targets `/api/generate`, and the Wrapper
adapts frozen dataset field `reference_output` to its read-only internal
`reference` alias for scoring. Neither modification affects Frozen V2 behavior
or any V5 prompt/checker/normalizer/scorer policy.

## Decision

V5 integration validation is complete. This authorizes only the next
separately approved validation/pilot decision; this report does **not** start
or authorize a Mini Pilot or full formal matrix.
