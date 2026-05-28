from flask import Flask, request, jsonify
import json
import os
from pathlib import Path
import re
import time
from datetime import datetime, timedelta
try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

import requests

app = Flask(__name__)

PORT = int(os.getenv("PORT", "5050"))
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
AGGREGATOR_URL = os.getenv(
    "AGGREGATOR_URL",
    "http://121.40.148.46:8080/all-status"
)
RULE_ENGINE_URL = os.getenv(
    "RULE_ENGINE_URL",
    "http://121.40.148.46:8080/rules"
)
DISPATCHER_URL = os.getenv(
    "DISPATCHER_URL",
    "http://121.40.148.46:8080/dispatch"
)
ROOT = Path(__file__).resolve().parent
PROMPTS_DIR = ROOT / "prompts"
V23_GATE_PROMPT_NAME = "improved_v23_gate"
V23_ORDINARY_PROMPT_NAME = "improved_v20_ordinary"
V23_RULE_PROMPT_NAME = "improved_v23_rule"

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

SENSOR_EXTRACTORS = {
    "temperatureSensor": "currentTemperature",
    "humiditySensor": "currentHumidity",
    "indoorPollutionSensor": "currentPollution",
    "outdoorPollutionSensor": "currentPollution",
    "co2Sensor": "currentCO2",
    "noiseSensor": "currentNoise",
    "pollutionSensor": "currentPollution",
}
V23_FUTURE_CUES = [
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
    'every day',
    'daily',
    'every morning',
    'every afternoon',
    'every evening',
    'every night',
    'before',
    'after',
    'until',
    'between',
    'from',
    'at ',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
    '',
]

V23_FUTURE_CUES += [
    "\u6bcf\u5929", "\u6bcf\u65e5", "\u6bcf\u665a", "\u6bcf\u65e9", "\u6bcf\u4e2a",
    "\u4e4b\u524d", "\u4ee5\u540e", "\u76f4\u5230", "\u4e4b\u95f4", "\u65e9\u4e8e", "\u665a\u4e8e",
    "\u4e0a\u5348", "\u4e0b\u5348", "\u665a\u4e0a", "\u4e2d\u5348", "\u51cc\u6668",
    "\u5b9a\u65f6", "\u51c6\u65f6", "\u6309\u65f6", "\u7761\u5230", "\u4fdd\u6301",
]


def clamp_int(value, minimum, maximum):
    if value is None:
        return None
    try:
        return max(minimum, min(maximum, int(value)))
    except (TypeError, ValueError):
        return None


def normalize_status(value):
    return "on" if str(value).lower() == "on" else "off"


def normalize_sensor_value(sensor_name, raw_value):
    if isinstance(raw_value, dict):
        nested_key = SENSOR_EXTRACTORS.get(sensor_name)
        if nested_key in raw_value:
            raw_value = raw_value[nested_key]
        elif len(raw_value) == 1:
            raw_value = next(iter(raw_value.values()))
        else:
            return None

    if sensor_name in {"humiditySensor", "co2Sensor"}:
        try:
            return int(raw_value)
        except (TypeError, ValueError):
            return None

    try:
        return float(raw_value)
    except (TypeError, ValueError):
        return None


