import argparse
import csv
import json
import platform
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from experiment_utils import (
    action_parameter_correct,
    canonicalize_output,
    detect_language,
    extract_json_payload,
    is_rule_output,
    load_prompt,
    language_consistency_correct,
    generation_platform_context,
    normalize_intent_result,
    normalization_diagnostic_details,
    output_format_valid,
    output_mode_correct,
    parameters_match,
    result_device_action_set,
    result_device_set,
    routing_platform_context,
    rule_intent_understanding_correct,
)

ROOT = Path(__file__).resolve().parent
DEFAULT_DATASET = ROOT / "dataset" / "dataset_new_aligned.jsonl"
DEFAULT_OUTPUT_DIR = ROOT / "experiment_outputs"
PROTOCOL_ID = "stage_aware_compact_context_v2"
DEFAULT_NUM_CTX = 4096
GENERATION_SETTINGS = {
    "num_ctx": DEFAULT_NUM_CTX,
    "temperature": None,
    "top_p": None,
    "top_k": None,
    "seed": None,
}
V9_FUTURE_CUES = [
    "whenever",
    "every time",
    "in the future",
    "from now on",
    "automatically",
    "next time",
    "never let",
    "don't let this happen again",
    "don't ever let",
    "if it gets like this again",
    "if it is this bad again",
    "just handle it for me next time",
    "just handle it for me when this happens again",
    "keep it quiet in the future",
    "keep the house sealed if it's like this",
    "do something about it whenever",
    "从今以后",
    "以后",
    "每次",
    "一直",
]

V21_STRONG_RULE_CUES = V9_FUTURE_CUES + [
    "close things up when it's this noisy",
    "close things up when it is this noisy",
    "if it's this dry",
    "if it is this dry",
    "if it's ever this dirty again",
    "if it is ever this dirty again",
    "if the air out there is this foul",
    "if it's this loud",
    "if it is this loud",
    "whenever it's this loud",
    "whenever it is this loud",
    "whenever it feels like a desert",
    "whenever it's this uncomfortable",
    "whenever it is this uncomfortable",
    "don't let me be bothered like this anymore",
    "don't let this filth into my home ever again",
    "don't let me feel this faint ever again",
    "just handle the moisture for me",
    "just make sure i never feel this suffocated again",
    "make sure the air is always clean",
    "cover the windows",
    "keep the windows tight",
    "shut the curtains and the windows",
    "whenever the air isn't fresh",
    "whenever the air is not fresh",
    "fix it whenever it's this cold",
    "fix it whenever it is this cold",
]


def load_dataset_records(dataset_path, limit):
    records = []
    with dataset_path.open("r", encoding="utf-8") as dataset_file:
        for line in dataset_file:
            if line.strip():
                records.append(json.loads(line))
    if limit is not None:
        records = records[:limit]
    return records


def experiment_dataset_name(dataset_path):
    return "rule" if "rule" in dataset_path.stem.lower() else "non_persistent"


def compact_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def build_model_input(record, context_kind="generation", outcome=None):
    if context_kind == "routing":
        context = routing_platform_context(
            record["input"]["current_state"],
            record["input"]["timestamp"],
        )
    elif context_kind == "generation":
        context = generation_platform_context(
            record["input"]["current_state"],
            record["input"]["timestamp"],
            outcome,
        )
    else:
        raise ValueError(f"Unknown context kind: {context_kind}")
    return {
        "userInstruction": record["input"]["userInstruction"],
        **context,
    }


def build_prompt(prompt_text, record, context_kind="generation", outcome=None):
    model_input = build_model_input(record, context_kind, outcome)
    return (
        prompt_text
        + "\n\nReturn only valid JSON. Do not include explanations, comments, markdown, or code fences."
        + f"\n\nInput:\n{compact_json(model_input)}"
    )


def build_twostage_stage1_prompt(prompt_text, record):
    local_context = routing_platform_context(
        record["input"]["current_state"],
        record["input"]["timestamp"],
    )
    return (
        prompt_text
        + f"\n\nUser request: {record['input']['userInstruction']}"
        + f"\nLocal context:\n{compact_json(local_context)}"
        + "\nOutput:"
    )


def parse_twostage_stage1_outcome(raw_response):
    allowed_outcomes = {"command", "rule", "clarification", "rejection"}
    outcome = raw_response.strip().lower()
    if outcome in allowed_outcomes:
        return outcome, True, ""
    return "clarification", False, (
        "invalid_stage1_outcome: expected exactly one of Command, Rule, "
        f"Clarification, Rejection; received {raw_response!r}"
    )


