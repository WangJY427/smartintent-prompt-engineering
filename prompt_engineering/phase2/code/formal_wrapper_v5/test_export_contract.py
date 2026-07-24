"""No-model contract checks for V5 taxonomy and export helpers."""
from formal_wrapper_v5 import classify_primary_error, repair_transition


def run() -> None:
    parse_failure = {"parse_success": False, "checker_diagnostics": [], "checker_errors": []}
    assert classify_primary_error(parse_failure, None, "command") == "format_error"
    parameter_failure = {"parse_success": True, "checker_diagnostics": [{"code": "missing_required_parameter"}], "checker_errors": []}
    assert classify_primary_error(parameter_failure, {"IU": 1, "DI": 1, "CH": 1, "APC": 1, "OFC": 1, "LC": 1}, "command") == "wrong_parameter"
    initial = {"checker_passed": False, "paper_metrics": {"IU": 0, "DI": 0, "CH": 0, "APC": 0, "OFC": 0, "LC": 0}}
    candidate = {"parse_success": True, "checker_passed": True, "paper_metrics": {"IU": 1, "DI": 1, "CH": 1, "APC": 1, "OFC": 1, "LC": 1}}
    assert repair_transition(initial, candidate, candidate, True, True, "accepted") == "triggered_repair_improved"


if __name__ == "__main__":
    run()
    print("Formal Wrapper V5 export contract checks: PASS")