def normalize_device_state(device_id, raw_state):
    state = dict(DEVICE_DEFAULTS[device_id])
    if isinstance(raw_state, dict):
        state.update(raw_state)

    state["status"] = normalize_status(state.get("status"))

    if device_id == "tv":
        state["channel"] = clamp_int(state.get("channel"), 1, 20) or DEVICE_DEFAULTS["tv"]["channel"]
        state["volume"] = clamp_int(state.get("volume"), 0, 100)
        if state["volume"] is None:
            state["volume"] = DEVICE_DEFAULTS["tv"]["volume"]
    elif device_id == "light":
        state["brightness"] = clamp_int(state.get("brightness"), 1, 5) or DEVICE_DEFAULTS["light"]["brightness"]
    elif device_id == "ac":
        state["temperature"] = clamp_int(state.get("temperature"), 16, 30) or DEVICE_DEFAULTS["ac"]["temperature"]
        state["mode"] = str(state.get("mode", "cool")).lower()
        if state["mode"] not in {"cool", "heat"}:
            state["mode"] = DEVICE_DEFAULTS["ac"]["mode"]
        state["fanSpeed"] = str(state.get("fanSpeed", "medium")).lower()
        if state["fanSpeed"] not in {"low", "medium", "high"}:
            state["fanSpeed"] = DEVICE_DEFAULTS["ac"]["fanSpeed"]
    elif device_id == "humidifier":
        state["level"] = clamp_int(state.get("level"), 1, 5) or DEVICE_DEFAULTS["humidifier"]["level"]
    elif device_id == "coffeeMachine":
        mode = str(state.get("brewMode", "Espresso")).strip().lower()
        state["brewMode"] = {
            "espresso": "Espresso",
            "latte": "Latte",
            "americano": "Americano",
        }.get(mode, DEVICE_DEFAULTS["coffeeMachine"]["brewMode"])
    elif device_id == "smartCurtains":
        state["openPercentage"] = clamp_int(state.get("openPercentage"), 0, 100)
        if state["openPercentage"] is None:
            state["openPercentage"] = 0 if state["status"] == "off" else 100
    elif device_id == "robotVacuum":
        mode = str(state.get("cleaningMode", "standard")).strip().lower()
        state["cleaningMode"] = {
            "standard": "standard",
            "quiet": "quiet",
            "strong": "turbo",
            "powerful": "turbo",
            "turbo": "turbo",
        }.get(mode, DEVICE_DEFAULTS["robotVacuum"]["cleaningMode"])
    elif device_id == "airPurifier":
        state["mode"] = str(state.get("mode", "manual")).lower()
        if state["mode"] not in {"manual", "auto"}:
            state["mode"] = DEVICE_DEFAULTS["airPurifier"]["mode"]
        state["fanSpeed"] = str(state.get("fanSpeed", "low")).lower()
        if state["fanSpeed"] not in {"low", "medium", "high"}:
            state["fanSpeed"] = DEVICE_DEFAULTS["airPurifier"]["fanSpeed"]
    elif device_id == "smartWindow":
        state["openPercentage"] = clamp_int(state.get("openPercentage"), 0, 100)
        if state["openPercentage"] is None:
            state["openPercentage"] = 0 if state["status"] == "off" else 100
        lock_status = str(state.get("lockStatus", "unlocked")).lower()
        state["lockStatus"] = lock_status if lock_status in {"locked", "unlocked"} else "unlocked"
    elif device_id == "waterHeater":
        state["mode"] = str(state.get("mode", "keep_warm")).lower()
        if state["mode"] not in {"heating", "keep_warm"}:
            state["mode"] = DEVICE_DEFAULTS["waterHeater"]["mode"]
        state["temperature"] = clamp_int(state.get("temperature"), 35, 75) or DEVICE_DEFAULTS["waterHeater"]["temperature"]

    normalized = {"status": state["status"]}
    for key in DEVICE_PARAMETER_KEYS[device_id]:
        normalized[key] = state[key]
    return normalized


def normalize_current_state(raw_state):
    raw_state = raw_state or {}
    normalized = {}

    device_aliases = {
        "tv": "tv",
        "light": "light",
        "airConditioner": "ac",
        "ac": "ac",
        "humidifier": "humidifier",
        "coffeeMachine": "coffeeMachine",
        "smartCurtains": "smartCurtains",
        "robotVacuum": "robotVacuum",
        "airPurifier": "airPurifier",
        "smartWindow": "smartWindow",
        "waterHeater": "waterHeater",
    }

    for raw_key, normalized_key in device_aliases.items():
        if raw_key in raw_state:
            normalized[normalized_key] = normalize_device_state(normalized_key, raw_state[raw_key])

    for device_id in DEVICE_PARAMETER_KEYS:
        if device_id not in normalized:
            normalized[device_id] = normalize_device_state(device_id, {})

    sensor_order = [
        "temperatureSensor",
        "humiditySensor",
        "indoorPollutionSensor",
        "outdoorPollutionSensor",
        "co2Sensor",
        "noiseSensor",
    ]

    for sensor_name in sensor_order:
        raw_value = raw_state.get(sensor_name)
        if raw_value is None and sensor_name == "indoorPollutionSensor":
            raw_value = raw_state.get("pollutionSensor")
        normalized[sensor_name] = normalize_sensor_value(sensor_name, raw_value)

    return normalized