def call_ollama(model, prompt, ollama_url, timeout):
    request_payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": -1,
    }
    explicit_options = {
        key: value for key, value in GENERATION_SETTINGS.items() if value is not None
    }
    if explicit_options:
        request_payload["options"] = explicit_options
    payload = json.dumps(request_payload).encode("utf-8")
    request = urllib.request.Request(
        ollama_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.time()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    latency = time.time() - started
    metadata = {
        "prompt_characters": len(prompt),
        "prompt_eval_count": body.get("prompt_eval_count"),
        "eval_count": body.get("eval_count"),
        "done_reason": body.get("done_reason"),
        "num_ctx": GENERATION_SETTINGS["num_ctx"],
        "elapsed_time_sec": latency,
    }
    return body.get("response", ""), latency, metadata


def command_output(command):
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    output = (completed.stdout or completed.stderr).strip()
    return output or "unavailable"


def write_hardware_info(output_dir, model):
    hardware = command_output(
        ["system_profiler", "SPHardwareDataType", "SPDisplaysDataType", "-detailLevel", "mini"]
    )
    ollama_version = command_output(["ollama", "--version"])
    ollama_processes = command_output(["ollama", "ps"])
    ollama_models = command_output(["ollama", "list"])
    settings = [
        f"{key}: {value if value is not None else 'not explicitly set (Ollama/model default)'}"
        for key, value in GENERATION_SETTINGS.items()
    ]
    content = "\n".join([
        f"OS: {platform.platform()}",
        f"Protocol: {PROTOCOL_ID}",
        f"Model version/tag: {model}",
        f"Ollama version: {ollama_version}",
        "Generation settings:",
        *[f"- {line}" for line in settings],
        "Runtime processor allocation (ollama ps):",
        ollama_processes,
        "Installed model inventory and IDs (ollama list):",
        ollama_models,
        "Hardware:",
        hardware,
        "",
    ])
    (output_dir / "hardware_info.txt").write_text(content, encoding="utf-8")


def heuristic_v9_gate_mode(user_instruction):
    lowered = user_instruction.lower()
    return "rule" if any(cue in lowered for cue in V9_FUTURE_CUES) else "ordinary"


def heuristic_v21_gate_mode(user_instruction):
    lowered = user_instruction.lower()
    return "rule" if any(cue in lowered for cue in V21_STRONG_RULE_CUES) else "ordinary"


def route_staged_prediction(
    record,
    model,
    ollama_url,
    timeout,
    gate_prompt_name,
    ordinary_prompt_name,
    rule_prompt_name,
    heuristic_gate_fn,
    override_ordinary_with_heuristic=False,
):
    gate_prompt_text = load_prompt(gate_prompt_name)
    ordinary_prompt_text = load_prompt(ordinary_prompt_name)
    rule_prompt_text = load_prompt(rule_prompt_name)

    total_latency = 0.0
    gate_raw_response = ""
    final_raw_response = ""

    gate_prompt = build_prompt(gate_prompt_text, record, context_kind="routing")
    gate_raw_response, gate_latency, gate_call = call_ollama(
        model, gate_prompt, ollama_url, timeout
    )
    gate_call["stage"] = "routing"
    total_latency += gate_latency

    try:
        gate_payload = extract_json_payload(gate_raw_response)
        route_mode = str(gate_payload.get("mode", "")).strip().lower()
    except (ValueError, json.JSONDecodeError, TypeError, AttributeError):
        route_mode = ""

    heuristic_mode = heuristic_gate_fn(record["input"]["userInstruction"])

    if route_mode not in {"ordinary", "rule"}:
        route_mode = heuristic_mode
    elif override_ordinary_with_heuristic and route_mode == "ordinary" and heuristic_mode == "rule":
        route_mode = "rule"

    chosen_prompt = rule_prompt_text if route_mode == "rule" else ordinary_prompt_text
    final_prompt = build_prompt(chosen_prompt, record, outcome=route_mode)
    final_raw_response, final_latency, final_call = call_ollama(
        model, final_prompt, ollama_url, timeout
    )
    final_call["stage"] = "generation"
    total_latency += final_latency
    final_payload = extract_json_payload(final_raw_response)

    return {
        "route_mode": route_mode,
        "gate_raw_response": gate_raw_response,
        "final_raw_response": final_raw_response,
        "final_payload": final_payload,
        "latency_seconds": total_latency,
        "ollama_calls": [gate_call, final_call],
    }


def route_v9_prediction(record, model, ollama_url, timeout):
    return route_staged_prediction(
        record=record,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        gate_prompt_name="improved_v9_gate",
        ordinary_prompt_name="improved_v9_ordinary",
        rule_prompt_name="improved_v9_rule",
        heuristic_gate_fn=heuristic_v9_gate_mode,
    )


def route_v20_prediction(record, model, ollama_url, timeout):
    return route_staged_prediction(
        record=record,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        gate_prompt_name="improved_v20_gate",
        ordinary_prompt_name="improved_v20_ordinary",
        rule_prompt_name="improved_v20_rule",
        heuristic_gate_fn=heuristic_v9_gate_mode,
    )


def route_v21_prediction(record, model, ollama_url, timeout):
    return route_staged_prediction(
        record=record,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        gate_prompt_name="improved_v21_gate",
        ordinary_prompt_name="improved_v20_ordinary",
        rule_prompt_name="improved_v20_rule",
        heuristic_gate_fn=heuristic_v21_gate_mode,
        override_ordinary_with_heuristic=True,
    )


def route_v22_prediction(record, model, ollama_url, timeout):
    return route_staged_prediction(
        record=record,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        gate_prompt_name="improved_v20_gate",
        ordinary_prompt_name="improved_v20_ordinary",
        rule_prompt_name="improved_v22_rule",
        heuristic_gate_fn=heuristic_v9_gate_mode,
    )


def route_v23_prediction(record, model, ollama_url, timeout):
    return route_staged_prediction(
        record=record,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        gate_prompt_name="improved_v23_gate",
        ordinary_prompt_name="improved_v20_ordinary",
        rule_prompt_name="improved_v23_rule",
        heuristic_gate_fn=heuristic_v9_gate_mode,
    )


def build_repair_prompt(
    prompt_text,
    record,
    raw_response,
    checker_messages,
    route_mode=None,
):
    return (
        prompt_text
        .replace("{REQUEST}", record["input"]["userInstruction"])
        .replace(
            "{CONTEXT}",
            compact_json(build_model_input(record, outcome=route_mode)),
        )
        .replace("{INVALID_OUTPUT}", raw_response)
        .replace("{CHECKER_ERROR}", "\n".join(f"- {message}" for message in checker_messages))
    )


def validate_model_output(raw_response, current_state):
    """Run the shared first-phase parser, normalizer, and automatic checker."""
    try:
        payload = extract_json_payload(raw_response)
    except (ValueError, json.JSONDecodeError, TypeError, AttributeError):
        diagnostic = {
            "code": "json_parse_failed",
            "path": "$",
            "message": "The response is not valid JSON. Return exactly one valid JSON object with no surrounding text.",
        }
        return {
            "raw_payload": None,
            "output": None,
            "parse_success": False,
            "checker_passed": False,
            "checker_errors": ["json_parse_failed"],
            "checker_diagnostics": [diagnostic],
            "checker_messages": [diagnostic["message"]],
        }

    checker_diagnostics = normalization_diagnostic_details(payload, current_state)
    checker_errors = sorted({item["code"] for item in checker_diagnostics})
    try:
        payload_copy = json.loads(json.dumps(payload, ensure_ascii=False))
        output = canonicalize_output(normalize_intent_result(payload_copy, current_state))
    except (TypeError, ValueError, AttributeError, KeyError) as exc:
        code = f"normalization_failed:{type(exc).__name__}"
        checker_errors.append(code)
        checker_diagnostics.append({
            "code": code,
            "path": "$",
            "message": f"The output could not be normalized because of {type(exc).__name__}; follow the shared output schema exactly.",
        })
        output = None

    if output is not None and not output_format_valid(output):
        checker_errors.append("output_format_invalid")
        checker_diagnostics.append({
            "code": "output_format_invalid",
            "path": "$",
            "message": "The normalized output still violates the shared backend output schema. Follow the output_schemas in local context exactly.",
        })

    checker_errors = sorted(set(checker_errors))
    checker_diagnostics = sorted(
        checker_diagnostics,
        key=lambda item: (item["code"], item.get("path", ""), item["message"]),
    )
    return {
        "raw_payload": payload,
        "output": output,
        "parse_success": True,
        "checker_passed": output is not None and not checker_errors,
        "checker_errors": checker_errors,
        "checker_diagnostics": checker_diagnostics,
        "checker_messages": [item["message"] for item in checker_diagnostics],
    }


def route_localintent_repair_prediction(record, model, ollama_url, timeout):
    """Run v23, then make one repair call only when its existing pipeline fails."""
    end_to_end_started = time.time()
    gate_prompt = build_prompt(
        load_prompt("improved_v23_gate"),
        record,
        context_kind="routing",
    )
    gate_raw_response, gate_latency, gate_call = call_ollama(
        model, gate_prompt, ollama_url, timeout
    )
    gate_call["stage"] = "routing"

    try:
        gate_payload = extract_json_payload(gate_raw_response)
        route_mode = str(gate_payload.get("mode", "")).strip().lower()
    except (ValueError, json.JSONDecodeError, TypeError, AttributeError):
        route_mode = ""
    if route_mode not in {"ordinary", "rule"}:
        route_mode = heuristic_v9_gate_mode(record["input"]["userInstruction"])

    localintent_prompt_name = "improved_v23_rule" if route_mode == "rule" else "improved_v20_ordinary"
    localintent_prompt = build_prompt(
        load_prompt(localintent_prompt_name),
        record,
        outcome=route_mode,
    )
    raw_localintent_response, localintent_generation_latency, initial_call = call_ollama(
        model, localintent_prompt, ollama_url, timeout
    )
    initial_call["stage"] = "initial_generation"
    current_state = record["input"]["current_state"]
    initial_check = validate_model_output(
        raw_localintent_response, current_state
    )

    repair_triggered = not initial_check["checker_passed"]
    raw_repair_response = ""
    repair_latency = 0.0
    repair_check = None
    final_check = initial_check
    ollama_calls = [gate_call, initial_call]
    if repair_triggered:
        repair_prompt = build_repair_prompt(
            load_prompt("localintent_repair"),
            record,
            raw_localintent_response,
            initial_check["checker_messages"],
            route_mode=route_mode,
        )
        raw_repair_response, repair_latency, repair_call = call_ollama(
            model, repair_prompt, ollama_url, timeout
        )
        repair_call["stage"] = "repair"
        ollama_calls.append(repair_call)
        repair_check = validate_model_output(
            raw_repair_response, current_state
        )
        final_check = repair_check

    localintent_latency = gate_latency + localintent_generation_latency
    return {
        "route_mode": route_mode,
        "gate_raw_response": gate_raw_response,
        "raw_localintent_response": raw_localintent_response,
        "initial_output": initial_check["output"],
        "initial_parse_success": initial_check["parse_success"],
        "checker_passed_initially": initial_check["checker_passed"],
        "initial_validation_failures": initial_check["checker_errors"],
        "initial_checker_diagnostics": initial_check["checker_diagnostics"],
        "initial_checker_messages": initial_check["checker_messages"],
        "repair_triggered": repair_triggered,
        "raw_repair_response": raw_repair_response,
        "repair_output": None if repair_check is None else repair_check["output"],
        "final_output": final_check["output"],
        "final_parse_success": final_check["parse_success"],
        "checker_passed_finally": final_check["checker_passed"],
        "final_validation_failures": final_check["checker_errors"],
        "final_checker_diagnostics": final_check["checker_diagnostics"],
        "final_checker_messages": final_check["checker_messages"],
        "repair_succeeded": repair_triggered and final_check["checker_passed"],
        "latency_seconds": localintent_latency + repair_latency,
        "localintent_latency_seconds": localintent_latency,
        "repair_latency_seconds": repair_latency,
        "end_to_end_latency_seconds": time.time() - end_to_end_started,
        "ollama_calls": ollama_calls,
    }


def route_v24_prediction(record, model, ollama_url, timeout):
    return route_staged_prediction(
        record=record,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        gate_prompt_name="improved_v23_gate",
        ordinary_prompt_name="improved_v20_ordinary",
        rule_prompt_name="improved_v24_rule",
        heuristic_gate_fn=heuristic_v9_gate_mode,
    )


def route_ki1_only_prediction(record, model, ollama_url, timeout):
    return route_staged_prediction(
        record=record,
        model=model,
        ollama_url=ollama_url,
        timeout=timeout,
        gate_prompt_name="improved_ki1_only_gate",
        ordinary_prompt_name="improved_ki1_only_ordinary",
        rule_prompt_name="improved_ki1_only_rule",
        heuristic_gate_fn=heuristic_v9_gate_mode,
    )


def route_twostage_generic_prediction(record, model, ollama_url, timeout):
    stage1_prompt_text = load_prompt("twostage_generic_stage1")
    stage2_prompt_names = {
        "command": "twostage_generic_stage2_command",
        "rule": "twostage_generic_stage2_rule",
        "clarification": "twostage_generic_stage2_clarification",
        "rejection": "twostage_generic_stage2_rejection",
    }

    stage1_prompt = build_twostage_stage1_prompt(stage1_prompt_text, record)
    stage1_raw_response, stage1_latency, stage1_call = call_ollama(
        model, stage1_prompt, ollama_url, timeout
    )
    stage1_call["stage"] = "stage1"
    stage1_outcome, stage1_response_valid, stage1_error = parse_twostage_stage1_outcome(
        stage1_raw_response
    )

    stage2_prompt_text = load_prompt(stage2_prompt_names[stage1_outcome])
    stage2_prompt = build_prompt(stage2_prompt_text, record, outcome=stage1_outcome)
    stage2_raw_response, stage2_latency, stage2_call = call_ollama(
        model, stage2_prompt, ollama_url, timeout
    )
    stage2_call["stage"] = "stage2"
    stage2_check = validate_model_output(
        stage2_raw_response,
        record["input"]["current_state"],
    )

    return {
        "route_mode": stage1_outcome,
        "stage1_outcome": stage1_outcome,
        "stage1_response_valid": stage1_response_valid,
        "stage1_error": stage1_error,
        "gate_raw_response": stage1_raw_response,
        "final_raw_response": stage2_raw_response,
        "final_payload": stage2_check["output"],
        "stage2_parse_success": stage2_check["parse_success"],
        "checker_passed": stage2_check["checker_passed"],
        "checker_errors": stage2_check["checker_errors"],
        "checker_diagnostics": stage2_check["checker_diagnostics"],
        "checker_messages": stage2_check["checker_messages"],
        "latency_seconds": stage1_latency + stage2_latency,
        "stage1_latency_seconds": stage1_latency,
        "stage2_latency_seconds": stage2_latency,
        "ollama_calls": [stage1_call, stage2_call],
    }


def evaluate_predictions(predictions):
    summary = {
        "samples": len(predictions),
        "json_parse_success": 0,
        "schema_valid": 0,
        "needs_clarification_correct": 0,
        "exact_match": 0,
        "result_match": 0,
        "message_nonempty": 0,
        "latency_seconds_mean": None,
        "latency_seconds_median": None,
        "errors": 0,
        "paper_metrics": {
            "IU": 0,
            "DI": 0,
            "CH": 0,
            "APC": 0,
            "OFC": 0,
            "LC": 0,
        },
    }

    latencies = []
    for item in predictions:
        if item["error"]:
            summary["errors"] += 1
            continue

        latencies.append(item["latency_seconds"])

        if item["parsed_success"]:
            summary["json_parse_success"] += 1
        if item["schema_valid"]:
            summary["schema_valid"] += 1
        if item["needs_clarification_correct"]:
            summary["needs_clarification_correct"] += 1
        if item["exact_match"]:
            summary["exact_match"] += 1
        if item["result_match"]:
            summary["result_match"] += 1
        if not is_rule_output(item["prediction"]) and item["prediction"]["message"]:
            summary["message_nonempty"] += 1
        if item.get("iu_correct"):
            summary["paper_metrics"]["IU"] += 1
        if item.get("di_correct"):
            summary["paper_metrics"]["DI"] += 1
        if item.get("ch_correct"):
            summary["paper_metrics"]["CH"] += 1
        if item.get("apc_correct"):
            summary["paper_metrics"]["APC"] += 1
        if item.get("ofc_correct"):
            summary["paper_metrics"]["OFC"] += 1
        if item.get("lc_correct"):
            summary["paper_metrics"]["LC"] += 1

    if latencies:
        summary["latency_seconds_mean"] = round(sum(latencies) / len(latencies), 3)
        summary["latency_seconds_median"] = round(statistics.median(latencies), 3)

    for key in [
        "json_parse_success",
        "schema_valid",
        "needs_clarification_correct",
        "exact_match",
        "result_match",
        "message_nonempty",
    ]:
        summary[f"{key}_rate"] = round(summary[key] / summary["samples"], 4) if summary["samples"] else 0.0

    for key, value in list(summary["paper_metrics"].items()):
        summary["paper_metrics"][key] = {
            "count": value,
            "rate": round(value / summary["samples"], 4) if summary["samples"] else 0.0,
        }

    return summary


def prediction_paths(output_dir, prompt_name):
    paths = {
        "json": output_dir / f"{prompt_name}_predictions.json",
        "jsonl": output_dir / f"{prompt_name}_predictions.jsonl",
        "summary": output_dir / f"{prompt_name}_summary.json",
    }
    if prompt_name in {"twostage_generic", "localintent_repair"}:
        paths["outputs_jsonl"] = output_dir / f"{prompt_name}_outputs.jsonl"
        paths["metrics_csv"] = output_dir / f"{prompt_name}_metrics.csv"
        paths["timing_csv"] = output_dir / "timing_results.csv"
    if prompt_name == "improved_v23":
        paths["timing_csv"] = output_dir / "timing_results.csv"
    if prompt_name == "localintent_repair":
        paths["comparison_metrics_csv"] = output_dir / "localintent_repair_comparison_metrics.csv"
    if prompt_name in {"improved_v23", "twostage_generic", "localintent_repair"}:
        paths["taxonomy_csv"] = output_dir / "error_taxonomy.csv"
        paths["ollama_calls_csv"] = output_dir / "ollama_calls.csv"
        paths["diagnostic_records_csv"] = output_dir / "diagnostic_records.csv"
        paths["diagnostic_metrics_csv"] = output_dir / "diagnostic_metrics.csv"
    return paths


def load_existing_predictions(jsonl_path):
    if not jsonl_path.exists():
        return []

    predictions = []
    with jsonl_path.open("r", encoding="utf-8") as jsonl_file:
        for line in jsonl_file:
            if not line.strip():
                continue
            predictions.append(json.loads(line))
    predictions.sort(key=lambda item: item["index"])
    return predictions


def write_outputs(output_dir, prompt_name, predictions):
    paths = prediction_paths(output_dir, prompt_name)
    summary = evaluate_predictions(predictions)
    paths["json"].write_text(json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf-8")
    paths["summary"].write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if prompt_name == "twostage_generic":
        write_twostage_generic_exports(paths, predictions)
    elif prompt_name == "localintent_repair":
        write_localintent_repair_exports(paths, predictions)
    method_names = {
        "improved_v23": "LocalIntent",
        "twostage_generic": "TwoStageGeneric",
        "localintent_repair": "LocalIntent+Repair",
    }
    if prompt_name in method_names:
        write_error_taxonomy(paths["taxonomy_csv"], method_names[prompt_name], predictions)
        write_ollama_calls(paths["ollama_calls_csv"], method_names[prompt_name], predictions)
        write_diagnostic_exports(
            paths["diagnostic_records_csv"],
            paths["diagnostic_metrics_csv"],
            method_names[prompt_name],
            predictions,
        )
    if prompt_name == "improved_v23":
        write_timing_results(paths["timing_csv"], "LocalIntent", predictions)
    return summary


def twostage_scores(prediction_record):
    """Keep the six paper metrics beside each raw two-stage output."""
    if prediction_record.get("error"):
        return {key: 0 for key in ["IU", "DI", "CH", "APC", "OFC", "LC"]}
    return {
        "IU": int(bool(prediction_record.get("iu_correct"))),
        "DI": int(bool(prediction_record.get("di_correct"))),
        "CH": int(bool(prediction_record.get("ch_correct"))),
        "APC": int(bool(prediction_record.get("apc_correct"))),
        "OFC": int(bool(prediction_record.get("ofc_correct"))),
        "LC": int(bool(prediction_record.get("lc_correct"))),
    }


def compute_paper_scores(prediction, reference, user_instruction):
    if prediction is None:
        return {key: 0 for key in ["IU", "DI", "CH", "APC", "OFC", "LC"]}

    canonical_prediction = canonicalize_output(prediction)
    canonical_reference = canonicalize_output(reference)
    if is_rule_output(canonical_reference):
        iu = rule_intent_understanding_correct(canonical_prediction, canonical_reference)
        ch = output_mode_correct(canonical_prediction, canonical_reference)
    else:
        iu = result_device_action_set(canonical_prediction) == result_device_action_set(canonical_reference)
        ch = (
            canonical_prediction.get("needsClarification")
            == canonical_reference.get("needsClarification")
        )

    return {
        "IU": int(iu),
        "DI": int(result_device_set(canonical_prediction) == result_device_set(canonical_reference)),
        "CH": int(ch),
        "APC": int(action_parameter_correct(canonical_prediction, canonical_reference)),
        "OFC": int(output_format_valid(canonical_prediction)),
        "LC": int(language_consistency_correct(canonical_prediction, detect_language(user_instruction))),
    }


def classify_primary_error(prediction_record):
    """Assign one mentor-defined root cause to a failed final output."""
    scores = twostage_scores(prediction_record)
    if all(scores[key] == 1 for key in METRIC_NAMES):
        return None
    if (
        prediction_record.get("error")
        or not prediction_record.get("parsed_success")
        or not scores["OFC"]
    ):
        return "format_error"

    prediction = prediction_record["prediction"]
    reference = prediction_record["reference"]
    prediction_is_rule = is_rule_output(prediction)
    reference_is_rule = is_rule_output(reference)
    if prediction_is_rule != reference_is_rule:
        return "wrong_outcome"

    if not reference_is_rule:
        prediction_clarifies = bool(prediction.get("needsClarification"))
        reference_clarifies = bool(reference.get("needsClarification"))
        if reference_clarifies and not prediction_clarifies:
            return "missing_clarification"
        if prediction_clarifies and not reference_clarifies:
            return "unnecessary_clarification"
        if result_device_set(prediction) != result_device_set(reference):
            return "wrong_device_sensor"
        if result_device_action_set(prediction) != result_device_action_set(reference):
            return "wrong_action"
        if not action_parameter_correct(prediction, reference):
            return "wrong_parameter"
        return "format_error" if not scores["LC"] else "wrong_action"

    prediction_rule = prediction["rule"]
    reference_rule = reference["rule"]
    prediction_trigger = prediction_rule.get("trigger", {})
    reference_trigger = reference_rule.get("trigger", {})
    prediction_action = prediction_rule.get("action", {})
    reference_action = reference_rule.get("action", {})
    if (
        prediction_trigger.get("sensor") != reference_trigger.get("sensor")
        or prediction_action.get("deviceId") != reference_action.get("deviceId")
    ):
        return "wrong_device_sensor"
    if prediction_action.get("action") != reference_action.get("action"):
        return "wrong_action"
    if not parameters_match(
        prediction_action.get("parameters", {}),
        reference_action.get("parameters", {}),
    ):
        return "wrong_parameter"
    if prediction_trigger != reference_trigger:
        return "rule_logic_error"
    return "format_error" if not scores["LC"] else "rule_logic_error"


def classify_failure_stage(prediction_record, primary_error):
    if primary_error is None:
        return None
    if prediction_record.get("repair_triggered"):
        if not prediction_record.get("checker_passed_finally"):
            return "repair_checker"
        return "final_scoring"
    if (
        prediction_record.get("error")
        or not prediction_record.get("parsed_success")
        or not prediction_record.get("schema_valid")
    ):
        return "initial_checker"
    return "final_scoring"


def write_error_taxonomy(path, method, predictions):
    fieldnames = ["method", "model", "dataset", "request_id", "primary_error"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in predictions:
            primary_error = item.get("primary_error") or classify_primary_error(item)
            if primary_error is None:
                continue
            writer.writerow({
                "method": method,
                "model": item["model"],
                "dataset": item["dataset"],
                "request_id": item["request_id"],
                "primary_error": primary_error,
            })


METRIC_NAMES = ["IU", "DI", "CH", "APC", "OFC", "LC"]


def expected_outcome(output):
    if is_rule_output(output):
        return "rule"
    if output.get("needsClarification"):
        return "clarification"
    if output.get("result"):
        return "command"
    return "rejection"


def predicted_outcome(output):
    return expected_outcome(output)


def write_ollama_calls(path, method, predictions):
    fieldnames = [
        "protocol", "method", "model", "dataset", "request_id", "stage",
        "prompt_characters", "prompt_eval_count", "eval_count", "done_reason",
        "num_ctx", "elapsed_time_sec",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in predictions:
            for call in item.get("ollama_calls", []):
                writer.writerow({
                    "protocol": item.get("protocol", PROTOCOL_ID),
                    "method": method,
                    "model": item["model"],
                    "dataset": item["dataset"],
                    "request_id": item["request_id"],
                    **{key: call.get(key) for key in fieldnames[5:]},
                })


def write_diagnostic_exports(records_path, metrics_path, method, predictions):
    record_fields = [
        "protocol", "method", "model", "dataset", "request_id",
        "expected_outcome", "predicted_outcome", "outcome_correct",
        "routing_prediction", "routing_horizon_correct", "stage1_outcome_correct",
        "reference_executable", "prediction_executable", "both_outputs_empty",
        "checker_passed", *[f"executable_{metric}" for metric in METRIC_NAMES],
    ]
    rows = []
    for item in predictions:
        reference = item["reference"]
        prediction = item["prediction"]
        expected = expected_outcome(reference)
        predicted = predicted_outcome(prediction)
        routing_prediction = item.get("stage1_outcome") or item.get("route_mode")
        if routing_prediction in {"ordinary", "command", "clarification", "rejection"}:
            routing_horizon = expected != "rule"
        else:
            routing_horizon = expected == "rule"
        reference_executable = is_rule_output(reference) or bool(reference.get("result"))
        prediction_executable = is_rule_output(prediction) or bool(prediction.get("result"))
        both_empty = (
            not is_rule_output(reference)
            and not is_rule_output(prediction)
            and not reference.get("result")
            and not prediction.get("result")
        )
        rows.append({
            "protocol": item.get("protocol", PROTOCOL_ID),
            "method": method,
            "model": item["model"],
            "dataset": item["dataset"],
            "request_id": item["request_id"],
            "expected_outcome": expected,
            "predicted_outcome": predicted,
            "outcome_correct": predicted == expected,
            "routing_prediction": routing_prediction,
            "routing_horizon_correct": routing_horizon,
            "stage1_outcome_correct": (
                routing_prediction == expected if method == "TwoStageGeneric" else ""
            ),
            "reference_executable": reference_executable,
            "prediction_executable": prediction_executable,
            "both_outputs_empty": both_empty,
            "checker_passed": item.get("checker_passed_finally", False),
            **{
                f"executable_{metric}": (
                    twostage_scores(item)[metric] if reference_executable else ""
                )
                for metric in METRIC_NAMES
            },
        })

    with records_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=record_fields)
        writer.writeheader()
        writer.writerows(rows)

    executable_rows = [row for row in rows if row["reference_executable"]]
    metric_fields = [
        "protocol", "method", "model", "dataset", "samples",
        "outcome_accuracy", "routing_horizon_accuracy", "stage1_outcome_accuracy",
        "reference_executable_count", "prediction_execution_rate",
        "both_outputs_empty_rate", "checker_pass_rate",
        *[f"executable_{metric}" for metric in METRIC_NAMES],
    ]

    def mean_boolean(key, source):
        values = [row[key] for row in source if row[key] != ""]
        return round(sum(bool(value) for value in values) / len(values), 4) if values else ""

    aggregate = {
        "protocol": rows[0]["protocol"] if rows else PROTOCOL_ID,
        "method": method,
        "model": rows[0]["model"] if rows else "",
        "dataset": rows[0]["dataset"] if rows else "",
        "samples": len(rows),
        "outcome_accuracy": mean_boolean("outcome_correct", rows),
        "routing_horizon_accuracy": mean_boolean("routing_horizon_correct", rows),
        "stage1_outcome_accuracy": mean_boolean("stage1_outcome_correct", rows),
        "reference_executable_count": len(executable_rows),
        "prediction_execution_rate": mean_boolean("prediction_executable", rows),
        "both_outputs_empty_rate": mean_boolean("both_outputs_empty", rows),
        "checker_pass_rate": mean_boolean("checker_passed", rows),
        **{
            f"executable_{metric}": mean_boolean(
                f"executable_{metric}", executable_rows
            )
            for metric in METRIC_NAMES
        },
    }
    with metrics_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=metric_fields)
        writer.writeheader()
        writer.writerow(aggregate)


def average_scores(rows, score_key):
    if not rows:
        return {key: "" for key in METRIC_NAMES}
    return {
        key: round(sum(row[score_key][key] for row in rows) / len(rows), 4)
        for key in METRIC_NAMES
    }


def write_aggregate_metrics(path, method, rows, score_key):
    fieldnames = ["method", "model", "dataset", *METRIC_NAMES]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        if rows:
            writer.writerow({
                "method": method,
                "model": rows[0]["model"],
                "dataset": rows[0]["dataset"],
                **average_scores(rows, score_key),
            })


def write_timing_results(path, method, predictions):
    fieldnames = [
        "method", "model", "dataset", "request_id", "stage", "elapsed_time_sec",
        "parse_success", "ofc_success", "repair_used",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in predictions:
            common = {
                "method": method,
                "model": item["model"],
                "dataset": item["dataset"],
                "request_id": item["request_id"],
                "repair_used": item.get("repair_triggered", False),
            }
            if method == "TwoStageGeneric":
                stage_rows = [
                    ("stage1", item.get("stage1_latency_seconds"), item.get("stage1_response_valid"), item.get("stage1_response_valid")),
                    ("stage2", item.get("stage2_latency_seconds"), item.get("parsed_success"), item.get("ofc_correct")),
                    ("end_to_end", item.get("end_to_end_latency_seconds"), item.get("parsed_success"), item.get("ofc_correct")),
                ]
            elif method == "LocalIntent+Repair":
                stage_rows = [
                    ("initial", item.get("localintent_latency_seconds"), item.get("initial_parse_success"), item.get("checker_passed_initially")),
                ]
                if item.get("repair_triggered"):
                    stage_rows.append((
                        "repair", item.get("repair_latency_seconds"), item.get("parsed_success"), item.get("checker_passed_finally")
                    ))
                stage_rows.append((
                    "end_to_end", item.get("end_to_end_latency_seconds"), item.get("parsed_success"), item.get("ofc_correct")
                ))
            else:
                stage_rows = [
                    ("initial", item.get("latency_seconds"), item.get("parsed_success"), item.get("ofc_correct")),
                    ("end_to_end", item.get("end_to_end_latency_seconds"), item.get("parsed_success"), item.get("ofc_correct")),
                ]
            for stage, elapsed, parse_success, ofc_success in stage_rows:
                writer.writerow({
                    **common,
                    "stage": stage,
                    "elapsed_time_sec": elapsed,
                    "parse_success": parse_success,
                    "ofc_success": ofc_success,
                })


def write_twostage_generic_exports(paths, predictions):
    output_rows = []
    for item in predictions:
        output_rows.append({
            "model": item["model"],
            "dataset": item["dataset"],
            "request_id": item["request_id"],
            "request": item["userInstruction"],
            "stage1_outcome": item.get("stage1_outcome"),
            "stage1_response_valid": item.get("stage1_response_valid"),
            "stage1_error": item.get("stage1_error", ""),
            "stage2_parse_success": item.get("parsed_success", False),
            "checker_passed": item.get("checker_passed_finally", False),
            "checker_errors": item.get("final_validation_failures", []),
            "checker_diagnostics": item.get("final_checker_diagnostics", []),
            "checker_messages": item.get("final_checker_messages", []),
            "stage2_output": item.get("prediction"),
            "raw_stage1_response": item.get("raw_stage1_response", ""),
            "raw_stage2_response": item.get("raw_stage2_response", ""),
            "scores": twostage_scores(item),
            "failure_stage": item.get("failure_stage"),
            "primary_error": item.get("primary_error"),
        })

    with paths["outputs_jsonl"].open("w", encoding="utf-8") as handle:
        for row in output_rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    write_aggregate_metrics(paths["metrics_csv"], "TwoStageGeneric", output_rows, "scores")
    write_timing_results(paths["timing_csv"], "TwoStageGeneric", predictions)


def write_localintent_repair_exports(paths, predictions):
    output_rows = []
    for item in predictions:
        output_rows.append({
            "model": item["model"],
            "dataset": item["dataset"],
            "request_id": item["request_id"],
            "request": item["userInstruction"],
            "initial_output": item.get("stage1_output"),
            "checker_passed_initially": item.get("checker_passed_initially", False),
            "checker_passed_finally": item.get("checker_passed_finally", False),
            "checker_error": "; ".join(item.get("initial_validation_failures", [])),
            "checker_diagnostics_initial": item.get("initial_checker_diagnostics", []),
            "checker_messages_initial": item.get("initial_checker_messages", []),
            "repair_used": item.get("repair_triggered", False),
            "repair_succeeded": item.get("repair_succeeded", False),
            "repair_output": item.get("repair_output"),
            "final_output": item.get("prediction"),
            "raw_repair_response": item.get("raw_stage2_response", ""),
            "initial_scores": item.get("initial_scores"),
            "final_scores": item.get("final_scores"),
            "raw_initial_response": item.get("raw_stage1_response", ""),
            "checker_error_final": "; ".join(item.get("final_validation_failures", [])),
            "checker_diagnostics_final": item.get("final_checker_diagnostics", []),
            "checker_messages_final": item.get("final_checker_messages", []),
            "failure_stage": item.get("failure_stage"),
            "primary_error": item.get("primary_error"),
        })

    with paths["outputs_jsonl"].open("w", encoding="utf-8") as handle:
        for row in output_rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    write_aggregate_metrics(paths["metrics_csv"], "LocalIntent+Repair", output_rows, "final_scores")
    comparison_fields = ["model", "dataset", "subset", "phase", *METRIC_NAMES]
    with paths["comparison_metrics_csv"].open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=comparison_fields)
        writer.writeheader()
        subsets = {
            "all_requests": output_rows,
            "repair_attempted": [row for row in output_rows if row["repair_used"]],
        }
        for subset_name, subset_rows in subsets.items():
            for phase, score_key in [("initial", "initial_scores"), ("final", "final_scores")]:
                writer.writerow({
                    "model": output_rows[0]["model"] if output_rows else "",
                    "dataset": output_rows[0]["dataset"] if output_rows else "",
                    "subset": subset_name,
                    "phase": phase,
                    **average_scores(subset_rows, score_key),
                })
    write_timing_results(paths["timing_csv"], "LocalIntent+Repair", predictions)


def append_prediction(jsonl_path, prediction_record):
    with jsonl_path.open("a", encoding="utf-8") as jsonl_file:
        jsonl_file.write(json.dumps(prediction_record, ensure_ascii=False) + "\n")


def enrich_prediction_record(prediction_record):
    canonical_prediction = canonicalize_output(prediction_record["prediction"])
    canonical_reference = canonicalize_output(prediction_record["reference"])
    prediction_record["prediction"] = canonical_prediction
    prediction_record["reference"] = canonical_reference

    if is_rule_output(canonical_reference):
        prediction_record["needs_clarification_correct"] = output_mode_correct(
            canonical_prediction,
            canonical_reference,
        )
        prediction_record["result_match"] = canonical_prediction == canonical_reference
        prediction_record["iu_correct"] = rule_intent_understanding_correct(
            canonical_prediction,
            canonical_reference,
        )
    else:
        prediction_record["needs_clarification_correct"] = (
            canonical_prediction.get("needsClarification") == canonical_reference.get("needsClarification")
        )
        prediction_record["result_match"] = canonical_prediction.get("result") == canonical_reference.get("result")
        prediction_record["iu_correct"] = (
            result_device_action_set(canonical_prediction) == result_device_action_set(canonical_reference)
        )

    prediction_record["exact_match"] = canonical_prediction == canonical_reference
    prediction_record["di_correct"] = result_device_set(canonical_prediction) == result_device_set(canonical_reference)
    prediction_record["ch_correct"] = prediction_record["needs_clarification_correct"]
    prediction_record["apc_correct"] = action_parameter_correct(canonical_prediction, canonical_reference)
    prediction_record["ofc_correct"] = output_format_valid(canonical_prediction)
    prediction_record["instruction_language"] = detect_language(prediction_record.get("userInstruction", ""))
    prediction_record["message_language"] = (
        "structured_rule"
        if is_rule_output(canonical_prediction)
        else detect_language(canonical_prediction.get("message", ""))
    )
    prediction_record["lc_correct"] = language_consistency_correct(
        canonical_prediction,
        prediction_record["instruction_language"],
    )
    prediction_record["primary_error"] = classify_primary_error(prediction_record)
    prediction_record["failure_stage"] = classify_failure_stage(
        prediction_record,
        prediction_record["primary_error"],
    )
    return prediction_record


def revalidate_saved_prediction(prediction_record, prompt_name):
    """Reapply the shared validator to saved raw responses without model calls."""
    current_state = prediction_record["input"]["current_state"]
    empty_output = {"needsClarification": False, "message": "", "result": []}

    if prompt_name == "twostage_generic":
        final_check = validate_model_output(
            prediction_record.get("raw_stage2_response", ""),
            current_state,
        )
        prediction_record["stage2_output"] = final_check["output"]
        prediction_record["prediction"] = final_check["output"] or empty_output
        prediction_record["parsed_success"] = final_check["parse_success"]
        prediction_record["schema_valid"] = final_check["checker_passed"]
        prediction_record["checker_passed_finally"] = final_check["checker_passed"]
        prediction_record["final_validation_failures"] = final_check["checker_errors"]
        prediction_record["final_checker_diagnostics"] = final_check["checker_diagnostics"]
        prediction_record["final_checker_messages"] = final_check["checker_messages"]
    elif prompt_name == "improved_v23":
        final_check = validate_model_output(
            prediction_record.get("raw_response", ""),
            current_state,
        )
        prediction_record["prediction"] = final_check["output"] or empty_output
        prediction_record["parsed_success"] = final_check["parse_success"]
        prediction_record["schema_valid"] = final_check["checker_passed"]
        prediction_record["checker_passed_initially"] = final_check["checker_passed"]
        prediction_record["checker_passed_finally"] = final_check["checker_passed"]
        prediction_record["initial_validation_failures"] = final_check["checker_errors"]
        prediction_record["final_validation_failures"] = final_check["checker_errors"]
        prediction_record["initial_checker_diagnostics"] = final_check["checker_diagnostics"]
        prediction_record["final_checker_diagnostics"] = final_check["checker_diagnostics"]
        prediction_record["initial_checker_messages"] = final_check["checker_messages"]
        prediction_record["final_checker_messages"] = final_check["checker_messages"]
    elif prompt_name == "localintent_repair":
        initial_check = validate_model_output(
            prediction_record.get("raw_stage1_response", ""),
            current_state,
        )
        repair_used = bool(prediction_record.get("repair_triggered"))
        final_check = initial_check
        repair_check = None
        if repair_used:
            repair_check = validate_model_output(
                prediction_record.get("raw_stage2_response", ""),
                current_state,
            )
            final_check = repair_check
        prediction_record["stage1_output"] = initial_check["output"]
        prediction_record["stage2_output"] = final_check["output"]
        prediction_record["repair_output"] = None if repair_check is None else repair_check["output"]
        prediction_record["prediction"] = final_check["output"] or empty_output
        prediction_record["initial_parse_success"] = initial_check["parse_success"]
        prediction_record["parsed_success"] = final_check["parse_success"]
        prediction_record["checker_passed_initially"] = initial_check["checker_passed"]
        prediction_record["checker_passed_finally"] = final_check["checker_passed"]
        prediction_record["schema_valid"] = final_check["checker_passed"]
        prediction_record["initial_validation_failures"] = initial_check["checker_errors"]
        prediction_record["final_validation_failures"] = final_check["checker_errors"]
        prediction_record["initial_checker_diagnostics"] = initial_check["checker_diagnostics"]
        prediction_record["final_checker_diagnostics"] = final_check["checker_diagnostics"]
        prediction_record["initial_checker_messages"] = initial_check["checker_messages"]
        prediction_record["final_checker_messages"] = final_check["checker_messages"]
        prediction_record["repair_succeeded"] = repair_used and final_check["checker_passed"]
    return prediction_record


def run_single_prompt(prompt_name, dataset_path, model, ollama_url, timeout, limit, output_dir, resume):
    prompt_text = None if prompt_name in {"improved_v9", "improved_v20", "improved_v21", "improved_v22", "improved_v23", "improved_v24", "improved_ki1_only", "twostage_generic", "localintent_repair"} else load_prompt(prompt_name)
    records = load_dataset_records(dataset_path, limit)
    paths = prediction_paths(output_dir, prompt_name)
    if resume:
        predictions = load_existing_predictions(paths["jsonl"])
    else:
        predictions = []
        for path in paths.values():
            if path.exists():
                path.unlink()
    completed_indices = {item["index"] for item in predictions}

    for index, record in enumerate(records, start=1):
        if index in completed_indices:
            continue

        request_started = time.time()
        raw_response = ""
        latency = None
        error = None
        parsed_success = False
        schema_valid = False
        route_mode = None
        gate_raw_response = ""
        stage1_outcome = None
        stage1_response_valid = None
        stage1_error = ""
        stage1_latency_seconds = None
        stage2_latency_seconds = None
        raw_stage1_response = ""
        raw_stage2_response = ""
        stage2_output = None
        stage1_output = None
        repair_triggered = False
        initial_validation_failures = []
        final_validation_failures = []
        initial_checker_diagnostics = []
        final_checker_diagnostics = []
        initial_checker_messages = []
        final_checker_messages = []
        localintent_latency_seconds = None
        repair_latency_seconds = None
        end_to_end_latency_seconds = None
        initial_parse_success = False
        checker_passed_initially = False
        checker_passed_finally = False
        repair_succeeded = False
        repair_output = None
        routed = None
        ollama_calls = []
        prediction = {
            "needsClarification": False,
            "message": "",
            "result": [],
        }

        try:
            if prompt_name == "improved_v9":
                routed = route_v9_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                parsed = routed["final_payload"]
            elif prompt_name == "improved_v20":
                routed = route_v20_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                parsed = routed["final_payload"]
            elif prompt_name == "improved_v21":
                routed = route_v21_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                parsed = routed["final_payload"]
            elif prompt_name == "improved_v22":
                routed = route_v22_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                parsed = routed["final_payload"]
            elif prompt_name == "improved_v23":
                routed = route_v23_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                localintent_check = validate_model_output(
                    raw_response,
                    record["input"]["current_state"],
                )
                parsed = localintent_check["output"]
                parsed_success = localintent_check["parse_success"]
                schema_valid = localintent_check["checker_passed"]
                checker_passed_initially = localintent_check["checker_passed"]
                checker_passed_finally = localintent_check["checker_passed"]
                initial_validation_failures = localintent_check["checker_errors"]
                final_validation_failures = localintent_check["checker_errors"]
                initial_checker_diagnostics = localintent_check["checker_diagnostics"]
                final_checker_diagnostics = localintent_check["checker_diagnostics"]
                initial_checker_messages = localintent_check["checker_messages"]
                final_checker_messages = localintent_check["checker_messages"]
            elif prompt_name == "improved_v24":
                routed = route_v24_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                parsed = routed["final_payload"]
            elif prompt_name == "improved_ki1_only":
                routed = route_ki1_only_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                parsed = routed["final_payload"]
            elif prompt_name == "twostage_generic":
                routed = route_twostage_generic_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                stage1_outcome = routed["stage1_outcome"]
                stage1_response_valid = routed["stage1_response_valid"]
                stage1_error = routed["stage1_error"]
                gate_raw_response = routed["gate_raw_response"]
                raw_response = routed["final_raw_response"]
                raw_stage1_response = routed["gate_raw_response"]
                raw_stage2_response = routed["final_raw_response"]
                latency = routed["latency_seconds"]
                stage1_latency_seconds = routed["stage1_latency_seconds"]
                stage2_latency_seconds = routed["stage2_latency_seconds"]
                parsed = routed["final_payload"]
                stage2_output = parsed
                parsed_success = routed["stage2_parse_success"]
                schema_valid = routed["checker_passed"]
                checker_passed_finally = routed["checker_passed"]
                final_validation_failures = routed["checker_errors"]
                final_checker_diagnostics = routed["checker_diagnostics"]
                final_checker_messages = routed["checker_messages"]
            elif prompt_name == "localintent_repair":
                routed = route_localintent_repair_prediction(record, model, ollama_url, timeout)
                route_mode = routed["route_mode"]
                gate_raw_response = routed["gate_raw_response"]
                raw_stage1_response = routed["raw_localintent_response"]
                raw_stage2_response = routed["raw_repair_response"]
                stage1_output = routed["initial_output"]
                stage2_output = routed["final_output"]
                repair_output = routed["repair_output"]
                initial_parse_success = routed["initial_parse_success"]
                checker_passed_initially = routed["checker_passed_initially"]
                checker_passed_finally = routed["checker_passed_finally"]
                repair_succeeded = routed["repair_succeeded"]
                initial_validation_failures = routed["initial_validation_failures"]
                final_validation_failures = routed["final_validation_failures"]
                initial_checker_diagnostics = routed["initial_checker_diagnostics"]
                final_checker_diagnostics = routed["final_checker_diagnostics"]
                initial_checker_messages = routed["initial_checker_messages"]
                final_checker_messages = routed["final_checker_messages"]
                repair_triggered = routed["repair_triggered"]
                localintent_latency_seconds = routed["localintent_latency_seconds"]
                repair_latency_seconds = routed["repair_latency_seconds"]
                raw_response = raw_stage2_response if repair_triggered else raw_stage1_response
                latency = routed["latency_seconds"]
                parsed = stage2_output
                parsed_success = routed["final_parse_success"]
                schema_valid = checker_passed_finally
            else:
                prompt = build_prompt(prompt_text, record)
                raw_response, latency, generic_call = call_ollama(
                    model, prompt, ollama_url, timeout
                )
                generic_call["stage"] = "generation"
                ollama_calls = [generic_call]
                parsed = extract_json_payload(raw_response)
            if routed is not None:
                ollama_calls = routed.get("ollama_calls", [])
            if prompt_name not in {"improved_v23", "twostage_generic", "localintent_repair"}:
                parsed_success = True
            prediction = normalize_intent_result(parsed or {}, record["input"]["current_state"])
            if prompt_name not in {"improved_v23", "twostage_generic", "localintent_repair"}:
                schema_valid = output_format_valid(canonicalize_output(prediction))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            error = str(exc)
        except Exception as exc:  # noqa: BLE001
            error = str(exc)

        end_to_end_latency_seconds = time.time() - request_started

        reference = record["reference_output"]
        canonical_prediction = canonicalize_output(prediction)
        canonical_reference = canonicalize_output(reference)

        prediction_record = {
            "index": index,
            "model": model,
            "dataset": experiment_dataset_name(dataset_path),
            "request_id": f"{experiment_dataset_name(dataset_path)}-{index:04d}",
            "userInstruction": record["input"]["userInstruction"],
            "input": build_model_input(record, outcome=route_mode),
            "protocol": PROTOCOL_ID,
            "ollama_calls": ollama_calls,
            "raw_response": raw_response,
            "gate_raw_response": gate_raw_response,
            "raw_stage1_response": raw_stage1_response,
            "raw_stage2_response": raw_stage2_response,
            "stage1_output": stage1_output,
            "stage2_output": stage2_output,
            "route_mode": route_mode,
            "stage1_outcome": stage1_outcome,
            "stage1_response_valid": stage1_response_valid,
            "stage1_error": stage1_error,
            "stage1_latency_seconds": stage1_latency_seconds,
            "stage2_latency_seconds": stage2_latency_seconds,
            "repair_triggered": repair_triggered,
            "repair_succeeded": repair_succeeded,
            "repair_output": repair_output,
            "initial_parse_success": initial_parse_success,
            "checker_passed_initially": checker_passed_initially,
            "checker_passed_finally": checker_passed_finally,
            "initial_validation_failures": initial_validation_failures,
            "final_validation_failures": final_validation_failures,
            "initial_checker_diagnostics": initial_checker_diagnostics,
            "final_checker_diagnostics": final_checker_diagnostics,
            "initial_checker_messages": initial_checker_messages,
            "final_checker_messages": final_checker_messages,
            "localintent_latency_seconds": localintent_latency_seconds,
            "repair_latency_seconds": repair_latency_seconds,
            "end_to_end_latency_seconds": end_to_end_latency_seconds,
            "parsed_success": parsed_success,
            "schema_valid": schema_valid,
            "prediction": canonical_prediction,
            "reference": canonical_reference,
            "needs_clarification_correct": (
                canonical_prediction.get("needsClarification") == canonical_reference.get("needsClarification")
            ),
            "result_match": canonical_prediction.get("result") == canonical_reference.get("result"),
            "exact_match": canonical_prediction == canonical_reference,
            "latency_seconds": latency,
            "error": error,
        }
        prediction_record = enrich_prediction_record(prediction_record)
        if prompt_name == "localintent_repair":
            prediction_record["initial_scores"] = (
                compute_paper_scores(stage1_output, canonical_reference, record["input"]["userInstruction"])
                if error is None else {key: 0 for key in METRIC_NAMES}
            )
            prediction_record["final_scores"] = twostage_scores(prediction_record)
        predictions.append(prediction_record)
        append_prediction(paths["jsonl"], prediction_record)
        write_outputs(output_dir, prompt_name, predictions)

    return predictions, write_outputs(output_dir, prompt_name, predictions)


def recompute_saved_outputs(output_dir, prompt_names):
    experiment_summary = {"results": {}}
    for prompt_name in prompt_names:
        paths = prediction_paths(output_dir, prompt_name)
        predictions_path = paths["json"]
        predictions = json.loads(predictions_path.read_text(encoding="utf-8"))
        predictions = [
            enrich_prediction_record(revalidate_saved_prediction(item, prompt_name))
            for item in predictions
        ]
        if prompt_name == "localintent_repair":
            for item in predictions:
                item["initial_scores"] = compute_paper_scores(
                    item.get("stage1_output"),
                    item["reference"],
                    item["userInstruction"],
                )
                item["final_scores"] = twostage_scores(item)
        with paths["jsonl"].open("w", encoding="utf-8") as handle:
            for item in predictions:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")
        summary = write_outputs(output_dir, prompt_name, predictions)
        experiment_summary["results"][prompt_name] = summary
    return experiment_summary


def main():
    global GENERATION_SETTINGS
    parser = argparse.ArgumentParser(description="Run offline prompt-engineering experiments with a local Ollama model.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--top-p", type=float, default=None)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--num-ctx", type=int, default=DEFAULT_NUM_CTX)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--prompt", choices=["baseline", "improved", "improved_v2", "improved_v3", "improved_v4", "improved_v5", "improved_v6", "improved_v7", "improved_v7_1", "improved_v7_2", "improved_v7_2a", "improved_v8", "improved_v9", "improved_v10", "improved_v11", "improved_v11a", "improved_v11b", "improved_v12", "improved_v12a", "improved_v13", "improved_v13a", "improved_v13b", "improved_v14", "improved_v15", "improved_v16", "improved_v16_wjy", "improved_v17", "improved_v18", "improved_v19", "improved_v20", "improved_v21", "improved_v22", "improved_v23", "improved_v24", "improved_ki1_only", "improved_ki2_only", "improved_ki3_only", "twostage_generic", "localintent_repair", "both", "all"], default="both")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--recompute-only", action="store_true")
    args = parser.parse_args()
    GENERATION_SETTINGS = {
        "num_ctx": args.num_ctx,
        "temperature": args.temperature,
        "top_p": args.top_p,
        "top_k": args.top_k,
        "seed": args.seed,
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.prompt == "both":
        prompt_names = ["baseline", "improved"]
    elif args.prompt == "all":
        prompt_names = ["baseline", "improved", "improved_v2", "improved_v3", "improved_v4", "improved_v5", "improved_v6", "improved_v7", "improved_v7_1", "improved_v7_2", "improved_v7_2a", "improved_v8", "improved_v9", "improved_v10", "improved_v11", "improved_v11a", "improved_v11b", "improved_v12", "improved_v12a", "improved_v13", "improved_v13a", "improved_v13b", "improved_v14", "improved_v15", "improved_v16", "improved_v16_wjy", "improved_v17", "improved_v18", "improved_v19", "improved_v20", "improved_v21", "improved_v22", "improved_v23", "improved_v24", "improved_ki1_only", "improved_ki2_only", "improved_ki3_only", "twostage_generic", "localintent_repair"]
    else:
        prompt_names = [args.prompt]

    experiment_summary = {
        "protocol": PROTOCOL_ID,
        "dataset": str(args.dataset),
        "model": args.model,
        "ollama_url": args.ollama_url,
        "timeout_seconds": args.timeout,
        "generation_settings": GENERATION_SETTINGS,
        "limit": args.limit,
        "results": {},
    }

    if args.recompute_only:
        experiment_summary["results"] = recompute_saved_outputs(args.output_dir, prompt_names)["results"]
    else:
        for prompt_name in prompt_names:
            predictions, summary = run_single_prompt(
                prompt_name=prompt_name,
                dataset_path=args.dataset,
                model=args.model,
                ollama_url=args.ollama_url,
                timeout=args.timeout,
                limit=args.limit,
                output_dir=args.output_dir,
                resume=args.resume,
            )
            experiment_summary["results"][prompt_name] = summary

    combined_path = args.output_dir / "comparison_summary.json"
    combined_path.write_text(json.dumps(experiment_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_hardware_info(args.output_dir, args.model)
    print(json.dumps(experiment_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
