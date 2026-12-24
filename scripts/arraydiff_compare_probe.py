import os
import sys

import numpy as np

from array_compare import non_finite_allclose


def check(name, actual, expected, failures):
    actual = bool(actual)
    ok = actual == expected
    print(f"{'PASS' if ok else 'FAIL'} {name}: actual={actual} expected={expected}")
    if not ok:
        failures.append(name)


def main():
    failures = []
    cwd = os.getcwd()
    if cwd not in sys.path and os.path.isdir(os.path.join(cwd, "chromosome")):
        sys.path.insert(0, cwd)

    complex_a = np.array([np.inf + 0.8664813575272332j])
    complex_b = np.array([np.inf + 0.866481357527233j])
    cases = [
        ("complex_inf_ulp_close", complex_a, complex_b, True),
        ("complex_inf_imag_far", complex_a, np.array([np.inf + 0.9j]), False),
        (
            "real_inf_nan_close",
            np.array([np.inf, 1.0, -np.inf, np.nan]),
            np.array([np.inf, 1.0 + 1e-9, -np.inf, np.nan]),
            True,
        ),
        ("inf_sign_mismatch", np.array([np.inf, -np.inf]), np.array([np.inf, np.inf]), False),
        ("inf_position_mismatch", np.array([np.inf, 1.0]), np.array([1.0, np.inf]), False),
        ("nan_position_mismatch", np.array([1.0, np.nan]), np.array([np.nan, 1.0]), False),
        ("nan_vs_finite_mismatch", np.array([np.nan]), np.array([1.0]), False),
        ("complex_inf_component_swap", np.array([np.inf + 1.0j]), np.array([1.0 + np.inf * 1j]), False),
        ("finite_within_tolerance", np.array([1.0, 2.0]), np.array([1.0 + 1e-9, 2.0]), True),
        ("finite_beyond_tolerance", np.array([1.0]), np.array([1.001]), False),
        ("int_equal", np.array([1, 2]), np.array([1, 2]), True),
        ("int_different", np.array([1, 2]), np.array([1, 3]), False),
        ("shape_mismatch", np.array([np.inf, 1.0]), np.array([[np.inf, 1.0]]), False),
    ]
    for name, a, b, expected in cases:
        check(name, non_finite_allclose(a, b, rtol=1e-7, equal_nan=True), expected, failures)

    expected_hook = os.environ.get("ARRAYDIFF_COMPARE_FIX", "").strip() == "1"
    hook_active = False
    try:
        import chromosome.runner as runner

        hook_active = type(runner.np).__name__ == "NumpyProxy"
        print(f"runner_np_type={type(runner.np).__name__}")
    except ImportError as exc:
        print(f"runner import skipped: {exc}")

    check("hook_active_matches_flag", hook_active, expected_hook, failures)

    if len(sys.argv) > 1:
        case_dir = sys.argv[1]
        a_data = np.load(os.path.join(case_dir, "a", "result_arrays.npz"))
        b_data = np.load(os.path.join(case_dir, "b", "result_arrays.npz"))
        a374 = a_data["a374"]
        b374 = b_data["a374"]
        raw = np.allclose(a374, b374, rtol=1e-7, equal_nan=True)
        check("actual_a374_raw_allclose_false", raw, False, failures)
        check(
            "actual_a374_fixed_allclose_true",
            non_finite_allclose(a374, b374, rtol=1e-7, equal_nan=True),
            True,
            failures,
        )
        if expected_hook:
            import chromosome.runner as runner

            check(
                "runner_proxy_allclose_actual_true",
                runner.np.allclose(a374, b374, rtol=1e-7, equal_nan=True),
                True,
                failures,
            )

    if failures:
        print(f"RESULT: FAIL ({len(failures)} failed: {failures})")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
