# Results Summary for Supervisor

## Experimental setup

The completed evaluation compares four methods under a common V5-compatible runtime, parser, normalizer, checker, scorer, datasets, and model-generation configuration:

- **Monolithic**: one model call per request, without routing or repair.
- **TwoStageGeneric**: frozen generic two-stage decomposition.
- **LocalIntent**: frozen LocalIntent method.
- **LocalIntent+Repair**: LocalIntent with at most one internally triggered repair attempt and an acceptance/fallback policy.

The matrix covers four local models (`qwen2.5:3b`, `gemma2:2b`, `gemma2:9b`, and `gemma3:4b`) and two datasets: `non_persistent` (101 requests per model) and `rule` (54 per model). The four-method comparison therefore contains 620 requests per method (the exported TwoStageGeneric metric denominator is 619 for one scored request; no value has been imputed). The six paper metrics are IU, DI, CH, APC, OFC, and LC. All outputs, per-request records, timing records, repair transitions, error taxonomy records, CSV tables, and PDF/PNG figures are frozen in the final paper delivery package.

## Main findings

The results support a clear distinction between **generic decomposition** and **LocalIntent-specific decomposition**. Monolithic and TwoStageGeneric are not uniformly ordered: their aggregate IU is effectively tied (0.326 in both methods, subject to the 619/620 denominator difference), while TwoStageGeneric improves CH (0.400 to 0.548) but lowers DI (0.471 to 0.454) and APC (0.237 to 0.213). Generic two-stage prompting is therefore a useful comparative baseline, but it does not by itself account for the LocalIntent gains.

LocalIntent is substantially stronger than TwoStageGeneric on the primary semantic measures: IU improves from 0.326 to 0.631, DI from 0.454 to 0.656, CH from 0.548 to 0.750, and APC from 0.213 to 0.435. The difference is particularly visible on the `rule` dataset, where LocalIntent reaches IU 0.796 and CH 0.986, compared with TwoStageGeneric IU 0.259 and CH 0.505. This is evidence that the LocalIntent design - not simply splitting a request into two generic stages - provides useful task-specific structure for routing and action generation. OFC and LC are close to ceiling for most cells, so they are important validity checks but weaker discriminators of method quality.

LocalIntent+Repair provides a smaller, more qualified effect. At the aggregate final-output level, IU rises from 0.631 to 0.634, DI from 0.656 to 0.661, and OFC from 0.987 to 0.997 relative to LocalIntent, while CH and APC are slightly lower and LC remains 1.000. Because the two method runs use `seed=null`, that method-level comparison is not a raw-output paired comparison. The appropriate repair evidence is the paired initial-to-final record within LocalIntent+Repair: IU improves from 388 to 393 successes, DI from 405 to 410, APC from 264 to 267, and OFC from 612 to 618; CH and LC are unchanged. Repair should therefore be described as producing **limited but real, condition-dependent benefit**, not as a large universal improvement across all metrics.

## Repair analysis

Repair was triggered for 107/620 requests (17.3%), so the repair path has adequate observed coverage. Of those triggered requests, 68/107 candidate repairs were accepted (63.6%). The recorded outcomes are 513 not-triggered requests, 61 triggered-but-unchanged requests, 39 rejected candidates that fall back to the initial output, and 7 recorded improved transitions. These figures are not contradictory: accepted candidate repair and recorded `improved` transition use different definitions; acceptance follows the policy guard, while `improved` is the narrower recorded error/metric transition category.

Repair behavior depends strongly on model and dataset. For example, qwen2.5:3b triggers on 50/101 non-persistent requests (49.5%), whereas gemma2:2b and gemma3:4b have no triggered cases on the rule dataset. The paper should consequently show repair results by model and dataset alongside the aggregate rather than imply equal utility everywhere.

## Timing and error analysis

Weighted mean end-to-end latency is 9.663 s for TwoStageGeneric, 10.163 s for LocalIntent, 11.173 s for Monolithic, and 11.957 s for LocalIntent+Repair. The repair-capable method adds about 1.79 s (17.7%) relative to LocalIntent on average. Given that repair is conditional and offers measurable paired gains, this is a plausible cost for the current local, sequential setting; it should not be claimed to be universally acceptable without deployment-specific latency requirements. The timing package also provides stage-level mean, median, p95, min, max, and sample count.

The leading primary errors are `wrong_outcome` and `wrong_parameter`. LocalIntent has fewer aggregate primary errors in these categories than Monolithic and TwoStageGeneric in several cells, while LocalIntent+Repair’s final distribution contains fewer `wrong_parameter` errors but more `wrong_outcome` errors than LocalIntent. This pattern is useful diagnostic evidence, but it does not justify a blanket claim that repair reduces every error type.

## Limitations

- `seed=null` prevents raw-generation pairing across independently run methods; only initial-to-final repair analysis is intrinsically paired.
- Sequential local-model timing includes cold/warm and runtime variability.
- Results are limited to four local models and two evaluated datasets.
- OFC and LC show ceiling effects and should not be overemphasized as comparative evidence.
- One TwoStageGeneric request has a native exported metric denominator of 619 rather than 620; the package reports this transparently and does not fabricate a score.
