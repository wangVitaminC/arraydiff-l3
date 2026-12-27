#!/usr/bin/env python3
"""Deterministic integration probe for FFT filter post-generation audit.

Run inside the fuzzer container with ``ARRAYDIFF_ENABLE_FFT=1``,
``ARRAYDIFF_FFT_NONFINITE_MODE=filter`` and ``PYTHONPATH=/hook`` so that
``sitecustomize.py`` installs the runner wrapper before this script starts.
"""

import json
import os
import tempfile

import fft_handlers
from chromosome.base import ArrayCreateStatement, ArrayManipulationStatement, Chromosome
from chromosome.basic import ArrayVariable, ArrayVariableManager, Creation, DType
from chromosome.create_array import Full
from chromosome.runner import DifferentPythonRunner
from chromosome.scalar import INF


def main():
    checks = {
        "runner_wrapper_installed": getattr(
            DifferentPythonRunner.run_batch, "_arraydiff_fft_static_audit", False
        ),
    }
    full = Full(DType.Float64, 9, 1)
    full.options["fill_value"] = INF().get_value()
    avm = ArrayVariableManager()
    av_bad = ArrayVariable(1, "a_bad", Creation(full), DType.Float64, 9, 1)
    avm.add_variable(av_bad)

    mani = fft_handlers.FftForward(avm)
    mani.chosen_variable = av_bad
    mani.chosen_variable_index = avm.variables.index(av_bad)
    mani.opts = {}
    mani.out_shapes = [9]
    mani.out_dtype = DType.Complex
    av_out = ArrayVariable(2, "a_out", Creation(mani), DType.Complex, 9)
    avm.add_variable(av_out)

    chromosome = Chromosome()
    chromosome.statements.statements = [
        ArrayCreateStatement(1, av_bad, full),
        ArrayManipulationStatement(2, av_out, mani),
    ]
    chromosome.statements.array_variable_manager = avm
    chromosome.statements.variables_to_assert = [av_bad, av_out]

    runner_dir = tempfile.mkdtemp(prefix="fft_audit_probe_")
    runner = DifferentPythonRunner(runner_dir, {"np": "numpy"})
    result = runner.run_batch([chromosome], ["AUDIT1"])[0]
    single_result = runner.run(chromosome, rs="AUDIT2")
    log_path = os.path.join(runner_dir, "fft_static_audit.jsonl")
    events = []
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8") as handle:
            events = [json.loads(line) for line in handle if line.strip()]

    violations = events[0]["violations"] if events else []
    checks.update({
        "result_success": result.success,
        "result_no_error": result.error is None,
        "result_origin_output_is_none": result.origin_output is None,
        "single_result_success": single_result.success,
        "single_result_origin_output_is_none": single_result.origin_output is None,
        "audit_log_exists": os.path.exists(log_path),
        "audit_event_count": len(events),
        "violation_count": len(violations),
        "violation_api": violations[0]["api"] if violations else None,
        "violation_input": violations[0]["input"] if violations else None,
        "generated_a_test_exists": os.path.exists(
            os.path.join(result.dir, "a", "test_AUDIT1.py")
        ),
        "single_generated_a_test_exists": os.path.exists(
            os.path.join(single_result.dir, "a", "test_AUDIT2.py")
        ),
        "not_executed_no_result_txt": not os.path.exists(
            os.path.join(result.dir, "a", "result.txt")
        ),
        "single_not_executed_no_result_txt": not os.path.exists(
            os.path.join(single_result.dir, "a", "result.txt")
        ),
    })
    failures = []
    expected = {
        "runner_wrapper_installed": True,
        "result_success": True,
        "result_no_error": True,
        "result_origin_output_is_none": True,
        "single_result_success": True,
        "single_result_origin_output_is_none": True,
        "audit_log_exists": True,
        "audit_event_count": 2,
        "violation_count": 1,
        "violation_api": "fft.fft",
        "violation_input": "a_bad",
        "generated_a_test_exists": True,
        "single_generated_a_test_exists": True,
        "not_executed_no_result_txt": True,
        "single_not_executed_no_result_txt": True,
    }
    for key, value in expected.items():
        if checks[key] != value:
            failures.append(f"{key}: expected {value!r}, got {checks[key]!r}")

    print(json.dumps({
        "probe": "fft_static_audit_integration",
        "passed": not failures,
        "failures": failures,
        "checks": checks,
    }, ensure_ascii=True, indent=2, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
