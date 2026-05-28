import json
import re
from pathlib import Path

DEVICE_PARAMETER_KEYS = {
    "tv": ["channel", "volume"],
    "light": ["brightness"],
    "ac": ["temperature", "mode", "fanSpeed"],
    "humidifier": ["level"],
    "coffeeMachine": ["brewMode"],
    "smartCurtains": ["openPercentage"],
    "robotVacuum": ["cleaningMode"],
    "airPurifier": ["mode", "fanSpeed"],
    "smartWindow": ["openPercentage", "lockStatus"],
    "waterHeater": ["mode", "temperature"],
}

SUPPORTED_SENSORS = {
    "temperatureSensor",
    "humiditySensor",
    "indoorPollutionSensor",
    "outdoorPollutionSensor",
    "co2Sensor",
    "noiseSensor",
}

VALID_RULE_OPERATORS = {">", "<", ">=", "<=", "==", "!="}

DEVICE_DEFAULTS = {
    "tv": {"status": "off", "channel": 1, "volume": 10},
    "light": {"status": "off", "brightness": 1},
    "ac": {"status": "off", "temperature": 24, "mode": "cool", "fanSpeed": "medium"},
    "humidifier": {"status": "off", "level": 1},
    "coffeeMachine": {"status": "off", "brewMode": "Espresso"},
    "smartCurtains": {"status": "off", "openPercentage": 0},
    "robotVacuum": {"status": "off", "cleaningMode": "standard"},
    "airPurifier": {"status": "off", "mode": "manual", "fanSpeed": "low"},
    "smartWindow": {"status": "off", "openPercentage": 0, "lockStatus": "unlocked"},
    "waterHeater": {"status": "off", "mode": "keep_warm", "temperature": 45},
}

NUMERIC_PARAMETER_TOLERANCES = {
    "temperature": 1,
    "brightness": 1,
    "level": 1,
    "channel": 1,
    "volume": 5,
    "openPercentage": 5,
}


def load_prompt(prompt_name: str) -> str:
    prompt_path = Path(__file__).resolve().parent / "prompts" / f"{prompt_name}_prompt.txt"
    return prompt_path.read_text(encoding="utf-8")


def extract_json_payload(text: str):
    cleaned = re.sub(r"^```(?:json)?\s*", "", text.strip())
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for index, char in enumerate(cleaned):
        if char not in "{[":
            continue
        try:
            parsed, _ = decoder.raw_decode(cleaned[index:])
            return parsed
        except json.JSONDecodeError:
            continue

    raise ValueError("No valid JSON object found in model response")


def clamp_int(value, minimum, maximum):
    if value is None:
        return None
    try:
        return max(minimum, min(maximum, int(value)))
    except (TypeError, ValueError):
        return None


def sanitize_parameters(device_id, parameters):
    parameters = parameters or {}

    if device_id == "tv":
        return {
            "channel": clamp_int(parameters.get("channel"), 1, 20),
            "volume": clamp_int(parameters.get("volume"), 0, 100),
        }
    if device_id == "light":
        return {"brightness": clamp_int(parameters.get("brightness"), 1, 5)}
    if device_id == "ac":
        mode = parameters.get("mode")
        if mode is not None:
            mode = str(mode).lower()
            if mode not in {"cool", "heat"}:
                mode = None
        fan_speed = parameters.get("fanSpeed")
        if fan_speed is not None:
            fan_speed = str(fan_speed).lower()
            if fan_speed not in {"low", "medium", "high"}:
                fan_speed = None
        return {
            "temperature": clamp_int(parameters.get("temperature"), 16, 30),
            "mode": mode,
            "fanSpeed": fan_speed,
        }
    if device_id == "humidifier":
        return {"level": clamp_int(parameters.get("level"), 1, 5)}
    if device_id == "coffeeMachine":
        mode = parameters.get("brewMode")
        normalized_mode = None if mode is None else {
            "espresso": "Espresso",
            "latte": "Latte",
            "americano": "Americano",
        }.get(str(mode).lower())
        return {"brewMode": normalized_mode}
    if device_id == "smartCurtains":
        return {"openPercentage": clamp_int(parameters.get("openPercentage"), 0, 100)}
    if device_id == "robotVacuum":
        mode = parameters.get("cleaningMode")
        normalized_mode = None if mode is None else {
            "standard": "standard",
            "quiet": "quiet",
            "strong": "turbo",
            "powerful": "turbo",
            "turbo": "turbo",
        }.get(str(mode).lower())
        return {"cleaningMode": normalized_mode}
    if device_id == "airPurifier":
        mode = parameters.get("mode")
        if mode is not None:
            mode = str(mode).lower()
            if mode not in {"manual", "auto"}:
                mode = None
        fan_speed = parameters.get("fanSpeed")
        if fan_speed is not None:
            fan_speed = str(fan_speed).lower()
            if fan_speed not in {"low", "medium", "high"}:
                fan_speed = None
        return {"mode": mode, "fanSpeed": fan_speed}
    if device_id == "smartWindow":
        lock_status = parameters.get("lockStatus")
        if lock_status is not None:
            lock_status = str(lock_status).lower()
            if lock_status not in {"locked", "unlocked"}:
                lock_status = None
        return {
            "openPercentage": clamp_int(parameters.get("openPercentage"), 0, 100),
            "lockStatus": lock_status,
        }
    if device_id == "waterHeater":
        mode = parameters.get("mode")
        if mode is not None:
            mode = str(mode).lower()
            if mode not in {"heating", "keep_warm"}:
                mode = None
        return {
            "mode": mode,
            "temperature": clamp_int(parameters.get("temperature"), 35, 75),
        }
    return {}


