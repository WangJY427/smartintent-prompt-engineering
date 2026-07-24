# Final Submission Checklist

## Supervisor ToDo coverage

- [x] Four-model, two-dataset experimental matrix completed.
- [x] Comparable Monolithic, TwoStageGeneric, LocalIntent, and LocalIntent+Repair method chain delivered.
- [x] IU, DI, CH, APC, OFC, and LC exported with numerators and denominators.
- [x] LocalIntent+Repair initial/candidate/final records, trigger/acceptance fields, and transition analysis exported.
- [x] Stage-specific and end-to-end timing records, summary statistics, and timing figures delivered.
- [x] Request-level primary-error taxonomy with method/model/dataset breakdown delivered.
- [x] Paper-ready method, repair, timing, and taxonomy CSV tables delivered in CSV, Markdown, and LaTeX forms.
- [x] Required figure inputs, PDF figures, PNG figures, plotting script, README, source SHA provenance, and reconciliation reports delivered.

## Package completeness

- [x] V5 Full Matrix complete and frozen.
- [x] V5-compatible Monolithic Compatibility Matrix complete and frozen.
- [x] Read-only merge package complete: 1,860 V5 rows + 620 Monolithic rows = 2,480 source rows.
- [x] Upstream merge reconciliation: 0 mismatches.
- [x] Delivery table projections: 0 column/value mismatches.
- [x] Seven figures are present in both PDF and PNG.
- [x] Four paper tables are present in CSV, Markdown, and LaTeX.
- [x] Results Summary for Supervisor completed.
- [x] English Executive Summary completed.
- [x] Narrative claims and limitations reviewed.

## Items to disclose in the paper/supervisor discussion

- [!] The TwoStageGeneric source metric denominator is 619 rather than 620 for one request; this is transparently retained rather than imputed.
- [!] `seed=null` means independent method comparisons are not raw-output paired; repair attribution must use the paired initial-to-final records.
- [!] Timing is sequential local-runtime timing and may vary with warm/cold state and hardware conditions.
- [!] OFC and LC have a ceiling effect in much of the matrix.
- [!] Repair claims should be framed as limited and model/dataset-dependent.

## Submission decision

**Paper experiment package is ready for supervisor review.**

No unresolved issue requires rerunning a model or changing frozen experimental evidence. The disclosure items above are reporting limitations, not blockers to supervisor review.
