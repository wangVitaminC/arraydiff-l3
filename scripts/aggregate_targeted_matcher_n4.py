#!/usr/bin/env python3
"""Aggregate the targeted matcher baseline plus three resamples into n=4.

Reads only existing offline field-level analysis records. No network or LLM
calls are made.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APIS = ["mean", "diff", "diag", "reshape"]
MODEL_KEYS = ["deepseek", "dashscope"]
DEFAULT_TARGET_DIRS = [
    "results/official_matcher_calib_20261226/targeted_4api_20261227",
    "results/official_matcher_calib_20261226/targeted_4api_20261227_rep2",
    "results/official_matcher_calib_20261226/targeted_4api_20261227_rep3",
]
DEFAULT_OUTPUT_DIR = (
    "results/official_matcher_calib_20261226/targeted_4api_n4_analysis_20261227"
)
CRITERION_THRESHOLD = 6


def _rel(path: Path, repo_root: Path) -> str:
    return str(path.relative_to(repo_root)).replace("\\", "/")


def _sample_label(target_dir: Path) -> str:
    name = target_dir.name
    if name == "targeted_4api_20261227":
        return "run1"
    if name.startswith("targeted_4api_20261227_"):
        return name[len("targeted_4api_20261227_") :]
    return name


def _normalize_ellipsis(category: str) -> str:
    return category.replace("…", "...")


def _load_records(repo_root: Path, target_dir: Path) -> dict[tuple[str, str], dict[str, Any]]:
    records_path = target_dir / "field_level_analysis" / "targeted_field_records.json"
    if not records_path.is_file():
        raise FileNotFoundError(f"Missing analyzer records: {records_path}")
    rows = json.loads(records_path.read_text(encoding="utf-8"))
    by_combo: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = (row["model_key"], row["api"])
        if key in by_combo:
            raise ValueError(f"Duplicate combo in {records_path}: {key}")
        by_combo[key] = row
    expected = {(model_key, api) for model_key in MODEL_KEYS for api in APIS}
    if set(by_combo) != expected:
        raise ValueError(
            f"Unexpected combos in {records_path}: missing={sorted(expected - set(by_combo))} "
            f"extra={sorted(set(by_combo) - expected)}"
        )
    for key, row in by_combo.items():
        if row.get("resample") is None:
            raise ValueError(f"Missing resample profile for {key} in {records_path}")
    return by_combo


def _sample_execution(
    repo_root: Path, target_dir: Path, label: str
) -> dict[str, Any]:
    summary_path = target_dir / "field_level_analysis" / "targeted_field_summary.json"
    if not summary_path.is_file():
        raise FileNotFoundError(f"Missing analyzer summary: {summary_path}")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    providers: list[dict[str, Any]] = []
    for provider in summary["execution"]["providers"]:
        requests = provider.get("requests") or {}
        outputs = provider.get("outputs") or {}
        statuses = requests.get("upstream_status_counts") or {}
        tokens = requests.get("tokens") or {}
        providers.append(
            {
                "provider": provider["provider"],
                "model_name": provider["model_name"],
                "host_exit_code": provider.get("host_exit_code"),
                "matcher_exit_code": provider.get("matcher_exit_code"),
                "verified_exit_code": provider.get("verified_exit_code"),
                "requests": requests.get("rows", 0),
                "http_200": statuses.get("200", 0),
                "non_200": sum(v for k, v in statuses.items() if str(k) != "200"),
                "blocked": requests.get("blocked_by_max_requests", 0),
                "total_tokens": tokens.get("total_tokens", 0),
                "prompt_tokens": tokens.get("prompt_tokens", 0),
                "completion_tokens": tokens.get("completion_tokens", 0),
                "reasoning_tokens": tokens.get("reasoning_tokens", 0),
                "yaml_count": outputs.get("yaml_count", 0),
                "parse_ok_count": outputs.get("parse_ok_count", 0),
                "mapping_exact_count": outputs.get("mapping_exact_count", 0),
            }
        )
    overall = summary["overall"]
    return {
        "label": label,
        "target_dir": _rel(target_dir, repo_root),
        "providers": providers,
        "totals": {
            "requests": sum(p["requests"] for p in providers),
            "http_200": sum(p["http_200"] for p in providers),
            "non_200": sum(p["non_200"] for p in providers),
            "blocked": sum(p["blocked"] for p in providers),
            "total_tokens": sum(p["total_tokens"] for p in providers),
            "prompt_tokens": sum(p["prompt_tokens"] for p in providers),
            "completion_tokens": sum(p["completion_tokens"] for p in providers),
            "reasoning_tokens": sum(p["reasoning_tokens"] for p in providers),
            "yaml_count": sum(p["yaml_count"] for p in providers),
            "parse_ok_count": sum(p["parse_ok_count"] for p in providers),
            "mapping_exact_count": sum(p["mapping_exact_count"] for p in providers),
        },
        "reproduces_all_baseline_main": overall["reproduces_all_baseline_main"],
        "same_main_category_set": overall["same_main_category_set"],
        "raw_exact": overall["raw_exact"],
        "parsed_exact": overall["parsed_exact"],
        "criterion_label": overall["criterion_label"],
    }


def _combo_aggregate(
    model_key: str,
    model_name: str,
    api: str,
    sample_specs: list[dict[str, Any]],
    baseline_record: dict[str, Any],
) -> dict[str, Any]:
    baseline_profile = baseline_record["baseline"]
    baseline_categories = baseline_profile["main_categories"]
    baseline_set = set(baseline_categories)
    baseline_norm = {_normalize_ellipsis(c) for c in baseline_categories}

    resample_details: list[dict[str, Any]] = []
    resample_sets: list[set[str]] = []
    resample_norm_sets: list[set[str]] = []
    for sample in sample_specs:
        record = sample["records"][(model_key, api)]
        new_profile = record["resample"]
        categories = new_profile["main_categories"]
        categories_set = set(categories)
        norm_set = {_normalize_ellipsis(c) for c in categories}
        comparison = record["comparison"]
        parse_ok = bool(new_profile.get("parse_ok"))
        mapping_exact = bool(new_profile.get("raw_corresponding_numpy_api_exact"))
        reproduces_all = parse_ok and baseline_set.issubset(categories_set)
        same_set = parse_ok and baseline_set == categories_set
        norm_reproduces_all = parse_ok and baseline_norm.issubset(norm_set)
        norm_same_set = parse_ok and baseline_norm == norm_set
        resample_sets.append(categories_set)
        resample_norm_sets.append(norm_set)
        resample_details.append(
            {
                "sample": sample["label"],
                "target_dir": sample["target_dir"],
                "parse_ok": parse_ok,
                "mapping_exact": mapping_exact,
                "raw_exact": bool(new_profile.get("raw_exact")),
                "parsed_exact": bool(new_profile.get("parsed_exact")),
                "main_categories": categories,
                "category_count": len(categories),
                "reproduces_all_baseline_main": reproduces_all,
                "same_main_category_set": same_set,
                "status": comparison.get("status"),
                "added_main_categories": comparison.get("added_main_categories", []),
                "disappeared_main_categories": comparison.get(
                    "disappeared_main_categories", []
                ),
                "ellipsis_normalized_reproduces_all_baseline_main": norm_reproduces_all,
                "ellipsis_normalized_same_main_category_set": norm_same_set,
            }
        )

    all_sets = [baseline_set] + resample_sets
    distinct_all = len({frozenset(s) for s in all_sets})
    distinct_resamples = len({frozenset(s) for s in resample_sets})
    resamples_identical = distinct_resamples == 1
    resamples_same_as_baseline_all = all(s == baseline_set for s in resample_sets)
    reproduces_count = sum(
        int(item["reproduces_all_baseline_main"]) for item in resample_details
    )
    same_set_count = sum(
        int(item["same_main_category_set"]) for item in resample_details
    )
    norm_reproduces_count = sum(
        int(item["ellipsis_normalized_reproduces_all_baseline_main"])
        for item in resample_details
    )
    norm_same_set_count = sum(
        int(item["ellipsis_normalized_same_main_category_set"])
        for item in resample_details
    )
    norm_resamples_identical = len({frozenset(s) for s in resample_norm_sets}) == 1
    norm_baseline_persistent = all(
        baseline_norm.issubset(s) for s in resample_norm_sets
    )

    baseline_persistent = sorted(
        c for c in baseline_set if all(c in s for s in resample_sets)
    )
    baseline_variable = sorted(
        c for c in baseline_set if not all(c in s for s in resample_sets)
    )
    resample_only_union = sorted(set().union(*resample_sets) - baseline_set)

    all_counter: Counter[str] = Counter()
    resample_counter: Counter[str] = Counter()
    for categories in all_sets:
        all_counter.update(categories)
    for categories in resample_sets:
        resample_counter.update(categories)
    category_details = []
    for category in sorted(all_counter):
        in_baseline = category in baseline_set
        count_all = all_counter[category]
        count_resamples = resample_counter[category]
        category_details.append(
            {
                "category": category,
                "in_baseline": in_baseline,
                "count_all_4": count_all,
                "frequency_all_4": round(count_all / len(all_sets), 6),
                "count_resamples_3": count_resamples,
                "frequency_resamples_3": round(
                    count_resamples / len(resample_sets), 6
                ),
                "present_in_all_4": count_all == len(all_sets),
                "present_in_all_resamples": count_resamples == len(resample_sets),
                "resample_only": not in_baseline,
            }
        )

    if resamples_same_as_baseline_all:
        stability_label = "stable_same_categories_all_resamples"
    elif reproduces_count == len(resample_details):
        stability_label = "reproduces_all_baseline_all_resamples_with_variation"
    elif reproduces_count == 0:
        stability_label = "baseline_not_reproduced_in_any_resample"
    else:
        stability_label = "partial_or_variable_reproduction"

    return {
        "model_key": model_key,
        "model_name": model_name,
        "api": api,
        "baseline_main_categories": baseline_categories,
        "baseline_category_count": len(baseline_categories),
        "baseline_parse_ok": bool(baseline_profile.get("parse_ok")),
        "baseline_mapping_exact": bool(
            baseline_profile.get("raw_corresponding_numpy_api_exact")
        ),
        "baseline_raw_exact": bool(baseline_profile.get("raw_exact")),
        "baseline_parsed_exact": bool(baseline_profile.get("parsed_exact")),
        "resamples": resample_details,
        "resamples_reproducing_all_baseline_main": reproduces_count,
        "resamples_same_main_category_set": same_set_count,
        "resample_count": len(resample_details),
        "all_resamples_reproduce_all_baseline_main": (
            reproduces_count == len(resample_details)
        ),
        "all_resamples_same_main_category_set": resamples_same_as_baseline_all,
        "resamples_identical_to_each_other": resamples_identical,
        "all_4_observations_same_category_set": resamples_same_as_baseline_all,
        "distinct_category_sets_across_all_4": distinct_all,
        "distinct_category_sets_across_resamples": distinct_resamples,
        "baseline_categories_persistent_all_resamples": baseline_persistent,
        "baseline_categories_variable_across_resamples": baseline_variable,
        "resample_only_categories_union": resample_only_union,
        "category_details": category_details,
        "stability_label": stability_label,
        "ellipsis_normalized": {
            "baseline_main_categories": sorted(baseline_norm),
            "resamples_reproducing_all_baseline_main": norm_reproduces_count,
            "resamples_same_main_category_set": norm_same_set_count,
            "all_resamples_reproduce_all_baseline_main": (
                norm_reproduces_count == len(resample_details)
            ),
            "all_resamples_same_main_category_set": all(
                item["ellipsis_normalized_same_main_category_set"]
                for item in resample_details
            ),
            "resamples_identical_to_each_other": norm_resamples_identical,
            "baseline_categories_persistent_all_resamples": norm_baseline_persistent,
            "resample_sets": [
                sorted(s) for s in resample_norm_sets
            ],
        },
    }


def _sample_summary(
    label: str, sample_exec: dict[str, Any], combos: list[dict[str, Any]]
) -> dict[str, Any]:
    reproduced = sum(
        int(item["reproduces_all_baseline_main"]) for item in combos
    )
    same_set = sum(int(item["same_main_category_set"]) for item in combos)
    parse_ok = sum(int(item["parse_ok"]) for item in combos)
    mapping_exact = sum(int(item["mapping_exact"]) for item in combos)
    criterion_ok = parse_ok == len(combos) and reproduced >= CRITERION_THRESHOLD
    return {
        **sample_exec,
        "combos": len(combos),
        "parse_ok": parse_ok,
        "mapping_exact": mapping_exact,
        "raw_exact": sum(int(item["raw_exact"]) for item in combos),
        "parsed_exact": sum(int(item["parsed_exact"]) for item in combos),
        "reproduces_all_baseline_main": reproduced,
        "same_main_category_set": same_set,
        "criterion_reached": criterion_ok,
        "criterion_label": (
            "incomplete_or_parse_failure"
            if parse_ok != len(combos)
            else (
                "H1_systematic_tendency"
                if criterion_ok
                else "H2_sampling_variance_or_more_repeats_needed"
            )
        ),
        "ellipsis_normalized": {
            "reproduces_all_baseline_main": sum(
                int(
                    item["ellipsis_normalized_reproduces_all_baseline_main"]
                )
                for item in combos
            ),
            "same_main_category_set": sum(
                int(item["ellipsis_normalized_same_main_category_set"])
                for item in combos
            ),
        },
    }


def _model_summary(model_key: str, combos: list[dict[str, Any]]) -> dict[str, Any]:
    resample_observations = sum(item["resample_count"] for item in combos)
    return {
        "model_key": model_key,
        "model_name": combos[0]["model_name"],
        "combos": len(combos),
        "resample_observations": resample_observations,
        "resamples_reproducing_all_baseline_main": sum(
            item["resamples_reproducing_all_baseline_main"] for item in combos
        ),
        "resamples_same_main_category_set": sum(
            item["resamples_same_main_category_set"] for item in combos
        ),
        "combos_same_set_all_resamples": sorted(
            item["api"] for item in combos if item["all_resamples_same_main_category_set"]
        ),
        "combos_reproduce_all_all_resamples": sorted(
            item["api"]
            for item in combos
            if item["all_resamples_reproduce_all_baseline_main"]
        ),
        "combos_never_reproduce_all_baseline_main": sorted(
            item["api"]
            for item in combos
            if item["resamples_reproducing_all_baseline_main"] == 0
        ),
    }


def build_outputs(
    repo_root: Path,
    target_dirs: list[Path],
    output_dir: Path,
) -> dict[str, Any]:
    if not target_dirs:
        raise ValueError("At least one target directory is required")
    sample_specs: list[dict[str, Any]] = []
    baseline_by_combo: dict[tuple[str, str], list[str]] = {}
    for target_dir in target_dirs:
        label = _sample_label(target_dir)
        records = _load_records(repo_root, target_dir)
        sample_exec = _sample_execution(repo_root, target_dir, label)
        sample_specs.append(
            {
                "label": label,
                "target_dir": _rel(target_dir, repo_root),
                "records": records,
                "execution": sample_exec,
            }
        )
        for key, record in records.items():
            baseline_by_combo.setdefault(key, []).append(
                record["baseline"]["main_categories"]
            )
    for key, baselines in baseline_by_combo.items():
        if any(value != baselines[0] for value in baselines[1:]):
            raise ValueError(f"Baseline categories differ across sample records: {key}")

    combos: list[dict[str, Any]] = []
    for model_key in MODEL_KEYS:
        for api in APIS:
            first_record = sample_specs[0]["records"][(model_key, api)]
            combos.append(
                _combo_aggregate(
                    model_key=model_key,
                    model_name=first_record["model_name"],
                    api=api,
                    sample_specs=sample_specs,
                    baseline_record=first_record,
                )
            )

    per_sample: list[dict[str, Any]] = []
    baseline_combos = [
        {
            "parse_ok": bool(sample_specs[0]["records"][(c["model_key"], c["api"])]["baseline"].get("parse_ok")),
            "mapping_exact": bool(
                sample_specs[0]["records"][(c["model_key"], c["api"])]["baseline"].get(
                    "raw_corresponding_numpy_api_exact"
                )
            ),
            "raw_exact": bool(
                sample_specs[0]["records"][(c["model_key"], c["api"])]["baseline"].get(
                    "raw_exact"
                )
            ),
            "parsed_exact": bool(
                sample_specs[0]["records"][(c["model_key"], c["api"])]["baseline"].get(
                    "parsed_exact"
                )
            ),
            "reproduces_all_baseline_main": True,
            "same_main_category_set": True,
            "baseline_main_categories": sample_specs[0]["records"][
                (c["model_key"], c["api"])
            ]["baseline"]["main_categories"],
            "ellipsis_normalized_reproduces_all_baseline_main": True,
            "ellipsis_normalized_same_main_category_set": True,
        }
        for c in combos
    ]
    per_sample.append(
        {
            "label": "baseline",
            "target_dir": "existing baseline outputs (n=1)",
            "combos": len(combos),
            "parse_ok": sum(int(item["parse_ok"]) for item in baseline_combos),
            "mapping_exact": sum(int(item["mapping_exact"]) for item in baseline_combos),
            "raw_exact": sum(int(item["raw_exact"]) for item in baseline_combos),
            "parsed_exact": sum(int(item["parsed_exact"]) for item in baseline_combos),
            "reproduces_all_baseline_main": 8,
            "same_main_category_set": 8,
            "criterion_reached": False,
            "criterion_label": "baseline_reference",
            "ellipsis_normalized": {
                "reproduces_all_baseline_main": 8,
                "same_main_category_set": 8,
            },
        }
    )
    for sample in sample_specs:
        sample_combos: list[dict[str, Any]] = []
        for combo in combos:
            record = sample["records"][(combo["model_key"], combo["api"])]
            sample_combos.append(
                {
                    "parse_ok": bool(record["resample"].get("parse_ok")),
                    "mapping_exact": bool(
                        record["resample"].get("raw_corresponding_numpy_api_exact")
                    ),
                    "raw_exact": bool(record["resample"].get("raw_exact")),
                    "parsed_exact": bool(record["resample"].get("parsed_exact")),
                    "reproduces_all_baseline_main": bool(
                        record["comparison"].get("reproduces_all_baseline_main")
                    ),
                    "same_main_category_set": bool(
                        record["comparison"].get("same_main_category_set")
                    ),
                    "ellipsis_normalized_reproduces_all_baseline_main": next(
                        item["ellipsis_normalized_reproduces_all_baseline_main"]
                        for item in combo["resamples"]
                        if item["sample"] == sample["label"]
                    ),
                    "ellipsis_normalized_same_main_category_set": next(
                        item["ellipsis_normalized_same_main_category_set"]
                        for item in combo["resamples"]
                        if item["sample"] == sample["label"]
                    ),
                }
            )
        per_sample.append(
            _sample_summary(sample["label"], sample["execution"], sample_combos)
        )

    resample_sample_summaries = per_sample[1:]
    resample_observation_count = sum(c["resample_count"] for c in combos)
    resample_reproduced_total = sum(
        c["resamples_reproducing_all_baseline_main"] for c in combos
    )
    resample_same_set_total = sum(c["resamples_same_main_category_set"] for c in combos)
    norm_reproduced_total = sum(
        c["ellipsis_normalized"]["resamples_reproducing_all_baseline_main"]
        for c in combos
    )
    norm_same_set_total = sum(
        c["ellipsis_normalized"]["resamples_same_main_category_set"] for c in combos
    )
    combos_strict_same_all = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if c["all_resamples_same_main_category_set"]
    ]
    combos_reproduce_all_all = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if c["all_resamples_reproduce_all_baseline_main"]
    ]
    combos_never_reproduce = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if c["resamples_reproducing_all_baseline_main"] == 0
    ]
    combos_sometimes_reproduce = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if 0 < c["resamples_reproducing_all_baseline_main"] < c["resample_count"]
    ]
    combos_resamples_identical = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if c["resamples_identical_to_each_other"]
    ]
    combos_vary_all_4 = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if c["distinct_category_sets_across_all_4"] > 1
    ]
    norm_combos_strict_same_all = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if c["ellipsis_normalized"]["all_resamples_same_main_category_set"]
    ]
    norm_combos_reproduce_all_all = [
        f"{c['model_key']}:{c['api']}"
        for c in combos
        if c["ellipsis_normalized"]["all_resamples_reproduce_all_baseline_main"]
    ]
    any_h1 = any(s["criterion_reached"] for s in resample_sample_summaries)
    overall_label = (
        "H1_systematic_tendency"
        if any_h1
        else "H2_sampling_variance_or_more_repeats_needed"
    )
    total_observations = len(combos) * (1 + len(sample_specs))
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "2 models x 4 APIs; baseline + 3 targeted resamples = n=4 observations per combo",
        "combo_ids": [f"{c['model_key']}:{c['api']}" for c in combos],
        "target_dirs": [spec["target_dir"] for spec in sample_specs],
        "sample_labels": [spec["label"] for spec in sample_specs],
        "criterion_threshold_per_sample": CRITERION_THRESHOLD,
        "overall": {
            "combos": len(combos),
            "samples_per_combo": 1 + len(sample_specs),
            "resamples_per_combo": len(sample_specs),
            "total_combo_sample_observations": total_observations,
            "resample_combo_observations": resample_observation_count,
            "per_sample_reproduces_all": {
                s["label"]: s["reproduces_all_baseline_main"]
                for s in resample_sample_summaries
            },
            "per_sample_same_main_category_set": {
                s["label"]: s["same_main_category_set"]
                for s in resample_sample_summaries
            },
            "per_sample_criterion_labels": {
                s["label"]: s["criterion_label"]
                for s in resample_sample_summaries
            },
            "any_resample_reached_h1_threshold": any_h1,
            "overall_criterion_label": overall_label,
            "resample_observations_reproducing_all_baseline_main": resample_reproduced_total,
            "resample_observations_same_main_category_set": resample_same_set_total,
            "combos_strict_same_set_all_resamples": combos_strict_same_all,
            "combos_reproduce_all_baseline_all_resamples": combos_reproduce_all_all,
            "combos_sometimes_reproduce_all_baseline": combos_sometimes_reproduce,
            "combos_never_reproduce_all_baseline": combos_never_reproduce,
            "combos_resamples_identical_to_each_other": combos_resamples_identical,
            "combos_vary_across_all_4_observations": combos_vary_all_4,
            "ellipsis_normalized": {
                "resample_observations_reproducing_all_baseline_main": norm_reproduced_total,
                "resample_observations_same_main_category_set": norm_same_set_total,
                "per_sample_reproduces_all": {
                    s["label"]: s["ellipsis_normalized"]["reproduces_all_baseline_main"]
                    for s in resample_sample_summaries
                },
                "per_sample_same_main_category_set": {
                    s["label"]: s["ellipsis_normalized"]["same_main_category_set"]
                    for s in resample_sample_summaries
                },
                "combos_strict_same_set_all_resamples": norm_combos_strict_same_all,
                "combos_reproduce_all_baseline_all_resamples": norm_combos_reproduce_all_all,
                "overall_criterion_label": overall_label,
            },
        },
        "per_sample": per_sample,
        "per_model": [
            _model_summary(model_key, [c for c in combos if c["model_key"] == model_key])
            for model_key in MODEL_KEYS
        ],
        "combos": combos,
    }
    write_outputs(output_dir, summary)
    return summary


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_outputs(output_dir: Path, summary: dict[str, Any]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "targeted_n4_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    combo_rows: list[dict[str, Any]] = []
    sample_rows: list[dict[str, Any]] = []
    category_rows: list[dict[str, Any]] = []
    for combo in summary["combos"]:
        resample_cats = [r["main_categories"] for r in combo["resamples"]]
        combo_rows.append(
            {
                "model_key": combo["model_key"],
                "model_name": combo["model_name"],
                "api": combo["api"],
                "baseline_main_categories": ";".join(combo["baseline_main_categories"]),
                "baseline_category_count": combo["baseline_category_count"],
                "resample_category_counts": ";".join(
                    str(len(cats)) for cats in resample_cats
                ),
                "resample_main_categories": " | ".join(
                    ";".join(cats) for cats in resample_cats
                ),
                "resamples_reproducing_all_baseline_main": combo[
                    "resamples_reproducing_all_baseline_main"
                ],
                "resamples_same_main_category_set": combo[
                    "resamples_same_main_category_set"
                ],
                "resample_count": combo["resample_count"],
                "all_resamples_reproduce_all_baseline_main": combo[
                    "all_resamples_reproduce_all_baseline_main"
                ],
                "all_resamples_same_main_category_set": combo[
                    "all_resamples_same_main_category_set"
                ],
                "resamples_identical_to_each_other": combo[
                    "resamples_identical_to_each_other"
                ],
                "distinct_category_sets_across_all_4": combo[
                    "distinct_category_sets_across_all_4"
                ],
                "distinct_category_sets_across_resamples": combo[
                    "distinct_category_sets_across_resamples"
                ],
                "baseline_categories_persistent_all_resamples": ";".join(
                    combo["baseline_categories_persistent_all_resamples"]
                ),
                "baseline_categories_variable_across_resamples": ";".join(
                    combo["baseline_categories_variable_across_resamples"]
                ),
                "resample_only_categories_union": ";".join(
                    combo["resample_only_categories_union"]
                ),
                "stability_label": combo["stability_label"],
                "ellipsis_normalized_resamples_reproducing_all": combo[
                    "ellipsis_normalized"
                ]["resamples_reproducing_all_baseline_main"],
                "ellipsis_normalized_resamples_same_set": combo[
                    "ellipsis_normalized"
                ]["resamples_same_main_category_set"],
            }
        )
        baseline_record = {
            "sample": "baseline",
            "target_dir": "existing baseline outputs (n=1)",
            "parse_ok": combo["baseline_parse_ok"],
            "mapping_exact": combo["baseline_mapping_exact"],
            "raw_exact": combo["baseline_raw_exact"],
            "parsed_exact": combo["baseline_parsed_exact"],
            "main_categories": combo["baseline_main_categories"],
            "category_count": combo["baseline_category_count"],
            "reproduces_all_baseline_main": True,
            "same_main_category_set": True,
            "status": "baseline_reference",
            "added_main_categories": [],
            "disappeared_main_categories": [],
            "ellipsis_normalized_reproduces_all_baseline_main": True,
            "ellipsis_normalized_same_main_category_set": True,
        }
        for sample in [baseline_record] + combo["resamples"]:
            sample_rows.append(
                {
                    "model_key": combo["model_key"],
                    "model_name": combo["model_name"],
                    "api": combo["api"],
                    "sample": sample["sample"],
                    "target_dir": sample["target_dir"],
                    "parse_ok": sample["parse_ok"],
                    "mapping_exact": sample["mapping_exact"],
                    "raw_exact": sample["raw_exact"],
                    "parsed_exact": sample["parsed_exact"],
                    "category_count": sample["category_count"],
                    "main_categories": ";".join(sample["main_categories"]),
                    "reproduces_all_baseline_main": sample[
                        "reproduces_all_baseline_main"
                    ],
                    "same_main_category_set": sample["same_main_category_set"],
                    "status": sample["status"],
                    "added_main_categories": ";".join(
                        sample["added_main_categories"]
                    ),
                    "disappeared_main_categories": ";".join(
                        sample["disappeared_main_categories"]
                    ),
                    "ellipsis_normalized_reproduces_all_baseline_main": sample[
                        "ellipsis_normalized_reproduces_all_baseline_main"
                    ],
                    "ellipsis_normalized_same_main_category_set": sample[
                        "ellipsis_normalized_same_main_category_set"
                    ],
                }
            )
        for item in combo["category_details"]:
            category_rows.append(
                {
                    "model_key": combo["model_key"],
                    "model_name": combo["model_name"],
                    "api": combo["api"],
                    **item,
                }
            )

    _write_csv(output_dir / "targeted_n4_per_combo.csv", combo_rows)
    _write_csv(output_dir / "targeted_n4_sample_categories.csv", sample_rows)
    _write_csv(output_dir / "targeted_n4_per_category.csv", category_rows)

    overall = summary["overall"]
    lines: list[str] = []
    lines.append("# 官方 api_matcher 定向重采样 n=4 汇总分析（2026-12-27）")
    lines.append("")
    lines.append(
        "- 范围：2 个模型 ×4 个 API = 8 个组合；每个组合为既有基线 + 3 次定向重采样 = **n=4** 次观测（共 32 个组合×观测）。"
    )
    lines.append(
        "- 输入：`targeted_4api_20261227`（run1）、`targeted_4api_20261227_rep2`（rep2）、`targeted_4api_20261227_rep3`（rep3）各自的 `field_level_analysis/targeted_field_records.json`；既有基线为 DeepSeek、DashScope 的 5 模型批次输出。"
    )
    lines.append(
        "- 判定口径：沿用单批分析，`main_categories` 只包含结构性类别；`description` 措辞差异不计入。类别名称保留原始省略号码点（ASCII `...` 与 Unicode `…` 区分），另给省略号归一化敏感性结果。"
    )
    lines.append("- 离线只读，无 API 调用；不改变 5 模型 ×16 API 主口径。")
    lines.append("")
    lines.append("## 各样本执行概览")
    lines.append("")
    lines.append(
        "| 样本 | 请求 | HTTP 200 | 非 200 / 拦截 | total tokens | YAML / 可解析 / 映射一致 | 复现全部基线类别 | 严格同集合 | 判定标签 |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for sample in summary["per_sample"]:
        if sample["label"] == "baseline":
            lines.append(
                "| `baseline` | - | - | - | - | 8 / 8 / 8 | 8/8（参照） | 8/8（参照） | `baseline_reference` |"
            )
            continue
        totals = sample["totals"]
        lines.append(
            "| `{label}` | {requests} | {ok200} | {non200} / {blocked} | {tokens} | {yaml} / {parse} / {mapping} | {rep}/{combos} | {same}/{combos} | `{label_text}` |".format(
                label=sample["label"],
                requests=totals["requests"],
                ok200=totals["http_200"],
                non200=totals["non_200"],
                blocked=totals["blocked"],
                tokens=totals["total_tokens"],
                yaml=totals["yaml_count"],
                parse=totals["parse_ok_count"],
                mapping=totals["mapping_exact_count"],
                rep=sample["reproduces_all_baseline_main"],
                same=sample["same_main_category_set"],
                combos=sample["combos"],
                label_text=sample["criterion_label"],
            )
        )
    lines.append("")
    lines.append("## n=4 总体稳定性")
    lines.append("")
    lines.append(
        f"- 三次重采样独立按预注册阈值（≥{summary['criterion_threshold_per_sample']}/{overall['combos']} 复现基线全部主要类别）判定："
        + "、".join(
            f"`{label}` {overall['per_sample_reproduces_all'][label]}/{overall['combos']}"
            for label in summary["sample_labels"]
        )
        + f"；严格同集合分别为 "
        + "、".join(
            f"`{label}` {overall['per_sample_same_main_category_set'][label]}/{overall['combos']}"
            for label in summary["sample_labels"]
        )
        + f"。没有任何一次达到阈值，总体标签仍为 `{overall['overall_criterion_label']}`。"
    )
    lines.append(
        f"- 24 个重采样组合×观测（8 组合 ×3 次）中，复现基线全部主要类别的观测为 **{overall['resample_observations_reproducing_all_baseline_main']}/{overall['resample_combo_observations']}**，严格同集合为 **{overall['resample_observations_same_main_category_set']}/{overall['resample_combo_observations']}**。"
    )
    lines.append(
        "- 三次重采样均严格同集合的组合（{}）：{}。".format(
            len(overall["combos_strict_same_set_all_resamples"]),
            ", ".join(f"`{x}`" for x in overall["combos_strict_same_set_all_resamples"])
            or "（无）",
        )
    )
    lines.append(
        "- 三次重采样均复现基线全部主要类别的组合（{}）：{}。".format(
            len(overall["combos_reproduce_all_baseline_all_resamples"]),
            ", ".join(
                f"`{x}`" for x in overall["combos_reproduce_all_baseline_all_resamples"]
            )
            or "（无）",
        )
    )
    lines.append(
        "- 三次中部分复现（1–2 次）的组合（{}）：{}；三次均未复现全部基线类别的组合（{}）：{}。".format(
            len(overall["combos_sometimes_reproduce_all_baseline"]),
            ", ".join(
                f"`{x}`" for x in overall["combos_sometimes_reproduce_all_baseline"]
            )
            or "（无）",
            len(overall["combos_never_reproduce_all_baseline"]),
            ", ".join(f"`{x}`" for x in overall["combos_never_reproduce_all_baseline"])
            or "（无）",
        )
    )
    lines.append(
        "- 三次重采样的类别集合彼此完全相同的组合（{}）：{}；在 n=4 全部观测中类别集合发生变化的组合（{}）：{}。".format(
            len(overall["combos_resamples_identical_to_each_other"]),
            ", ".join(
                f"`{x}`" for x in overall["combos_resamples_identical_to_each_other"]
            )
            or "（无）",
            len(overall["combos_vary_across_all_4_observations"]),
            ", ".join(f"`{x}`" for x in overall["combos_vary_across_all_4_observations"])
            or "（无）",
        )
    )
    norm = overall["ellipsis_normalized"]
    lines.append(
        f"- 省略号归一化敏感性（把 Unicode `…` 与 ASCII `...` 视为同一名称）：三次重采样复现全部基线类别观测为 {norm['resample_observations_reproducing_all_baseline_main']}/24，严格同集合为 {norm['resample_observations_same_main_category_set']}/24；逐次复现全部为 "
        + "、".join(
            f"`{label}` {norm['per_sample_reproduces_all'][label]}/8"
            for label in summary["sample_labels"]
        )
        + "；三次均严格同集合组合为 "
        + (
            ", ".join(f"`{x}`" for x in norm["combos_strict_same_set_all_resamples"])
            or "（无）"
        )
        + "。没有样本达到 ≥6/8 阈值，H2 倾向不变。"
    )
    lines.append("")
    lines.append("## 逐组合 n=4 稳定性")
    lines.append("")
    lines.append(
        "| 模型 | API | 基线类别数 | run1 / rep2 / rep3 类别数 | 复现全部基线（次数） | 严格同集合（次数） | 三次重采样集合互同 | n=4 中不同集合数 | 三次均保留的基线类别 | 波动/丢失的基线类别 | 重采样新增类别并集 | 分类 |"
    )
    lines.append("|---|---|---:|---|---:|---:|---:|---:|---|---|---|---|")
    for combo in summary["combos"]:
        counts = " / ".join(
            str(len(item["main_categories"])) for item in combo["resamples"]
        )
        persistent = (
            ", ".join(f"`{c}`" for c in combo["baseline_categories_persistent_all_resamples"])
            or "（无）"
        )
        variable = (
            ", ".join(
                f"`{c}`" for c in combo["baseline_categories_variable_across_resamples"]
            )
            or "（无）"
        )
        added = (
            ", ".join(f"`{c}`" for c in combo["resample_only_categories_union"])
            or "（无）"
        )
        lines.append(
            "| `{model}` | `{api}` | {bcount} | {counts} | {rep}/{total} | {same}/{total} | {identical} | {distinct} | {persistent} | {variable} | {added} | `{label}` |".format(
                model=combo["model_name"],
                api=combo["api"],
                bcount=combo["baseline_category_count"],
                counts=counts,
                rep=combo["resamples_reproducing_all_baseline_main"],
                same=combo["resamples_same_main_category_set"],
                total=combo["resample_count"],
                identical=combo["resamples_identical_to_each_other"],
                distinct=combo["distinct_category_sets_across_all_4"],
                persistent=persistent,
                variable=variable,
                added=added,
                label=combo["stability_label"],
            )
        )
    lines.append("")
    lines.append("## 逐组合各次观测类别集合")
    lines.append("")
    for combo in summary["combos"]:
        lines.append(f"### {combo['model_name']} × `{combo['api']}`")
        lines.append("")
        lines.append(
            "- 基线（n=1）："
            + (", ".join(f"`{c}`" for c in combo["baseline_main_categories"]) or "（无）")
        )
        for item in combo["resamples"]:
            lines.append(
                "- `{sample}`（n={n}）：{categories}；复现全部={rep}，同集合={same}，status=`{status}`".format(
                    sample=item["sample"],
                    n=2 + combo["resamples"].index(item),
                    categories=", ".join(f"`{c}`" for c in item["main_categories"])
                    or "（无）",
                    rep=item["reproduces_all_baseline_main"],
                    same=item["same_main_category_set"],
                    status=item["status"],
                )
            )
        lines.append(
            "- 三次重采样中每次都出现的类别："
            + (
                ", ".join(
                    f"`{item['category']}`"
                    for item in combo["category_details"]
                    if item["present_in_all_resamples"]
                )
                or "（无）"
            )
        )
        lines.append(
            "- 三次重采样中频次 1–2/3 的类别："
            + (
                ", ".join(
                    f"`{item['category']}`({item['count_resamples_3']}/3)"
                    for item in combo["category_details"]
                    if 0 < item["count_resamples_3"] < combo["resample_count"]
                )
                or "（无）"
            )
        )
        lines.append("")
    lines.append("## 分模型汇总")
    lines.append("")
    lines.append(
        "| 模型 | 组合数 | 重采样观测数 | 复现全部基线（观测） | 严格同集合（观测） | 三次均同集合组合 | 三次均复现全部组合 | 三次均未复现全部组合 |"
    )
    lines.append("|---|---:|---:|---:|---:|---|---|---|")
    for model in summary["per_model"]:
        lines.append(
            "| `{model}` | {combos} | {obs} | {rep}/{obs} | {same}/{obs} | {strict} | {allrep} | {never} |".format(
                model=model["model_name"],
                combos=model["combos"],
                obs=model["resample_observations"],
                rep=model["resamples_reproducing_all_baseline_main"],
                same=model["resamples_same_main_category_set"],
                strict=", ".join(f"`{x}`" for x in model["combos_same_set_all_resamples"])
                or "（无）",
                allrep=", ".join(
                    f"`{x}`" for x in model["combos_reproduce_all_all_resamples"]
                )
                or "（无）",
                never=", ".join(
                    f"`{x}`"
                    for x in model["combos_never_reproduce_all_baseline_main"]
                )
                or "（无）",
            )
        )
    lines.append("")
    lines.append("## 解释边界")
    lines.append("")
    lines.append(
        "- 本汇总仅做同模型既有基线与三次定向重采样的字段结构对比；`description` 措辞差异未计入主要类别。"
    )
    lines.append(
        "- 结果仍是 2 模型 ×4 API 的探索性重复采样证据（n=4 次观测/组合），不作显著性结论，不替代 5 模型 ×16 API 主口径，也不产生新的 bug 结论。"
    )
    lines.append(
        "- 类别明细与频次见 `targeted_n4_sample_categories.csv`、`targeted_n4_per_category.csv`、`targeted_n4_per_combo.csv` 与 `targeted_n4_summary.json`。"
    )
    lines.append("")
    (output_dir / "targeted_n4_report.md").write_text(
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
        "--target-dir",
        action="append",
        default=None,
        help="Targeted resampling batch directory, relative to repo root; repeat to add samples",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT_DIR,
        help="Aggregate analysis output directory, relative to repo root",
    )
    args = parser.parse_args()
    repo_root = Path(args.repo_root).resolve()
    target_dirs = [
        (repo_root / rel).resolve()
        for rel in (args.target_dir if args.target_dir else DEFAULT_TARGET_DIRS)
    ]
    for target_dir in target_dirs:
        if not target_dir.is_dir():
            raise FileNotFoundError(f"Missing target directory: {target_dir}")
    output_dir = (repo_root / args.output_dir).resolve()
    summary = build_outputs(repo_root, target_dirs, output_dir)
    overall = summary["overall"]
    print(
        "samples={} combos={} observations={} per_sample_reproduced={} per_sample_same_set={} "
        "resample_obs_reproduced={}/{} resample_obs_same_set={}/{} "
        "strict_all={} reproduce_all_all={} never={} criterion={}".format(
            len(summary["sample_labels"]),
            overall["combos"],
            overall["total_combo_sample_observations"],
            overall["per_sample_reproduces_all"],
            overall["per_sample_same_main_category_set"],
            overall["resample_observations_reproducing_all_baseline_main"],
            overall["resample_combo_observations"],
            overall["resample_observations_same_main_category_set"],
            overall["resample_combo_observations"],
            overall["combos_strict_same_set_all_resamples"],
            overall["combos_reproduce_all_baseline_all_resamples"],
            overall["combos_never_reproduce_all_baseline"],
            overall["overall_criterion_label"],
        )
    )
    print(f"wrote {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