def inherit_device_parameters(device_id, parameters, current_state):
    merged = {}
    current_params = current_state.get(device_id, {})
    sanitized = sanitize_parameters(device_id, parameters)

    for key in DEVICE_PARAMETER_KEYS.get(device_id, []):
        value = sanitized.get(key)
        if value is None:
            value = current_params.get(key, DEVICE_DEFAULTS[device_id].get(key))
        merged[key] = value

    return merged


def normalize_intent_result(payload, current_state):
    if not isinstance(payload, dict):
        # Keep malformed top-level payloads invalid without throwing.
        return {
            "needsClarification": False,
            "message": "",
            "result": [],
        }

    if "rule" in payload:
        rule = payload.get("rule", {})
        action = rule.get("action", {})
        device_id = action.get("deviceId")
        if device_id in DEVICE_PARAMETER_KEYS:
            action["parameters"] = inherit_device_parameters(
                device_id,
                action.get("parameters"),
                current_state
            )
        rule["action"] = action
        return {"rule": rule}

    result_items = payload.get("result")
    if result_items is None:
        result_items = payload.get("results", [])

    normalized_result = []
    for item in result_items or []:
        if not isinstance(item, dict):
            continue
        device_id = item.get("deviceId")
        action = item.get("action")
        if device_id not in DEVICE_PARAMETER_KEYS or action not in {"turn_on", "turn_off"}:
            continue

        normalized_result.append({
            "deviceId": device_id,
            "action": action,
            "parameters": inherit_device_parameters(
                device_id,
                item.get("parameters"),
                current_state
            )
        })

    needs_clarification = bool(payload.get("needsClarification", False))
    if needs_clarification:
        normalized_result = []

    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        if needs_clarification:
            message = "I need a little more information before I can decide."
        elif normalized_result:
            message = "I will handle that for you."
        else:
            message = "No action is needed right now."

    return {
        "needsClarification": needs_clarification,
        "message": message.strip(),
        "result": normalized_result,
    }


def canonicalize_result(result):
    return [
        {
            "deviceId": item["deviceId"],
            "action": item["action"],
            "parameters": {k: item["parameters"][k] for k in sorted(item.get("parameters", {}))}
        }
        for item in sorted(result, key=lambda x: (x["deviceId"], x["action"]))
    ]


def is_rule_output(output):
    return isinstance(output, dict) and isinstance(output.get("rule"), dict)


def canonicalize_rule_output(output):
    rule = output.get("rule", {})
    trigger = rule.get("trigger", {})
    action = rule.get("action", {})
    canonical_action = {
        "deviceId": action.get("deviceId"),
        "action": action.get("action"),
        "parameters": {k: action["parameters"][k] for k in sorted(action.get("parameters", {}))}
        if isinstance(action.get("parameters"), dict) else {},
    }
    return {
        "rule": {
            "trigger": {
                "sensor": trigger.get("sensor"),
                "operator": trigger.get("operator"),
                "value": trigger.get("value"),
            },
            "action": canonical_action,
        }
    }


def canonicalize_output(output):
    if is_rule_output(output):
        return canonicalize_rule_output(output)
    return {
        "needsClarification": bool(output.get("needsClarification")),
        "message": output.get("message", ""),
        "result": canonicalize_result(output.get("result", []))
    }


def detect_language(text):
    text = (text or "").strip()
    if not text:
        return "unknown"

    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"

    lowered = text.lower()
    french_markers = [
        " le ", " la ", " les ", " un ", " une ", " des ", " est ", " pour ", " avec ",
        "bonjour", "merci", "s'il", "ça", "être", "très", " plus ", " moins ",
    ]
    if any(marker in f" {lowered} " for marker in french_markers) or re.search(r"[àâçéèêëîïôûùüÿœ]", lowered):
        return "fr"

    return "en"


def result_device_set(output):
    if is_rule_output(output):
        action = output.get("rule", {}).get("action", {})
        return [action["deviceId"]] if action.get("deviceId") else []
    return sorted({item["deviceId"] for item in output.get("result", [])})


