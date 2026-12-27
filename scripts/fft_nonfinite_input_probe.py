#!/usr/bin/env python3
"""Deterministic probe for FFT fuzzer non-finite input mark/filter policy."""

import json
import os
import random

import fft_handlers
import fft_static_audit
from chromosome.basic import ArrayVariable, ArrayVariableManager, Creation, DType
from chromosome.create_array import AtLeast2D, CreateArray, Full
from chromosome.scalar import INF, NAN


MODE_ENV = fft_handlers.FFT_NONFINITE_MODE_ENV
MARK = fft_handlers.FFT_NONFINITE_MARK


def nested(shape, leaf):
    if not shape:
        return leaf
    return [nested(shape[1:], leaf) for _ in range(shape[0])]


def scalar_getter(kind):
    if kind == "inf":
        return INF().get_value()
    if kind == "nan":
        return NAN().get_value()
    return lambda lib_name: "1.0"


def make_create_array(shape, kind):
    obj = CreateArray(DType.Float64, *shape)
    getter = scalar_getter(kind)
    if shape:
        obj.zero_dim = False
        obj.item = None
        obj.items = nested(shape, getter)
    else:
        obj.zero_dim = True
        obj.item = getter
        obj.items = None
    return obj


def make_var(name, obj, shape):
    return ArrayVariable(1, name, Creation(obj), DType.Float64, *shape)


def make_avm(*variables):
    avm = ArrayVariableManager()
    for var in variables:
        avm.add_variable(var)
    return avm


def set_mode(mode):
    if mode is None:
        os.environ.pop(MODE_ENV, None)
    else:
        os.environ[MODE_ENV] = mode


def check(condition, message, failures):
    if not condition:
        failures.append(message)


