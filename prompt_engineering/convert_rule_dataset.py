import json
from pathlib import Path


ROOT = Path("/Users/lty/Desktop/smartintent-main_fixed/prompt_engineering")
SOURCE_PATH = ROOT / "WJY_modified" / "dataset_rule_en.jsonl"
TARGET_PATH = ROOT / "dataset" / "dataset_rule_en.jsonl"


def convert_record(record):
    reference_output = record.get("reference_output", {})
    result = reference_output.get("result", [])

    converted = []
    for item in result:
        rule = item.get("rule")
        if not rule:
            continue
        converted.append({
            "input": record["input"],
            "reference_output": {
                "rule": rule,
            },
        })
    return converted


def main():
    converted_records = []
    skipped_lines = []
    with SOURCE_PATH.open("r", encoding="utf-8") as source_file:
        for line_number, line in enumerate(source_file, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
                converted = convert_record(record)
                if not converted:
                    skipped_lines.append(line_number)
                    continue
                converted_records.extend(converted)
            except Exception as exc:  # noqa: BLE001
                raise ValueError(f"Failed to convert line {line_number}: {exc}") from exc

    with TARGET_PATH.open("w", encoding="utf-8") as target_file:
        for record in converted_records:
            target_file.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Converted {len(converted_records)} records to {TARGET_PATH}")
    if skipped_lines:
        print(f"Skipped non-rule lines: {skipped_lines}")


if __name__ == "__main__":
    main()
