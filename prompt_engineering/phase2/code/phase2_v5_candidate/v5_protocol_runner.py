"""V5 protocol runner: V3 exact controls plus the V4 Repair policy bundle."""
from __future__ import annotations

import json
import time
from pathlib import Path

from v3_archive_loader import ROOT, load_v3_runner


PROTOCOL_ID = "phase2_v5_candidate"
V4_REPAIR_PROMPT = ROOT / "phase2/experiments/phase2_v4_development/prompts/localintent_repair_prompt.txt"


def load_v4_repair_prompt() -> str:
    return V4_REPAIR_PROMPT.read_text(encoding="utf-8")


def structured_diagnostics(diagnostics: list[dict]) -> list[dict]:
    return [
        {key: item.get(key) for key in ("code", "path", "message", "received", "allowed")}
        for item in diagnostics
        if isinstance(item, dict)
    ]


def diagnostic_guidance(diagnostics: list[dict]) -> str:
    codes = {item.get("code") for item in diagnostics if isinstance(item, dict)}
    guidance: list[str] = []
    if "missing_required_parameter" in codes:
        guidance.append("Copy missing backend-required fields from the normalized initial candidate or current device state unless the request explicitly supplies a different value.")
    if "action_incomplete" in codes or "rule_action_incomplete" in codes:
        guidance.append("Complete the existing action in place; do not add an unrelated device or a second action.")
    if "outcome_schema_conflict" in codes or "output_format_invalid" in codes:
        guidance.append("Rebuild the top-level object using the route-compatible output schema while preserving the initial intent and outcome family.")
    if "unsupported_action" in codes:
        guidance.append("Replace the unsupported action only with a listed action that preserves the same requested device behavior.")
    if "action_parameter_conflict" in codes:
        guidance.append("Resolve the conflicting action/parameter pair without changing the selected device or adding another action.")
    if any(code and str(code).startswith("rule_") for code in codes):
        guidance.append("Keep one nested Rule trigger and one nested Rule action; change only the trigger/action field identified by diagnostics.")
    return "\n".join(f"- {item}" for item in guidance or ["Apply only the changes directly required by the structured diagnostics."])


def build_repair_prompt(record: dict, raw_initial: str, diagnostics: list[dict], route_mode: str | None) -> str:
    base = load_v3_runner()
    initial_check = base.validate_model_output(raw_initial, record["input"]["current_state"])
    context = base.build_model_input(record, outcome=route_mode)
    return (
        load_v4_repair_prompt()
        .replace("{REQUEST}", record["input"]["userInstruction"])
        .replace("{CONTEXT}", json.dumps(context, ensure_ascii=False, indent=2))
        .replace("{INVALID_OUTPUT}", raw_initial)
        .replace("{NORMALIZED_CANDIDATE}", json.dumps(initial_check.get("output"), ensure_ascii=False, indent=2))
        .replace("{CHECKER_DIAGNOSTICS}", json.dumps(structured_diagnostics(diagnostics), ensure_ascii=False, indent=2))
        .replace("{DIAGNOSTIC_GUIDANCE}", diagnostic_guidance(diagnostics))
        .replace("{CHECKER_ERROR}", json.dumps(structured_diagnostics(diagnostics), ensure_ascii=False, indent=2))
    )


def outcome_family(output):
    if not isinstance(output, dict):
        return None
    if isinstance(output.get("rule"), dict):
        return "rule"
    if output.get("needsClarification") is True:
        return "clarification"
    if isinstance(output.get("result"), list) and output["result"]:
        return "command"
    if isinstance(output.get("result"), list):
        return "rejection"
    return None


def action_identities(output):
    if not isinstance(output, dict):
        return []
    if isinstance(output.get("rule"), dict):
        action = output["rule"].get("action")
        return [] if not isinstance(action, dict) else [(action.get("deviceId"), action.get("action"))]
    return [(item.get("deviceId"), item.get("action")) for item in output.get("result", []) if isinstance(item, dict)]


def semantic_payload_without_message(output):
    if not isinstance(output, dict):
        return output
    return {"rule": output.get("rule")} if "rule" in output else {"needsClarification": output.get("needsClarification"), "result": output.get("result")}