def result_device_action_set(output):
    if is_rule_output(output):
        action = output.get("rule", {}).get("action", {})
        if action.get("deviceId") and action.get("action"):
            return [(action["deviceId"], action["action"])]
        return []
    return sorted((item["deviceId"], item["action"]) for item in output.get("result", []))


def parameters_match(predicted_parameters, reference_parameters):
    for key, reference_value in reference_parameters.items():
        predicted_value = predicted_parameters.get(key)
        if isinstance(reference_value, (int, float)) and isinstance(predicted_value, (int, float)):
            tolerance = NUMERIC_PARAMETER_TOLERANCES.get(key, 0)
            if abs(predicted_value - reference_value) > tolerance:
                return False
        else:
            if predicted_value != reference_value:
                return False
    return True


def action_parameter_correct(prediction, reference):
    if is_rule_output(prediction) or is_rule_output(reference):
        if not (is_rule_output(prediction) and is_rule_output(reference)):
            return False

        prediction_rule = prediction["rule"]
        reference_rule = reference["rule"]
        prediction_trigger = prediction_rule.get("trigger", {})
        reference_trigger = reference_rule.get("trigger", {})
        if prediction_trigger != reference_trigger:
            return False

        prediction_action = prediction_rule.get("action", {})
        reference_action = reference_rule.get("action", {})
        if (
            prediction_action.get("deviceId") != reference_action.get("deviceId")
            or prediction_action.get("action") != reference_action.get("action")
        ):
            return False

        return parameters_match(
            prediction_action.get("parameters", {}),
            reference_action.get("parameters", {}),
        )

    prediction_items = {
        (item["deviceId"], item["action"]): item["parameters"]
        for item in prediction.get("result", [])
    }
    reference_items = {
        (item["deviceId"], item["action"]): item["parameters"]
        for item in reference.get("result", [])
    }

    if prediction_items.keys() != reference_items.keys():
        return False

    return all(
        parameters_match(prediction_items[key], reference_items[key])
        for key in reference_items
    )


def output_mode_correct(prediction, reference):
    return is_rule_output(prediction) == is_rule_output(reference)


def rule_intent_understanding_correct(prediction, reference):
    if not (is_rule_output(prediction) and is_rule_output(reference)):
        return False

    prediction_rule = prediction["rule"]
    reference_rule = reference["rule"]
    prediction_trigger = prediction_rule.get("trigger", {})
    reference_trigger = reference_rule.get("trigger", {})
    prediction_action = prediction_rule.get("action", {})
    reference_action = reference_rule.get("action", {})

    return (
        prediction_trigger.get("sensor") == reference_trigger.get("sensor")
        and prediction_action.get("deviceId") == reference_action.get("deviceId")
        and prediction_action.get("action") == reference_action.get("action")
    )


def output_format_valid(output):
    if is_rule_output(output):
        rule = output.get("rule", {})
        trigger = rule.get("trigger", {})
        action = rule.get("action", {})
        device_id = action.get("deviceId")

        if set(output.keys()) != {"rule"}:
            return False
        if set(rule.keys()) != {"trigger", "action"}:
            return False
        if set(trigger.keys()) != {"sensor", "operator", "value"}:
            return False
        if trigger.get("sensor") not in SUPPORTED_SENSORS:
            return False
        if trigger.get("operator") not in VALID_RULE_OPERATORS:
            return False
        if not isinstance(trigger.get("value"), (int, float)):
            return False
        if device_id not in DEVICE_PARAMETER_KEYS:
            return False
        if action.get("action") not in {"turn_on", "turn_off"}:
            return False
        if not isinstance(action.get("parameters"), dict):
            return False
        if "status" in action.get("parameters", {}):
            return False
        return sorted(action["parameters"].keys()) == sorted(DEVICE_PARAMETER_KEYS[device_id])

    result = output.get("result", [])
    if set(output.keys()) != {"needsClarification", "message", "result"}:
        return False
    if not isinstance(output.get("needsClarification"), bool):
        return False
    if not isinstance(output.get("message"), str) or not output["message"].strip():
        return False
    if not isinstance(result, list):
        return False
    if output["needsClarification"] and result:
        return False

    for item in result:
        if set(item.keys()) != {"deviceId", "action", "parameters"}:
            return False
        device_id = item.get("deviceId")
        if device_id not in DEVICE_PARAMETER_KEYS:
            return False
        if item.get("action") not in {"turn_on", "turn_off"}:
            return False
        if not isinstance(item.get("parameters"), dict):
            return False
        if "status" in item["parameters"]:
            return False
        if sorted(item["parameters"].keys()) != sorted(DEVICE_PARAMETER_KEYS[device_id]):
            return False

    return True


def language_consistency_correct(prediction, instruction_language):
    if instruction_language == "unknown":
        return False

    if is_rule_output(prediction):
        rule = prediction.get("rule", {})
        return set(prediction.keys()) == {"rule"} and set(rule.keys()) == {"trigger", "action"}

    message_language = detect_language(prediction.get("message", ""))
    return message_language == instruction_language
