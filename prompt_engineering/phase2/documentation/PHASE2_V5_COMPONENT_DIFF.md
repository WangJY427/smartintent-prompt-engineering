# Phase2 V5 Component Diff

## V5 versus V3

| Component | V3 | V5 | Change status |
| --- | --- | --- | --- |
| TwoStageGeneric Stage 1/2 | V3 exact | V3 exact | unchanged |
| LocalIntent v23 | V3 exact | V3 exact | unchanged |
| Shared checker/parser/scorer | V3 shared | V3 shared | unchanged |
| Repair prompt | V3 structured diagnostics/minimal edit | V4 normalized anchor + diagnostic-specific guidance | changed |
| Repair final selection | always adopts repair result after a trigger | accepts only checker- and guard-approved candidate; otherwise fallback initial | changed |
| Max repair calls | one | one | unchanged |

## V5 versus V4

| Component | V4 | V5 | Change status |
| --- | --- | --- | --- |
| LocalIntent v23 | V3 exact base | same | unchanged |
| Shared checker | V3 shared base | same | unchanged |
| Repair policy/prompt | V4 bundle | same | unchanged |
| TwoStageGeneric Stage 1 | V4 decision-order/affordance prompt | V3 exact Stage 1 | changed |
| TwoStageGeneric Stage 2 | V3 base prompts | V3 exact prompts | unchanged |

## Design rationale and boundary

Historical live evidence suggests V3's TwoStageGeneric retains higher IU, DI,
and APC than V4's modified TwoStageGeneric, while V4's paired Repair policy
shows larger six-metric improvements than V3's Repair. This motivates V5 but
does not validate it: both observations came from post-hoc historical runs
with `seed=null`. V5 must therefore be reported as a newly registered protocol
and evaluated in a new, isolated output root.

No V2 frozen source, tag, prompt, protocol, or formal artifact is a V5 input
to be overwritten. V2 remains the frozen historical baseline.
