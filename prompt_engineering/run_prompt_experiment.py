import argparse
import json
import statistics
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
    normalize_intent_result,
    output_format_valid,
    output_mode_correct,
    result_device_action_set,
    result_device_set,
    rule_intent_understanding_correct,
)

ROOT = Path(__file__).resolve().parent
DEFAULT_DATASET = ROOT / "dataset" / "dataset_new_aligned.jsonl"
DEFAULT_OUTPUT_DIR = ROOT / "experiment_outputs"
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


def build_model_input(record):
    return {
        "userInstruction": record["input"]["userInstruction"],
        "current_state": record["input"]["current_state"],
        "timestamp": record["input"]["timestamp"],
    }


def build_prompt(prompt_text, record):
    model_input = build_model_input(record)
    return (
        prompt_text
        + "\n\nReturn only valid JSON. Do not include explanations, comments, markdown, or code fences."
        + f"\n\nInput:\n{json.dumps(model_input, ensure_ascii=False, indent=2)}"
    )


def call_ollama(model, prompt, ollama_url, timeout):
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": -1,
    }).encode("utf-8")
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
    return body.get("response", ""), latency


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

    gate_prompt = build_prompt(gate_prompt_text, record)
    gate_raw_response, gate_latency = call_ollama(model, gate_prompt, ollama_url, timeout)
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
    final_prompt = build_prompt(chosen_prompt, record)
    final_raw_response, final_latency = call_ollama(model, final_prompt, ollama_url, timeout)
    total_latency += final_latency
    final_payload = extract_json_payload(final_raw_response)

    return {
        "route_mode": route_mode,
        "gate_raw_response": gate_raw_response,
        "final_raw_response": final_raw_response,
        "final_payload": final_payload,
        "latency_seconds": total_latency,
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
    return {
        "json": output_dir / f"{prompt_name}_predictions.json",
        "jsonl": output_dir / f"{prompt_name}_predictions.jsonl",
        "summary": output_dir / f"{prompt_name}_summary.json",
    }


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
    return summary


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
    return prediction_record


def run_single_prompt(prompt_name, dataset_path, model, ollama_url, timeout, limit, output_dir, resume):
    prompt_text = None if prompt_name in {"improved_v9", "improved_v20", "improved_v21", "improved_v22", "improved_v23", "improved_v24", "improved_ki1_only"} else load_prompt(prompt_name)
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

        raw_response = ""
        latency = None
        error = None
        parsed_success = False
        schema_valid = False
        route_mode = None
        gate_raw_response = ""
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
                parsed = routed["final_payload"]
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
            else:
                prompt = build_prompt(prompt_text, record)
                raw_response, latency = call_ollama(model, prompt, ollama_url, timeout)
                parsed = extract_json_payload(raw_response)
            parsed_success = True
            prediction = normalize_intent_result(parsed or {}, record["input"]["current_state"])
            schema_valid = output_format_valid(canonicalize_output(prediction))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            error = str(exc)
        except Exception as exc:  # noqa: BLE001
            error = str(exc)

        reference = record["reference_output"]
        canonical_prediction = canonicalize_output(prediction)
        canonical_reference = canonicalize_output(reference)

        prediction_record = {
            "index": index,
            "userInstruction": record["input"]["userInstruction"],
            "raw_response": raw_response,
            "gate_raw_response": gate_raw_response,
            "route_mode": route_mode,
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
        predictions.append(prediction_record)
        append_prediction(paths["jsonl"], prediction_record)
        write_outputs(output_dir, prompt_name, predictions)

    return predictions, write_outputs(output_dir, prompt_name, predictions)


def recompute_saved_outputs(output_dir, prompt_names):
    experiment_summary = {"results": {}}
    for prompt_name in prompt_names:
        predictions_path = prediction_paths(output_dir, prompt_name)["json"]
        predictions = json.loads(predictions_path.read_text(encoding="utf-8"))
        predictions = [enrich_prediction_record(item) for item in predictions]
        summary = write_outputs(output_dir, prompt_name, predictions)
        experiment_summary["results"][prompt_name] = summary
    return experiment_summary


def main():
    parser = argparse.ArgumentParser(description="Run offline prompt-engineering experiments with a local Ollama model.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434/api/generate")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--prompt", choices=["baseline", "improved", "improved_v2", "improved_v3", "improved_v4", "improved_v5", "improved_v6", "improved_v7", "improved_v7_1", "improved_v7_2", "improved_v7_2a", "improved_v8", "improved_v9", "improved_v10", "improved_v11", "improved_v11a", "improved_v11b", "improved_v12", "improved_v12a", "improved_v13", "improved_v13a", "improved_v13b", "improved_v14", "improved_v15", "improved_v16", "improved_v16_wjy", "improved_v17", "improved_v18", "improved_v19", "improved_v20", "improved_v21", "improved_v22", "improved_v23", "improved_v24", "improved_ki1_only", "improved_ki2_only", "improved_ki3_only", "both", "all"], default="both")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--recompute-only", action="store_true")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.prompt == "both":
        prompt_names = ["baseline", "improved"]
    elif args.prompt == "all":
        prompt_names = ["baseline", "improved", "improved_v2", "improved_v3", "improved_v4", "improved_v5", "improved_v6", "improved_v7", "improved_v7_1", "improved_v7_2", "improved_v7_2a", "improved_v8", "improved_v9", "improved_v10", "improved_v11", "improved_v11a", "improved_v11b", "improved_v12", "improved_v12a", "improved_v13", "improved_v13a", "improved_v13b", "improved_v14", "improved_v15", "improved_v16", "improved_v16_wjy", "improved_v17", "improved_v18", "improved_v19", "improved_v20", "improved_v21", "improved_v22", "improved_v23", "improved_v24", "improved_ki1_only", "improved_ki2_only", "improved_ki3_only"]
    else:
        prompt_names = [args.prompt]

    experiment_summary = {
        "dataset": str(args.dataset),
        "model": args.model,
        "ollama_url": args.ollama_url,
        "timeout_seconds": args.timeout,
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
    print(json.dumps(experiment_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
