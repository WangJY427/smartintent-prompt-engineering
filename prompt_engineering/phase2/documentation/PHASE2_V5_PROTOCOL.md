# Phase2 V5 Protocol

Status: **FROZEN DESIGN SPECIFICATION v1.0 — execution not authorized**

## Purpose and non-goals

V5 is a new, separately named candidate protocol. It does not replace, rename,
or modify `phase2_v3_frozen`, `stage_aware_compact_context_v2`, or
`phase2_v4_development`. Historical V3/V4 results are design evidence only;
they must not be combined and presented as V5 results.

The registered question is whether the V4 validation-guided Repair policy can
be evaluated while retaining V3's generic two-stage control exactly. V5 is not
a claim that the historical combination has already been run.

## Frozen component contract

| Component | V5 source | Locked identity |
| --- | --- | --- |
| TwoStageGeneric | V3 exact | V3 runner `af681777...`; V3 Stage-1 and all four Stage-2 prompts; V3 routing, normalization, and final scoring paths |
| LocalIntent | `phase1_v23_exact` | V3 exact v23 gate/ordinary/rule prompts and sparse LocalIntent input path |
| Parser, normalizer, checker, scorer | V3 shared implementation | V3 `experiment_utils.py` SHA `4430d5be4de2a93ccaec589b6fc5b81b51dd9cf23d2a3558031b057a56e610ed` |
| LocalIntent+Repair | V4 policy bundle on the V3 base | V4 runner overlay SHA `4991a2f576fc9f98fabc524b9f16ec99f443aaad63c5d742d4907b9ac1eebbaa`; V4 repair prompt SHA `dfcc536021ba9296332de234fee633e0526aaddd459607f265cf3e5bff24eae0` |
| Datasets | V3 formal datasets | `dataset_new_aligned.jsonl` SHA `d940745...`; `dataset_rule_en.jsonl` SHA `d064b44...` |
| Models/settings | V3 formal settings | qwen2.5:3b, gemma2:2b, gemma3:4b, gemma2:9b; `num_ctx=4096`; temperature/top_p/top_k/seed `null`; timeout 120 s |

The full, non-abbreviated source SHA values are pre-populated in
`PHASE2_V5_MANIFEST_TEMPLATE.json` and must be verified before any V5 call.

## Method definitions

### TwoStageGeneric

V5 preserves the exact V3 implementation. There are exactly two internal model
calls: V3 Stage 1 predicts one of Command, Rule, Clarification, or Rejection;
V3 Stage 2 executes for that predicted outcome even when Stage 1 is wrong.
There is no Repair. V4 Stage-1 prompt/context changes and all V4 TwoStage
changes are excluded.

### LocalIntent

V5 uses the exact V3/V4 `phase1_v23_exact` LocalIntent path. It is a single
external request with internal route and generation calls. The v23 gate,
ordinary, and Rule prompt bytes are frozen; only their established V3 input
serialization is permitted.

### Shared validation

V5 uses the V3 shared parser, state-aware normalizer, automatic checker, six
metric scorer, and primary-error precedence without semantic changes. The six
metrics are IU, DI, CH, APC, OFC, and LC. The primary-error order is:

`format_error → wrong_outcome → wrong_device_sensor → wrong_action →
wrong_parameter → missing_clarification → unnecessary_clarification →
rule_logic_error`.

### LocalIntent+Repair

The initial LocalIntent output is validated by the shared checker. Repair is
triggered iff that checker reports failure; manual inspection and paper scores
must never trigger Repair. At most one Repair model call is allowed.

The V4 repair prompt receives: original user request; V3 shared backend
context; raw initial output; normalized initial candidate; structured initial
checker diagnostics; and diagnostic-specific guidance. It requests one
corrected JSON object only.

Definitions:

- **initial output**: shared-normalized form of the raw initial LocalIntent
  response, if a parseable candidate exists.
- **repair candidate**: raw Repair response plus its shared-normalized form and
  shared-checker result; it is always recorded when Repair is called.
- **accepted output**: the repair candidate only if it passes the shared
  checker and V4's reference-free minimal-change acceptance guard.
- **final output**: accepted output when accepted; otherwise the initial output
  (fallback). No second Repair call occurs.
- **initial scores**: the six-metric vector computed from initial output.
- **candidate scores**: the six-metric vector computed from the repair
  candidate when parseable; unavailable otherwise.
- **final scores**: the six-metric vector computed from final output.
- **repair_succeeded**: `repair_triggered && accepted`; checker pass alone is
  insufficient when the acceptance guard rejects the candidate.

Acceptance requires all of the following:

1. the candidate passes the shared checker;
2. unless a reconstruction diagnostic permits it, its outcome family is not
   changed;
3. unless an applicable diagnostic permits it, device/action identities are
   not changed;
4. for a `missing_required_parameter`-only diagnostic, the candidate preserves
   the normalized semantic payload while completing the required structure.

## Repair outcome and transition taxonomy

`repair_outcome_category` is observational and never affects selection:

- `not_triggered_initial_valid`
- `triggered_repair_accepted_improved`
- `triggered_repair_accepted_unchanged`
- `triggered_repair_accepted_degraded`
- `triggered_candidate_parse_failure_fallback_initial`
- `triggered_candidate_checker_failed_fallback_initial`
- `triggered_candidate_guard_rejected_fallback_initial`
- `triggered_final_still_invalid_no_initial_candidate`

Every repair record must additionally preserve `initial_primary_error`,
`candidate_primary_error`, `final_primary_error`, `repair_transition`, and the
acceptance reason. A fallback record's final checker/scores are those of the
initial output, not those of the rejected candidate.

## Controlled conditions

Datasets, model tags, model binaries/tags, context files, context
serialization, parser, checker, normalizer, scorer, metric definitions, Ollama
API endpoint/options, timeout policy, and taxonomy precedence are frozen. Any
change creates a new protocol ID.

## Registered differences

Relative to V3, V5 changes only the LocalIntent+Repair policy bundle: normalized
anchor, diagnostic-specific guidance, checker-gated/minimal-change acceptance,
and fallback. V3 TwoStageGeneric and LocalIntent remain controls.

Relative to V4, V5 changes only the TwoStageGeneric selection: V4's modified
Stage-1 is removed and V3 exact TwoStageGeneric is restored. V4 Repair remains
unchanged.

This is a protocol-level composition, not a claim of separate attribution to
each V4 Repair instruction. V5 must be independently executed and audited.