def repair_candidate_acceptable(initial_output, candidate_output, diagnostics: list[dict]) -> tuple[bool, str]:
    """V4 reference-free minimal-change acceptance guard, copied semantically."""
    if not isinstance(candidate_output, dict):
        return False, "repair_candidate_missing"
    codes = {item.get("code") for item in diagnostics if isinstance(item, dict)}
    if initial_output is None:
        return True, "no_parseable_initial_candidate"
    if outcome_family(initial_output) != outcome_family(candidate_output) and not codes.intersection({"json_parse_failed", "outcome_schema_conflict", "output_format_invalid"}):
        return False, "outcome_family_changed_without_diagnostic"
    identity_codes = {"unsupported_action", "unsupported_or_ungrounded_device", "action_incomplete", "rule_action_incomplete"}
    if action_identities(initial_output) and action_identities(initial_output) != action_identities(candidate_output) and not codes.intersection(identity_codes):
        return False, "device_or_action_changed_without_diagnostic"
    if codes == {"missing_required_parameter"} and semantic_payload_without_message(initial_output) != semantic_payload_without_message(candidate_output):
        return False, "parameter_completion_did_not_preserve_normalized_candidate"
    return True, "accepted"


def route_twostage_generic(record: dict, model: str, ollama_url: str, timeout: int) -> dict:
    """Call V3 exact TwoStageGeneric without any V4 overlay."""
    return load_v3_runner().route_twostage_generic_prediction(record, model, ollama_url, timeout)


def route_localintent(record: dict, model: str, ollama_url: str, timeout: int) -> dict:
    """Call V3 exact phase1_v23_exact LocalIntent."""
    return load_v3_runner().route_v23_prediction(record, model, ollama_url, timeout)


def route_localintent_repair(record: dict, model: str, ollama_url: str, timeout: int) -> dict:
    """V3 initial path with exactly one V4 policy-controlled Repair attempt."""
    base = load_v3_runner()
    start = time.perf_counter_ns()
    local = base.route_v23_prediction(record, model, ollama_url, timeout, tolerate_invalid_final=True)
    raw_initial = local["final_raw_response"]
    state = record["input"]["current_state"]
    initial = base.validate_model_output(raw_initial, state)
    initial_output = initial["output"]
    triggered = not initial["checker_passed"]
    candidate_raw = None
    candidate = None
    acceptance_reason = "repair_not_triggered"
    accepted = False
    final = initial
    final_output = initial_output
    calls = list(local["ollama_calls"])
    if len(calls) >= 2:
        calls[1]["stage"] = "initial_generation"
    repair_latency = 0.0
    repair_prompt = None
    if triggered:
        repair_prompt = build_repair_prompt(record, raw_initial, initial["checker_diagnostics"], local["route_mode"])
        candidate_raw, repair_latency, repair_call = base.call_ollama(model, repair_prompt, ollama_url, timeout)
        repair_call["stage"] = "repair"
        calls.append(repair_call)
        candidate = base.validate_model_output(candidate_raw, state)
        if candidate["checker_passed"]:
            accepted, acceptance_reason = repair_candidate_acceptable(initial_output, candidate["output"], initial["checker_diagnostics"])
            if accepted:
                final = candidate
                final_output = candidate["output"]
        else:
            acceptance_reason = "repair_candidate_failed_checker"
    return {
        "protocol": PROTOCOL_ID,
        "route_mode": local["route_mode"],
        "gate_raw_response": local["gate_raw_response"],
        "initial_raw_output": raw_initial,
        "initial": initial,
        "repair_triggered": triggered,
        "repair_prompt": repair_prompt,
        "candidate_raw_output": candidate_raw,
        "candidate": candidate,
        "repair_accepted": accepted,
        "repair_succeeded": triggered and accepted,
        "acceptance_reason": acceptance_reason,
        "final": final,
        "final_output": final_output,
        "final_raw_output": candidate_raw if accepted else raw_initial,
        "fallback_to_initial": triggered and not accepted,
        "localintent_latency_seconds": local["latency_seconds"],
        "repair_latency_seconds": repair_latency,
        "end_to_end_latency_ns": time.perf_counter_ns() - start,
        "ollama_calls": calls,
    }
