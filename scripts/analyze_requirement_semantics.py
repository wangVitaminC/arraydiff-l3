#!/usr/bin/env python3
"""Aggregate requirement-semantics experiment audit JSON files."""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def _merge_values(dst, src):
    for key, count in (src or {}).items():
        dst[key] += int(count)


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _describe(values):
    nums = [x for x in (_number(v) for v in values) if x is not None]
    if not nums:
        return {"n": 0, "mean": None, "std": None, "min": None, "max": None}
    mean = sum(nums) / len(nums)
    if len(nums) > 1:
        std = (sum((x - mean) ** 2 for x in nums) / (len(nums) - 1)) ** 0.5
    else:
        std = 0.0
    return {
        "n": len(nums),
        "mean": round(mean, 2),
        "std": round(std, 2),
        "min": round(min(nums), 2),
        "max": round(max(nums), 2),
    }


def _describe_cell(desc):
    if not desc["n"]:
        return "-"
    return f"{desc['mean']:.2f} ± {desc['std']:.2f} [{desc['min']:.2f}–{desc['max']:.2f}]"


def _load_audit(path, arm, seed):
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        "arm": arm,
        "seed": seed,
        "path": str(path),
        "run_dir": data.get("run_dir"),
        "spec_kind": data.get("spec_kind"),
        "tests_total": data.get("tests_total", 0),
        "tests_valid": data.get("tests_valid", 0),
        "tests_invalid": data.get("tests_invalid", 0),
        "target_apis_covered": data.get("target_apis_covered", 0),
        "target_apis_missing": data.get("target_apis_missing", []),
        "target_api_calls_total": data.get("target_api_calls_total", 0),
        "candidate_bug_rows": data.get("candidate_bug_rows", 0),
        "unexpected_np_calls": data.get("unexpected_np_calls", {}),
        "target_api_coverage": data.get("target_api_coverage", {}),
        "optional_kwargs_by_target": data.get("optional_kwargs_by_target", {}),
        "requirement_audit": data.get("requirement_audit", []),
        "statistics": data.get("statistics", {}),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audits-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    audits_dir = Path(args.audits_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    runs = []
    for path in sorted(audits_dir.glob("*.json")):
        stem = path.stem
        if "_" not in stem:
            continue
        arm, seed_text = stem.rsplit("_", 1)
        if not seed_text.isdigit():
            continue
        runs.append(_load_audit(path, arm, int(seed_text)))

    arms = sorted({run["arm"] for run in runs})
    req_order = []
    req_meta = {}
    arm_meta = {arm: {} for arm in arms}
    arm_req = {arm: defaultdict(lambda: {
        "calls": 0, "observations": 0, "present": 0, "absent": 0,
        "violations": 0, "values": Counter(),
    }) for arm in arms}
    arm_cov = {arm: defaultdict(lambda: {"calls": 0, "tests": 0}) for arm in arms}
    arm_optional = {arm: defaultdict(lambda: Counter()) for arm in arms}

    for run in runs:
        arm = run["arm"]
        for req in run["requirement_audit"]:
            key = (req.get("octave_api"), req.get("requirement"))
            meta = {
                "type": req.get("type"),
                "spec_status": req.get("spec_status"),
                "mapped_param": req.get("mapped_param"),
                "mapping_kind": req.get("mapping_kind"),
                "note": req.get("note", ""),
            }
            if key not in req_meta:
                req_order.append(key)
                req_meta[key] = meta
            arm_meta[arm].setdefault(key, meta)
            agg = arm_req[arm][key]
            for field in ("calls", "observations", "present", "absent", "violations"):
                agg[field] += int(req.get(field, 0) or 0)
            _merge_values(agg["values"], req.get("values", {}))
        for api, cov in run["target_api_coverage"].items():
            arm_cov[arm][api]["calls"] += int(cov.get("calls", 0))
            arm_cov[arm][api]["tests"] += int(cov.get("tests", 0))
        for api, kwargs in run["optional_kwargs_by_target"].items():
            for param, count in kwargs.items():
                arm_optional[arm][api][param] += int(count)

    arm_summary = {}
    for arm in arms:
        arm_runs = [r for r in runs if r["arm"] == arm]
        reqs = {}
        for key in req_order:
            agg = arm_req[arm][key]
            obs = agg["observations"]
            meta = arm_meta[arm].get(key, req_meta[key])
            reqs[f"{key[0]}.{key[1]}"] = {
                **meta,
                **{k: agg[k] for k in ("calls", "observations", "present", "absent", "violations")},
                "present_rate": (agg["present"] / obs) if obs else None,
                "values": dict(agg["values"].most_common(30)),
            }
        cov = {}
        for api, counts in sorted(arm_cov[arm].items()):
            cov[api] = {
                **counts,
                "optional_kwargs": dict(arm_optional[arm].get(api, {})),
            }
        arm_summary[arm] = {
            "runs": len(arm_runs),
            "tests_total": sum(r["tests_total"] for r in arm_runs),
            "tests_valid": sum(r["tests_valid"] for r in arm_runs),
            "tests_invalid": sum(r["tests_invalid"] for r in arm_runs),
            "target_api_calls_total": sum(r["target_api_calls_total"] for r in arm_runs),
            "candidate_bug_rows": sum(r["candidate_bug_rows"] for r in arm_runs),
            "metric_summary": {
                "round": _describe(r["statistics"].get("round") for r in arm_runs),
                "time": _describe(r["statistics"].get("time") for r in arm_runs),
                "tests_total": _describe(r["tests_total"] for r in arm_runs),
                "tests_invalid": _describe(r["tests_invalid"] for r in arm_runs),
                "target_apis_covered": _describe(r["target_apis_covered"] for r in arm_runs),
                "target_api_calls_total": _describe(r["target_api_calls_total"] for r in arm_runs),
                "candidate_bug_rows": _describe(r["candidate_bug_rows"] for r in arm_runs),
            },
            "target_coverage_by_run": [
                {"seed": r["seed"], "covered": r["target_apis_covered"], "missing": r["target_apis_missing"]}
                for r in sorted(arm_runs, key=lambda x: x["seed"])
            ],
            "unexpected_np_calls": dict(
                sum(
                    (Counter(r["unexpected_np_calls"]) for r in arm_runs),
                    Counter(),
                )
            ),
            "requirement_audit": reqs,
            "target_api_coverage": cov,
        }

    summary = {
        "arms": arm_summary,
        "runs": [
            {k: v for k, v in run.items() if k not in ("requirement_audit", "target_api_coverage", "optional_kwargs_by_target")}
            for run in sorted(runs, key=lambda x: (x["arm"], x["seed"]))
        ],
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = ["# Requirement semantics experiment audit summary", ""]
    lines.append("## Arm metric summary")
    lines.append("")
    lines.append("| arm | n | round | time(s) | tests | invalid | coverage | target calls | candidates |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for arm in arms:
        metrics = arm_summary[arm]["metric_summary"]
        lines.append(
            f"| {arm} | {arm_summary[arm]['runs']} | {_describe_cell(metrics['round'])} | "
            f"{_describe_cell(metrics['time'])} | {_describe_cell(metrics['tests_total'])} | "
            f"{_describe_cell(metrics['tests_invalid'])} | {_describe_cell(metrics['target_apis_covered'])} | "
            f"{_describe_cell(metrics['target_api_calls_total'])} | {_describe_cell(metrics['candidate_bug_rows'])} |"
        )
    lines.append("")
    lines.append("## Runs")
    lines.append("")
    lines.append("| arm | seed | tests | invalid | coverage | missing | target calls | candidates |")
    lines.append("|---|---:|---:|---:|---:|---|---:|---:|")
    for run in sorted(runs, key=lambda x: (arms.index(x["arm"]), x["seed"])):
        missing = ",".join(run["target_apis_missing"]) or "-"
        lines.append(
            f"| {run['arm']} | {run['seed']} | {run['tests_total']} | {run['tests_invalid']} | "
            f"{run['target_apis_covered']}/16 | {missing} | {run['target_api_calls_total']} | {run['candidate_bug_rows']} |"
        )
    lines.append("")
    lines.append("## Mapped requirement keyword presence")
    lines.append("")
    header = "| requirement | type | param | " + " | ".join(arms) + " |"
    lines.append(header)
    lines.append("|---|---|---|" + "|".join("---" for _ in arms) + "|")
    for key in req_order:
        meta = req_meta[key]
        if not meta["mapped_param"]:
            continue
        cells = []
        for arm in arms:
            agg = arm_req[arm][key]
            obs = agg["observations"]
            rate = f"{agg['present']}/{obs}" if obs else "0/0"
            if agg["violations"]:
                rate += f" (viol {agg['violations']})"
            cells.append(rate)
        lines.append(
            f"| {key[0]}.{key[1]} | {meta['type']} | {meta['mapped_param']} | " + " | ".join(cells) + " |"
        )
    lines.append("")
    lines.append("## Requirement value distributions")
    lines.append("")
    for arm in arms:
        lines.append(f"### {arm}")
        lines.append("")
        lines.append("| requirement | values |")
        lines.append("|---|---|")
        for key in req_order:
            meta = req_meta[key]
            if not meta["mapped_param"]:
                continue
            values = arm_req[arm][key]["values"]
            if values:
                value_text = ", ".join(f"{k}:{v}" for k, v in values.most_common(12))
            else:
                value_text = "-"
            lines.append(f"| {key[0]}.{key[1]} | {value_text} |")
        lines.append("")
    lines.append("## Unmapped requirements")
    lines.append("")
    lines.append("| requirement | type | " + " | ".join(arms) + " |")
    lines.append("|---|---|" + "|".join("---" for _ in arms) + "|")
    for key in req_order:
        meta = req_meta[key]
        if meta["mapped_param"]:
            continue
        cells = []
        for arm in arms:
            agg = arm_req[arm][key]
            cells.append(f"calls {agg['calls']}, obs {agg['observations']}")
        lines.append(f"| {key[0]}.{key[1]} | {meta['type']} | " + " | ".join(cells) + " |")
    lines.append("")
    (output_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        arm: {
            "tests_total": arm_summary[arm]["tests_total"],
            "tests_invalid": arm_summary[arm]["tests_invalid"],
            "target_api_calls_total": arm_summary[arm]["target_api_calls_total"],
            "candidate_bug_rows": arm_summary[arm]["candidate_bug_rows"],
        }
        for arm in arms
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
