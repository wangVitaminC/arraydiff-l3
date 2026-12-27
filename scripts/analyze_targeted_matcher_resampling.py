#!/usr/bin/env python3
"""Offline analysis for the targeted 2-model x 4-API matcher resampling.

Compares the new resampled YAMLs with both the official reference and each
model's existing baseline output. No network or LLM calls are made.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyze_official_matcher_fields import (
    load_yaml,
    normalize_text,
    raw_mapping_value,
    requirement_map,
    requirement_names,
)

APIS = ["mean", "diff", "diag", "reshape"]
MODEL_SPECS = [
    {
        "key": "deepseek",
        "model_name": "deepseek-flash",
        "baseline_dir": "results/official_matcher_calib_20261226/real_5models_20261226/deepseek/output",
    },
    {
        "key": "dashscope",
        "model_name": "qwen3.8-flash",
        "baseline_dir": "results/official_matcher_calib_20261226/real_5models_retry_20261226/dashscope/output",
    },
]
DEFAULT_REFERENCE_DIR = "artifact/extracted/array_diff_artifact/rq1/deepseek-chat/exp_1"
DEFAULT_TARGET_DIR = "results/official_matcher_calib_20261226/targeted_4api_20261227"
DEFAULT_OUTPUT_DIR = DEFAULT_TARGET_DIR + "/field_level_analysis"
SCALAR_FIELDS = ["name", "html_filename", "parameters", "corresponding_numpy_api"]


def _ordered_common(sequence: list[str], allowed: set[str]) -> list[str]:
    return [item for item in sequence if item in allowed]


def _token_value(usage: dict[str, Any], key: str) -> int:
    value = usage.get(key)
    if isinstance(value, int):
        return value
    if key == "reasoning_tokens":
        details = usage.get("completion_tokens_details")
        if isinstance(details, dict) and isinstance(details.get("reasoning_tokens"), int):
            return details["reasoning_tokens"]
    return 0


def profile_yaml(path: Path, reference_path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    ref_text = reference_path.read_text(encoding="utf-8")
    ref_ok, ref_data, ref_error = load_yaml(reference_path)
    if not ref_ok:
        raise RuntimeError(f"Reference YAML failed to parse: {reference_path}: {ref_error}")
    ok, data, error = load_yaml(path)

    profile: dict[str, Any] = {
        "parse_ok": ok,
        "parse_error": error,
        "raw_exact": text == ref_text,
        "raw_corresponding_numpy_api_exact": (
            raw_mapping_value(ref_text) is not None
            and raw_mapping_value(ref_text) == raw_mapping_value(text)
        ),
        "parsed_exact": False,
        "scalar_field_exact": {},
        "optional_parameters_presence_exact": False,
        "optional_parameters_ref": [],
        "optional_parameters_model": [],
        "optional_missing": [],
        "optional_extra": [],
        "optional_common_order_changed": False,
        "optional_order_exact": False,
        "requirements_presence_exact": False,
        "requirements_list_exact": False,
        "req_ref_names": [],
        "req_model_names": [],
        "req_missing": [],
        "req_extra": [],
        "req_common_order_changed": False,
        "req_name_sequence_exact": False,
        "req_name_set_exact": False,
        "req_matched_count": 0,
        "req_type_mismatch": [],
        "req_desc_exact_names": [],
        "req_desc_exact_count": 0,
        "req_desc_ws_count": 0,
        "req_desc_similarity_mean": None,
        "main_categories": [],
    }
    if not ok:
        profile["main_categories"] = ["parse_failure"]
        return profile

    ref_empty = not isinstance(ref_data, dict)
    out_empty = not isinstance(data, dict)
    if ref_empty or out_empty:
        profile["parsed_exact"] = ref_data == data
        if ref_data != data:
            profile["main_categories"] = ["non_mapping_mismatch"]
        return profile

    profile["parsed_exact"] = ref_data == data
    profile["scalar_field_exact"] = {
        field: (field in ref_data and field in data and ref_data[field] == data[field])
        for field in SCALAR_FIELDS
    }
    categories: set[str] = {
        f"scalar_mismatch:{field}"
        for field, exact in profile["scalar_field_exact"].items()
        if not exact
    }

    ref_optional = [str(x) for x in (ref_data.get("optional_parameters", []) or [])]
    out_optional = [str(x) for x in (data.get("optional_parameters", []) or [])]
    profile["optional_parameters_ref"] = ref_optional
    profile["optional_parameters_model"] = out_optional
    profile["optional_parameters_presence_exact"] = (
        ("optional_parameters" in ref_data) == ("optional_parameters" in data)
    )
    if not profile["optional_parameters_presence_exact"]:
        categories.add("optional_presence_changed")
    missing_opt = [name for name in ref_optional if name not in out_optional]
    extra_opt = [name for name in out_optional if name not in ref_optional]
    profile["optional_missing"] = missing_opt
    profile["optional_extra"] = extra_opt
    categories.update(f"optional_missing:{name}" for name in missing_opt)
    categories.update(f"optional_extra:{name}" for name in extra_opt)
    common_opt = set(ref_optional) & set(out_optional)
    profile["optional_common_order_changed"] = (
        _ordered_common(ref_optional, common_opt) != _ordered_common(out_optional, common_opt)
    )
    profile["optional_order_exact"] = ref_optional == out_optional
    if profile["optional_common_order_changed"]:
        categories.add("optional_order_changed")

    ref_req_raw = ref_data.get("optional_parameter_requirements", []) or []
    out_req_raw = data.get("optional_parameter_requirements", []) or []
    profile["requirements_presence_exact"] = (
        ("optional_parameter_requirements" in ref_data)
        == ("optional_parameter_requirements" in data)
    )
    if not profile["requirements_presence_exact"]:
        categories.add("requirements_presence_changed")
    profile["requirements_list_exact"] = ref_req_raw == out_req_raw
    ref_names = requirement_names(ref_req_raw)
    out_names = requirement_names(out_req_raw)
    profile["req_ref_names"] = ref_names
    profile["req_model_names"] = out_names
    missing_req = [name for name in ref_names if name not in out_names]
    extra_req = [name for name in out_names if name not in ref_names]
    profile["req_missing"] = missing_req
    profile["req_extra"] = extra_req
    categories.update(f"req_missing:{name}" for name in missing_req)
    categories.update(f"req_extra:{name}" for name in extra_req)
    common_req = set(ref_names) & set(out_names)
    profile["req_common_order_changed"] = (
        _ordered_common(ref_names, common_req) != _ordered_common(out_names, common_req)
    )
    profile["req_name_sequence_exact"] = ref_names == out_names
    profile["req_name_set_exact"] = set(ref_names) == set(out_names)
    if profile["req_common_order_changed"]:
        categories.add("req_order_changed")

    ref_by_name = requirement_map(ref_req_raw)
    out_by_name = requirement_map(out_req_raw)
    matched = [name for name in ref_names if name in out_by_name]
    profile["req_matched_count"] = len(matched)
    type_mismatch: list[str] = []
    desc_exact_names: list[str] = []
    desc_ws_count = 0
    similarities: list[float] = []
    for name in matched:
        ref_entry = ref_by_name[name]
        out_entry = out_by_name[name]
        if ref_entry.get("type") != out_entry.get("type"):
            type_mismatch.append(name)
        ref_desc = ref_entry.get("description")
        out_desc = out_entry.get("description")
        if ref_desc == out_desc:
            desc_exact_names.append(name)
        if normalize_text(ref_desc) == normalize_text(out_desc):
            desc_ws_count += 1
        similarities.append(
            difflib.SequenceMatcher(
                None, normalize_text(ref_desc), normalize_text(out_desc)
            ).ratio()
        )
    profile["req_type_mismatch"] = type_mismatch
    categories.update(f"req_type_mismatch:{name}" for name in type_mismatch)
    profile["req_desc_exact_names"] = desc_exact_names
    profile["req_desc_exact_count"] = len(desc_exact_names)
    profile["req_desc_ws_count"] = desc_ws_count
    profile["req_desc_similarity_mean"] = (
        round(sum(similarities) / len(similarities), 6) if similarities else None
    )
    profile["main_categories"] = sorted(categories)
    return profile


def compare_profiles(baseline: dict[str, Any], resample: dict[str, Any]) -> dict[str, Any]:
    base_main = set(baseline["main_categories"])
    new_main = set(resample["main_categories"])
    stable = sorted(base_main & new_main)
    disappeared = sorted(base_main - new_main)
    added = sorted(new_main - base_main)
    reproduces_all = bool(resample["parse_ok"]) and base_main.issubset(new_main)
    same_set = bool(resample["parse_ok"]) and base_main == new_main
    if not resample["parse_ok"]:
        status = "parse_failure"
    elif same_set and not base_main:
        status = "no_structural_difference_in_either"
    elif same_set:
        status = "stable_same_categories"
    elif reproduces_all:
        status = "baseline_categories_reproduced_with_additions"
    elif base_main and new_main:
        status = "partial_or_changed"
    elif base_main and not new_main:
        status = "baseline_differences_not_reproduced"
    else:
        status = "new_differences_only"
    return {
        "baseline_main_categories": sorted(base_main),
        "resample_main_categories": sorted(new_main),
        "stable_main_categories": stable,
        "disappeared_main_categories": disappeared,
        "added_main_categories": added,
        "reproduces_all_baseline_main": reproduces_all,
        "same_main_category_set": same_set,
        "status": status,
    }


def summarize_execution(target_dir: Path, repo_root: Path, ref_dir: Path) -> dict[str, Any]:
    providers: list[dict[str, Any]] = []
    for model in MODEL_SPECS:
        provider_dir = target_dir / model["key"]
        entry: dict[str, Any] = {
            "provider": model["key"],
            "model_name": model["model_name"],
            "provider_dir": str(provider_dir.relative_to(repo_root)).replace("\\", "/"),
            "present": provider_dir.is_dir(),
        }
        if not provider_dir.is_dir():
            providers.append(entry)
            continue
        for filename, key in [
            ("verified_exit_code", "verified_exit_code"),
            ("host_exit_code", "host_exit_code"),
            ("matcher_exit_code", "matcher_exit_code"),
        ]:
            path = provider_dir / filename
            if path.is_file():
                raw = path.read_text(encoding="utf-8").strip()
                entry[key] = int(raw) if raw.lstrip("-").isdigit() else raw
            else:
                entry[key] = None
        config_path = provider_dir / "run_config.json"
        if config_path.is_file():
            entry["config"] = json.loads(config_path.read_text(encoding="utf-8"))
        else:
            entry["config"] = None

        log_path = provider_dir / "llm_requests.jsonl"
        status_counts: Counter[str] = Counter()
        finish_counts: Counter[str] = Counter()
        token_totals = {
            "total_tokens": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "reasoning_tokens": 0,
        }
        latencies: list[float] = []
        timestamps: list[str] = []
        rows = 0
        blocked = 0
        bad_json_lines = 0
        if log_path.is_file():
            for line in log_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    bad_json_lines += 1
                    continue
                rows += 1
                if row.get("blocked_by_max_requests"):
                    blocked += 1
                upstream_status = str(row.get("upstream_status"))
                status_counts[upstream_status] += 1
                if upstream_status == "200":
                    finish_counts[str(row.get("finish_reason"))] += 1
                    latency = row.get("latency_s")
                    if isinstance(latency, (int, float)):
                        latencies.append(float(latency))
                    usage = row.get("usage") or {}
                    for token_key in token_totals:
                        token_totals[token_key] += _token_value(usage, token_key)
                if isinstance(row.get("timestamp_utc"), str):
                    timestamps.append(row["timestamp_utc"])
        entry["requests"] = {
            "rows": rows,
            "bad_json_lines": bad_json_lines,
            "blocked_by_max_requests": blocked,
            "upstream_status_counts": dict(sorted(status_counts.items())),
            "success_finish_reason_counts": dict(sorted(finish_counts.items())),
            "tokens": token_totals,
            "success_latency_s_sum": round(sum(latencies), 3) if latencies else 0.0,
            "success_latency_s_mean": round(sum(latencies) / len(latencies), 3) if latencies else None,
            "success_latency_s_max": round(max(latencies), 3) if latencies else None,
            "first_timestamp_utc": min(timestamps) if timestamps else None,
            "last_timestamp_utc": max(timestamps) if timestamps else None,
        }
        output_dir = provider_dir / "output"
        yaml_paths = sorted(output_dir.glob("*.yaml")) if output_dir.is_dir() else []
        parse_ok = 0
        mapping_exact = 0
        yaml_details: list[dict[str, Any]] = []
        for yaml_path in yaml_paths:
            api = yaml_path.stem
            reference_path = ref_dir / f"{api}.yaml"
            ok, _, error = load_yaml(yaml_path)
            text = yaml_path.read_text(encoding="utf-8")
            raw_mapping = raw_mapping_value(text)
            ref_text = reference_path.read_text(encoding="utf-8")
            ref_mapping = raw_mapping_value(ref_text)
            mapping_ok = raw_mapping is not None and raw_mapping == ref_mapping
            parse_ok += int(ok)
            mapping_exact += int(mapping_ok)
            yaml_details.append(
                {
                    "api": api,
                    "parse_ok": ok,
                    "parse_error": error,
                    "corresponding_numpy_api": raw_mapping,
                    "reference_corresponding_numpy_api": ref_mapping,
                    "mapping_exact": mapping_ok,
                }
            )
        entry["outputs"] = {
            "yaml_count": len(yaml_paths),
            "parse_ok_count": parse_ok,
            "mapping_exact_count": mapping_exact,
            "yaml_details": yaml_details,
        }
        providers.append(entry)

    batch_log = target_dir / "batch.log"
    batch_lines: list[str] = []
    if batch_log.is_file():
        for line in batch_log.read_text(encoding="utf-8").splitlines():
            if any(
                marker in line
                for marker in (
                    "START provider=",
                    "END provider=",
                    "STOP_TOTAL_TOKEN_CAP",
                    "BATCH_DONE",
                    "REFUSE_EXISTING",
                    "MISSING_KEY",
                    "UNKNOWN_PROVIDER",
                )
            ):
                batch_lines.append(line)
    return {
        "target_dir": str(target_dir.relative_to(repo_root)).replace("\\", "/"),
        "providers": providers,
        "batch_log_events": batch_lines,
    }


def build_outputs(
    repo_root: Path,
    ref_dir: Path,
    target_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    for model in MODEL_SPECS:
        baseline_dir = repo_root / model["baseline_dir"]
        new_dir = target_dir / model["key"] / "output"
        for api in APIS:
            ref_path = ref_dir / f"{api}.yaml"
            baseline_path = baseline_dir / f"{api}.yaml"
            new_path = new_dir / f"{api}.yaml"
            record: dict[str, Any] = {
                "model_key": model["key"],
                "model_name": model["model_name"],
                "api": api,
                "reference_file": str(ref_path.relative_to(repo_root)).replace("\\", "/"),
                "baseline_file": str(baseline_path.relative_to(repo_root)).replace("\\", "/"),
                "resample_file": str(new_path.relative_to(repo_root)).replace("\\", "/"),
                "resample_exists": new_path.is_file(),
            }
            if not baseline_path.is_file():
                raise FileNotFoundError(f"Missing baseline YAML: {baseline_path}")
            baseline_profile = profile_yaml(baseline_path, ref_path)
            if new_path.is_file():
                new_profile = profile_yaml(new_path, ref_path)
                comparison = compare_profiles(baseline_profile, new_profile)
            else:
                new_profile = None
                comparison = {
                    "status": "missing_resample",
                    "reproduces_all_baseline_main": False,
                    "same_main_category_set": False,
                }
            record["baseline"] = baseline_profile
            record["resample"] = new_profile
            record["comparison"] = comparison
            records.append(record)

    present_records = [r for r in records if r["resample"] is not None]
    parse_ok_records = [r for r in present_records if r["resample"]["parse_ok"]]
    reproduced_all = sum(
        int(r["comparison"]["reproduces_all_baseline_main"]) for r in present_records
    )
    same_set = sum(int(r["comparison"]["same_main_category_set"]) for r in present_records)
    baseline_diff_combos = sum(
        int(bool(r["baseline"]["main_categories"])) for r in records
    )
    valid_combos = len(records)
    criterion_supported = reproduced_all >= 6 and len(parse_ok_records) == valid_combos
    if len(parse_ok_records) != valid_combos:
        criterion_label = "incomplete_or_parse_failure"
    elif criterion_supported:
        criterion_label = "H1_systematic_tendency"
    else:
        criterion_label = "H2_sampling_variance_or_more_repeats_needed"

    per_model = []
    for model in MODEL_SPECS:
        subset = [r for r in records if r["model_key"] == model["key"]]
        per_model.append(
            {
                "model_key": model["key"],
                "model_name": model["model_name"],
                "combos": len(subset),
                "present": sum(int(r["resample"] is not None) for r in subset),
                "parse_ok": sum(int(r["resample"] and r["resample"]["parse_ok"]) for r in subset),
                "mapping_exact": sum(
                    int(r["resample"] and r["resample"]["raw_corresponding_numpy_api_exact"])
                    for r in subset
                ),
                "reproduces_all_baseline_main": sum(
                    int(r["comparison"]["reproduces_all_baseline_main"]) for r in subset
                ),
                "same_main_category_set": sum(
                    int(r["comparison"]["same_main_category_set"]) for r in subset
                ),
            }
        )

    execution = summarize_execution(target_dir, repo_root, ref_dir)
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "reference_dir": str(ref_dir.relative_to(repo_root)).replace("\\", "/"),
        "target_dir": str(target_dir.relative_to(repo_root)).replace("\\", "/"),
        "apis": APIS,
        "models": MODEL_SPECS,
        "overall": {
            "combos": valid_combos,
            "resample_present": len(present_records),
            "parse_ok": len(parse_ok_records),
            "mapping_exact": sum(
                int(r["resample"] and r["resample"]["raw_corresponding_numpy_api_exact"])
                for r in records
            ),
            "raw_exact": sum(int(r["resample"] and r["resample"]["raw_exact"]) for r in records),
            "parsed_exact": sum(
                int(r["resample"] and r["resample"]["parsed_exact"]) for r in records
            ),
            "baseline_had_main_differences": baseline_diff_combos,
            "reproduces_all_baseline_main": reproduced_all,
            "same_main_category_set": same_set,
            "criterion_threshold": 6,
            "criterion_label": criterion_label,
        },
        "per_model": per_model,
        "records": records,
        "execution": execution,
    }
    write_outputs(output_dir, summary, records)
    return summary


def write_outputs(
    output_dir: Path,
    summary: dict[str, Any],
    records: list[dict[str, Any]],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "targeted_field_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "targeted_field_records.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    def category_match(categories: list[str], prefix: str) -> list[str]:
        return [c.split(":", 1)[1] for c in categories if c.startswith(prefix)]

    csv_rows: list[dict[str, Any]] = []
    for record in records:
        new = record["resample"] or {}
        base = record["baseline"]
        comp = record["comparison"]
        csv_rows.append(
            {
                "model_key": record["model_key"],
                "model_name": record["model_name"],
                "api": record["api"],
                "resample_exists": record["resample_exists"],
                "parse_ok": new.get("parse_ok"),
                "mapping_exact": new.get("raw_corresponding_numpy_api_exact"),
                "raw_exact": new.get("raw_exact"),
                "parsed_exact": new.get("parsed_exact"),
                "baseline_main_categories": ";".join(comp.get("baseline_main_categories", [])),
                "resample_main_categories": ";".join(comp.get("resample_main_categories", [])),
                "stable_main_categories": ";".join(comp.get("stable_main_categories", [])),
                "disappeared_main_categories": ";".join(comp.get("disappeared_main_categories", [])),
                "added_main_categories": ";".join(comp.get("added_main_categories", [])),
                "reproduces_all_baseline_main": comp.get("reproduces_all_baseline_main"),
                "same_main_category_set": comp.get("same_main_category_set"),
                "status": comp.get("status"),
                "baseline_optional_missing": ";".join(base.get("optional_missing", [])),
                "resample_optional_missing": ";".join(new.get("optional_missing", [])),
                "baseline_optional_extra": ";".join(base.get("optional_extra", [])),
                "resample_optional_extra": ";".join(new.get("optional_extra", [])),
                "baseline_req_missing": ";".join(base.get("req_missing", [])),
                "resample_req_missing": ";".join(new.get("req_missing", [])),
                "baseline_req_extra": ";".join(base.get("req_extra", [])),
                "resample_req_extra": ";".join(new.get("req_extra", [])),
                "baseline_req_type_mismatch": ";".join(base.get("req_type_mismatch", [])),
                "resample_req_type_mismatch": ";".join(new.get("req_type_mismatch", [])),
                "resample_req_matched_count": new.get("req_matched_count"),
                "resample_req_desc_exact_count": new.get("req_desc_exact_count"),
                "resample_req_desc_similarity_mean": new.get("req_desc_similarity_mean"),
            }
        )
    if csv_rows:
        with (output_dir / "targeted_field_per_combo.csv").open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=list(csv_rows[0].keys()))
            writer.writeheader()
            writer.writerows(csv_rows)

    overall = summary["overall"]
    lines: list[str] = []
    lines.append("# 官方 api_matcher 定向重采样字段级分析（2026-12-27）")
    lines.append("")
    lines.append(
        f"- 参考目录：`{summary['reference_dir']}`；新采样目录：`{summary['target_dir']}`"
    )
    lines.append(
        f"- 范围：2 个模型 ×4 个 API = {overall['combos']} 个组合；离线只读，无 API 调用。"
    )
    lines.append(
        "- 判定口径：`main_categories` 只包含结构性类别（optional_parameters 的缺失/多出/顺序，"
        "optional_parameter_requirements 的缺失/多出/顺序/type 不匹配，presence 或标量字段不匹配）；"
        "`description` 措辞差异单独统计，不计入主要结构类别。"
    )
    lines.append("")
    lines.append("## 执行与预算摘要")
    lines.append("")
    lines.append(
        "| provider | model | verified_exit_code | requests | HTTP 200 | non-200 | blocked | total_tokens | prompt/completion/reasoning | YAML | parse_ok | mapping_exact |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for provider in summary["execution"]["providers"]:
        if not provider.get("present"):
            lines.append(
                f"| `{provider['provider']}` | `{provider['model_name']}` | - | - | - | - | - | - | - | - | - | - |"
            )
            continue
        req = provider["requests"]
        out = provider["outputs"]
        statuses = req["upstream_status_counts"]
        ok200 = statuses.get("200", 0)
        non200 = sum(v for k, v in statuses.items() if k != "200")
        tokens = req["tokens"]
        lines.append(
            "| `{provider}` | `{model}` | {exit_code} | {rows} | {ok200} | {non200} | {blocked} | {total} | {prompt}/{completion}/{reasoning} | {yamls} | {parse_ok} | {mapping} |".format(
                provider=provider["provider"],
                model=provider["model_name"],
                exit_code=provider.get("verified_exit_code"),
                rows=req["rows"],
                ok200=ok200,
                non200=non200,
                blocked=req["blocked_by_max_requests"],
                total=tokens["total_tokens"],
                prompt=tokens["prompt_tokens"],
                completion=tokens["completion_tokens"],
                reasoning=tokens["reasoning_tokens"],
                yamls=out["yaml_count"],
                parse_ok=out["parse_ok_count"],
                mapping=out["mapping_exact_count"],
            )
        )
    lines.append("")
    if summary["execution"]["batch_log_events"]:
        lines.append("批次事件：")
        lines.append("")
        lines.append("```text")
        lines.extend(summary["execution"]["batch_log_events"])
        lines.append("```")
        lines.append("")
    lines.append("## 预先约定判定")
    lines.append("")
    lines.append(
        f"- 复现基线全部主要结构类别的组合：**{overall['reproduces_all_baseline_main']}/{overall['combos']}**；"
        f"严格同类别集合：**{overall['same_main_category_set']}/{overall['combos']}**（基线有结构差异的组合数：{overall['baseline_had_main_differences']}）。"
    )
    lines.append(
        f"- 预注册阈值：≥{overall['criterion_threshold']}/{overall['combos']} 复现基线主要差异类别倾向支持 H1；"
        f"本批结果标签：`{overall['criterion_label']}`。"
    )
    lines.append(
        "- 该判定只基于新采样与各模型既有基线的字段结构对比，n=2 样本属探索性结果，不作显著性结论，也不改变 5 模型 ×16 API 主口径。"
    )
    lines.append("")
    lines.append("## 逐组合对比")
    lines.append("")
    lines.append(
        "| 模型 | API | parse_ok | mapping | 基线主要类别数 | 新采样主要类别数 | 复现全部基线类别 | 严格同集合 | status |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---|")
    for record in records:
        new = record["resample"] or {}
        comp = record["comparison"]
        lines.append(
            "| `{model}` | `{api}` | {parse} | {mapping} | {bcount} | {ncount} | {rep} | {same} | `{status}` |".format(
                model=record["model_name"],
                api=record["api"],
                parse=new.get("parse_ok", False),
                mapping=new.get("raw_corresponding_numpy_api_exact", False),
                bcount=len(comp.get("baseline_main_categories", [])),
                ncount=len(comp.get("resample_main_categories", [])),
                rep=comp.get("reproduces_all_baseline_main", False),
                same=comp.get("same_main_category_set", False),
                status=comp.get("status"),
            )
        )
    lines.append("")
    lines.append("## 逐组合字段细节")
    lines.append("")
    lines.append(
        "| 模型 | API | optional 缺失（基线→新） | optional 多出（基线→新） | 需求缺失（基线→新） | 需求多出（基线→新） | type 不匹配（基线→新） | 描述精确一致/匹配（新） |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for record in records:
        base = record["baseline"]
        new = record["resample"] or {}
        lines.append(
            "| `{model}` | `{api}` | {bom}&rarr;{nom} | {boe}&rarr;{noe} | {brm}&rarr;{nrm} | {bre}&rarr;{nre} | {btm}&rarr;{ntm} | {dec}/{matched} |".format(
                model=record["model_name"],
                api=record["api"],
                bom=",".join(base.get("optional_missing", [])) or "-",
                nom=",".join(new.get("optional_missing", [])) or "-",
                boe=",".join(base.get("optional_extra", [])) or "-",
                noe=",".join(new.get("optional_extra", [])) or "-",
                brm=",".join(base.get("req_missing", [])) or "-",
                nrm=",".join(new.get("req_missing", [])) or "-",
                bre=",".join(base.get("req_extra", [])) or "-",
                nre=",".join(new.get("req_extra", [])) or "-",
                btm=",".join(base.get("req_type_mismatch", [])) or "-",
                ntm=",".join(new.get("req_type_mismatch", [])) or "-",
                dec=new.get("req_desc_exact_count", "-"),
                matched=new.get("req_matched_count", "-"),
            )
        )
    lines.append("")
    lines.append("## 逐组合结构类别与差异清单")
    lines.append("")
    for record in records:
        comp = record["comparison"]
        new = record["resample"] or {}
        lines.append(f"### {record['model_name']} × `{record['api']}`")
        lines.append("")
        lines.append(f"- status：`{comp.get('status')}`")
        lines.append(
            "- 基线主要类别："
            + (", ".join(f"`{c}`" for c in comp.get("baseline_main_categories", [])) or "（无）")
        )
        lines.append(
            "- 新采样主要类别："
            + (", ".join(f"`{c}`" for c in comp.get("resample_main_categories", [])) or "（无）")
        )
        lines.append(
            "- 稳定类别："
            + (", ".join(f"`{c}`" for c in comp.get("stable_main_categories", [])) or "（无）")
        )
        lines.append(
            "- 消失类别："
            + (", ".join(f"`{c}`" for c in comp.get("disappeared_main_categories", [])) or "（无）")
        )
        lines.append(
            "- 新增类别："
            + (", ".join(f"`{c}`" for c in comp.get("added_main_categories", [])) or "（无）")
        )
        if new:
            lines.append(
                f"- optional_parameters：基线 `{record['baseline']['optional_parameters_model']}` → 新 `{new['optional_parameters_model']}`；参考 `{new['optional_parameters_ref']}`"
            )
            lines.append(
                f"- 新采样需求名称：`{new['req_model_names']}`；参考 `{new['req_ref_names']}`；匹配 {new['req_matched_count']}，描述精确一致 {new['req_desc_exact_count']}，词面相似度均值 {new['req_desc_similarity_mean']}"
            )
        lines.append("")
    (output_dir / "targeted_field_report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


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
        help="Official reference directory, relative to repo root",
    )
    parser.add_argument(
        "--target-dir",
        default=DEFAULT_TARGET_DIR,
        help="Targeted resampling batch directory, relative to repo root",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT_DIR,
        help="Analysis output directory, relative to repo root",
    )
    args = parser.parse_args()
    repo_root = Path(args.repo_root).resolve()
    ref_dir = repo_root / args.reference_dir
    target_dir = repo_root / args.target_dir
    output_dir = repo_root / args.output_dir
    if not ref_dir.is_dir():
        raise FileNotFoundError(f"Missing reference directory: {ref_dir}")
    summary = build_outputs(repo_root, ref_dir, target_dir, output_dir)
    overall = summary["overall"]
    print(
        f"combos={overall['combos']} present={overall['resample_present']} "
        f"parse_ok={overall['parse_ok']} mapping_exact={overall['mapping_exact']} "
        f"reproduced_all={overall['reproduces_all_baseline_main']} "
        f"same_set={overall['same_main_category_set']} "
        f"criterion={overall['criterion_label']}"
    )
    print(f"wrote {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
