import json
import os
import platform
import sys
import warnings

_numpy_path = os.environ.get("ARRAYDIFF_PROBE_NUMPY_PATH")
if _numpy_path:
    sys.path.insert(0, _numpy_path)

import numpy as np

SENTINEL = -99.0

CASES = {
    "fft": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axis": -1}, "out_shape": (4, 3), "out_dtype": "complex128"},
    "ifft": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axis": -1}, "out_shape": (4, 3), "out_dtype": "complex128"},
    "rfft": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axis": -1}, "out_shape": (4, 2), "out_dtype": "complex128"},
    "irfft": {"input_shape": (1, 2), "input_dtype": "complex128", "kwargs": {"axis": -1}, "out_shape": (4, 2), "out_dtype": "float64"},
    "hfft": {"input_shape": (1, 2), "input_dtype": "complex128", "kwargs": {"axis": -1}, "out_shape": (4, 2), "out_dtype": "float64"},
    "ihfft": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axis": -1}, "out_shape": (4, 2), "out_dtype": "complex128"},
    "fft2": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axes": (1,)}, "out_shape": (4, 3), "out_dtype": "complex128"},
    "ifft2": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axes": (1,)}, "out_shape": (4, 3), "out_dtype": "complex128"},
    "rfft2": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axes": (1,)}, "out_shape": (4, 2), "out_dtype": "complex128"},
    "irfft2": {"input_shape": (1, 2), "input_dtype": "complex128", "kwargs": {"axes": (1,)}, "out_shape": (4, 2), "out_dtype": "float64"},
    "fftn": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axes": (1,)}, "out_shape": (4, 3), "out_dtype": "complex128"},
    "ifftn": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axes": (1,)}, "out_shape": (4, 3), "out_dtype": "complex128"},
    "rfftn": {"input_shape": (1, 3), "input_dtype": "float64", "kwargs": {"axes": (1,)}, "out_shape": (4, 2), "out_dtype": "complex128"},
    "irfftn": {"input_shape": (1, 2), "input_dtype": "complex128", "kwargs": {"axes": (1,)}, "out_shape": (4, 2), "out_dtype": "float64"},
}


def _make_input(shape, dtype):
    dtype = np.dtype(dtype)
    base = (np.arange(int(np.prod(shape)), dtype=np.float64) + 1.0).reshape(shape)
    if np.issubdtype(dtype, np.complexfloating):
        base = base + 1j * (base * 0.5 + 0.25)
    return base.astype(dtype)


def _arrays_equal(a, b):
    try:
        return bool(np.array_equal(a, b, equal_nan=True))
    except TypeError:
        return bool(np.array_equal(a, b))


def _warnings_info(ws):
    return [{"category": w.category.__name__, "message": str(w.message)} for w in ws]


def _broadcast_compare(r, baseline):
    try:
        bcast = np.broadcast_to(baseline, r.shape)
    except (TypeError, ValueError):
        return {"broadcastable": False}
    try:
        max_abs_diff = float(np.max(np.abs(r - bcast)))
    except (TypeError, ValueError):
        max_abs_diff = None
    return {
        "broadcastable": True,
        "exact_match_broadcast_baseline": _arrays_equal(r, bcast),
        "allclose_broadcast_baseline": bool(np.allclose(r, bcast, rtol=1e-10, atol=1e-10, equal_nan=True)),
        "max_abs_diff_vs_broadcast_baseline": max_abs_diff,
    }


def _run_case(api, case_name, x, kwargs, out_shape, out_dtype, out=None, container=None, out_view_mask=None):
    func = getattr(np.fft, api)
    baseline = func(x.copy(), **kwargs)
    if out is None:
        out = np.full(out_shape, SENTINEL, dtype=out_dtype)
        if container is not None:
            out = container[:, ::2]
    x_before = x.copy()
    record = {
        "api": api,
        "case": case_name,
        "input_shape": list(x.shape),
        "input_dtype": str(x.dtype),
        "kwargs": kwargs,
        "out_shape": list(out_shape),
        "out_dtype": str(np.dtype(out_dtype)),
        "baseline_shape": list(baseline.shape),
        "baseline_dtype": str(baseline.dtype),
    }
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter("always")
        try:
            r = func(x, out=out, **kwargs)
            record["status"] = "ok"
            record["returned_is_out"] = bool(r is out)
            record["return_shape"] = list(r.shape)
            record["return_dtype"] = str(r.dtype)
            record["returned_matches_baseline_shape"] = list(r.shape) == list(baseline.shape)
            record.update(_broadcast_compare(r, baseline))
            record["sentinel_cells_left"] = int(np.sum(out == SENTINEL))
            record["out_changed"] = bool(record["sentinel_cells_left"] != out.size)
            if container is not None and out_view_mask is not None:
                record["outside_view_untouched"] = bool(np.all(container[out_view_mask] == SENTINEL))
            if np.shares_memory(x, out):
                record["shares_memory_with_input"] = True
                r_before = None
            else:
                record["shares_memory_with_input"] = False
            record["input_changed"] = not _arrays_equal(x, x_before)
        except Exception as exc:
            record["status"] = "error"
            record["error_type"] = type(exc).__name__
            record["error_message"] = str(exc)
        record["warnings"] = _warnings_info(ws)
    return record


def _run_error_control(api, case_name, x, kwargs, out_shape, out_dtype):
    func = getattr(np.fft, api)
    out = np.full(out_shape, SENTINEL, dtype=out_dtype)
    record = {
        "api": api,
        "case": case_name,
        "input_shape": list(x.shape),
        "input_dtype": str(x.dtype),
        "kwargs": kwargs,
        "out_shape": list(out_shape),
        "out_dtype": str(np.dtype(out_dtype)),
    }
    try:
        r = func(x, out=out, **kwargs)
        record["status"] = "ok"
        record["returned_is_out"] = bool(r is out)
        record["return_shape"] = list(r.shape)
    except Exception as exc:
        record["status"] = "error"
        record["error_type"] = type(exc).__name__
        record["error_message"] = str(exc)
    return record