def extract_json_payload(text):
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


def load_prompt(prompt_name):
    prompt_path = PROMPTS_DIR / f"{prompt_name}_prompt.txt"
    return prompt_path.read_text(encoding="utf-8")


DEFAULT_TIMEZONE = os.getenv("SMARTINTENT_TZ", "Asia/Shanghai")


def get_runtime_context(timestamp=None):
    tz_name = DEFAULT_TIMEZONE
    tz = ZoneInfo(tz_name) if ZoneInfo else None
    now = datetime.now(tz) if tz else datetime.now()
    return {
        "timezone": tz_name,
        "current_date": now.strftime("%Y-%m-%d"),
        "current_time": now.strftime("%H:%M:%S"),
        "current_weekday": now.strftime("%A"),
        "iso_now": now.isoformat(),
        "epoch_seconds": int(now.timestamp()),
        "provided_timestamp": timestamp,
    }


def build_model_input(user_instruction, current_state, timestamp):
    runtime_context = get_runtime_context(timestamp)
    return {
        "userInstruction": user_instruction,
        "current_state": current_state,
        "timestamp": timestamp,
        "runtime_context": runtime_context,
    }


def build_prompt(prompt_text, user_instruction, current_state, timestamp):
    model_input = build_model_input(user_instruction, current_state, timestamp)
    time_contract = (
        "\n\nTime-awareness contract: runtime_context is authoritative for current date, "
        "clock time, weekday, and timezone. Do not invent current time or device state. "
        "If the instruction contains a concrete time, relative delay, before/after/until window, "
        "or a maintain/keep-until request, preserve it as a scheduled rule. If a time phrase is "
        "too vague (for example only afternoon/evening with no hour), ask for clarification instead "
        "of making up a time."
    )
    return (
        prompt_text
        + time_contract
        + "\n\nReturn only valid JSON. Do not include explanations, comments, markdown, or code fences."
        + f"\n\nInput:\n{json.dumps(model_input, ensure_ascii=False, indent=2)}"
    )


def call_ollama(prompt_text):
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt_text,
            "stream": False,
            "keep_alive": -1,
        },
        timeout=120,
    )
    response.raise_for_status()
    data = response.json()
    return data.get("response")


def heuristic_v23_gate_mode(user_instruction):
    lowered = user_instruction.lower()
    return "rule" if any(cue and cue in lowered for cue in V23_FUTURE_CUES) else "ordinary"


