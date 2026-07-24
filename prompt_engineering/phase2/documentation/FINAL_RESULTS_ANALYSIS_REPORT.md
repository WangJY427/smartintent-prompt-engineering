# Final Results Analysis Report

## Scope and provenance

This report is a read-only analysis of the frozen V5 Full Matrix plus the completed Monolithic Compatibility Matrix. No model was called and no request-level result was edited. All reported numbers come from the merge-package CSVs listed in `DELIVERY_MANIFEST.json`.

- Models: `qwen2.5:3b`, `gemma2:2b`, `gemma2:9b`, and `gemma3:4b`.
- Datasets: `non_persistent` (101 requests/model) and `rule` (54 requests/model).
- Per four-method comparison: 620 requests/method, except that the exported TwoStageGeneric metric denominator is 619 because one request was excluded by the existing scoring denominator. Its request count is still 620 and this report retains the source denominator without imputation.
- Metrics: IU, DI, CH, APC, OFC, and LC. Rates below are numerator/denominator weighted across model--dataset cells.

## Experimental setup

The comparison chain is: Monolithic (one call, no routing or repair), TwoStageGeneric (frozen V5), LocalIntent (frozen V5), and LocalIntent+Repair (frozen V5 repair policy). All use the V5-compatible parser, normalizer, checker, scorer, datasets, model tags, and generation settings. LocalIntent+Repair allows at most one repair call and records initial, candidate, accepted/rejected, and final results.

## Main findings

| Method | IU | DI | CH | APC | OFC | LC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Monolithic (n=620) | 0.326 | 0.471 | 0.400 | 0.237 | 0.998 | 0.998 |
| TwoStageGeneric (n=619 for metric rates) | 0.326 | 0.454 | 0.548 | 0.213 | 0.981 | 0.989 |
| LocalIntent (n=620) | 0.631 | 0.656 | 0.750 | 0.435 | 0.987 | 1.000 |
| LocalIntent+Repair final (n=620) | 0.634 | 0.661 | 0.740 | 0.431 | 0.997 | 1.000 |

### Monolithic versus TwoStageGeneric

TwoStageGeneric is not uniformly stronger than the compatible Monolithic baseline: its aggregate IU is effectively tied (202 successes in each method, subject to the 619/620 denominator difference), while CH rises from 0.400 to 0.548. DI declines from 0.471 to 0.454 and APC from 0.237 to 0.213. This supports treating TwoStageGeneric as a meaningful explanatory comparative baseline rather than as the strongest method in the matrix.

### TwoStageGeneric versus LocalIntent

LocalIntent is the clear improvement over generic two-stage prompting: IU rises from 0.326 to 0.631, DI from 0.454 to 0.656, CH from 0.548 to 0.750, and APC from 0.213 to 0.435. The contrast is especially pronounced on `rule`: LocalIntent achieves IU 0.796 and CH 0.986, versus TwoStageGeneric IU 0.259 and CH 0.505. OFC and LC are near ceiling for most conditions and should not be used as the principal discriminative evidence.

### LocalIntent versus LocalIntent+Repair

The final LocalIntent+Repair output has small aggregate gains in IU (+0.003, 391 to 393 successes), DI (+0.005, 407 to 410), and OFC (+0.010, 612 to 618). CH (-0.010) and APC (-0.005) are slightly lower in the independently sampled method-level comparison, while LC remains 1.000. The directly paired initial-to-final analysis inside LocalIntent+Repair is the correct evidence for the repair mechanism: IU increases 388 to 393 (+0.008), DI 405 to 410 (+0.008), APC 264 to 267 (+0.005), OFC 612 to 618 (+0.010); CH and LC are unchanged. Thus repair provides limited but observable final-output gains, not a large across-the-board semantic uplift.

## Repair behavior and model dependence

- Repairs were triggered for 107/620 requests (17.3%), satisfying the requirement that repair is observable rather than a vanishingly rare path.
- 68/107 triggered candidates were accepted (`repair_succeeded=1`), a 63.6% accepted-candidate rate.
- Outcome categories: 513 not triggered, 61 triggered/unchanged, 39 rejected with fallback to initial, and 7 triggered/improved. The accepted-candidate count and the narrower `improved` category are intentionally different: acceptance is a checker/minimal-change policy decision, whereas `improved` is the recorded outcome transition.
- Trigger rates are model- and dataset-dependent. The highest observed rate is qwen2.5:3b on `non_persistent` (50/101, 49.5%); gemma2:2b and gemma2:9b each trigger 21/101 (20.8%) on that dataset. On `rule`, only qwen2.5:3b (11/54) and gemma2:9b (1/54) trigger repairs. No repair is triggered for gemma2:2b or gemma3:4b on `rule`.

The repair policy therefore produces useful paired evidence, but its benefit is heterogeneous and should be reported by model and dataset rather than generalized as a uniform gain.

## Timing and cost

Weighted mean end-to-end latency is 9.663 s for TwoStageGeneric, 10.163 s for LocalIntent, 11.173 s for Monolithic, and 11.957 s for LocalIntent+Repair. The repair-capable method is about 1.79 s slower than LocalIntent on average (17.7%), reflecting the conditional repair path. Timing is model-dependent: cell-level p95 end-to-end latency ranges from 5.733 s to 21.233 s for TwoStageGeneric, 6.261 s to 24.250 s for LocalIntent, 6.141 s to 43.828 s for LocalIntent+Repair, and 6.199 s to 35.386 s for Monolithic. Timing figures present mean, median, p95, min, max, and sample count in the source table; conclusions should not conflate cold/warm environmental variance with method effect.

## Error analysis

Across all model--dataset cells, the most frequent primary errors are `wrong_outcome` and `wrong_parameter`. Monolithic records 273 `wrong_outcome` and 189 `wrong_parameter` errors; TwoStageGeneric records 199 and 232 respectively; LocalIntent records 150 and 152; LocalIntent+Repair final records 193 and 122. Repair reduces final `wrong_parameter` counts relative to LocalIntent in this aggregate view (152 to 122), but `wrong_outcome` increases (150 to 193), reinforcing the need to inspect error transitions rather than claim a universal repair improvement. The taxonomy plot and table retain model/dataset/method strata for this analysis.

## Limitations

1. `seed=null` means independent method runs are not paired at the raw-generation level; only the initial-to-final repair analysis is intrinsically paired.
2. The source scoring denominator for one TwoStageGeneric request is 619 rather than 620. Rates are reported exactly as exported; no missing result is fabricated.
3. OFC and LC are frequently near ceiling and have limited power to distinguish methods in this matrix.
4. All timing is sequential execution on the recorded hardware and includes live-runtime variability; it is a practical latency measurement, not a hardware-independent benchmark.
5. The matrix establishes results for the four specified local models and two datasets; it does not establish generalization to other models, datasets, or deployment architectures.

## Reproducibility

Use the copied plotting script in `scripts/generate_paper_delivery.py` with a new output directory. The script reads only the CSVs named in the delivery manifest and generates the PDF/PNG figures and CSV/LaTeX/Markdown tables.