def _nontrivial_s_control():
    api = "fftn"
    func = np.fft.fftn
    x = np.array([[1.0, 2.0, 3.0]])
    kwargs = {"s": (4, 5), "axes": (0, 1)}
    baseline = func(x, **kwargs)
    out = np.full(baseline.shape, SENTINEL, dtype=np.complex128)
    record = {
        "api": api,
        "case": "nontrivial_s_size1_axis_out_control",
        "input_shape": list(x.shape),
        "input_dtype": str(x.dtype),
        "kwargs": kwargs,
        "out_shape": list(baseline.shape),
        "out_dtype": str(out.dtype),
        "baseline_shape": list(baseline.shape),
        "baseline_dtype": str(baseline.dtype),
    }
    try:
        r = func(x, out=out, **kwargs)
        record["status"] = "ok"
        record["returned_is_out"] = bool(r is out)
        record["max_abs_diff_vs_no_out"] = float(np.max(np.abs(r - baseline)))
        record["values_match_no_out"] = bool(np.allclose(r, baseline, rtol=1e-10, atol=1e-10))
    except Exception as exc:
        record["status"] = "error"
        record["error_type"] = type(exc).__name__
        record["error_message"] = str(exc)
    return record


def main():
    output = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "numpy_file": str(np.__file__),
        "cases": [],
    }
    for api, cfg in CASES.items():
        x = _make_input(cfg["input_shape"], cfg["input_dtype"])
        output["cases"].append(
            _run_case(api, "wrong_shape_broadcastable", x, cfg["kwargs"], cfg["out_shape"], cfg["out_dtype"])
        )

    x = _make_input((1, 3), "float64")
    output["cases"].append(
        _run_case("fft", "dtype_float32_complex64", x.astype("float32"), {"axis": -1}, (4, 3), "complex64")
    )
    output["cases"].append(
        _run_case("fft", "dtype_complex64_complex64", x.astype("complex64"), {"axis": -1}, (4, 3), "complex64")
    )
    output["cases"].append(
        _run_case("fft", "dtype_complex128_complex128", x.astype("complex128"), {"axis": -1}, (4, 3), "complex128")
    )
    output["cases"].append(
        _run_case("fft", "multi_axis_broadcast", _make_input((1, 1, 3), "float64"), {"axis": -1}, (2, 4, 3), "complex128")
    )

    container = np.full((4, 6), SENTINEL, dtype=np.complex128)
    outside_mask = np.ones((4, 6), dtype=bool)
    outside_mask[:, ::2] = False
    output["cases"].append(
        _run_case(
            "fft", "wrong_shape_noncontiguous_out", x, {"axis": -1}, (4, 3), "complex128",
            container=container, out_view_mask=outside_mask,
        )
    )

    alias_base = _make_input((4, 3), "complex128")
    alias_x = alias_base[:1]
    output["cases"].append(
        _run_case("fft", "wrong_shape_out_shares_input_memory", alias_x, {"axis": -1}, (4, 3), "complex128", out=alias_base)
    )

    readonly_out = np.full((4, 3), SENTINEL, dtype=np.complex128)
    readonly_out.setflags(write=False)
    ro_record = {
        "api": "fft",
        "case": "wrong_shape_readonly_out",
        "input_shape": [1, 3],
        "input_dtype": "float64",
        "kwargs": {"axis": -1},
        "out_shape": [4, 3],
        "out_dtype": "complex128",
    }
    try:
        r = np.fft.fft(x, axis=-1, out=readonly_out)
        ro_record["status"] = "ok"
        ro_record["returned_is_out"] = bool(r is readonly_out)
        ro_record["return_shape"] = list(r.shape)
    except Exception as exc:
        ro_record["status"] = "error"
        ro_record["error_type"] = type(exc).__name__
        ro_record["error_message"] = str(exc)
    output["cases"].append(ro_record)

    output["cases"].append(
        _run_error_control("fft", "control_wrong_transformed_axis_length", _make_input((1, 3), "float64"), {"axis": -1}, (4, 4), "complex128")
    )
    output["cases"].append(
        _run_error_control("fft", "control_untransformed_axis_not_broadcastable", _make_input((2, 3), "float64"), {"axis": -1}, (3, 3), "complex128")
    )
    output["cases"].append(_nontrivial_s_control())

    main_cases = [c for c in output["cases"] if c["case"] == "wrong_shape_broadcastable"]
    accepted = [c for c in main_cases if c["status"] == "ok" and c.get("returned_is_out")]
    out_ignored = [c for c in main_cases if c["status"] == "ok" and not c.get("returned_is_out")]
    output["summary"] = {
        "main_broadcast_case_count": len(main_cases),
        "main_broadcast_accepted_count": len(accepted),
        "main_broadcast_out_ignored_count": len(out_ignored),
        "main_broadcast_accepted_exact_match_count": sum(c.get("exact_match_broadcast_baseline") is True for c in accepted),
        "main_broadcast_accepted_allclose_match_count": sum(c.get("allclose_broadcast_baseline") is True for c in accepted),
        "main_broadcast_accepted_numeric_mismatch_count": sum(
            c.get("exact_match_broadcast_baseline") is not True for c in accepted
        ),
        "main_broadcast_input_changed_count": sum(c.get("input_changed") is True for c in main_cases),
        "main_broadcast_sentinel_left_count": sum(c.get("sentinel_cells_left", 0) != 0 for c in main_cases),
        "all_cases_count": len(output["cases"]),
    }
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
