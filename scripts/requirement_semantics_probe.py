#!/usr/bin/env python3
"""Deterministic handler-sampling probe for requirement-semantics experiments.

Run inside the ArrayDiff image with the hook mounted and PYTHONPATH=/hook.
The hook applies the in-memory patches selected by ARRAYDIFF_REQUIREMENT_SEMANTICS.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path


def _make_avm(shapes_list):
    from chromosome.basic import ArrayVariable, ArrayVariableManager, Creation, DType
    from chromosome.create_array import CreateArray

    avm = ArrayVariableManager()
    for i, shape in enumerate(shapes_list, start=1):
        ca = CreateArray(DType.Int64, *shape)
        av = ArrayVariable(100 + i, f"a{i}", Creation(ca), DType.Int64, *shape)
        avm.add_variable(av)
    return avm


def _sample_summary(factory, avm, samples, seed):
    out = {"satisfied": 0, "axis_present": 0, "values": Counter(), "code_examples": []}
    for i in range(samples):
        random.seed(seed + i)
        try:
            h = factory()
            if not h.is_satisfied():
                continue
            out["satisfied"] += 1
            value = getattr(h, "axis", None)
            if value is not None:
                out["axis_present"] += 1
            out["values"][repr(value)] += 1
            if len(out["code_examples"]) < 3:
                out["code_examples"].append(h.get_code("np"))
        except Exception as exc:
            errors = out.setdefault("errors", [])
            if len(errors) < 5:
                errors.append(f"{type(exc).__name__}: {exc}")
    return out


def _sample_sort(factory, avm, samples, seed):
    out = {"satisfied": 0, "axis_present": 0, "values": Counter(), "code_examples": []}
    for i in range(samples):
        random.seed(seed + i)
        try:
            h = factory()
            if not h.is_satisfied():
                continue
            out["satisfied"] += 1
            value = h.opts.get("axis")
            if value is not None:
                out["axis_present"] += 1
            out["values"][repr(value)] += 1
            if len(out["code_examples"]) < 3:
                out["code_examples"].append(h.get_code("np"))
        except Exception as exc:
            errors = out.setdefault("errors", [])
            if len(errors) < 5:
                errors.append(f"{type(exc).__name__}: {exc}")
    return out


def _sample_conv(factory, avm, samples, seed):
    out = {"satisfied": 0, "mode_present": 0, "values": Counter(), "code_examples": []}
    for i in range(samples):
        random.seed(seed + i)
        try:
            h = factory()
            if not h.is_satisfied():
                continue
            out["satisfied"] += 1
            value = h.opts.get("mode")
            if value is not None:
                out["mode_present"] += 1
            out["values"][repr(value)] += 1
            if len(out["code_examples"]) < 3:
                out["code_examples"].append(h.get_code("np"))
        except Exception as exc:
            errors = out.setdefault("errors", [])
            if len(errors) < 5:
                errors.append(f"{type(exc).__name__}: {exc}")
    return out


def _sample_diff(factory, avm, samples, seed):
    out = {
        "satisfied": 0,
        "axis_present": 0,
        "n_present": 0,
        "axis_values": Counter(),
        "n_values": Counter(),
        "code_examples": [],
    }
    for i in range(samples):
        random.seed(seed + i)
        try:
            h = factory()
            if not h.is_satisfied():
                continue
            out["satisfied"] += 1
            axis = h.opts.get("axis")
            n = h.opts.get("n")
            if axis is not None:
                out["axis_present"] += 1
            if n is not None:
                out["n_present"] += 1
            out["axis_values"][repr(axis)] += 1
            out["n_values"][repr(n)] += 1
            if len(out["code_examples"]) < 3:
                out["code_examples"].append(h.get_code("np"))
        except Exception as exc:
            errors = out.setdefault("errors", [])
            if len(errors) < 5:
                errors.append(f"{type(exc).__name__}: {exc}")
    return out


def _sample_diag(factory, avm, samples, seed):
    out = {"satisfied": 0, "k_present": 0, "values": Counter(), "code_examples": []}
    for i in range(samples):
        random.seed(seed + i)
        try:
            h = factory()
            if not h.is_satisfied():
                continue
            out["satisfied"] += 1
            value = h.k
            if value is not None:
                out["k_present"] += 1
            out["values"][repr(value)] += 1
            if len(out["code_examples"]) < 3:
                out["code_examples"].append(h.get_code("np"))
        except Exception as exc:
            errors = out.setdefault("errors", [])
            if len(errors) < 5:
                errors.append(f"{type(exc).__name__}: {exc}")
    return out


def _sample_create(factory, samples, seed):
    out = {"satisfied": 0, "dtype_present": 0, "values": Counter(), "code_examples": []}
    for i in range(samples):
        random.seed(seed + i)
        try:
            h = factory()
            out["satisfied"] += 1
            value = h.dtype
            out["values"][repr(value)] += 1
            out["dtype_present"] += 1
            if len(out["code_examples"]) < 3:
                out["code_examples"].append(h.get_create_array_code("np"))
        except Exception as exc:
            errors = out.setdefault("errors", [])
            if len(errors) < 5:
                errors.append(f"{type(exc).__name__}: {exc}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261225)
    args = parser.parse_args()

    from utils.properties import Properties

    Properties.TEST_LIBRARY = "numpy"
    Properties.SEMANTIC_CHECK = True
    Properties.P_USE_OUT_VARIABLE = -1

    import chromosome.manipulation_array as ma
    import chromosome.create_array as ca

    avm_2d = _make_avm([(3, 4), (2, 3)])
    avm_1d = _make_avm([(3,), (4,)])

    specs = [
        ("Sum", "summary", lambda: ma.Sum(avm_2d)),
        ("Mean", "summary", lambda: ma.Mean(avm_2d)),
        ("All", "summary", lambda: ma.All(avm_2d)),
        ("Max", "summary", lambda: ma.Max(avm_2d)),
        ("Sort", "sort", lambda: ma.Sort(avm_2d)),
        ("Convolve", "conv", lambda: ma.Convolve(avm_1d)),
        ("Diff", "diff", lambda: ma.Diff(avm_2d)),
        ("Diag", "diag", lambda: ma.Diag(avm_2d)),
        ("Zeros", "create", lambda: ca.Zeros(ma.DType.Int64, 3, 4)),
        ("Ones", "create", lambda: ca.Ones(ma.DType.Int64, 3, 4)),
        ("Eye", "create", lambda: ca.Eye(ma.DType.Int64, 3, 4)),
    ]

    results = {}
    for name, kind, factory in specs:
        if kind == "summary":
            record = _sample_summary(factory, avm_2d, args.samples, args.seed)
        elif kind == "sort":
            record = _sample_sort(factory, avm_2d, args.samples, args.seed)
        elif kind == "conv":
            record = _sample_conv(factory, avm_1d, args.samples, args.seed)
        elif kind == "diff":
            record = _sample_diff(factory, avm_2d, args.samples, args.seed)
        elif kind == "diag":
            record = _sample_diag(factory, avm_2d, args.samples, args.seed)
        else:
            record = _sample_create(factory, args.samples, args.seed)
        if "values" in record:
            record["values"] = dict(record["values"].most_common(20))
        if "axis_values" in record:
            record["axis_values"] = dict(record["axis_values"].most_common(20))
        if "n_values" in record:
            record["n_values"] = dict(record["n_values"].most_common(20))
        results[name] = record

    payload = {
        "spec_path": os.environ.get("ARRAYDIFF_LLM_SPEC_PATH", ""),
        "requirement_semantics": os.environ.get("ARRAYDIFF_REQUIREMENT_SEMANTICS", ""),
        "samples": args.samples,
        "seed": args.seed,
        "handlers": results,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
