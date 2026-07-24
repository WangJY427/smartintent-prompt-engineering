# V5 Implementation Report

## Status

Implemented as an isolated candidate protocol. No live request, pilot, or
formal matrix was started in this implementation step.

## New implementation

- `v3_archive_loader.py` verifies and process-locally imports the immutable
  V3 archive (`a195f0d...`) rather than copying V3 source into V5.
- `v5_protocol_runner.py` calls that exact V3 implementation for
  `twostage_generic` and `improved_v23`.
- `localintent_repair` uses the V3/phase1-v23 initial route, then exactly one
  V4-policy Repair candidate call when its frozen checker fails. The candidate
  is accepted only when it checker-passes and satisfies the registered
  minimal-change guard. A rejection returns the normalized initial candidate;
  it does not retry Repair.

## Registered V5 observables

The runner returns initial, candidate, final, checker diagnostics, candidate
acceptance reason, `repair_succeeded`, `repair_outcome_category` inputs,
fallback state, per-call metadata, and stage timing. The Wrapper derives the
final transition category from these recorded decisions.

## Scope safeguards

TwoStageGeneric is V3 exact; no V4 Stage-1/Stage-2 code or prompt is imported.
No frozen V2 source, frozen prompt, checker, normalizer, scorer, protocol, or
tag was changed. Historical V3/V4 results have not been used as V5 results.

## Validation performed

`test_v5_protocol.py` is a no-model check of acceptance and rejection branches.
Live behavior equivalence and formal execution remain subsequent authorization
gates.
