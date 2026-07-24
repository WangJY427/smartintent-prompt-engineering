# Advisor Requirements for LocalIntent Paper (GPC 2026)

## Overview

The goal is to improve the LocalIntent paper before GPC 2026 submission.

The experiments should provide stronger evidence for:
1. The effectiveness of LocalIntent compared with a generic two-stage baseline.
2. The effectiveness of validation-guided repair.
3. Edge feasibility through timing measurements.
4. Failure analysis through error taxonomy.

The implementation should preserve direct comparability with existing experiments.

---

# General Experimental Constraints

All experiments must use the same:

- datasets
- models
- context files
- Ollama API
- parser
- checker
- scoring scripts

as the current experiments.

Models:

- qwen2.5:3b
- gemma2:2b
- gemma3:4b
- gemma2:9b


Datasets:

- non_persistent
- rule


Metrics:

- IU (Intent Understanding)
- DI (Device Identification)
- CH (Clarification Handling)
- APC (Action Parameter Correctness)
- OFC (Output Format Compliance)
- LC (Language Consistency)


Generation settings must be recorded:

- temperature
- top_p/top_k if used
- seed if used
- model version/tag


---

# Experiment 1: TwoStageGeneric Baseline

## Purpose

Determine whether a generic two-stage prompting approach can explain the improvement achieved by LocalIntent.

This baseline should represent a normal two-stage architecture without LocalIntent-specific advantages.

---

## Architecture

For every external request:

The sender submits only one request.

The Intent Engine internally performs:

Stage 1:
Outcome routing

Stage 2:
Generic schema generation


The second model call must NOT be exposed as another external request.

---

## Stage 1

Input:

- user request
- available local context


Output must be exactly one:

- Command
- Rule
- Clarification
- Rejection


Stage 1 should only perform routing.

It should not include:

- LocalIntent task-horizon guidance
- non-persistent guardrails
- rule-schema semantic mapping
- handcrafted examples


---

## Stage 2

Generate output according to the predicted outcome.

Important restrictions:

TwoStageGeneric should use:

- same context aggregator
- same capability registry
- same stored mappings
- same parser
- same checker
- same scoring pipeline


However, it should NOT use:

- LocalIntent semantic constraints
- LocalIntent rule mapping
- LocalIntent examples
- additional validity guidance
- repair mechanism


The goal is to evaluate generic two-stage prompting.


---

## Required Output

Save:

twostage_generic_outputs.jsonl

Include:

- model
- dataset
- request_id
- request
- stage1_outcome
- stage2_output
- raw_stage1_response
- raw_stage2_response
- scores


Also save:

twostage_generic_metrics.csv


Columns:

method,
model,
dataset,
IU,
DI,
CH,
APC,
OFC,
LC


---

# Experiment 2: LocalIntent+Repair

## Purpose

Evaluate whether one validation-guided repair attempt improves output quality.

---

## Pipeline

For each request:

1. Run existing LocalIntent exactly as before.

2. Run checker.

If checker passes:

- keep original output
- repair_used=false


If checker fails:

- perform exactly one repair attempt.

Repair receives:

- original request
- local context
- invalid output
- checker error


Repair returns:

corrected JSON only.


No second repair attempt.


---

## Evaluation

Compare:

Initial output

vs

Final repaired output


Record:

- initial checker result
- final checker result
- repair usage
- repair success
- initial metrics
- final metrics


Required files:

localintent_repair_outputs.jsonl

localintent_repair_metrics.csv

localintent_repair_comparison_metrics.csv


---

# Experiment 3: Timing Measurement

Measure:

## TwoStageGeneric

- stage1 generation time
- stage2 generation time
- end-to-end response time


## LocalIntent+Repair

- initial LocalIntent generation time
- repair generation time (only when repair happens)
- end-to-end response time


Save:

timing_results.csv


Also record:

hardware information:

- CPU
- GPU
- RAM
- OS
- Ollama version
- model version
- generation settings


---

# Experiment 4: Error Taxonomy

For failed final outputs classify one primary error.

Allowed categories:

- wrong_outcome
- wrong_device_sensor
- wrong_action
- wrong_parameter
- format_error
- missing_clarification
- unnecessary_clarification
- rule_logic_error


Save:

error_taxonomy.csv


---

# Figures Required

Generate figures only from CSV/JSON files.

Do not use screenshots.


Required:

1. Edge feasibility:
   - mean latency
   - median latency
   - 95th percentile latency


2. Baseline comparison:

Monolithic
vs
TwoStageGeneric
vs
LocalIntent


Focus on:

- IU
- APC
- OFC
- LC


Especially rule dataset.


3. Repair comparison:

LocalIntent
vs
LocalIntent+Repair


Metrics:

IU
DI
CH
APC
OFC
LC


4. Error taxonomy:

Failure type counts.


Figures should be:

- paper-ready
- PDF export
- PNG export
- reproducible with scripts
- accompanied by README


---

# Research Direction Constraint

The current implementation already contains a substantial second-stage experiment framework.

The goal is NOT to redesign the entire project.

The current architecture, datasets, evaluation pipeline, parser, checker and scoring framework should be preserved.

Future improvements should mainly focus on:

1. Improving TwoStageGeneric baseline quality while maintaining fairness.
2. Improving Repair effectiveness, especially semantic metrics.
3. Maintaining direct comparability with previous LocalIntent experiments.