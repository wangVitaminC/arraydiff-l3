#!/usr/bin/env python3
"""Deterministic probe for the 11 targeted handler extensions."""

import json
import random
import warnings

import numpy as np

import targeted_handlers as th
from chromosome.basic import ArrayVariable, ArrayVariableManager, Creation, DType
from chromosome.create_array import CreateArray, Ones


def make_var(name, dtype, *shape):
    return ArrayVariable(1, name, Creation(Ones(dtype, *shape)), dtype, *shape)


def make_negative_int_var(name):
    creator = CreateArray(DType.Int64, 4)
    creator.zero_dim = False
    creator.items = [
        lambda lib_name, value="-3": value,
        lambda lib_name, value="1": value,
        lambda lib_name, value="2": value,
        lambda lib_name, value="0": value,
    ]
    return ArrayVariable(1, name, Creation(creator), DType.Int64, 4)


def make_avm(*variables):
    avm = ArrayVariableManager()
    for var in variables:
        avm.add_variable(var)
    return avm


def evaluate_shape(handler, dtype_map):
    ns = {"np": np}
    for var in getattr(handler, "chosen_variables", []) or []:
        dtype = "int64" if var.dtype == DType.Int64 else "float64"
        ns[var.name] = np.ones(tuple(var.shapes), dtype=dtype)
    if getattr(handler, "chosen_variable", None) is not None:
        var = handler.chosen_variable
        dtype = "int64" if var.dtype == DType.Int64 else "float64"
        ns[var.name] = np.ones(tuple(var.shapes), dtype=dtype)
    if getattr(handler, "chosen_variable2", None) is not None:
        var = handler.chosen_variable2
        dtype = "int64" if var.dtype == DType.Int64 else "float64"
        ns[var.name] = np.ones(tuple(var.shapes), dtype=dtype)
    out = getattr(handler, "out_array_variable", None)
    if out is not None:
        ns[out.name] = np.zeros(tuple(handler.out_shapes), dtype="float64")
    code = handler.get_code("np")
    compile(code, "<targeted11-probe>", "exec")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = eval(code, ns)
    return code, list(np.asarray(result).shape)


