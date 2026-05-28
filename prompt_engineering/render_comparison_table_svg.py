import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "experiment_outputs" / "comparison_tables"

MODEL_DIR_KEYS = {
    "qwen2.5:3b": "final_eval",
    "gemma2:2b": "gemma2_eval",
    "gemma3:4b": "gemma3_eval",
    "gemma2:9b": "gemma2_9b_eval",
}

MODELS = [
    {
        "label": "qwen2.5:3b",
        "ordinary": {
            "baseline": ROOT / "experiment_outputs" / "final_eval" / "ordinary" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "final_eval" / "ordinary" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "final_eval" / "ordinary" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "final_eval" / "ordinary" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "final_eval" / "ordinary" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "final_eval" / "ordinary" / "improved_v23_summary.json",
        },
        "rule": {
            "baseline": ROOT / "experiment_outputs" / "final_eval" / "rule" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "final_eval" / "rule" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "final_eval" / "rule" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "final_eval" / "rule" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "final_eval" / "rule" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "final_eval" / "rule" / "improved_v23_summary.json",
        },
    },
    {
        "label": "gemma2:2b",
        "ordinary": {
            "baseline": ROOT / "experiment_outputs" / "gemma2_eval" / "ordinary" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "gemma2_eval" / "ordinary" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "gemma2_eval" / "ordinary" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "gemma2_eval" / "ordinary" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "gemma2_eval" / "ordinary" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "gemma2_eval" / "ordinary" / "improved_v23_summary.json",
        },
        "rule": {
            "baseline": ROOT / "experiment_outputs" / "gemma2_eval" / "rule" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "gemma2_eval" / "rule" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "gemma2_eval" / "rule" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "gemma2_eval" / "rule" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "gemma2_eval" / "rule" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "gemma2_eval" / "rule" / "improved_v23_summary.json",
        },
    },
    {
        "label": "gemma3:4b",
        "ordinary": {
            "baseline": ROOT / "experiment_outputs" / "gemma3_eval" / "ordinary" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "gemma3_eval" / "ordinary" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "gemma3_eval" / "ordinary" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "gemma3_eval" / "ordinary" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "gemma3_eval" / "ordinary" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "gemma3_eval" / "ordinary" / "improved_v23_summary.json",
        },
        "rule": {
            "baseline": ROOT / "experiment_outputs" / "gemma3_eval" / "rule" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "gemma3_eval" / "rule" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "gemma3_eval" / "rule" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "gemma3_eval" / "rule" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "gemma3_eval" / "rule" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "gemma3_eval" / "rule" / "improved_v23_summary.json",
        },
    },
    {
        "label": "gemma2:9b",
        "ordinary": {
            "baseline": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "ordinary" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "ordinary" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "ordinary" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "ordinary" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "gemma2_9b_eval" / "ordinary" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "gemma2_9b_eval" / "ordinary" / "improved_v23_summary.json",
        },
        "rule": {
            "baseline": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "rule" / "baseline_summary.json",
            "improved_v6": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "rule" / "improved_v6_summary.json",
            "improved_v7": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "rule" / "improved_v7_summary.json",
            "improved_v7_2": ROOT / "experiment_outputs" / "gemma2_9b_eval" / "rule" / "improved_v7_2_summary.json",
            "improved_v16_wjy": ROOT / "experiment_outputs" / "v16_wjy_probe" / "gemma2_9b_eval" / "rule" / "improved_v16_wjy_summary.json",
            "improved_v23": ROOT / "experiment_outputs" / "v23_full" / "gemma2_9b_eval" / "rule" / "improved_v23_summary.json",
        },
    },
]

METRICS = ["IU", "DI", "CH", "APC", "OFC", "LC"]

BG = "#f5f7fc"
TEXT = "#2e3a4d"
SUBTEXT = "#6d7b99"
BLUE = "#2f63df"
HEADER_BG = "#dfe8fb"
SECTION_BG = "#cddaf7"
ROW_BORDER = "#c9d4ea"
ROW_BG = "#f8fbff"
ROW_ALT_BG = "#f3f7ff"
WIN_BG = "#d7f5df"
TIE_BG = "#e8eef8"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rate(summary, metric):
    return summary["paper_metrics"][metric]["rate"]


def baseline_path_for(model_label, dataset_name, improved_key):
    if improved_key.startswith("improved_ki"):
        return (
            ROOT
            / "experiment_outputs"
            / "ki_ablation"
            / f"{improved_key}_rerun"
            / model_label
            / dataset_name
            / "baseline_summary.json"
        )
    model_dir = MODEL_DIR_KEYS[model_label]
    return ROOT / "experiment_outputs" / model_dir / dataset_name / "baseline_summary.json"


def improved_path_for(model_label, dataset_name, improved_key):
    if improved_key.startswith("improved_ki"):
        return (
            ROOT
            / "experiment_outputs"
            / "ki_ablation"
            / f"{improved_key}_rerun"
            / model_label
            / dataset_name
            / f"{improved_key}_summary.json"
        )

    for model in MODELS:
        if model["label"] == model_label:
            return model[dataset_name][improved_key]

    raise KeyError(f"Unknown model label: {model_label}")


