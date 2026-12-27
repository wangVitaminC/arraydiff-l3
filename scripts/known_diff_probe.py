#!/usr/bin/env python3
"""Deterministic handler-sampling probe for the known-difference benchmark.

Run inside the ArrayDiff image with the hook mounted and PYTHONPATH=/hook.
The same script is run with ARRAYDIFF_KNOWN_DIFF_SEMANTICS=0 and =1.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from collections import Counter
from pathlib import Path


class _ManipulationMarker:
    """Non-CreateArrayBase creation marker for a NumPy-scalar proxy variable."""


def _make_avm(specs):
    from chromosome.basic import ArrayVariable, ArrayVariableManager, Creation, DType
    from chromosome.create_array import CreateArray

    dtype_map = {"int64": DType.Int64, "float64": DType.Float64}
    avm = ArrayVariableManager()
    for i, (name, dtype_name, shape, creator_kind) in enumerate(specs, start=1):
        dtype = dtype_map[dtype_name]
        if creator_kind == "create":
            creator = CreateArray(dtype, *shape)
        else:
            creator = _ManipulationMarker()
        av = ArrayVariable(i, name, Creation(creator), dtype, *shape)
        avm.add_variable(av)
    return avm


def _is_real_trigger_scalar(var, create_class) -> bool:
    if var is None or len(var.shapes) != 0:
        return False
    return not isinstance(var.creation.o, create_class)


def _sample_diagflat(avm, create_class, samples, seed):
    import chromosome.manipulation_array as ma

    out = {
        "satisfied": 0,
        "trigger_condition": 0,
        "chosen_variables": Counter(),
        "chosen_creation": Counter(),
        "code_examples": [],
    }
    for i in range(samples):
        random.seed(seed + i)
        h = ma.DiagFlat(avm)
        if not h.is_satisfied():
            continue
        out["satisfied"] += 1
        out["chosen_variables"][h.chosen_variable.name] += 1
        out["chosen_creation"][type(h.chosen_variable.creation.o).__name__] += 1
        if _is_real_trigger_scalar(h.chosen_variable, create_class):
            out["trigger_condition"] += 1
        code = h.get_code("np")
        if len(out["code_examples"]) < 5 and code not in out["code_examples"]:
            out["code_examples"].append(code)
    return out


def _sample_delete(avm, create_class, samples, seed):
    import chromosome.manipulation_array as ma

    out = {
        "satisfied": 0,
        "trigger_condition": 0,
        "chosen_variables": Counter(),
        "chosen_creation": Counter(),
        "axis_values": Counter(),
        "code_examples": [],
    }
    for i in range(samples):
        random.seed(seed + i)
        h = ma.Delete(avm)
        if not h.is_satisfied():
            continue
        out["satisfied"] += 1
        out["chosen_variables"][h.chosen_variable.name] += 1
        out["chosen_creation"][type(h.chosen_variable.creation.o).__name__] += 1
        axis = h.opts.get("axis")
        out["axis_values"][repr(axis)] += 1
        if (
            _is_real_trigger_scalar(h.chosen_variable, create_class)
            and list(h.params) == [0]
            and axis is None
        ):
            out["trigger_condition"] += 1
        code = h.get_code("np")
        if len(out["code_examples"]) < 5 and code not in out["code_examples"]:
            out["code_examples"].append(code)
    return out


def _sample_trunc(avm, create_class, samples, seed):
    import chromosome.manipulation_array as ma
    from chromosome.basic import ArrayVariable, Creation, is_int_dtype

    out = {
        "satisfied": 0,
        "trigger_condition": 0,
        "chosen_variables": Counter(),
        "chosen_dtypes": Counter(),
        "out_present": 0,
        "code_examples": [],
    }
    for i in range(samples):
        random.seed(seed + i)
        h = ma.Trunc(avm)
        if not h.is_satisfied():
            continue
        out["satisfied"] += 1
        out["chosen_variables"][h.chosen_variable.name] += 1
        out["chosen_dtypes"][h.chosen_variable.dtype.name] += 1
        out_present = getattr(h, "out", None) is not None
        if out_present:
            out["out_present"] += 1
        out_dtype = getattr(h, "out_dtype", None)
        if out_dtype is None and out_present:
            out_dtype = getattr(h.out, "dtype", None)
        if (
            is_int_dtype(h.chosen_variable.dtype)
            and out_present
            and out_dtype == h.chosen_variable.dtype
        ):
            out["trigger_condition"] += 1
        if out_present:
            out_var = ArrayVariable(
                999, "out_probe", Creation(_ManipulationMarker()), out_dtype, *h.out_shapes
            )
            h.set_out_array_var(out_var)
        code = h.get_code("np")
        if len(out["code_examples"]) < 5 and code not in out["code_examples"]:
            out["code_examples"].append(code)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--samples", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261225)
    args = parser.parse_args()

    from chromosome.basic import CreateArrayBase
    from utils.properties import Properties

    Properties.TEST_LIBRARY = "numpy"
    Properties.SEMANTIC_CHECK = True
    # Keep the official default out probability so baseline reflects normal sampling.
    Properties.P_USE_OUT_VARIABLE = 0.05

    diagflat_specs = [
        (f"a{i}", "float64", (2,), "create") for i in range(1, 9)
    ] + [
        ("scalar_direct", "float64", (), "create"),
        ("scalar_trigger", "float64", (), "marker"),
    ]
    delete_specs = [
        (f"a{i}", "int64" if i % 2 else "float64", (2,), "create") for i in range(1, 9)
    ] + [
        ("scalar_direct", "float64", (), "create"),
        ("scalar_trigger", "int64", (), "marker"),
    ]
    trunc_specs = [
        (f"f{i}", "float64", (3,), "create") for i in range(1, 9)
    ] + [
        ("int_trigger", "int64", (4,), "marker"),
    ]

    avm_diagflat = _make_avm(diagflat_specs)
    avm_delete = _make_avm(delete_specs)
    avm_trunc = _make_avm(trunc_specs)

    results = {
        "DiagFlat": _sample_diagflat(avm_diagflat, CreateArrayBase, args.samples, args.seed),
        "Delete": _sample_delete(avm_delete, CreateArrayBase, args.samples, args.seed),
        "Trunc": _sample_trunc(avm_trunc, CreateArrayBase, args.samples, args.seed),
    }
    for record in results.values():
        for key in ("chosen_variables", "chosen_creation", "chosen_dtypes", "axis_values"):
            if key in record:
                record[key] = dict(record[key].most_common(20))

    payload = {
        "known_diff_semantics": os.environ.get("ARRAYDIFF_KNOWN_DIFF_SEMANTICS", ""),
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