CN_NUM = {
    "零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}
TIME_PERIODS = {
    "上午", "早上", "凌晨", "下午", "晚上", "傍晚", "中午"
}
TIME_PERIOD_RE = r"(?:上午|早上|凌晨|下午|晚上|傍晚|中午)?"
TIME_TOKEN = r"[0-9零一二两三四五六七八九十]{1,3}"
RECURRING_CUES = ["每天", "每日", "每晚", "每早", "每个", "every day", "daily", "every morning", "every afternoon", "every evening", "every night"]
COARSE_TIME_WORDS = ["上午", "早上", "凌晨", "下午", "晚上", "傍晚", "中午"]


def cn_number_to_int(value):
    value = str(value or "").strip()
    if not value:
        return None
    if value.isdigit():
        return int(value)
    if value == "十":
        return 10
    if "十" in value:
        left, _, right = value.partition("十")
        tens = CN_NUM.get(left, 1) if left else 1
        ones = CN_NUM.get(right, 0) if right else 0
        return tens * 10 + ones
    return CN_NUM.get(value)


def text_has_recurring_cue(text):
    lowered = (text or "").lower()
    return any(cue in lowered for cue in RECURRING_CUES)


def rule_repeat_value(text, runtime_context=None):
    if text_has_recurring_cue(text):
        return {"repeat": "daily"}
    runtime_context = runtime_context or get_runtime_context()
    return {"repeat": "once", "date": runtime_context.get("current_date")}


def period_in_text(text):
    text = text or ""
    for period in ["凌晨", "早上", "上午", "中午", "下午", "傍晚", "晚上"]:
        if period in text:
            return period
    lowered = text.lower()
    if "pm" in lowered:
        return "下午"
    if "am" in lowered:
        return "上午"
    return ""


def normalize_hour(hour, period):
    if hour is None:
        return None
    period = period or ""
    if period in {"下午", "晚上", "傍晚"} and hour < 12:
        return hour + 12
    if period == "中午" and hour <= 10:
        return hour + 12
    if period in {"凌晨", "上午", "早上"} and hour == 12:
        return 0
    return hour


def parse_time_point(period, hour_text, minute_text=None, half_text=None, text=None):
    period = period or period_in_text(text)
    hour = normalize_hour(cn_number_to_int(hour_text), period)
    minute = 30 if half_text else (cn_number_to_int(minute_text) if minute_text else 0)
    if hour is None or minute is None or hour < 0 or hour > 23 or minute < 0 or minute > 59:
        return None
    return "%02d:%02d" % (hour, minute)


def parse_colon_or_dot_time(text):
    text = text or ""
    # Handles ASR/browser forms such as "下午4.26", "4:26下午", and "4.26分钟, 下午".
    patterns = [
        re.compile(r"(上午|早上|凌晨|下午|晚上|傍晚|中午)?\s*(\d{1,2})\s*[:：.]\s*(\d{1,2})"),
        re.compile(r"(\d{1,2})\s*[:：.]\s*(\d{1,2})\s*(上午|早上|凌晨|下午|晚上|傍晚|中午|am|pm)?", re.I),
    ]
    for pattern in patterns:
        m = pattern.search(text)
        if not m:
            continue
        if len(m.groups()) == 3 and m.group(1) and not m.group(1).isdigit():
            period, hour_text, minute_text = m.group(1), m.group(2), m.group(3)
        else:
            hour_text, minute_text = m.group(1), m.group(2)
            period = m.group(3) if len(m.groups()) >= 3 else ""
        if minute_text and int(minute_text) > 59:
            continue
        point = parse_time_point(period, hour_text, minute_text, text=text)
        if point:
            return point
    return None


def parse_standard_time(text):
    text = text or ""
    pattern = re.compile(r"(上午|早上|凌晨|下午|晚上|傍晚|中午)?\s*(" + TIME_TOKEN + r")\s*点\s*(半)?\s*(?:(" + TIME_TOKEN + r")\s*分?)?")
    m = pattern.search(text)
    if not m:
        return None
    return parse_time_point(m.group(1), m.group(2), m.group(4), m.group(3), text=text)


def parse_any_absolute_time(text):
    return parse_colon_or_dot_time(text) or parse_standard_time(text)


def parse_runtime_now(runtime_context=None):
    runtime_context = runtime_context or get_runtime_context()
    iso_now = runtime_context.get("iso_now")
    try:
        return datetime.fromisoformat(iso_now)
    except Exception:
        tz = ZoneInfo(DEFAULT_TIMEZONE) if ZoneInfo else None
        return datetime.now(tz) if tz else datetime.now()


def parse_relative_time_trigger(user_instruction, runtime_context=None):
    text = user_instruction or ""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(秒|分钟|分|小时|个小时|天)\s*后", text)
    if not m:
        m = re.search(r"(半)\s*(小时|个小时)\s*后", text)
    if not m:
        return None

    if m.group(1) == "半":
        amount = 0.5
        unit = m.group(2)
    else:
        amount = float(m.group(1))
        unit = m.group(2)

    now = parse_runtime_now(runtime_context)
    if unit == "秒":
        target = now + timedelta(seconds=amount)
    elif unit in {"分钟", "分"}:
        target = now + timedelta(minutes=amount)
    elif unit in {"小时", "个小时"}:
        target = now + timedelta(hours=amount)
    else:
        target = now + timedelta(days=amount)

    return {
        "sensor": "timeOfDay",
        "operator": "at",
        "value": {"at": target.strftime("%H:%M"), "repeat": "once", "date": target.strftime("%Y-%m-%d")},
    }


def parse_explicit_time_trigger(user_instruction, runtime_context=None):
    text = user_instruction or ""
    relative = parse_relative_time_trigger(text, runtime_context)
    if relative:
        return relative

    repeat = rule_repeat_value(text, runtime_context)
    point = "(" + TIME_PERIOD_RE + ")(" + TIME_TOKEN + ")点(半)?(?:\s*(" + TIME_TOKEN + ")分?)?"

    between_re = re.compile(point + r"\s*(?:到|至|-|~)\s*" + point)
    m = between_re.search(text)
    if m:
        start = parse_time_point(m.group(1), m.group(2), m.group(4), m.group(3), text=text)
        end = parse_time_point(m.group(5) or m.group(1), m.group(6), m.group(8), m.group(7), text=text)
        if start and end:
            value = {"start": start, "end": end, **repeat}
            return {"sensor": "timeOfDay", "operator": "between", "value": value}

    if re.search(r"(之前|以前|前)", text):
        at = parse_any_absolute_time(text)
        if at:
            value = {"end": at, **repeat}
            return {"sensor": "timeOfDay", "operator": "before", "value": value}

    if ("直到" in text or "保持" in text or "一直" in text or "到" in text or "until" in text.lower()):
        at = parse_any_absolute_time(text)
        if at:
            value = {"end": at, **repeat}
            return {"sensor": "timeOfDay", "operator": "before", "value": value}

    at = parse_any_absolute_time(text)
    if at:
        value = {"at": at, **repeat}
        return {"sensor": "timeOfDay", "operator": "at", "value": value}

    return None


def infer_rule_action(user_instruction):
    text = user_instruction or ""
    lowered = text.lower()
    device_id = None
    parameters = {}
    if "空调" in text or "air conditioner" in lowered or re.search(r"\bac\b", lowered):
        device_id = "ac"
    elif "窗帘" in text:
        device_id = "smartCurtains"
    elif "窗户" in text or "窗" in text:
        device_id = "smartWindow"
    elif "咖啡" in text:
        device_id = "coffeeMachine"
    elif "加湿器" in text:
        device_id = "humidifier"
    elif "净化器" in text or "空气净化" in text:
        device_id = "airPurifier"
    elif "热水器" in text:
        device_id = "waterHeater"
    elif "电视" in text:
        device_id = "tv"
    elif "灯" in text:
        device_id = "light"
    if not device_id:
        return None

    off_words = ["关闭", "关上", "关掉", "关"]
    action = "turn_off" if any(word in text for word in off_words) else "turn_on"
    if device_id in {"smartCurtains", "smartWindow"}:
        parameters = {"openPercentage": 0 if action == "turn_off" else 100}
    elif device_id == "coffeeMachine":
        brew_mode = "Americano" if ("美式" in text or "americano" in lowered) else "Latte"
        parameters = {"brewMode": brew_mode}
    return {"deviceId": device_id, "action": action, "parameters": parameters}


def format_time_rule_summary(trigger, action, user_instruction=""):
    value = trigger.get("value") or {}
    operator = trigger.get("operator")
    device_id = action.get("deviceId") or "device"
    action_name = action.get("action") or "run"
    is_cn = any("\u4e00" <= ch <= "\u9fff" for ch in (user_instruction or ""))

    if operator == "at":
        time_text = value.get("at") or value.get("time") or "the specified time"
        cn_time_text = f"在{time_text}"
        en_time_text = f"at {time_text}"
    elif operator == "before":
        time_text = value.get("end") or value.get("before") or "the specified time"
        cn_time_text = f"在{time_text}前"
        en_time_text = f"before {time_text}"
    elif operator == "after":
        time_text = value.get("start") or value.get("after") or "the specified time"
        cn_time_text = f"在{time_text}后"
        en_time_text = f"after {time_text}"
    elif operator == "between":
        start = value.get("start") or "start"
        end = value.get("end") or "end"
        cn_time_text = f"在{start}到{end}之间"
        en_time_text = f"between {start} and {end}"
    else:
        cn_time_text = "在指定时间"
        en_time_text = "at the specified time"

    if value.get("repeat") == "once" and value.get("date"):
        cn_time_text = f"{value['date']} {cn_time_text}"
        en_time_text = f"on {value['date']} {en_time_text}"
    elif value.get("repeat") == "daily":
        cn_time_text = f"每天{cn_time_text}"
        en_time_text = f"daily {en_time_text}"

    if is_cn:
        device_names = {
            "ac": "空调",
            "light": "灯",
            "tv": "电视",
            "humidifier": "加湿器",
            "coffeeMachine": "咖啡机",
            "smartCurtains": "窗帘",
            "smartWindow": "窗户",
            "airPurifier": "空气净化器",
            "waterHeater": "热水器",
        }
        device_text = device_names.get(device_id, device_id)
        if action_name == "turn_off":
            action_text = f"关闭{device_text}"
        elif action_name == "turn_on" and "保持" in (user_instruction or ""):
            action_text = f"保持{device_text}打开"
        elif action_name == "turn_on":
            action_text = f"打开{device_text}"
        else:
            action_text = f"执行{device_text}控制"
        return f"已识别为规则：{cn_time_text}{action_text}。"

    return f"Rule recognized: {en_time_text}, {device_id} will run automatically."


def build_time_rule_payload(user_instruction, runtime_context=None):
    trigger = parse_explicit_time_trigger(user_instruction, runtime_context)
    action = infer_rule_action(user_instruction)
    if not trigger or not action:
        return None
    return {
        "id": "rule_%d" % int(time.time()),
        "trigger": trigger,
        "action": action,
        "active": True,
        "summary": format_time_rule_summary(trigger, action, user_instruction),
    }


def build_time_clarification_payload(user_instruction, runtime_context=None):
    text = user_instruction or ""
    if parse_explicit_time_trigger(text, runtime_context):
        return None
    if not infer_rule_action(text):
        return None
    if any(word in text for word in COARSE_TIME_WORDS):
        return {
            "needsClarification": True,
            "message": "请告诉我更具体的时间，例如下午4点半、晚上6点前，或者10分钟后。",
            "result": [],
        }
    return None


def repair_time_rule_payload(user_instruction, final_payload, runtime_context=None):
    clarification = build_time_clarification_payload(user_instruction, runtime_context)
    if clarification:
        return clarification

    override = build_time_rule_payload(user_instruction, runtime_context)
    if not override:
        return final_payload
    if not isinstance(final_payload, dict):
        final_payload = {}

    repaired = dict(final_payload)
    repaired["rule"] = {
        "trigger": override["trigger"],
        "action": override["action"],
    }
    repaired["route"] = "rule"
    repaired["needsClarification"] = False
    repaired["message"] = override.get("summary")
    return repaired

def route_v23_prediction(user_instruction, current_state, timestamp):
    gate_prompt_text = load_prompt(V23_GATE_PROMPT_NAME)
    ordinary_prompt_text = load_prompt(V23_ORDINARY_PROMPT_NAME)
    rule_prompt_text = load_prompt(V23_RULE_PROMPT_NAME)
    heuristic_route = heuristic_v23_gate_mode(user_instruction)
    runtime_context = get_runtime_context(timestamp)

    gate_prompt = build_prompt(gate_prompt_text, user_instruction, current_state, timestamp)
    gate_raw_response = call_ollama(gate_prompt)

    try:
        gate_payload = extract_json_payload(gate_raw_response)
        route_mode = str(gate_payload.get("mode", "")).strip().lower()
    except (ValueError, json.JSONDecodeError, TypeError, AttributeError):
        route_mode = ""

    if heuristic_route == "rule":
        route_mode = "rule"
    elif route_mode not in {"ordinary", "rule"}:
        route_mode = heuristic_route

    chosen_prompt = rule_prompt_text if route_mode == "rule" else ordinary_prompt_text
    final_prompt = build_prompt(chosen_prompt, user_instruction, current_state, timestamp)
    final_raw_response = call_ollama(final_prompt)
    final_payload = extract_json_payload(final_raw_response)
    if route_mode == "rule":
        final_payload = repair_time_rule_payload(user_instruction, final_payload, runtime_context)

    return {
        "route_mode": route_mode,
        "gate_raw_response": gate_raw_response,
        "final_raw_response": final_raw_response,
        "final_payload": final_payload,
    }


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
        if mode is None:
            normalized_mode = None
        else:
            normalized_mode = {
                "espresso": "Espresso",
                "latte": "Latte",
                "americano": "Americano",
            }.get(str(mode).lower())
        return {"brewMode": normalized_mode}
    if device_id == "smartCurtains":
        return {"openPercentage": clamp_int(parameters.get("openPercentage"), 0, 100)}
    if device_id == "robotVacuum":
        mode = parameters.get("cleaningMode")
        normalized_mode = {
            "standard": "standard",
            "quiet": "quiet",
            "strong": "turbo",
            "powerful": "turbo",
            "turbo": "turbo",
        }.get(str(mode).lower()) if mode is not None else None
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


def summarize_result(intent_result):
    if intent_result.get("message"):
        return intent_result["message"]

    if intent_result.get("needsClarification"):
        return "Clarification is required."

    actions = intent_result.get("result", [])
    if not actions:
        return "No action is needed."

    parts = []
    for item in actions:
        parts.append(f"{item['action']} {item['deviceId']}")
    return ", ".join(parts)


def normalize_intent_result(payload, current_state):
    if "rule" in payload:
        action = payload["rule"].get("action", {})
        device_id = action.get("deviceId")
        if device_id in DEVICE_PARAMETER_KEYS:
            action["parameters"] = inherit_device_parameters(
                device_id,
                action.get("parameters"),
                current_state
            )
        payload["rule"]["action"] = action
        return payload

    result_items = payload.get("result")
    if result_items is None:
        result_items = payload.get("results", [])

    normalized_result = []
    for item in result_items or []:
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


@app.route('/healthz', methods=['GET'])
def healthz():
    return jsonify({
        "status": "ok",
        "service": "intent-server-qwen",
        "model": OLLAMA_MODEL
    })


@app.route('/get-intent', methods=['POST'])
def get_intent():
    data = request.get_json() or {}
    print("[RAW BODY]:", request.data)
    user_instruction = data.get("userInstruction")
    print("[INTENT]:", user_instruction)

    if not user_instruction:
        return jsonify({"error": "userInstruction is necessary"}), 400

    try:
        state_resp = requests.get(AGGREGATOR_URL, timeout=50)
        state_resp.raise_for_status()
        raw_state = extract_json_payload(state_resp.text)
        current_state = normalize_current_state(raw_state)
        timestamp = data.get("timestamp") or time.strftime("%H:%M:%S")

        print("[AGGREGATOR RAW TEXT]:", state_resp.text)
        print("[NORMALIZED STATE]:", current_state)

        try:
            routed = route_v23_prediction(user_instruction, current_state, timestamp)
        except Exception as exc:
            print("[OLLAMA ERROR]:", str(exc))
            fallback = {
                "needsClarification": False,
                "message": "The local model is currently unavailable. Please try again later.",
                "result": []
            }
            return jsonify({
                "error": "LLM unavailable or Ollama failed",
                "fallback": True,
                "intent_result": fallback,
                "summary": fallback["message"],
                "allError": True
            }), 503

        print("[GATE RESULT TEXT]:", routed["gate_raw_response"])
        print("[ROUTE MODE]:", routed["route_mode"])
        print("[LLM RESULT TEXT]:", routed["final_raw_response"])

        try:
            parsed_payload = routed["final_payload"]
        except Exception:
            return jsonify({
                "error": "Model return result can not be parsed into JSON",
                "raw_result": routed["final_raw_response"]
            }), 500

        normalized_payload = normalize_intent_result(parsed_payload or {}, current_state)

        if "rule" in normalized_payload:
            rule_payload = {
                "id": f"rule_{int(time.time())}",
                "trigger": normalized_payload["rule"]["trigger"],
                "action": normalized_payload["rule"]["action"],
                "active": True
            }
            action_payload = rule_payload.get("action", {})
            if "deviceId" not in action_payload:
                for alias in ("device_id", "deviceid", "device"):
                    if alias in action_payload:
                        action_payload["deviceId"] = action_payload[alias]
                        break
            action_device_id = action_payload.get("deviceId", "device")
            return jsonify({
                "LLM_result": routed["final_raw_response"],
                "route_mode": routed["route_mode"],
                "gate_result": routed["gate_raw_response"],
                "rule_payload": rule_payload,
                "summary": format_time_rule_summary(
                    rule_payload["trigger"],
                    rule_payload["action"],
                    user_instruction,
                ),
                "allError": False
            })

        summary_text = summarize_result(normalized_payload)
        return jsonify({
            "intent_result": normalized_payload,
            "route_mode": routed["route_mode"],
            "gate_result": routed["gate_raw_response"],
            "summary": summary_text,
            "allError": False
        })
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route('/confirm-rule', methods=['POST'])
def confirm_rule():
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON body received"}), 400

        rule_payload = data.get("rule_payload")
        if not rule_payload:
            return jsonify({"error": "rule_payload is required"}), 400

        if not rule_payload.get("id") or not rule_payload.get("trigger") or not rule_payload.get("action"):
            return jsonify({"error": "rule_payload missing required fields"}), 400

        rule_resp = requests.post(
            RULE_ENGINE_URL,
            json=rule_payload,
            timeout=10
        )

        try:
            rule_engine_response = rule_resp.json()
        except Exception:
            rule_engine_response = {"raw_text": rule_resp.text}

        if rule_resp.status_code not in [200, 201]:
            return jsonify({
                "error": "rule-engine failed to save rule",
                "rule_engine_status": rule_resp.status_code,
                "rule_engine_response": rule_engine_response
            }), rule_resp.status_code

        return jsonify({
            "message": "Rule saved successfully",
            "rule_engine_status": rule_resp.status_code,
            "rule_engine_response": rule_engine_response
        }), 201
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route('/execute-intent', methods=['POST'])
def execute_intent():
    data = request.get_json() or {}
    results = data.get("result", data.get("results", []))

    dispatch_responses = []
    for item in results:
        payload = {
            "deviceId": item.get("deviceId"),
            "action": item.get("action"),
            "parameters": item.get("parameters") or {}
        }
        try:
            dispatch_resp = requests.post(
                DISPATCHER_URL,
                json=payload,
                timeout=5
            )
            dispatch_responses.append({
                "deviceId": payload.get("deviceId"),
                "status": "success" if dispatch_resp.ok else "failed",
                "response": dispatch_resp.json()
            })
        except Exception as exc:
            dispatch_responses.append({
                "deviceId": payload.get("deviceId"),
                "status": "error",
                "error": str(exc)
            })

    return jsonify({
        "dispatch_results": dispatch_responses
    })


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=PORT)