def build_sections(improved_key):
    prompt_display = improved_key.replace("improved_", "").replace("_", ".")
    sections = []
    for dataset_name in ["ordinary", "rule"]:
        rows = []
        for model in MODELS:
            baseline_path = baseline_path_for(model["label"], dataset_name, improved_key)
            improved_path = improved_path_for(model["label"], dataset_name, improved_key)
            if not baseline_path.exists() or not improved_path.exists():
                continue
            baseline_summary = load_json(baseline_path)
            improved_summary = load_json(improved_path)
            rows.append(
                {
                    "model": model["label"],
                    "prompt": "baseline",
                    "metrics": {metric: rate(baseline_summary, metric) for metric in METRICS},
                }
            )
            rows.append(
                {
                    "model": model["label"],
                    "prompt": prompt_display,
                    "metrics": {metric: rate(improved_summary, metric) for metric in METRICS},
                }
            )
        sections.append(
            {
                "title": "Ordinary Dataset" if dataset_name == "ordinary" else "Rule Dataset",
                "rows": rows,
            }
        )
    return sections


def esc(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def rounded_rect(x, y, w, h, fill, stroke="none", sw=1, rx=16):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def svg_text(x, y, text, size, fill, weight="400"):
    return (
        f'<text x="{x}" y="{y}" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}">{esc(text)}</text>'
    )


def render_table(output_path, improved_key):
    sections = build_sections(improved_key)
    prompt_label = improved_key.replace("improved_", "").replace("_", ".").upper()
    width = 1600
    left = 50
    top = 48
    content_width = 1240
    row_h = 56
    section_h = 44
    header_h = 54
    group_gap = 10
    section_gap = 24
    total_rows = sum(len(section["rows"]) for section in sections)
    model_count = max((len(section["rows"]) // 2 for section in sections), default=0)
    height = (
        top + 86 + 34
        + len(sections) * (section_h + header_h + 10)
        + total_rows * row_h
        + model_count * group_gap * len(sections)
        + section_gap
        + 140
    )

    columns = [
        ("Model", 210),
        ("Prompt", 110),
        ("IU", 145),
        ("DI", 145),
        ("CH", 145),
        ("APC", 145),
        ("OFC", 145),
        ("LC", 145),
    ]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        rounded_rect(0, 0, width, height, BG, rx=0),
        svg_text(left, top, f"Baseline vs {prompt_label}: Qwen / Gemma Experimental Metrics Comparison", 32, TEXT, "700"),
        svg_text(left, top + 42, "Datasets: Ordinary Instructions and Rule Instructions | Metrics: IU, DI, CH, APC, OFC, LC | Higher is better", 18, SUBTEXT),
    ]

    y = top + 76
    for section in sections:
        parts.append(rounded_rect(left, y, content_width, section_h, SECTION_BG, rx=14))
        parts.append(svg_text(left + 16, y + 29, section["title"], 20, BLUE, "600"))
        y += section_h + 14

        parts.append(rounded_rect(left, y, content_width, header_h, HEADER_BG, rx=14))
        cursor_x = left + 12
        for label, col_w in columns:
            parts.append(svg_text(cursor_x, y + 34, label, 18, TEXT, "600"))
            cursor_x += col_w
        y += header_h + 10

        for row_index, row in enumerate(section["rows"]):
            if row_index % 2 == 0:
                parts.append(rounded_rect(left, y, content_width, row_h * 2, ROW_BG, stroke=ROW_BORDER, sw=1, rx=16))

            fill = ROW_BG if row["prompt"] == "baseline" else ROW_ALT_BG
            parts.append(f'<rect x="{left + 2}" y="{y}" width="{content_width - 4}" height="{row_h}" fill="{fill}"/>')

            cursor_x = left + 12
            parts.append(svg_text(cursor_x, y + 35, row["model"], 17, TEXT, "500"))
            cursor_x += columns[0][1]
            prompt_fill = BLUE if row["prompt"] != "baseline" else TEXT
            prompt_weight = "600" if row["prompt"] != "baseline" else "500"
            parts.append(svg_text(cursor_x, y + 35, row["prompt"], 17, prompt_fill, prompt_weight))
            cursor_x += columns[1][1]

            peer = section["rows"][row_index + 1] if row["prompt"] == "baseline" else section["rows"][row_index - 1]
            metric_w = columns[2][1]
            for metric in METRICS:
                value = row["metrics"][metric]
                peer_value = peer["metrics"][metric]
                cell_fill = None
                if abs(value - peer_value) < 1e-9:
                    cell_fill = TIE_BG
                elif value > peer_value:
                    cell_fill = WIN_BG
                if cell_fill is not None:
                    parts.append(rounded_rect(cursor_x - 8, y + 6, metric_w - 12, row_h - 12, cell_fill, rx=11))
                parts.append(svg_text(cursor_x, y + 35, f"{value:.4f}", 17, TEXT, "500"))
                cursor_x += metric_w

            y += row_h
            if row["prompt"] != "baseline":
                y += group_gap

        y += section_gap

    parts.append(rounded_rect(left, y, 20, 20, WIN_BG, rx=5))
    parts.append(svg_text(left + 32, y + 16, f"Green cell: better within the same model (baseline vs {prompt_label.lower()})", 18, SUBTEXT))
    y += 30
    parts.append(rounded_rect(left, y, 20, 20, TIE_BG, rx=5))
    parts.append(svg_text(left + 32, y + 16, "Gray cell: tie within the same model", 18, SUBTEXT))
    y += 38
    parts.append(svg_text(left, y + 16, "Source: local Ollama evaluation summaries already generated in this project workspace.", 18, SUBTEXT))
    parts.append("</svg>")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(parts), encoding="utf-8")


def main():
    improved_key = sys.argv[1] if len(sys.argv) > 1 else "improved_v6"
    output_path = OUTPUT_DIR / f"baseline_vs_{improved_key.replace('improved_', '')}_qwen_gemma_metrics.svg"
    render_table(output_path, improved_key)
    print(output_path)


if __name__ == "__main__":
    main()
