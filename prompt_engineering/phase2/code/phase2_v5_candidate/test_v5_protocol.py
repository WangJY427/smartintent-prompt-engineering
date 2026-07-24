"""No-model contract checks for registered V5 policy-only functions."""
from v5_protocol_runner import repair_candidate_acceptable


def run() -> None:
    initial = {"result": [{"deviceId": "lamp-1", "action": "turn_on", "parameters": {"brightness": 20}}]}
    candidate = {"result": [{"deviceId": "lamp-1", "action": "turn_on", "parameters": {"brightness": 40}}]}
    accepted, reason = repair_candidate_acceptable(initial, candidate, [{"code": "wrong_parameter"}])
    assert accepted and reason == "accepted"
    changed_device = {"result": [{"deviceId": "lamp-2", "action": "turn_on", "parameters": {"brightness": 40}}]}
    accepted, reason = repair_candidate_acceptable(initial, changed_device, [{"code": "wrong_parameter"}])
    assert not accepted and reason == "device_or_action_changed_without_diagnostic"


if __name__ == "__main__":
    run()
    print("V5 protocol pure-function checks: PASS")