def main():
    failures = []
    samples = {}
    seed = 20261227

    cases = [
        (
            "bincount",
            th.T11BinCount,
            lambda: make_avm(make_var("a_int", DType.Int64, 4)),
            False,
        ),
        (
            "corrcoef_1d",
            th.T11CorrCoef,
            lambda: make_avm(make_var("a_1d", DType.Float64, 3)),
            True,
        ),
        (
            "corrcoef_2d",
            th.T11CorrCoef,
            lambda: make_avm(make_var("a_2d", DType.Float64, 3, 3)),
            True,
        ),
        (
            "divide",
            th.T11Divide,
            lambda: make_avm(
                make_var("a_2d", DType.Float64, 2, 3),
                make_var("a_1d", DType.Float64, 3),
            ),
            True,
        ),
        (
            "histogram",
            th.T11Histogram,
            lambda: make_avm(make_var("a_1d", DType.Float64, 5)),
            True,
        ),
        (
            "linalg.eig",
            th.T11Eig,
            lambda: make_avm(make_var("a_sq", DType.Float64, 3, 3)),
            True,
        ),
        (
            "linalg.svd",
            th.T11Svd,
            lambda: make_avm(make_var("a_rect", DType.Float64, 2, 3)),
            True,
        ),
        (
            "row_stack",
            th.T11RowStack,
            lambda: make_avm(
                make_var("a_top", DType.Float64, 2, 3),
                make_var("a_bottom", DType.Float64, 4, 3),
            ),
            True,
        ),
        (
            "sinc",
            th.T11SinC,
            lambda: make_avm(make_var("a_1d", DType.Float64, 3)),
            True,
        ),
        (
            "split",
            th.T11Split,
            lambda: make_avm(make_var("a_even", DType.Float64, 4, 3)),
            True,
        ),
        (
            "swapaxes",
            th.T11SwapAxes,
            lambda: make_avm(make_var("a_2d", DType.Float64, 2, 3)),
            True,
        ),
        (
            "tensordot",
            th.T11TensorDot,
            lambda: make_avm(
                make_var("a_left", DType.Float64, 2, 3),
                make_var("a_right", DType.Float64, 3, 4),
            ),
            True,
        ),
    ]

    for name, handler_cls, build_avm, check_shape in cases:
        random.seed(seed)
        handler = handler_cls(build_avm())
        satisfied = handler.is_satisfied()
        entry = {"satisfied": satisfied}
        if not satisfied:
            failures.append(f"{name}: handler not satisfied")
            samples[name] = entry
            continue
        try:
            code, runtime_shape = evaluate_shape(handler, {})
            entry["code"] = code
            entry["out_shapes"] = list(handler.out_shapes)
            entry["runtime_shape"] = runtime_shape
            if check_shape and list(handler.out_shapes) != runtime_shape:
                failures.append(
                    f"{name}: out_shapes {handler.out_shapes} != runtime {runtime_shape}"
                )
            if name == "bincount" and "bincount" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name.startswith("corrcoef") and "corrcoef" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "divide" and "divide" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "histogram" and "histogram" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "linalg.eig" and "linalg.eig" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "linalg.svd" and "linalg.svd" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "row_stack" and "row_stack" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "sinc" and "sinc" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "split" and "split" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "swapaxes" and "swapaxes" not in code:
                failures.append(f"{name}: unexpected code {code}")
            if name == "tensordot" and "tensordot" not in code:
                failures.append(f"{name}: unexpected code {code}")
        except Exception as exc:
            failures.append(f"{name}: evaluation failed: {type(exc).__name__}: {exc}")
            entry["error"] = f"{type(exc).__name__}: {exc}"
        samples[name] = entry

    # bincount must reject variables that may contain negative integers.
    random.seed(seed)
    negative_only = th.T11BinCount(make_avm(make_negative_int_var("a_neg")))
    samples["bincount_negative_excluded"] = {
        "satisfied": negative_only.is_satisfied(),
    }
    if negative_only.is_satisfied():
        failures.append("bincount_negative_excluded: negative input was accepted")

    random.seed(seed)
    negative_mixed = th.T11BinCount(
        make_avm(
            make_negative_int_var("a_neg"),
            make_var("a_pos", DType.Int64, 4),
        )
    )
    if not negative_mixed.is_satisfied():
        failures.append("bincount_nonnegative_mixed: handler not satisfied")
    else:
        try:
            code, runtime_shape = evaluate_shape(negative_mixed, {})
            if "a_neg" in code:
                failures.append(
                    f"bincount_nonnegative_mixed: selected negative variable {code}"
                )
            samples["bincount_nonnegative_mixed"] = {
                "satisfied": True,
                "code": code,
                "out_shapes": list(negative_mixed.out_shapes),
                "runtime_shape": runtime_shape,
            }
        except Exception as exc:
            failures.append(
                f"bincount_nonnegative_mixed: evaluation failed: "
                f"{type(exc).__name__}: {exc}"
            )

    # Verify post-mutation validation reverts creators that would make a
    # previously selected T11BinCount input potentially negative.
    import chromosome.base as base
    from chromosome.base import (
        ArrayCreateStatement,
        ArrayManipulationStatement,
        ChangeOperator,
        Statements,
    )

    random.seed(seed)
    create_avm = make_avm(make_var("a_nonneg", DType.Int64, 4))
    nonneg_var = create_avm.variables[0]
    old_create = nonneg_var.creation.o
    create_stmt = ArrayCreateStatement(1, nonneg_var, old_create)
    create_bin = th.T11BinCount(create_avm)
    if not create_bin.is_satisfied():
        failures.append("bincount_mutation_create: handler not satisfied")
    else:
        statements = Statements()
        statements.array_variable_manager = create_avm
        statements.statements = [
            create_stmt,
            ArrayManipulationStatement(2, None, create_bin),
        ]
        negative_creator = make_negative_int_var("a_neg").creation.o
        if th._is_known_nonnegative_creator(negative_creator):
            failures.append(
                "bincount_mutation_create: negative creator classified nonnegative"
            )
        original_get_create_handlers = base.get_create_handlers
        try:
            base.get_create_handlers = (
                lambda dtype, shapes, return_lambda=False: [negative_creator]
            )
            ChangeOperator().mutate_array_create_once(statements, 0, create_stmt)
        finally:
            base.get_create_handlers = original_get_create_handlers
        reverted = (
            create_stmt.create_array is old_create
            and create_stmt.rhs is old_create
            and nonneg_var.creation.o is old_create
            and create_bin.chosen_input_valid()
        )
        samples["bincount_mutation_create"] = {
            "reverted": reverted,
            "chosen_input_valid": create_bin.chosen_input_valid(),
        }
        if not reverted:
            failures.append(
                "bincount_mutation_create: negative creator mutation was not reverted"
            )

    random.seed(seed)
    source_var = make_var("a_src", DType.Int64, 4)
    source_avm = make_avm(source_var)
    split_handler = th.T11Split(source_avm)
    if not split_handler.is_satisfied():
        failures.append("bincount_mutation_manipulation: split handler not satisfied")
    else:
        split_rt = split_handler.get_return_type()
        split_output = ArrayVariable(
            2,
            "a_split",
            Creation(split_handler),
            split_rt.dtype,
            *split_rt.shapes,
        )
        split_output.shape_known = True
        bin_avm = make_avm(split_output)
        bin_handler = th.T11BinCount(bin_avm)
        if not bin_handler.is_satisfied():
            failures.append(
                "bincount_mutation_manipulation: handler not satisfied"
            )
        else:
            combined_avm = make_avm(source_var, split_output)
            split_stmt = ArrayManipulationStatement(2, split_output, split_handler)
            statements2 = Statements()
            statements2.array_variable_manager = combined_avm
            statements2.statements = [
                ArrayCreateStatement(1, source_var, source_var.creation.o),
                split_stmt,
                ArrayManipulationStatement(3, None, bin_handler),
            ]
            negative_creator_two = CreateArray(DType.Int64, 2)
            negative_creator_two.zero_dim = False
            negative_creator_two.items = [
                lambda lib_name, value="-3": value,
                lambda lib_name, value="1": value,
            ]
            original_get_add_handlers = base.get_add_handler_random_generator
            try:
                base.get_add_handler_random_generator = (
                    lambda dtype, shapes, avm: [lambda: negative_creator_two]
                )
                ChangeOperator().mutate_array_manipulation_once(
                    statements2, 1, split_stmt
                )
            finally:
                base.get_add_handler_random_generator = original_get_add_handlers
            reverted2 = (
                statements2.statements[1] is split_stmt
                and split_stmt.manipulation is split_handler
                and split_stmt.rhs is split_handler
                and split_output.creation.o is split_handler
                and bin_handler.chosen_input_valid()
            )
            samples["bincount_mutation_manipulation"] = {
                "reverted": reverted2,
                "chosen_input_valid": bin_handler.chosen_input_valid(),
            }
            if not reverted2:
                failures.append(
                    "bincount_mutation_manipulation: negative creator mutation "
                    "was not reverted"
                )

    # SinC must never enable the unsupported out= path.
    sinc_out_runs = []
    for probe_seed in range(20261200, 20261500):
        random.seed(probe_seed)
        sinc_handler = th.T11SinC(
            make_avm(make_var("a_sinc", DType.Float64, 3))
        )
        if getattr(sinc_handler, "out", None) is not None or sinc_handler.support_out:
            failures.append(f"sinc_no_out: out enabled at seed {probe_seed}")
            break
        code = sinc_handler.get_code("np")
        if "out=" in code:
            failures.append(f"sinc_no_out: out= generated at seed {probe_seed}")
            break
        if probe_seed == 20261200:
            compile(code, "<targeted11-probe-sinc>", "exec")
            sinc_out_runs.append(code)
    samples["sinc_no_out"] = {
        "seeds_checked": 300,
        "sample_code": sinc_out_runs[0] if sinc_out_runs else None,
    }

    # split with an odd-only shape still has a valid single-section path.
    random.seed(seed)
    split_one = th.T11Split(make_avm(make_var("a_odd", DType.Float64, 3, 3)))
    if not split_one.is_satisfied():
        failures.append("split_odd: handler not satisfied")
    else:
        try:
            code, runtime_shape = evaluate_shape(split_one, {})
            if list(split_one.out_shapes) != runtime_shape:
                failures.append(
                    f"split_odd: out_shapes {split_one.out_shapes} != runtime {runtime_shape}"
                )
            samples["split_odd"] = {
                "satisfied": True,
                "code": code,
                "out_shapes": list(split_one.out_shapes),
                "runtime_shape": runtime_shape,
            }
        except Exception as exc:
            failures.append(f"split_odd: evaluation failed: {type(exc).__name__}: {exc}")

    # Verify generated code references the targeted API names in one round-trip.
    # Verify the hook's subset filter selects all 11 T11 handlers plus creators.
    import chromosome.base as base

    hook_avm = make_avm(make_var("a_hook", DType.Float64, 2))
    factories = base.get_add_handlers(DType.Float64, (2,), hook_avm, True)
    selected_names = sorted(
        {
            name
            for factory in factories
            for name in (
                set(getattr(getattr(factory, "__code__", None), "co_names", ()) or ())
                | set(getattr(getattr(factory, "__code__", None), "co_freevars", ()) or ())
            )
            if name.startswith("T11")
        }
    )
    expected_t11 = [
        "T11BinCount",
        "T11CorrCoef",
        "T11Divide",
        "T11Eig",
        "T11Histogram",
        "T11RowStack",
        "T11SinC",
        "T11Split",
        "T11Svd",
        "T11SwapAxes",
        "T11TensorDot",
    ]
    if selected_names != expected_t11:
        failures.append(f"hook selection mismatch: {selected_names} != {expected_t11}")
    samples["hook_selection"] = {
        "handler_factory_count": len(factories),
        "t11_names": selected_names,
    }

    result = {
        "passed": not failures,
        "failures": failures,
        "samples": samples,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"TARGETED11_PROBE_RC={0 if result['passed'] else 1}")
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
