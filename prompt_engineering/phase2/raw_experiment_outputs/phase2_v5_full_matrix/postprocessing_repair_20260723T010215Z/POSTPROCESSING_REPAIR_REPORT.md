# V5 Full Matrix Post-processing Repair Report

## Scope and result

Status: **PASS**. This repair performed zero model calls and did not modify the
source request-level JSONL, V5 protocol, Formal Wrapper, prompts, checker,
normalizer, scorer, or Repair policy.

Source: `../final_matrix_aggregation/exports/per_request.jsonl`  
Source SHA-256: `f92cee713d4ee6c934463b922ff267173fe4ee43ab3c63e0a3e2b2404cf1dec9`  
Source rows: 1,860

## Defect repaired

The failed aggregation attempted to sort tuple keys containing both Python
`None` and strings in `final_primary_error`. The source field is intentionally
nullable: `null` means no primary error was assigned. Python cannot order
`None` against a string when tuple prefixes match.

This repair preserves every source JSONL `final_primary_error` value. Only the
new aggregation tables use the explicit stable label `NO_ERROR` for source
`null`; all non-null labels are preserved verbatim.

## Rebuilt outputs

- `error_taxonomy_summary.csv` (120 model × dataset × method × label rows)
- `method_comparison_table.csv`
- `localintent_repair_paired_comparison.csv`
- `repair_analysis_table.csv`
- `timing_analysis.csv`
- four figure-data CSVs and four paper-ready CSVs

## Reconciliation

| Check | Result |
|---|---:|
| Source JSONL rows | 1,860 |
| Method aggregation rows | 24 |
| Taxonomy denominators | 1,860 |
| Repair table rows | 8 |
| Reconciliation mismatches | 0 |

The pre-existing combined Wrapper export reconciliation was also 0 mismatches.
This output is the authoritative repaired aggregation layer; the original
partial `final_matrix_aggregation` directory remains preserved as historical
evidence of the stopped post-processing attempt.
