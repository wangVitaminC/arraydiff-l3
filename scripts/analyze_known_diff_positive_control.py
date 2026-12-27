#!/usr/bin/env python3
"""Aggregate known-difference positive-control runs and deterministic probes."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

KNOWN_CLASSES = ("delete", "diagflat", "trunc")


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


def _read_statistics(path: Path):
    values = {}
    if not path.exists():
        return values
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) < 2 or row[0] == "key":
                continue
            key, raw = row[0], row[1]
            num = _number(raw)
            values[key] = int(num) if num is not None and num.is_integer() else (num if num is not None else raw)
    return values


def _read_bugs(path: Path):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _read_events(path: Path):
    if not path.exists():
        return []
    events = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                events.append({"_parse_error": line[:500]})
    return events


def _classify_event(event):
    if not isinstance(event, dict):
        return None
    cls = event.get("bug_expression_class")
    trig = event.get("trigger") or {}
    shapes = trig.get("chosen_shapes")
    creation_is_create = trig.get("chosen_creation_is_create_array")
    if cls == "DiagFlat":
        if shapes == [] and creation_is_create is False:
            return "diagflat"
        return None
    if cls == "Delete":
        if (
            shapes == []
            and creation_is_create is False
            and trig.get("params") == [0]
            and trig.get("axis") is None
        ):
            return "delete"
        return None
    if cls == "Trunc":
        if (
            trig.get("chosen_dtype") == "Int64"
            and trig.get("out_present") is True
            and trig.get("out_dtype") == "Int64"
            and shapes == trig.get("out_shapes")
        ):
            return "trunc"
        return None
    return None


def _candidate_api(event):
    if not isinstance(event, dict):
        return None
    cls = event.get("bug_expression_class")
    mapping = {"DiagFlat": "diagflat", "Delete": "delete", "Trunc": "trunc"}
    if cls in mapping:
        return mapping[cls]
    locate = str(event.get("locate") or "")
    code = str(event.get("bug_expression_code") or "")
    text = f"{locate} {code}"
    for api in KNOWN_CLASSES:
        if f"np.{api}(" in text:
            return api
    return None


def _load_run(run_dir: Path, arm: str, seed: int):
    ga_dirs = sorted(p for p in run_dir.glob("ga_*") if p.is_dir())
    ga_dir = ga_dirs[-1] if ga_dirs else None
    statistics = _read_statistics(ga_dir / "reports" / "statistics.csv") if ga_dir else {}
    bug_rows = _read_bugs(ga_dir / "reports" / "bugs" / "bugs.csv") if ga_dir else []
    events = _read_events(run_dir / "bench_events.jsonl")

    compact_events = []
    first_by_class = {}
    for idx, event in enumerate(events):
        if not isinstance(event, dict) or "_parse_error" in event:
            compact_events.append({"index": idx, "parse_error": event.get("_parse_error")})
            continue
        known_class = _classify_event(event)
        api = _candidate_api(event)
        compact = {
            "index": idx,
            "round": event.get("round"),
            "test_count": event.get("test_count"),
            "elapsed_s": event.get("elapsed_s"),
            "file_name": event.get("file_name"),
            "error": event.get("error"),
            "locate": event.get("locate"),
            "bug_expression_class": event.get("bug_expression_class"),
            "candidate_api": api,
            "known_class": known_class,
            "trigger": event.get("trigger", {}),
        }
        compact_events.append(compact)
        if known_class and known_class not in first_by_class:
            first_by_class[known_class] = {
                "event_index": idx,
                "round": compact["round"],
                "test_count": compact["test_count"],
                "elapsed_s": compact["elapsed_s"],
                "file_name": compact["file_name"],
                "locate": compact["locate"],
                "error": compact["error"],
            }

    known_events = [e for e in compact_events if e.get("known_class")]
    first_known = None
    if known_events:
        first_known = min(
            known_events,
            key=lambda e: (
                e.get("elapsed_s") if e.get("elapsed_s") is not None else float("inf"),
                e.get("test_count") if e.get("test_count") is not None else float("inf"),
                e.get("index", 0),
            ),
        )

    target_candidates = [e for e in compact_events if e.get("candidate_api") in KNOWN_CLASSES]
    unclassified_target = [
        e for e in target_candidates if not e.get("known_class")
    ]
    non_target = [
        e for e in compact_events
        if e.get("candidate_api") not in KNOWN_CLASSES and "parse_error" not in e
    ]

    return {
        "arm": arm,
        "seed": seed,
        "path": str(run_dir),
        "ga_dir": str(ga_dir) if ga_dir else None,
        "statistics": statistics,
        "rounds": statistics.get("round"),
        "time_s": statistics.get("time"),
        "tests_total": statistics.get("test_count"),
        "invalid_tests": statistics.get("invalid_test_count"),
        "bugs_rows": len(bug_rows),
        "trace_events": len(events),
        "known_classes": sorted(first_by_class),
        "candidate_api_classes": sorted(
            {e.get("candidate_api") for e in compact_events if e.get("candidate_api")}
        ),
        "first_by_class": first_by_class,
        "first_known": first_known,
        "known_event_count": len(known_events),
        "unclassified_target_event_count": len(unclassified_target),
        "non_target_event_count": len(non_target),
        "events": compact_events,
    }


def _load_probe(probe_dir: Path):
    probes = {}
    if not probe_dir or not probe_dir.is_dir():
        return probes
    for path in sorted(probe_dir.glob("probe_*.json")):
        arm = path.stem[len("probe_"):]
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            probes[arm] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        handlers = {}
        for name, record in (data.get("handlers") or {}).items():
            satisfied = int(record.get("satisfied", 0) or 0)
            triggered = int(record.get("trigger_condition", 0) or 0)
            handlers[name] = {
                "satisfied": satisfied,
                "trigger_condition": triggered,
                "trigger_rate": (triggered / satisfied) if satisfied else None,
                "code_examples": record.get("code_examples", []),
                "chosen_variables": record.get("chosen_variables", {}),
            }
        probes[arm] = {
            "samples": data.get("samples"),
            "seed": data.get("seed"),
            "known_diff_semantics": data.get("known_diff_semantics"),
            "handlers": handlers,
        }
    return probes


def _arm_summary(runs, arm):
    arm_runs = sorted([r for r in runs if r["arm"] == arm], key=lambda x: x["seed"])
    n = len(arm_runs)
    known_union = sorted({c for r in arm_runs for c in r["known_classes"]})
    hit_runs = [r for r in arm_runs if r["known_classes"]]
    first_elapsed = [
        r["first_known"].get("elapsed_s")
        for r in hit_runs
        if r["first_known"] and r["first_known"].get("elapsed_s") is not None
    ]
    first_tests = [
        r["first_known"].get("test_count")
        for r in hit_runs
        if r["first_known"] and r["first_known"].get("test_count") is not None
    ]
    per_class = {}
    for cls in KNOWN_CLASSES:
        cls_runs = [r for r in arm_runs if cls in r["known_classes"]]
        cls_elapsed = [
            r["first_by_class"][cls].get("elapsed_s")
            for r in cls_runs
            if r["first_by_class"][cls].get("elapsed_s") is not None
        ]
        cls_tests = [
            r["first_by_class"][cls].get("test_count")
            for r in cls_runs
            if r["first_by_class"][cls].get("test_count") is not None
        ]
        per_class[cls] = {
            "runs_hit": len(cls_runs),
            "run_hit_rate": (len(cls_runs) / n) if n else None,
            "events": sum(
                1 for r in arm_runs for e in r["events"] if e.get("known_class") == cls
            ),
            "first_elapsed_s": _describe(cls_elapsed),
            "first_test_count": _describe(cls_tests),
        }
    return {
        "runs": n,
        "tests_total": _describe(r["tests_total"] for r in arm_runs),
        "invalid_tests": _describe(r["invalid_tests"] for r in arm_runs),
        "time_s": _describe(r["time_s"] for r in arm_runs),
        "rounds": _describe(r["rounds"] for r in arm_runs),
        "candidate_events": _describe(r["trace_events"] for r in arm_runs),
        "known_events": _describe(r["known_event_count"] for r in arm_runs),
        "runs_with_known_hit": len(hit_runs),
        "known_hit_rate": (len(hit_runs) / n) if n else None,
        "unique_known_classes": known_union,
        "unique_known_class_count": len(known_union),
        "first_known_elapsed_s": _describe(first_elapsed),
        "first_known_test_count": _describe(first_tests),
        "per_class": per_class,
        "unclassified_target_events": sum(r["unclassified_target_event_count"] for r in arm_runs),
        "non_target_events": sum(r["non_target_event_count"] for r in arm_runs),
        "runs_detail": arm_runs,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs-dir", required=True)
    parser.add_argument("--probe-dir", default="")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    runs_dir = Path(args.runs_dir)
    probe_dir = Path(args.probe_dir) if args.probe_dir else None
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    runs = []
    for run_dir in sorted(p for p in runs_dir.iterdir() if p.is_dir()):
        stem = run_dir.name
        if "_" not in stem:
            continue
        arm, seed_text = stem.rsplit("_", 1)
        if not seed_text.isdigit():
            continue
        runs.append(_load_run(run_dir, arm, int(seed_text)))

    arms = sorted({r["arm"] for r in runs})
    arm_summary = {arm: _arm_summary(runs, arm) for arm in arms}
    probes = _load_probe(probe_dir)

    summary = {
        "known_classes": list(KNOWN_CLASSES),
        "arms": {
            arm: {k: v for k, v in data.items() if k != "runs_detail"}
            for arm, data in arm_summary.items()
        },
        "runs": [
            {k: v for k, v in run.items() if k != "events"}
            for run in sorted(runs, key=lambda r: (r["arm"], r["seed"]))
        ],
        "probes": probes,
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = ["# Known-difference positive-control summary", ""]
    lines.append(
        "Two offline arms (`baseline` vs constructed `trigger_aware`) share the same "
        "API subset and fixed-round settings. Known classes are verified structurally "
        "from trace fields: `delete`/`diagflat` require a manipulation-created NumPy "
        "scalar, and `trunc` requires an integer variable with an integer `out`."
    )
    lines.append("")
    lines.append("## Arm metric summary")
    lines.append("")
    lines.append(
        "| arm | n | rounds | time(s) | tests | invalid | candidate events | known events | "
        "runs with known hit | hit rate | unique known classes |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for arm in arms:
        s = arm_summary[arm]
        hit_rate = "-" if s["known_hit_rate"] is None else f"{s['known_hit_rate']:.2f}"
        unique = ",".join(s["unique_known_classes"]) or "-"
        lines.append(
            f"| {arm} | {s['runs']} | {_describe_cell(s['rounds'])} | "
            f"{_describe_cell(s['time_s'])} | {_describe_cell(s['tests_total'])} | "
            f"{_describe_cell(s['invalid_tests'])} | {_describe_cell(s['candidate_events'])} | "
            f"{_describe_cell(s['known_events'])} | {s['runs_with_known_hit']} | "
            f"{hit_rate} | {unique} |"
        )
    lines.append("")
    lines.append("## Runs")
    lines.append("")
    lines.append(
        "| arm | seed | tests | invalid | rounds | time(s) | trace events | bugs rows | "
        "known classes | first known (round/test/s) | first locate |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|")
    for run in sorted(runs, key=lambda r: (arms.index(r["arm"]), r["seed"])):
        fk = run.get("first_known") or {}
        first_desc = (
            f"{fk.get('round')}/{fk.get('test_count')}/{fk.get('elapsed_s')}" if fk else "-"
        )
        first_locate = (fk.get("locate") or "-") if fk else "-"
        first_locate = str(first_locate).replace("|", "\\|")
        classes = ",".join(run["known_classes"]) or "-"
        lines.append(
            f"| {run['arm']} | {run['seed']} | {run['tests_total']} | {run['invalid_tests']} | "
            f"{run['rounds']} | {run['time_s']} | {run['trace_events']} | {run['bugs_rows']} | "
            f"{classes} | {first_desc} | {first_locate} |"
        )
    lines.append("")
    lines.append("## Per-class detection")
    lines.append("")
    lines.append(
        "| class | arm | runs hit/n | hit rate | events | first elapsed s (mean±std[min–max]) | "
        "first test_count (mean±std[min–max]) |"
    )
    lines.append("|---|---|---:|---:|---:|---|---|")
    for cls in KNOWN_CLASSES:
        for arm in arms:
            pc = arm_summary[arm]["per_class"][cls]
            rate = "-" if pc["run_hit_rate"] is None else f"{pc['run_hit_rate']:.2f}"
            lines.append(
                f"| {cls} | {arm} | {pc['runs_hit']}/{arm_summary[arm]['runs']} | {rate} | "
                f"{pc['events']} | {_describe_cell(pc['first_elapsed_s'])} | "
                f"{_describe_cell(pc['first_test_count'])} |"
            )
    lines.append("")
    lines.append("## Unclassified events")
    lines.append("")
    for arm in arms:
        s = arm_summary[arm]
        lines.append(
            f"- `{arm}`: unclassified target-API events = {s['unclassified_target_events']}, "
            f"non-target events = {s['non_target_events']}."
        )
    lines.append("")
    if probes:
        lines.append("## Deterministic handler probe")
        lines.append("")
        lines.append("| arm | handler | trigger_condition/satisfied | rate | code examples |")
        lines.append("|---|---|---:|---:|---|")
        for probe_arm in sorted(probes):
            data = probes[probe_arm]
            if "error" in data:
                lines.append(f"| {probe_arm} | error | - | - | {data['error']} |")
                continue
            for handler in ("DiagFlat", "Delete", "Trunc"):
                rec = (data.get("handlers") or {}).get(handler)
                if not rec:
                    continue
                sat = rec["satisfied"]
                trig = rec["trigger_condition"]
                rate = "-" if not sat else f"{rec['trigger_rate']:.2f}"
                examples = "; ".join(rec.get("code_examples", [])[:2]).replace("|", "\\|")
                lines.append(
                    f"| {probe_arm} | {handler} | {trig}/{sat} | {rate} | {examples} |"
                )
        lines.append("")
    (output_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"arms": list(arm_summary), "runs": len(runs), "probes": list(probes)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
