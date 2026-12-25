#!/usr/bin/env python3
"""Build fuzzer specs from the frozen LLM migration pilot and audit fuzzer runs.

The official ArrayDiff fuzzer does not read RQ1 YAML at runtime; requirement
semantics live in the handler classes.  This script therefore treats the LLM
output as a handler-selection spec, then audits generated tests for exact
target-API calls and observable optional-parameter usage.
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import re
from collections import Counter
from pathlib import Path

PILOT_APIS = [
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

REFERENCE_NUMPY = {
    "sum": "sum",
    "mean": "mean",
    "sort": "sort",
    "conv": "convolve",
    "zeros": "zeros",
    "ones": "ones",
    "diag": "diag",
    "reshape": "reshape",
    "transpose": "transpose",
    "all": "all",
    "diff": "diff",
    "trace": "trace",
    "max": "max",
    "eye": "eye",
    "inv": "linalg.inv",
    "sin": "sin",
}

REFERENCE_REQUIREMENTS = {
    "sum": [("dim", "dynamic_range"), ("type", "static_range")],
    "mean": [
        ("dim", "dynamic_range"),
        ("vecdim", "dynamic_range"),
        ("all", "static_range"),
        ("outtype", "static_range"),
        ("nanflag", "static_range"),
    ],
    "sort": [("dim", "dynamic_range"), ("mode", "static_range")],
    "conv": [("shape", "static_range")],
    "zeros": [("class", "static_range")],
    "ones": [("class", "static_range")],
    "diag": [],
    "reshape": [],
    "transpose": [],
    "all": [("dim", "dynamic_range")],
    "diff": [("k", "dynamic_range"), ("dim", "dynamic_range")],
    "trace": [],
    "max": [("dim", "dynamic_range")],
    "eye": [("class", "static_range")],
    "inv": [],
    "sin": [],
}

HANDLER_CLASSES = {
    "sum": ["Sum"],
    "mean": ["Mean"],
    "sort": ["Sort"],
    "conv": ["Convolve"],
    "zeros": ["Zeros"],
    "ones": ["Ones"],
    "diag": ["Diag"],
    "reshape": ["Reshape"],
    "transpose": ["Transpose"],
    "all": ["All"],
    "diff": ["Diff"],
    "trace": ["Trace"],
    "max": ["Max"],
    "eye": ["Eye"],
    "inv": ["LinAlgInv"],
    "sin": ["Sin"],
}

API_TO_CALL = {
    api: ("np.linalg.inv" if numpy_api == "linalg.inv" else f"np.{numpy_api}")
    for api, numpy_api in REFERENCE_NUMPY.items()
}
CALL_TO_API = {call: api for api, call in API_TO_CALL.items()}

ALLOWED_NP_CALLS = set(API_TO_CALL.values()) | {
    "np.array",
    "np.savez",
    "np.full",
    "np.empty",
    "np.identity",
    "np.tri",
    "np.arange",
    "np.linspace",
    "np.logspace",
    "np.atleast_1d",
    "np.atleast_2d",
    "np.atleast_3d",
}

# Observable fuzzer-handler parameter for each requirement name.  None means
# the requirement is Octave-only or otherwise not emitted by the existing
# NumPy handler (recorded as unmapped rather than silently dropped).
REQUIREMENT_PARAM = {
    ("sum", "dim"): ("axis", "dynamic"),
    ("mean", "dim"): ("axis", "dynamic"),
    ("sort", "dim"): ("axis", "dynamic"),
    ("conv", "shape"): ("mode", "static_conv"),
    ("zeros", "class"): ("dtype", "static_dtype"),
    ("ones", "class"): ("dtype", "static_dtype"),
    ("all", "dim"): ("axis", "dynamic"),
    ("diff", "k"): ("n", "dynamic"),
    ("diff", "dim"): ("axis", "dynamic"),
    ("max", "dim"): ("axis", "dynamic"),
    ("eye", "class"): ("dtype", "static_dtype"),
    ("diag", "k"): ("k", "dynamic"),
}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_raw_records(raw_dir: Path) -> list[dict]:
    records = []
    for path in sorted(raw_dir.glob("*.json")):
        with path.open(encoding="utf-8") as f:
            record = json.load(f)
        record["_path"] = str(path)
        records.append(record)
    return records


def _majority(counter: Counter, tie_break: list[str] | None = None) -> tuple:
    max_count = max(counter.values()) if counter else 0
    if max_count == 0:
        return None, 0, True
    winners = sorted(key for key, count in counter.items() if count == max_count)
    if len(winners) == 1:
        return winners[0], max_count, False
    if tie_break:
        for candidate in tie_break:
            if candidate in winners:
                return candidate, max_count, True
    return winners[0], max_count, True


def build_specs(raw_dir: Path, out_dir: Path) -> dict:
    records = load_raw_records(raw_dir)
    by_api: dict[str, list[dict]] = {api: [] for api in PILOT_APIS}
    skipped = []
    for record in records:
        api = record.get("api")
        if api not in by_api:
            skipped.append({"path": record["_path"], "reason": f"unknown api {api!r}"})
            continue
        by_api[api].append(record)

    providers = sorted({r.get("provider") for r in records if r.get("provider")})
    out_dir.mkdir(parents=True, exist_ok=True)

    reference_apis = []
    for api in PILOT_APIS:
        reference_apis.append(
            {
                "octave_api": api,
                "numpy_api": REFERENCE_NUMPY[api],
                "handler_classes": HANDLER_CLASSES[api],
                "requirements": [
                    {"name": name, "type": req_type}
                    for name, req_type in REFERENCE_REQUIREMENTS[api]
                ],
            }
        )

    consensus_apis = []
    mapping_votes_all = {}
    schema_valid_total = 0
    schema_invalid_total = 0
    mapping_correct_total = 0
    mapping_correct_valid = 0
    valid_providers_by_api = {}

    for api in PILOT_APIS:
        api_records = sorted(by_api[api], key=lambda r: str(r.get("provider")))
        valid = [
            r
            for r in api_records
            if (r.get("metrics") or {}).get("schema_valid") is True
            and isinstance(r.get("parsed"), dict)
        ]
        invalid = [r for r in api_records if r not in valid]
        schema_valid_total += len(valid)
        schema_invalid_total += len(invalid)
        valid_providers = [r.get("provider") for r in valid]
        valid_providers_by_api[api] = valid_providers

        mapping_counter = Counter()
        for record in valid:
            pred = (record["parsed"] or {}).get("corresponding_numpy_api")
            mapping_counter[str(pred)] += 1
            if pred == REFERENCE_NUMPY[api]:
                mapping_correct_valid += 1
        for record in api_records:
            if (record.get("metrics") or {}).get("mapping_correct") is True:
                mapping_correct_total += 1
        mapping_choice, mapping_count, mapping_tie = _majority(
            mapping_counter, tie_break=[REFERENCE_NUMPY[api]]
        )
        if mapping_choice is None:
            mapping_choice = REFERENCE_NUMPY[api]
        mapping_votes_all[api] = {
            "winner": mapping_choice,
            "votes": dict(mapping_counter.most_common()),
            "tied": mapping_tie,
            "agrees_with_reference": mapping_choice == REFERENCE_NUMPY[api],
        }

        req_names: set[str] = set()
        req_maps = []
        for record in valid:
            parsed = record["parsed"]
            optional = parsed.get("optional_parameters") or []
            req_map = {}
            for item in parsed.get("optional_parameter_requirements") or []:
                if isinstance(item, dict) and item.get("name"):
                    req_map[item["name"]] = item.get("type")
            for name in set(optional) | set(req_map):
                req_names.add(name)
                if name not in req_map:
                    req_map[name] = "missing"
            req_maps.append(req_map)

        requirements = []
        for name in sorted(req_names):
            def _norm_req_type(rm: dict) -> str:
                value = rm.get(name)
                return str(value) if value not in (None, "missing") else "none"

            type_counter = Counter(_norm_req_type(rm) for rm in req_maps)
            winner, count, tied = _majority(type_counter)
            majority = bool(count > len(valid) / 2) and not tied
            requirements.append(
                {
                    "name": name,
                    "type": winner if majority else "conflict",
                    "status": "agreed" if majority else "conflict",
                    "votes": dict(type_counter.most_common()),
                }
            )

        consensus_apis.append(
            {
                "octave_api": api,
                "numpy_api": mapping_choice,
                "handler_classes": HANDLER_CLASSES[api],
                "valid_providers": valid_providers,
                "invalid_providers": [r.get("provider") for r in invalid],
                "mapping_votes": mapping_votes_all[api],
                "requirements": requirements,
            }
        )

    metadata = {
        "source_raw_dir": str(raw_dir),
        "providers": providers,
        "provider_count": len(providers),
        "records_total": len(records),
        "records_skipped": skipped,
        "schema_valid_total": schema_valid_total,
        "schema_invalid_total": schema_invalid_total,
        "schema_valid_rate": round(schema_valid_total / len(records), 6) if records else 0.0,
        "mapping_correct_from_metrics": mapping_correct_total,
        "mapping_correct_among_valid": mapping_correct_valid,
        "mapping_agrees_with_reference": all(
            item["mapping_votes"]["agrees_with_reference"] for item in consensus_apis
        ),
        "reference_requirement_count": sum(len(v) for v in REFERENCE_REQUIREMENTS.values()),
        "consensus_requirement_count": sum(
            1
            for api in consensus_apis
            for req in api["requirements"]
            if req["type"] in {"dynamic_range", "static_range"}
        ),
        "consensus_conflict_count": sum(
            1
            for api in consensus_apis
            for req in api["requirements"]
            if req["status"] == "conflict"
        ),
    }

    reference_spec = {
        "spec_version": 1,
        "spec_kind": "reference",
        "note": "Official RQ1 requirement mapping for the 16 frozen pilot APIs.",
        "metadata": {
            "source": "artifact rq1 YAML reference requirements (frozen pilot ground truth)",
            "reference_requirement_count": metadata["reference_requirement_count"],
        },
        "apis": reference_apis,
    }
    consensus_spec = {
        "spec_version": 1,
        "spec_kind": "llm_consensus",
        "note": (
            "Majority vote across schema-valid provider outputs from the frozen "
            "16-API LLM pilot; votes and conflicts are retained per requirement."
        ),
        "metadata": metadata,
        "apis": consensus_apis,
    }

    with (out_dir / "spec_reference.json").open("w", encoding="utf-8") as f:
        json.dump(reference_spec, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with (out_dir / "spec_llm_consensus.json").open("w", encoding="utf-8") as f:
        json.dump(consensus_spec, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with (out_dir / "spec_build_summary.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    return {
        "reference": reference_spec,
        "llm_consensus": consensus_spec,
        "summary": metadata,
    }


def _call_label(node: ast.Call) -> str | None:
    parts = []
    func = node.func
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    if isinstance(func, ast.Name):
        parts.append(func.id)
        parts.reverse()
        return ".".join(parts)
    return None


def _literal_or_source(node: ast.AST):
    try:
        value = ast.literal_eval(node)
        if isinstance(value, float) and value != value:
            return "nan"
        return value
    except Exception:
        return ast.unparse(node)


def _read_result(path: Path) -> str | None:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8", errors="replace").strip()


def _read_error(path: Path) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    return text[:300]


def _find_report(run_dir: Path, rel: str) -> Path:
    candidates = [run_dir / "reports" / rel]
    candidates.extend(sorted(run_dir.glob(f"ga_*/reports/{rel}")))
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _read_bugs(run_dir: Path) -> tuple[list[dict], str]:
    path = _find_report(run_dir, "bugs/bugs.csv")
    if not path.exists():
        return [], ""
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows, str(path)


def _read_statistics(run_dir: Path) -> dict:
    path = _find_report(run_dir, "statistics.csv")
    if not path.exists():
        return {"_path": str(path), "_missing": True}
    stats = {"_path": str(path)}
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            key = row.get("key")
            if key:
                stats[key] = row.get("value")
    return stats


def audit_run(run_dir: Path, spec_path: Path, output: Path | None) -> dict:
    with spec_path.open(encoding="utf-8") as f:
        spec = json.load(f)

    stat = _read_statistics(run_dir)
    bugs, bugs_path = _read_bugs(run_dir)
    test_files = sorted(run_dir.glob("ga_*/**/a/test_*.py"))

    target_calls = Counter()
    target_tests = Counter()
    all_np_calls = Counter()
    kwargs_by_api = {call: Counter() for call in API_TO_CALL.values()}
    kwargs_by_api_all = {call: Counter() for call in API_TO_CALL.values()}
    req_obs = {}
    test_details = []
    invalid_examples = []
    parse_errors = []

    for test_file in test_files:
        rel = str(test_file.relative_to(run_dir))
        a_dir = test_file.parent
        b_dir = a_dir.parent / "b"
        a_result = _read_result(a_dir / "result.txt")
        b_result = _read_result(b_dir / "result.txt")
        valid = a_result == "1" and (b_result is None or b_result == "1")
        if not valid and len(invalid_examples) < 10:
            invalid_examples.append(
                {
                    "test": rel,
                    "a_result": a_result,
                    "b_result": b_result,
                    "a_error": _read_error(a_dir / "error.txt"),
                    "b_error": _read_error(b_dir / "error.txt"),
                }
            )
        try:
            tree = ast.parse(test_file.read_text(encoding="utf-8", errors="replace"))
        except Exception as exc:
            parse_errors.append({"test": rel, "error": str(exc)})
            test_details.append({"test": rel, "valid": valid, "parse_error": True})
            continue

        api_this_test = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            label = _call_label(node)
            if not label:
                continue
            if label.startswith("np."):
                all_np_calls[label] += 1
            if label not in CALL_TO_API:
                continue
            api = CALL_TO_API[label]
            target_calls[label] += 1
            api_this_test.add(label)
            kw_nodes = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            for name in kw_nodes:
                kwargs_by_api_all[label][name] += 1
                if name in {
                    "axis",
                    "axes",
                    "dtype",
                    "mode",
                    "kind",
                    "n",
                    "k",
                    "order",
                    "keepdims",
                    "offset",
                    "axis1",
                    "axis2",
                    "out",
                }:
                    kwargs_by_api[label][name] += 1
            for req_key, (_param, _kind) in REQUIREMENT_PARAM.items():
                if req_key[0] != api or _param not in kw_nodes:
                    continue
                obs = req_obs.setdefault(
                    req_key,
                    {"present": 0, "values": Counter(), "violations": 0},
                )
                obs["present"] += 1
                value = _literal_or_source(kw_nodes[_param])
                obs["values"][repr(value)] += 1
                if not _value_valid(_kind, value):
                    obs["violations"] += 1

        for label in api_this_test:
            target_tests[label] += 1
        test_details.append(
            {
                "test": rel,
                "valid": valid,
                "a_result": a_result,
                "b_result": b_result,
                "targets": sorted(api_this_test),
            }
        )

    requirement_audit = []
    for entry in spec.get("apis", []):
        api = entry.get("octave_api")
        call = API_TO_CALL.get(api)
        for req in entry.get("requirements", []):
            if req.get("type") not in {"dynamic_range", "static_range"}:
                continue
            name = req.get("name")
            param_info = REQUIREMENT_PARAM.get((api, name))
            record = {
                "octave_api": api,
                "requirement": name,
                "type": req.get("type"),
                "spec_status": req.get("status", "reference"),
                "mapped_param": param_info[0] if param_info else None,
                "mapping_kind": param_info[1] if param_info else "unmapped",
                "calls": target_calls.get(call, 0) if call else 0,
                "observations": 0,
                "present": 0,
                "absent": 0,
                "violations": 0,
                "values": {},
                "note": "",
            }
            if not param_info or not call:
                record["note"] = "Octave-only or not emitted by existing NumPy handler"
            else:
                obs = req_obs.get((api, name), {"present": 0, "values": Counter(), "violations": 0})
                record["observations"] = target_calls.get(call, 0)
                record["present"] = obs["present"]
                record["absent"] = max(0, target_calls.get(call, 0) - obs["present"])
                record["violations"] = obs["violations"]
                record["values"] = dict(obs["values"].most_common(20))
            requirement_audit.append(record)

    unexpected = {
        label: count
        for label, count in sorted(all_np_calls.items())
        if label not in ALLOWED_NP_CALLS
    }
    target_api_coverage = {
        API_TO_CALL[api]: {
            "calls": target_calls.get(API_TO_CALL[api], 0),
            "tests": target_tests.get(API_TO_CALL[api], 0),
        }
        for api in PILOT_APIS
    }
    audit = {
        "run_dir": str(run_dir),
        "spec_path": str(spec_path),
        "spec_kind": spec.get("spec_kind"),
        "statistics": stat,
        "tests_total": len(test_files),
        "tests_valid": sum(1 for d in test_details if d.get("valid")),
        "tests_invalid": sum(1 for d in test_details if not d.get("valid")),
        "invalid_test_examples": invalid_examples,
        "test_parse_errors": parse_errors,
        "target_api_coverage": target_api_coverage,
        "target_apis_covered": sum(
            1 for v in target_api_coverage.values() if v["calls"] > 0
        ),
        "target_apis_missing": [
            call for call, v in target_api_coverage.items() if v["calls"] == 0
        ],
        "target_api_calls_total": sum(target_calls.values()),
        "all_np_calls": dict(all_np_calls.most_common()),
        "unexpected_np_calls": unexpected,
        "optional_kwargs_by_target": {
            call: dict(counter.most_common())
            for call, counter in kwargs_by_api.items()
            if counter
        },
        "all_kwargs_by_target": {
            call: dict(counter.most_common())
            for call, counter in kwargs_by_api_all.items()
            if counter
        },
        "requirement_audit": requirement_audit,
        "candidate_bug_rows": len(bugs),
        "candidate_bugs_path": bugs_path,
        "candidate_bug_file_names": [row.get("file_name") for row in bugs],
        "tests": test_details,
    }

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8") as f:
            json.dump(audit, f, ensure_ascii=False, indent=2)
            f.write("\n")

    print(json.dumps({k: v for k, v in audit.items() if k != "tests"}, ensure_ascii=False, indent=2)[:12000])
    return audit


def _value_valid(kind: str, value) -> bool:
    if kind == "static_conv":
        return value in {"full", "valid", "same"}
    if kind == "static_dtype":
        return isinstance(value, str) and bool(value.strip())
    if kind == "dynamic":
        if value is None or value == "None":
            return True
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        if isinstance(value, tuple):
            return all(isinstance(item, int) and not isinstance(item, bool) for item in value)
        return False
    return True


def summarize(reference_audit: Path, consensus_audit: Path, out_dir: Path) -> dict:
    with reference_audit.open(encoding="utf-8") as f:
        ref = json.load(f)
    with consensus_audit.open(encoding="utf-8") as f:
        con = json.load(f)
    summary = {
        "reference": {
            "run_dir": ref["run_dir"],
            "statistics": ref["statistics"],
            "tests_total": ref["tests_total"],
            "tests_valid": ref["tests_valid"],
            "tests_invalid": ref["tests_invalid"],
            "target_apis_covered": ref["target_apis_covered"],
            "target_apis_missing": ref["target_apis_missing"],
            "target_api_calls_total": ref["target_api_calls_total"],
            "target_api_coverage": ref["target_api_coverage"],
            "unexpected_np_calls": ref["unexpected_np_calls"],
            "optional_kwargs_by_target": ref["optional_kwargs_by_target"],
            "requirement_audit": ref["requirement_audit"],
            "candidate_bug_rows": ref["candidate_bug_rows"],
        },
        "llm_consensus": {
            "run_dir": con["run_dir"],
            "statistics": con["statistics"],
            "tests_total": con["tests_total"],
            "tests_valid": con["tests_valid"],
            "tests_invalid": con["tests_invalid"],
            "target_apis_covered": con["target_apis_covered"],
            "target_apis_missing": con["target_apis_missing"],
            "target_api_calls_total": con["target_api_calls_total"],
            "target_api_coverage": con["target_api_coverage"],
            "unexpected_np_calls": con["unexpected_np_calls"],
            "optional_kwargs_by_target": con["optional_kwargs_by_target"],
            "requirement_audit": con["requirement_audit"],
            "candidate_bug_rows": con["candidate_bug_rows"],
        },
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "comparison.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2)[:12000])
    return summary


def main() -> None:
    root = repo_root()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="build reference and LLM-consensus specs")
    p_build.add_argument(
        "--raw-dir",
        type=Path,
        default=root / "results" / "llm_pilot_20261225" / "raw",
    )
    p_build.add_argument(
        "--out-dir",
        type=Path,
        default=root / "results" / "llm_pilot_to_fuzzer" / "specs",
    )

    p_audit = sub.add_parser("audit", help="audit one fuzzer run against a spec")
    p_audit.add_argument("--run-dir", type=Path, required=True)
    p_audit.add_argument("--spec", type=Path, required=True)
    p_audit.add_argument("--output", type=Path, default=None)

    p_sum = sub.add_parser("summarize", help="compare two audit JSON files")
    p_sum.add_argument("--reference-audit", type=Path, required=True)
    p_sum.add_argument("--consensus-audit", type=Path, required=True)
    p_sum.add_argument(
        "--out-dir",
        type=Path,
        default=root / "results" / "llm_pilot_to_fuzzer",
    )

    args = parser.parse_args()
    if args.command == "build":
        build_specs(args.raw_dir, args.out_dir)
    elif args.command == "audit":
        audit_run(args.run_dir, args.spec, args.output)
    elif args.command == "summarize":
        summarize(args.reference_audit, args.consensus_audit, args.out_dir)


if __name__ == "__main__":
    main()
