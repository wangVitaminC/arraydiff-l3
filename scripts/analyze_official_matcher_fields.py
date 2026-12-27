#!/usr/bin/env python3
"""Offline field-level comparison of official api_matcher outputs.

Reads the five existing 16-API calibration outputs and the official
deepseek-chat reference YAMLs.  It performs no network or LLM calls and never
writes to the reference or model output directories.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

APIS = [
    "sum",
    "mean",
    "sort",
    "conv",
    "zeros",
    "ones",
    "diag",
    "reshape",
    "transpose",
    "all",
    "diff",
    "trace",
    "max",
    "eye",
    "inv",
    "sin",
]

MODEL_SPECS = [
    {
        "key": "deepseek",
        "model_name": "deepseek-flash",
        "output_dir": "results/official_matcher_calib_20261226/real_5models_20261226/deepseek/output",
    },
    {
        "key": "dashscope",
        "model_name": "qwen3.8-flash",
        "output_dir": "results/official_matcher_calib_20261226/real_5models_retry_20261226/dashscope/output",
    },
    {
        "key": "zhipu",
        "model_name": "glm-5.3-flash",
        "output_dir": "results/official_matcher_calib_20261226/real_5models_retry_20261226/zhipu/output",
    },
    {
        "key": "ark",
        "model_name": "doubao-seed-2-2-turbo-261215",
        "output_dir": "results/official_matcher_calib_20261226/real_5models_retry_20261226/ark/output",
    },
    {
        "key": "moonshot",
        "model_name": "kimi-k3",
        "output_dir": "results/official_matcher_calib_20261226/real_5models_moonshot_fill_20261226/moonshot/combined_output",
    },
]

DEFAULT_REFERENCE_DIR = (
    "artifact/extracted/array_diff_artifact/rq1/deepseek-chat/exp_1"
)
DEFAULT_OUTPUT_DIR = (
    "results/official_matcher_calib_20261226/field_level_analysis_20261227"
)

SCALAR_FIELDS = [
    "name",
    "html_filename",
    "parameters",
    "corresponding_numpy_api",
]

TOP_LEVEL_BOOLEAN_KEYS = {
    "optional_parameters_order": "optional_parameters_order_exact",
    "optional_parameters_set": "optional_parameters_set_exact",
    "top_level_keys_set": "top_level_keys_set_exact",
    "requirements_presence": "requirements_presence_exact",
    "requirements_list": "requirements_list_exact",
    "req_name_sequence": "req_name_sequence_exact",
    "req_name_set": "req_name_set_exact",
}


def load_yaml(path: Path) -> tuple[bool, Any, str | None]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return True, data, None
    except Exception as exc:  # YAML parse failure is a reported outcome.
        lines = str(exc).splitlines()
        message = lines[0] if lines else ""
        return False, None, f"{type(exc).__name__}: {message}"


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def raw_mapping_value(text: str) -> str | None:
    match = re.search(r"^corresponding_numpy_api:\s*(.*?)\s*$", text, re.MULTILINE)
    if not match:
        return None
    value = match.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    return value


def requirement_names(entries: list[Any]) -> list[str]:
    names: list[str] = []
    for entry in entries:
        if isinstance(entry, dict):
            names.append(str(entry.get("name")))
        else:
            names.append(str(entry))
    return names


def requirement_map(entries: list[Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if isinstance(entry, dict):
            result[str(entry.get("name"))] = entry
    return result


def compare_record(
    model: dict[str, str],
    api: str,
    reference_dir: Path,
    repo_root: Path,
) -> dict[str, Any]:
    output_path = repo_root / model["output_dir"] / f"{api}.yaml"
    reference_path = reference_dir / f"{api}.yaml"
    reference_text = reference_path.read_text(encoding="utf-8")
    output_text = output_path.read_text(encoding="utf-8")

    ref_ok, ref_data, ref_error = load_yaml(reference_path)
    out_ok, out_data, out_error = load_yaml(output_path)
    if not ref_ok:
        raise RuntimeError(f"Reference YAML failed to parse: {reference_path}: {ref_error}")
    ref_raw_mapping = raw_mapping_value(reference_text)
    out_raw_mapping = raw_mapping_value(output_text)

    record: dict[str, Any] = {
        "model_key": model["key"],
        "model_name": model["model_name"],
        "api": api,
        "output_file": str(output_path.relative_to(repo_root)).replace("\\", "/"),
        "reference_file": str(reference_path.relative_to(repo_root)).replace("\\", "/"),
        "raw_exact": reference_text == output_text,
        "raw_corresponding_numpy_api_exact": (
            ref_raw_mapping is not None
            and out_raw_mapping is not None
            and ref_raw_mapping == out_raw_mapping
        ),
        "parse_ok": out_ok,
        "parse_error": out_error,
        "parsed_exact": False,
    }

    if not out_ok:
        return record

    ref_empty = not isinstance(ref_data, dict)
    out_empty = not isinstance(out_data, dict)
    if ref_empty or out_empty:
        record["parsed_exact"] = ref_data == out_data
        record["non_mapping_yaml"] = True
        return record

    record["parsed_exact"] = ref_data == out_data
    record["top_level_keys_set_exact"] = set(ref_data) == set(out_data)
    record["field_exact"] = {
        field: (field in ref_data and field in out_data and ref_data[field] == out_data[field])
        for field in SCALAR_FIELDS
    }
    record["field_exact"]["optional_parameters_presence"] = (
        ("optional_parameters" in ref_data)
        == ("optional_parameters" in out_data)
    )
    ref_optional = ref_data.get("optional_parameters", [])
    out_optional = out_data.get("optional_parameters", [])
    record["optional_parameters_order_exact"] = ref_optional == out_optional
    record["optional_parameters_set_exact"] = set(ref_optional or []) == set(out_optional or [])

    ref_req_raw = ref_data.get("optional_parameter_requirements", []) or []
    out_req_raw = out_data.get("optional_parameter_requirements", []) or []
    record["requirements_presence_exact"] = (
        ("optional_parameter_requirements" in ref_data)
        == ("optional_parameter_requirements" in out_data)
    )
    record["requirements_list_exact"] = ref_req_raw == out_req_raw
    ref_req_names = requirement_names(ref_req_raw)
    out_req_names = requirement_names(out_req_raw)
    record["req_name_sequence_exact"] = ref_req_names == out_req_names
    record["req_name_set_exact"] = set(ref_req_names) == set(out_req_names)
    record["req_ref_count"] = len(ref_req_names)
    record["req_model_count"] = len(out_req_names)

    ref_by_name = requirement_map(ref_req_raw)
    out_by_name = requirement_map(out_req_raw)
    matched_names = [name for name in ref_by_name if name in out_by_name]
    missing_names = [name for name in ref_by_name if name not in out_by_name]
    extra_names = [name for name in out_by_name if name not in ref_by_name]
    record["req_matched_count"] = len(matched_names)
    record["req_missing_names"] = missing_names
    record["req_extra_names"] = extra_names

    type_exact = 0
    type_mismatch_names: list[str] = []
    desc_exact = 0
    desc_ws_exact = 0
    similarities: list[float] = []
    for name in matched_names:
        ref_entry = ref_by_name[name]
        out_entry = out_by_name[name]
        if ref_entry.get("type") == out_entry.get("type"):
            type_exact += 1
        else:
            type_mismatch_names.append(name)
        ref_desc = ref_entry.get("description")
        out_desc = out_entry.get("description")
        if ref_desc == out_desc:
            desc_exact += 1
        if normalize_text(ref_desc) == normalize_text(out_desc):
            desc_ws_exact += 1
        similarities.append(
            difflib.SequenceMatcher(
                None, normalize_text(ref_desc), normalize_text(out_desc)
            ).ratio()
        )
    record["req_type_exact_count"] = type_exact
    record["req_type_mismatch_names"] = type_mismatch_names
    record["req_desc_exact_count"] = desc_exact
    record["req_desc_ws_normalized_count"] = desc_ws_exact
    record["req_desc_similarity_sum"] = round(sum(similarities), 6)
    record["req_desc_similarity_mean"] = (
        round(sum(similarities) / len(similarities), 6) if similarities else None
    )
    record["req_desc_similarity_min"] = (
        round(min(similarities), 6) if similarities else None
    )
    return record


def pct(numerator: int | float, denominator: int | float) -> float | None:
    if denominator == 0:
        return None
    return round(100.0 * numerator / denominator, 2)


def aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    parse_ok_records = [record for record in records if record["parse_ok"]]
    parsed_ok = len(parse_ok_records)
    field_names = [
        "name",
        "html_filename",
        "parameters",
        "corresponding_numpy_api",
        "optional_parameters_presence",
        "optional_parameters_order",
        "optional_parameters_set",
        "top_level_keys_set",
        "requirements_presence",
        "requirements_list",
        "req_name_sequence",
        "req_name_set",
    ]
    field_counts = {}
    for field in field_names:
        count = 0
        for record in parse_ok_records:
            if field in TOP_LEVEL_BOOLEAN_KEYS:
                count += int(record.get(TOP_LEVEL_BOOLEAN_KEYS[field], False))
            else:
                count += int(record.get("field_exact", {}).get(field, False))
        field_counts[field] = count

    ref_total = sum(r.get("req_ref_count", 0) for r in parse_ok_records)
    model_total = sum(r.get("req_model_count", 0) for r in parse_ok_records)
    matched_total = sum(r.get("req_matched_count", 0) for r in parse_ok_records)
    missing_total = sum(len(r.get("req_missing_names", [])) for r in parse_ok_records)
    extra_total = sum(len(r.get("req_extra_names", [])) for r in parse_ok_records)
    type_exact = sum(r.get("req_type_exact_count", 0) for r in parse_ok_records)
    desc_exact = sum(r.get("req_desc_exact_count", 0) for r in parse_ok_records)
    desc_ws = sum(r.get("req_desc_ws_normalized_count", 0) for r in parse_ok_records)
    sim_sum = sum(r.get("req_desc_similarity_sum", 0.0) for r in parse_ok_records)
    precision = (matched_total / model_total) if model_total else None
    recall = (matched_total / ref_total) if ref_total else None
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and (precision + recall) > 0
        else None
    )

    return {
        "records": total,
        "raw_exact": sum(int(r["raw_exact"]) for r in records),
        "raw_exact_pct": pct(sum(int(r["raw_exact"]) for r in records), total),
        "raw_corresponding_numpy_api_exact": sum(
            int(r["raw_corresponding_numpy_api_exact"]) for r in records
        ),
        "raw_corresponding_numpy_api_exact_pct": pct(
            sum(int(r["raw_corresponding_numpy_api_exact"]) for r in records), total
        ),
        "parse_ok": parsed_ok,
        "parse_ok_pct": pct(parsed_ok, total),
        "parsed_exact": sum(int(r["parsed_exact"]) for r in parse_ok_records),
        "parsed_exact_of_parseable_pct": pct(
            sum(int(r["parsed_exact"]) for r in parse_ok_records), parsed_ok
        ),
        "parsed_exact_of_total_pct": pct(
            sum(int(r["parsed_exact"]) for r in parse_ok_records), total
        ),
        "field_exact_counts": field_counts,
        "field_exact_denominator": parsed_ok,
        "requirements": {
            "ref_total": ref_total,
            "model_total": model_total,
            "matched_total": matched_total,
            "missing_total": missing_total,
            "extra_total": extra_total,
            "name_precision": round(precision, 6) if precision is not None else None,
            "name_recall": round(recall, 6) if recall is not None else None,
            "name_f1": round(f1, 6) if f1 is not None else None,
            "type_exact": type_exact,
            "type_accuracy_pct": pct(type_exact, matched_total),
            "desc_exact": desc_exact,
            "desc_exact_pct": pct(desc_exact, matched_total),
            "desc_ws_normalized": desc_ws,
            "desc_ws_normalized_pct": pct(desc_ws, matched_total),
            "desc_lexical_similarity_mean": (
                round(sim_sum / matched_total, 6) if matched_total else None
            ),
        },
    }


def write_outputs(
    output_dir: Path,
    repo_root: Path,
    reference_dir: Path,
    records: list[dict[str, Any]],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    overall = aggregate(records)
    per_model: list[dict[str, Any]] = []
    for model in MODEL_SPECS:
        subset = [r for r in records if r["model_key"] == model["key"]]
        entry = aggregate(subset)
        entry["model_key"] = model["key"]
        entry["model_name"] = model["model_name"]
        entry["output_dir"] = model["output_dir"]
        per_model.append(entry)
    per_api: list[dict[str, Any]] = []
    for api in APIS:
        subset = [r for r in records if r["api"] == api]
        entry = aggregate(subset)
        entry["api"] = api
        per_api.append(entry)
    parse_failures = [
        {
            "model_key": r["model_key"],
            "model_name": r["model_name"],
            "api": r["api"],
            "output_file": r["output_file"],
            "parse_error": r["parse_error"],
        }
        for r in records
        if not r["parse_ok"]
    ]

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "reference_dir": str(reference_dir.relative_to(repo_root)).replace("\\", "/"),
        "apis": APIS,
        "models": [
            {
                "model_key": model["key"],
                "model_name": model["model_name"],
                "output_dir": model["output_dir"],
            }
            for model in MODEL_SPECS
        ],
        "overall": overall,
        "per_model": per_model,
        "per_api": per_api,
        "parse_failures": parse_failures,
    }
    (output_dir / "field_level_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "field_level_records.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    field_columns = [
        ("name", "name"),
        ("html_filename", "html_filename"),
        ("parameters", "parameters"),
        ("optional_parameters_presence", "optional_parameters_presence"),
        ("optional_parameters_set", "optional_parameters_set"),
        ("optional_parameters_order", "optional_parameters_order"),
        ("corresponding_numpy_api", "corresponding_numpy_api"),
        ("top_level_keys_set", "top_level_keys_set"),
        ("requirements_presence", "requirements_presence"),
        ("requirements_list", "requirements_list"),
        ("req_name_set", "req_name_set"),
        ("req_name_sequence", "req_name_sequence"),
    ]
    csv_fields = [
        "model_key",
        "model_name",
        "records",
        "raw_exact",
        "raw_exact_pct",
        "raw_corresponding_numpy_api_exact",
        "raw_corresponding_numpy_api_exact_pct",
        "parse_ok",
        "parse_ok_pct",
        "parsed_exact",
        "parsed_exact_of_parseable_pct",
        "parsed_exact_of_total_pct",
    ] + [name for _, name in field_columns] + [
        "req_ref_total",
        "req_model_total",
        "req_matched_total",
        "req_missing_total",
        "req_extra_total",
        "req_name_precision",
        "req_name_recall",
        "req_name_f1",
        "req_type_exact",
        "req_type_accuracy_pct",
        "req_desc_exact",
        "req_desc_exact_pct",
        "req_desc_ws_normalized",
        "req_desc_ws_normalized_pct",
        "req_desc_lexical_similarity_mean",
    ]

    def csv_row(entry: dict[str, Any]) -> dict[str, Any]:
        row = {
            key: entry.get(key)
            for key in csv_fields
            if key not in {
                "req_ref_total",
                "req_model_total",
                "req_matched_total",
                "req_missing_total",
                "req_extra_total",
                "req_name_precision",
                "req_name_recall",
                "req_name_f1",
                "req_type_exact",
                "req_type_accuracy_pct",
                "req_desc_exact",
                "req_desc_exact_pct",
                "req_desc_ws_normalized",
                "req_desc_ws_normalized_pct",
                "req_desc_lexical_similarity_mean",
            }
        }
        for field, column in field_columns:
            row[column] = entry["field_exact_counts"].get(field, 0)
        req = entry["requirements"]
        row.update(
            {
                "req_ref_total": req["ref_total"],
                "req_model_total": req["model_total"],
                "req_matched_total": req["matched_total"],
                "req_missing_total": req["missing_total"],
                "req_extra_total": req["extra_total"],
                "req_name_precision": req["name_precision"],
                "req_name_recall": req["name_recall"],
                "req_name_f1": req["name_f1"],
                "req_type_exact": req["type_exact"],
                "req_type_accuracy_pct": req["type_accuracy_pct"],
                "req_desc_exact": req["desc_exact"],
                "req_desc_exact_pct": req["desc_exact_pct"],
                "req_desc_ws_normalized": req["desc_ws_normalized"],
                "req_desc_ws_normalized_pct": req["desc_ws_normalized_pct"],
                "req_desc_lexical_similarity_mean": req["desc_lexical_similarity_mean"],
            }
        )
        return row

    for filename, entries, key_field in [
        ("field_level_per_model.csv", per_model, "model_key"),
        ("field_level_per_api.csv", per_api, "api"),
    ]:
        with (output_dir / filename).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[key_field] + csv_fields[1:] if key_field == "model_key" else ["api"] + csv_fields[2:])
            writer.writeheader()
            for entry in entries:
                row = csv_row(entry)
                if key_field == "api":
                    row["api"] = entry["api"]
                writer.writerow({key: row.get(key) for key in writer.fieldnames})

    # Human-readable Markdown report.
    lines: list[str] = []
    lines.append("# 官方 api_matcher 输出字段级分析")
    lines.append("")
    lines.append(f"- 参考目录：`{summary['reference_dir']}`")
    lines.append(
        f"- 对比对象：5 个模型 × 16 个 API = {overall['records']} 个 YAML 文件（离线只读；无 API 调用）"
    )
    lines.append("")
    lines.append("## 总体结果")
    lines.append("")
    lines.append(
        f"- 原始文本完全一致：**{overall['raw_exact']}/{overall['records']}**"
        f"（{overall['raw_exact_pct']}%）"
    )
    lines.append(
        f"- 原始文本中 `corresponding_numpy_api` 一致：**{overall['raw_corresponding_numpy_api_exact']}/{overall['records']}**"
        f"（{overall['raw_corresponding_numpy_api_exact_pct']}%，包含无法解析的 YAML）"
    )
    lines.append(
        f"- 可被 PyYAML 解析：**{overall['parse_ok']}/{overall['records']}**"
        f"（{overall['parse_ok_pct']}%）；解析失败：{len(parse_failures)} 个"
    )
    for failure in parse_failures:
        lines.append(
            f"  - `{failure['model_key']}:{failure['api']}`：{failure['parse_error']}"
        )
    lines.append(
        f"- 解析后结构完全一致：**{overall['parsed_exact']}/{overall['parse_ok']}**"
        f"（可解析文件口径 {overall['parsed_exact_of_parseable_pct']}%；"
        f"全部文件口径 {overall['parsed_exact_of_total_pct']}%）"
    )
    lines.append("")
    lines.append("### 字段级一致数（分母为可解析文件数）")
    lines.append("")
    lines.append("| 字段 | 一致数 | 一致率 |")
    lines.append("|---|---:|---:|")
    denom = overall["field_exact_denominator"]
    for field, _ in field_columns:
        count = overall["field_exact_counts"][field]
        lines.append(f"| `{field}` | {count}/{denom} | {pct(count, denom)}% |")
    lines.append("")
    req = overall["requirements"]
    lines.append("### `optional_parameter_requirements` 细项")
    lines.append("")
    lines.append(
        f"- 需求名称集合匹配：参考 {req['ref_total']} 个，模型 {req['model_total']} 个，"
        f"按名称匹配 {req['matched_total']} 个，缺失 {req['missing_total']} 个，多出 {req['extra_total']} 个"
    )
    lines.append(
        f"- 需求名称 micro P/R/F1：**{req['name_precision']}/{req['name_recall']}/{req['name_f1']}**"
    )
    lines.append(
        f"- 匹配需求上的 `type` 一致：**{req['type_exact']}/{req['matched_total']}**"
        f"（{req['type_accuracy_pct']}%）"
    )
    lines.append(
        f"- 匹配需求上的 `description` 精确一致：**{req['desc_exact']}/{req['matched_total']}**"
        f"（{req['desc_exact_pct']}%）"
    )
    lines.append(
        f"- `description` 仅空白规范化后一致：**{req['desc_ws_normalized']}/{req['matched_total']}**"
        f"（{req['desc_ws_normalized_pct']}%）；词面相似度均值（非语义判定）："
        f"**{req['desc_lexical_similarity_mean']}**"
    )
    lines.append("")
    lines.append("## 分模型")
    lines.append("")
    lines.append(
        "| 模型 | 原始一致 | 可解析 | 解析后一致/可解析 | optional 集合一致 | 需求名称集合一致 | 需求顺序一致 | 需求列表一致 | 需求 P/R/F1 | 类型一致/匹配 | 描述精确一致/匹配 | 词面相似度均值 |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for entry in per_model:
        req_entry = entry["requirements"]
        fields = entry["field_exact_counts"]
        lines.append(
            "| {model} | {raw}/{n} | {ok}/{n} | {parsed}/{ok} | {opt}/{ok} | {names}/{ok} | {seq}/{ok} | {req_list}/{ok} | {p}/{r}/{f} | {type_exact}/{matched} | {desc_exact}/{matched} | {sim} |".format(
                model=entry["model_name"],
                raw=entry["raw_exact"],
                n=entry["records"],
                ok=entry["parse_ok"],
                parsed=entry["parsed_exact"],
                opt=fields["optional_parameters_set"],
                names=fields["req_name_set"],
                seq=fields["req_name_sequence"],
                req_list=fields["requirements_list"],
                p=req_entry["name_precision"],
                r=req_entry["name_recall"],
                f=req_entry["name_f1"],
                type_exact=req_entry["type_exact"],
                matched=req_entry["matched_total"],
                desc_exact=req_entry["desc_exact"],
                sim=req_entry["desc_lexical_similarity_mean"],
            )
        )
    lines.append("")
    lines.append("## 分 API")
    lines.append("")
    lines.append(
        "| API | 原始一致/5 | 可解析/5 | 解析后一致/可解析 | optional_parameters 集合一致 | 需求名称集合一致 | 缺失/多出需求名称数 | 类型一致/匹配 | 描述精确一致/匹配 |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for entry in per_api:
        req_entry = entry["requirements"]
        lines.append(
            "| {api} | {raw}/5 | {ok}/5 | {parsed}/{ok} | {opt}/{ok} | {names}/{ok} | {missing}/{extra} | {type_exact}/{matched} | {desc_exact}/{matched} |".format(
                api=entry["api"],
                raw=entry["raw_exact"],
                ok=entry["parse_ok"],
                parsed=entry["parsed_exact"],
                opt=entry["field_exact_counts"]["optional_parameters_set"],
                names=entry["field_exact_counts"]["req_name_set"],
                missing=req_entry["missing_total"],
                extra=req_entry["extra_total"],
                type_exact=req_entry["type_exact"],
                matched=req_entry["matched_total"],
                desc_exact=req_entry["desc_exact"],
            )
        )
    lines.append("")
    lines.append("## 说明")
    lines.append("")
    lines.append(
        "- `raw_exact` 是原始文本精确比较（保留键顺序/换行/描述措辞差异）；`parsed_exact` 是 PyYAML 解析后的字典完全相等。"
    )
    lines.append(
        "- 字段级统计只对 `parse_ok` 的 YAML 计算；解析失败样本单列，不纳入解析字段分母。"
    )
    lines.append(
        "- `optional_parameters_set` 忽略列表顺序；`optional_parameters_order` 保留顺序；缺失键与空集合按空集合处理但 `optional_parameters_presence` 单独记录。"
    )
    lines.append(
        "- `description` 的 `词面相似度` 使用标准库 `difflib.SequenceMatcher` 计算，只是措辞差异描述，不是语义正确性判定。"
    )
    lines.append("")
    (output_dir / "field_level_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parents[1]),
        help="Repository root (default: parent of scripts/)",
    )
    parser.add_argument(
        "--reference-dir",
        default=DEFAULT_REFERENCE_DIR,
        help="Official deepseek-chat exp_1 reference directory, relative to repo root",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory, relative to repo root",
    )
    args = parser.parse_args()
    repo_root = Path(args.repo_root).resolve()
    reference_dir = repo_root / args.reference_dir
    output_dir = repo_root / args.output_dir

    for model in MODEL_SPECS:
        model_dir = repo_root / model["output_dir"]
        if not model_dir.is_dir():
            raise FileNotFoundError(f"Missing model output directory: {model_dir}")
    if not reference_dir.is_dir():
        raise FileNotFoundError(f"Missing reference directory: {reference_dir}")

    records: list[dict[str, Any]] = []
    for model in MODEL_SPECS:
        for api in APIS:
            records.append(compare_record(model, api, reference_dir, repo_root))
    write_outputs(output_dir, repo_root, reference_dir, records)
    summary = aggregate(records)
    print(
        f"records={summary['records']} raw_exact={summary['raw_exact']} "
        f"parse_ok={summary['parse_ok']} parsed_exact={summary['parsed_exact']} "
        f"req_name_f1={summary['requirements']['name_f1']} "
        f"type_acc={summary['requirements']['type_accuracy_pct']} "
        f"desc_exact_pct={summary['requirements']['desc_exact_pct']}"
    )
    print(f"wrote {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