def main():
    previous_mode = os.environ.get(MODE_ENV)
    failures = []
    checks = 0
    samples = {}
    cases = [
        ("fft.fft", fft_handlers.FftForward, (8,)),
        ("fft.fft2", fft_handlers.Fft2Forward, (4, 4)),
        ("fft.fftn", fft_handlers.FftNForward, (2, 2, 2)),
        ("fft.fftshift", fft_handlers.FftShift, (8,)),
    ]
    try:
        for api, handler_cls, shape in cases:
            for kind in ("inf", "nan"):
                obj = make_create_array(shape, kind)

                set_mode("off")
                random.seed(20261227)
                handler_off = handler_cls(make_avm(make_var("a_bad", obj, shape)))
                checks += 1
                code_off = handler_off.get_code("np") if handler_off.is_satisfied() else ""
                check(handler_off.is_satisfied(), f"{api} off {kind} should be satisfied", failures)
                check(MARK not in code_off, f"{api} off {kind} should not be marked", failures)
                samples[f"off_{kind}"] = code_off

                set_mode("mark")
                random.seed(20261227)
                handler_mark = handler_cls(make_avm(make_var("a_bad", obj, shape)))
                checks += 1
                code_mark = handler_mark.get_code("np") if handler_mark.is_satisfied() else ""
                check(handler_mark.is_satisfied(), f"{api} mark {kind} should be satisfied", failures)
                check(MARK in code_mark, f"{api} mark {kind} should be marked", failures)
                samples[f"mark_{kind}"] = code_mark

                set_mode("filter")
                random.seed(20261227)
                handler_only_bad = handler_cls(make_avm(make_var("a_bad", obj, shape)))
                checks += 1
                check(
                    not handler_only_bad.is_satisfied(),
                    f"{api} filter {kind} should reject non-finite-only input",
                    failures,
                )

                finite_obj = make_create_array(shape, "finite")
                finite_var = make_var("a_finite", finite_obj, shape)
                bad_var = make_var("a_bad", make_create_array(shape, kind), shape)
                random.seed(20261227)
                handler_mixed = handler_cls(make_avm(finite_var, bad_var))
                checks += 1
                code_mixed = handler_mixed.get_code("np") if handler_mixed.is_satisfied() else ""
                check(handler_mixed.is_satisfied(), f"{api} filter {kind} mixed should satisfy", failures)
                chosen = getattr(handler_mixed, "chosen_variable", None)
                check(
                    chosen is not None and chosen.name == "a_finite",
                    f"{api} filter {kind} should choose finite input, got {getattr(chosen, 'name', None)}",
                    failures,
                )
                check(MARK not in code_mixed, f"{api} filter {kind} should not mark finite code", failures)
                samples[f"filter_{kind}"] = code_mixed

            finite_obj = make_create_array(shape, "finite")
            for mode in ("off", "mark", "filter"):
                set_mode(mode)
                random.seed(20261227)
                handler = handler_cls(make_avm(make_var("a_finite", finite_obj, shape)))
                checks += 1
                code = handler.get_code("np") if handler.is_satisfied() else ""
                check(handler.is_satisfied(), f"{api} {mode} finite should be satisfied", failures)
                check(MARK not in code, f"{api} {mode} finite should not be marked", failures)
            samples[f"finite_{api}"] = code

        full = Full(DType.Float64, 8)
        full.options["fill_value"] = NAN().get_value()
        full_var = make_var("a_full_nan", full, (8,))
        set_mode("filter")
        checks += 1
        check(fft_handlers._creation_has_nonfinite(full_var), "full nan should be detected", failures)
        set_mode("mark")
        random.seed(20261227)
        handler_full = fft_handlers.FftForward(make_avm(full_var))
        checks += 1
        code_full = handler_full.get_code("np") if handler_full.is_satisfied() else ""
        check(MARK in code_full, "full nan mark should be marked", failures)
        samples["mark_full_nan"] = code_full

        wrapper = AtLeast2D(2)
        wrapper.arrays = [make_create_array((2,), "finite"), make_create_array((2,), "inf")]
        v_fin = make_var("a_fin", wrapper, (1, 2))
        v_bad = make_var("a_bad", wrapper, (1, 2))
        wrapper_avm = make_avm(v_fin, v_bad)
        checks += 1
        check(
            not fft_handlers._creation_has_nonfinite(v_fin, wrapper_avm),
            "fixed-multiple finite sibling should not be detected",
            failures,
        )
        check(
            fft_handlers._creation_has_nonfinite(v_bad, wrapper_avm),
            "fixed-multiple non-finite sibling should be detected",
            failures,
        )
        set_mode("filter")
        random.seed(20261227)
        handler_wrapper_filter = fft_handlers.FftForward(wrapper_avm)
        checks += 1
        check(handler_wrapper_filter.is_satisfied(), "fixed-multiple filter should satisfy", failures)
        check(
            getattr(handler_wrapper_filter.chosen_variable, "name", None) == "a_fin",
            "fixed-multiple filter should choose only finite sibling",
            failures,
        )
        set_mode("mark")
        random.seed(20261227)
        handler_wrapper_mark = fft_handlers.FftForward(wrapper_avm)
        handler_wrapper_mark.chosen_variable = v_bad
        code_wrapper_mark = handler_wrapper_mark.get_code("np")
        checks += 1
        check(MARK in code_wrapper_mark, "fixed-multiple non-finite sibling should be marked", failures)
        samples["mark_fixed_multiple"] = code_wrapper_mark

        set_mode("invalid")
        checks += 1
        try:
            fft_handlers.fft_nonfinite_mode()
        except ValueError:
            pass
        else:
            failures.append("invalid mode should raise ValueError")

        set_mode(None)
        random.seed(20261227)
        handler_default = fft_handlers.Fft2Forward(
            make_avm(make_var("a_bad", make_create_array((4, 4), "inf"), (4, 4)))
        )
        checks += 1
        code_default = handler_default.get_code("np") if handler_default.is_satisfied() else ""
        check(MARK in code_default, "default mode should mark non-finite input", failures)
        samples["default_mark"] = code_default

        audit_cases = [
            (
                "audit_direct_inf",
                'a_bad = np.full((2, 2), np.inf, dtype="float64")\n'
                "a_out = np.fft.fft2(a_bad)\n",
                1,
                "fft.fft2",
                "a_bad",
            ),
            (
                "audit_direct_nan",
                'a_bad = np.array([np.nan], dtype="float64")\n'
                "a_out = np.fft.fft(a_bad)\n",
                1,
                "fft.fft",
                "a_bad",
            ),
            (
                "audit_finite",
                'a_ok = np.zeros((4,), dtype="float64")\n'
                "a_out = np.fft.rfft(a_ok)\n",
                0,
                None,
                None,
            ),
            (
                "audit_unrelated_inf",
                'a_bad = np.full((2,), np.inf, dtype="float64")\n'
                'a_ok = np.zeros((4,), dtype="float64")\n'
                "a_out = np.fft.fft(a_ok)\n",
                0,
                None,
                None,
            ),
            (
                "audit_fixed_multiple_finite_sibling",
                "a_fin, a_bad = np.atleast_1d([1.0], [np.inf])\n"
                "a_out = np.fft.fft(a_fin)\n",
                0,
                None,
                None,
            ),
            (
                "audit_fixed_multiple_bad_sibling",
                "a_fin, a_bad = np.atleast_1d([1.0], [np.inf])\n"
                "a_out = np.fft.fft(a_bad)\n",
                1,
                "fft.fft",
                "a_bad",
            ),
            (
                "audit_reassigned_finite",
                'a_bad = np.full((2,), np.inf, dtype="float64")\n'
                'a_bad = np.zeros((2,), dtype="float64")\n'
                "a_out = np.fft.fft(a_bad)\n",
                0,
                None,
                None,
            ),
            (
                "audit_inside_run_np",
                "def run_np():\n"
                '    a_bad = np.full((2,), np.inf, dtype="float64")\n'
                "    return np.fft.fft(a_bad)\n"
                "def test_np():\n"
                "    run_np()\n",
                1,
                "fft.fft",
                "a_bad",
            ),
            (
                "audit_fftfreq_source",
                "a_freq = np.fft.fftfreq(8, d=1.0)\n"
                "a_out = np.fft.fft(a_freq)\n",
                0,
                None,
                None,
            ),
            (
                "audit_direct_literal_arg",
                "a_out = np.fft.fft(np.array([np.inf]))\n",
                1,
                "fft.fft",
                "np.array([np.inf])",
            ),
            (
                "audit_keyword_arg",
                'a_bad = np.full((2,), np.inf, dtype="float64")\n'
                "a_out = np.fft.fft(a=a_bad)\n",
                1,
                "fft.fft",
                "a_bad",
            ),
        ]
        for case_name, audit_code, expected_count, expected_api, expected_input in audit_cases:
            checks += 1
            violations = fft_static_audit.audit_generated_code(audit_code)
            if len(violations) != expected_count:
                failures.append(
                    f"{case_name} expected {expected_count} violations, got {len(violations)}"
                )
                continue
            if expected_count:
                if violations[0].get("api") != expected_api:
                    failures.append(
                        f"{case_name} expected api {expected_api}, got {violations[0].get('api')}"
                    )
                if violations[0].get("input") != expected_input:
                    failures.append(
                        f"{case_name} expected input {expected_input}, got {violations[0].get('input')}"
                    )
        samples["audit_direct_inf"] = fft_static_audit.audit_generated_code(
            'a_bad = np.full((2, 2), np.inf, dtype="float64")\n'
            "a_out = np.fft.fft2(a_bad)\n"
        )
        samples["audit_fixed_multiple_bad_sibling"] = fft_static_audit.audit_generated_code(
            "a_fin, a_bad = np.atleast_1d([1.0], [np.inf])\n"
            "a_out = np.fft.fft(a_bad)\n"
        )
    finally:
        set_mode(previous_mode)

    result = {
        "probe": "fft_nonfinite_input_policy",
        "mode_env": MODE_ENV,
        "marker": MARK,
        "modes": list(fft_handlers.FFT_NONFINITE_MODES),
        "checks": checks,
        "passed": not failures,
        "failures": failures,
        "sample_codes": samples,
    }
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
