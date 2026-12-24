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

SPECS = [
    {
        "api": "fft",
        "kind": "1d",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 3),
        "out_dtype": "complex128",
        "kwargs": {"axis": -1},
        "n_value": 5,
        "n_out_shape": (2, 5),
    },
    {
        "api": "ifft",
        "kind": "1d",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 3),
        "out_dtype": "complex128",
        "kwargs": {"axis": -1},
        "n_value": 5,
        "n_out_shape": (2, 5),
    },
    {
        "api": "rfft",
        "kind": "1d",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 2),
        "out_dtype": "complex128",
        "kwargs": {"axis": -1},
        "n_value": 5,
        "n_out_shape": (2, 3),
    },
    {
        "api": "irfft",
        "kind": "1d",
        "input_shape": (2, 2),
        "input_dtype": "complex128",
        "out_shape": (2, 2),
        "out_dtype": "float64",
        "kwargs": {"axis": -1},
        "n_value": 5,
        "n_out_shape": (2, 5),
    },
    {
        "api": "hfft",
        "kind": "1d",
        "input_shape": (2, 2),
        "input_dtype": "complex128",
        "out_shape": (2, 2),
        "out_dtype": "float64",
        "kwargs": {"axis": -1},
        "n_value": 5,
        "n_out_shape": (2, 5),
    },
    {
        "api": "ihfft",
        "kind": "1d",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 2),
        "out_dtype": "complex128",
        "kwargs": {"axis": -1},
        "n_value": 5,
        "n_out_shape": (2, 3),
    },
    {
        "api": "fft2",
        "kind": "2d",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 3),
        "out_dtype": "complex128",
        "kwargs": {},
    },
    {
        "api": "ifft2",
        "kind": "2d",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 3),
        "out_dtype": "complex128",
        "kwargs": {},
    },
    {
        "api": "rfft2",
        "kind": "2d",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 2),
        "out_dtype": "complex128",
        "kwargs": {},
    },
    {
        "api": "irfft2",
        "kind": "2d",
        "input_shape": (2, 2),
        "input_dtype": "complex128",
        "out_shape": (2, 3),
        "out_dtype": "float64",
        "kwargs": {"s": (2, 3), "axes": (0, 1)},
    },
    {
        "api": "fftn",
        "kind": "nd",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 3),
        "out_dtype": "complex128",
        "kwargs": {"axes": (0, 1)},
    },
    {
        "api": "ifftn",
        "kind": "nd",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 3),
        "out_dtype": "complex128",
        "kwargs": {"axes": (0, 1)},
    },
    {
        "api": "rfftn",
        "kind": "nd",
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_shape": (2, 2),
        "out_dtype": "complex128",
        "kwargs": {"axes": (0, 1)},
    },
    {
        "api": "irfftn",
        "kind": "nd",
        "input_shape": (2, 2),
        "input_dtype": "complex128",
        "out_shape": (2, 3),
        "out_dtype": "float64",
        "kwargs": {"s": (2, 3), "axes": (0, 1)},
    },
]

ALIAS_APIS = {"fft", "ifft", "fft2", "ifft2", "fftn", "ifftn"}

MULTIDIM_APIS = {
    "fft2", "ifft2", "rfft2", "irfft2", "fftn", "ifftn", "rfftn", "irfftn"
}

RESTRICTED_AXES_CASES = {
    "fft2": ((1, 3), "float64", {"axes": (1,)}, (4, 3), "complex128"),
    "ifft2": ((1, 3), "float64", {"axes": (1,)}, (4, 3), "complex128"),
    "rfft2": ((1, 3), "float64", {"axes": (1,)}, (4, 2), "complex128"),
    "irfft2": ((1, 2), "complex128", {"axes": (1,)}, (4, 2), "float64"),
    "fftn": ((1, 3), "float64", {"axes": (1,)}, (4, 3), "complex128"),
    "ifftn": ((1, 3), "float64", {"axes": (1,)}, (4, 3), "complex128"),
    "rfftn": ((1, 3), "float64", {"axes": (1,)}, (4, 2), "complex128"),
    "irfftn": ((1, 2), "complex128", {"axes": (1,)}, (4, 2), "float64"),
}

EMPTY_AXES_SPECS = {
    "fft2": ("float64", (2, 3)),
    "ifft2": ("float64", (2, 3)),
    "rfft2": ("float64", (2, 3)),
    "irfft2": ("complex128", (2, 3)),
    "fftn": ("float64", (2, 3)),
    "ifftn": ("float64", (2, 3)),
    "rfftn": ("float64", (2, 3)),
    "irfftn": ("complex128", (2, 3)),
}

MULTI_S_CASES = {
    "fft2": {
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_dtype": "complex128",
        "multi_kwargs": {"s": (4, 5), "axes": (0, 1)},
        "multi_out_shape": (4, 5),
        "single_kwargs": {"s": (2, 5), "axes": (0, 1)},
        "single_out_shape": (2, 5),
        "size1_input_shape": (1, 3),
        "size1_out_shape": (4, 5),
    },
    "ifft2": {
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_dtype": "complex128",
        "multi_kwargs": {"s": (4, 5), "axes": (0, 1)},
        "multi_out_shape": (4, 5),
        "single_kwargs": {"s": (2, 5), "axes": (0, 1)},
        "single_out_shape": (2, 5),
        "size1_input_shape": (1, 3),
        "size1_out_shape": (4, 5),
    },
    "rfft2": {
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_dtype": "complex128",
        "multi_kwargs": {"s": (4, 5), "axes": (0, 1)},
        "multi_out_shape": (4, 3),
        "single_kwargs": {"s": (2, 5), "axes": (0, 1)},
        "single_out_shape": (2, 3),
        "size1_input_shape": (1, 3),
        "size1_out_shape": (4, 3),
    },
    "irfft2": {
        "input_shape": (2, 2),
        "input_dtype": "complex128",
        "out_dtype": "float64",
        "multi_kwargs": {"s": (4, 3), "axes": (0, 1)},
        "multi_out_shape": (4, 3),
        "single_kwargs": {"s": (2, 3), "axes": (0, 1)},
        "single_out_shape": (2, 3),
        "size1_input_shape": (1, 2),
        "size1_out_shape": (4, 3),
    },
    "fftn": {
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_dtype": "complex128",
        "multi_kwargs": {"s": (4, 5), "axes": (0, 1)},
        "multi_out_shape": (4, 5),
        "single_kwargs": {"s": (2, 5), "axes": (0, 1)},
        "single_out_shape": (2, 5),
        "size1_input_shape": (1, 3),
        "size1_out_shape": (4, 5),
    },
    "ifftn": {
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_dtype": "complex128",
        "multi_kwargs": {"s": (4, 5), "axes": (0, 1)},
        "multi_out_shape": (4, 5),
        "single_kwargs": {"s": (2, 5), "axes": (0, 1)},
        "single_out_shape": (2, 5),
        "size1_input_shape": (1, 3),
        "size1_out_shape": (4, 5),
    },
    "rfftn": {
        "input_shape": (2, 3),
        "input_dtype": "float64",
        "out_dtype": "complex128",
        "multi_kwargs": {"s": (4, 5), "axes": (0, 1)},
        "multi_out_shape": (4, 3),
        "single_kwargs": {"s": (2, 5), "axes": (0, 1)},
        "single_out_shape": (2, 3),
        "size1_input_shape": (1, 3),
        "size1_out_shape": (4, 3),
    },
    "irfftn": {
        "input_shape": (2, 2),
        "input_dtype": "complex128",
        "out_dtype": "float64",
        "multi_kwargs": {"s": (4, 3), "axes": (0, 1)},
        "multi_out_shape": (4, 3),
        "single_kwargs": {"s": (2, 3), "axes": (0, 1)},
        "single_out_shape": (2, 3),
        "size1_input_shape": (1, 2),
        "size1_out_shape": (4, 3),
    },
}


def _make_input(shape, dtype):
    dtype = np.dtype(dtype)
    base = (np.arange(int(np.prod(shape)), dtype=np.float64) + 1.0).reshape(shape)
    if np.issubdtype(dtype, np.complexfloating):
        base = base + 1j * (base * 0.5 + 0.25)
    return base.astype(dtype)


def _sentinel_out(shape, dtype):
    return np.full(shape, SENTINEL, dtype=dtype)


def _warnings_info(ws):
    return [
        {"category": w.category.__name__, "message": str(w.message)}
        for w in ws
    ]


def _arrays_equal(a, b):
    try:
        return bool(np.array_equal(a, b, equal_nan=True))
    except TypeError:
        return bool(np.array_equal(a, b))


def _allclose(a, b):
    if np.shape(a) != np.shape(b):
        return False
    try:
        return bool(np.allclose(a, b, rtol=1e-10, atol=1e-10, equal_nan=True))
    except (TypeError, ValueError):
        return False


def _jsonable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    return value


def _try_call(func, x, kwargs):
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter("always")
        try:
            value = func(x, **kwargs)
            return {"ok": True, "value": value, "warnings": _warnings_info(ws)}
        except Exception as exc:
            return {
                "ok": False,
                "error_type": type(exc).__name__,
                "error_message": str(exc),
                "warnings": _warnings_info(ws),
            }


def _execute(
    api,
    case,
    func,
    x,
    kwargs,
    out=None,
    baseline=None,
    expected_shape=None,
    expected_dtype=None,
    out_container=None,
    out_view_mask=None,
    broadcast_baseline=False,
):
    record = {
        "api": api,
        "case": case,
        "input_shape": list(x.shape),
        "input_dtype": str(x.dtype),
        "kwargs": _jsonable(kwargs),
        "out_shape": None if out is None else list(out.shape),
        "out_dtype": None if out is None else str(out.dtype),
        "expected_shape": None if expected_shape is None else list(expected_shape),
        "expected_dtype": None if expected_dtype is None else str(np.dtype(expected_dtype)),
    }
    x_before = x.copy()
    call_kwargs = dict(kwargs)
    if out is not None:
        call_kwargs["out"] = out
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter("always")
        try:
            r = func(x, **call_kwargs)
            record["status"] = "ok"
            record["return_shape"] = list(r.shape)
            record["return_dtype"] = str(r.dtype)
            record["returned_is_input"] = bool(r is x)
            record["returned_is_out"] = bool(out is not None and r is out)
            record["shares_memory_input"] = bool(np.shares_memory(r, x))
            record["shares_memory_out"] = bool(
                out is not None and np.shares_memory(r, out)
            )
            if expected_shape is not None:
                record["return_matches_expected_shape"] = (
                    list(r.shape) == list(expected_shape)
                )
            if expected_dtype is not None:
                record["return_matches_expected_dtype"] = (
                    str(r.dtype) == str(np.dtype(expected_dtype))
                )
            baseline_value = None
            if baseline is not None:
                record["baseline_status"] = "ok" if baseline["ok"] else "error"
                if baseline["ok"]:
                    baseline_value = baseline["value"]
                    record["values_match_no_out"] = _allclose(r, baseline_value)
                    record["values_exact_match_no_out"] = _arrays_equal(r, baseline_value)
                    if broadcast_baseline:
                        try:
                            bcast = np.broadcast_to(baseline_value, r.shape)
                            record["values_match_broadcast_baseline"] = _allclose(r, bcast)
                        except (TypeError, ValueError):
                            record["values_match_broadcast_baseline"] = False
                else:
                    record["baseline_error_type"] = baseline.get("error_type")
                    record["baseline_error_message"] = baseline.get("error_message")
        except Exception as exc:
            record["status"] = "error"
            record["error_type"] = type(exc).__name__
            record["error_message"] = str(exc)
        record["warnings"] = _warnings_info(ws)

    if out is not None:
        try:
            record["out_changed"] = bool(not np.all(out == SENTINEL))
            record["out_all_sentinel"] = bool(np.all(out == SENTINEL))
        except Exception:
            record["out_changed"] = None
            record["out_all_sentinel"] = None
        if out_container is not None and out_view_mask is not None:
            try:
                record["outside_view_untouched"] = bool(
                    np.all(out_container[out_view_mask] == SENTINEL)
                )
            except Exception:
                record["outside_view_untouched"] = None

    record["input_changed"] = not _arrays_equal(x, x_before)
    return record


def _add_flags(record):
    flags = []
    case = record["case"]
    status = record["status"]
    has_out = record["out_shape"] is not None

    if status == "error":
        if case in {"basic_valid", "noncontiguous_out", "n_changed_valid"}:
            flags.append("unexpected_error")
        if case.startswith("alias"):
            flags.append("alias_error")
    else:
        if has_out and case in {
            "basic_valid",
            "noncontiguous_out",
            "n_changed_valid",
            "nontrivial_s_out",
            "nontrivial_s_single_axis_out",
            "nontrivial_s_size1_axis_out",
        }:
            if not record.get("returned_is_out") or not record.get("out_changed"):
                flags.append("out_not_used")
        if case.startswith("empty_axes") and has_out:
            if not record.get("returned_is_out") or not record.get("out_changed"):
                flags.append("out_not_used")
        if case.startswith("empty_axes") and record.get("returned_is_input"):
            flags.append("returned_input")
        if case in {
            "wrong_shape_axis",
            "wrong_shape_other_axis",
            "wrong_shape_broadcastable",
            "restricted_axes_broadcastable_wrong_shape",
            "n_changed_wrong_shape",
        }:
            flags.append("wrong_shape_accepted")
        if case == "wrong_dtype_kind":
            flags.append("wrong_dtype_kind_accepted")
        if case == "readonly_out":
            flags.append("readonly_out_accepted")
            if record.get("out_changed"):
                flags.append("readonly_out_changed")
        if case == "noncontiguous_out" and record.get("outside_view_untouched") is False:
            flags.append("outside_view_modified")
        if record.get("baseline_status") == "ok" and case in {
            "basic_valid",
            "noncontiguous_out",
            "n_changed_valid",
            "nontrivial_s_single_axis_out",
            "nontrivial_s_size1_axis_out",
        }:
            if record.get("values_match_no_out") is False:
                flags.append("values_mismatch")
        if case.startswith("alias") and (
            not record.get("returned_is_out")
            or record.get("values_match_no_out") is False
        ):
            flags.append("alias_mismatch")

    record["flags"] = flags
    return record


def _run(func, api, case, x, kwargs, **kwargs_extra):
    return _add_flags(_execute(api, case, func, x, kwargs, **kwargs_extra))


def _generic_cases(api, func, spec, output):
    x = _make_input(spec["input_shape"], spec["input_dtype"])
    base_kwargs = spec["kwargs"]
    out_shape = spec["out_shape"]
    out_dtype = spec["out_dtype"]
    baseline = _try_call(func, x, base_kwargs)

    out = _sentinel_out(out_shape, out_dtype)
    output.append(
        _run(
            func, api, "basic_valid", x.copy(), base_kwargs,
            out=out, baseline=baseline,
            expected_shape=out_shape, expected_dtype=out_dtype,
        )
    )

    bad_shape = list(out_shape)
    bad_shape[-1] += 1
    out = _sentinel_out(bad_shape, out_dtype)
    output.append(
        _run(
            func, api, "wrong_shape_axis", x.copy(), base_kwargs,
            out=out, baseline=baseline,
            expected_shape=out_shape, expected_dtype=out_dtype,
        )
    )

    bad_shape = list(out_shape)
    bad_shape[0] += 1
    out = _sentinel_out(bad_shape, out_dtype)
    output.append(
        _run(
            func, api, "wrong_shape_other_axis", x.copy(), base_kwargs,
            out=out, baseline=baseline,
            expected_shape=out_shape, expected_dtype=out_dtype,
        )
    )

    if np.issubdtype(np.dtype(out_dtype), np.complexfloating):
        wrong_kind_dtype = "float64"
        narrow_dtype = "complex64"
    else:
        wrong_kind_dtype = "complex128"
        narrow_dtype = "float32"

    out = _sentinel_out(out_shape, wrong_kind_dtype)
    output.append(
        _run(
            func, api, "wrong_dtype_kind", x.copy(), base_kwargs,
            out=out, baseline=baseline,
            expected_shape=out_shape, expected_dtype=out_dtype,
        )
    )

    out = _sentinel_out(out_shape, narrow_dtype)
    output.append(
        _run(
            func, api, "narrower_dtype", x.copy(), base_kwargs,
            out=out, baseline=baseline,
            expected_shape=out_shape, expected_dtype=out_dtype,
        )
    )

    base_shape = list(out_shape[:-1]) + [out_shape[-1] * 2]
    container = _sentinel_out(base_shape, out_dtype)
    noncontig_out = container[..., ::2]
    mask = np.ones(base_shape, dtype=bool)
    mask[..., ::2] = False
    output.append(
        _run(
            func, api, "noncontiguous_out", x.copy(), base_kwargs,
            out=noncontig_out, baseline=baseline,
            expected_shape=out_shape, expected_dtype=out_dtype,
            out_container=container, out_view_mask=mask,
        )
    )

    readonly_out = _sentinel_out(out_shape, out_dtype)
    readonly_out.setflags(write=False)
    output.append(
        _run(
            func, api, "readonly_out", x.copy(), base_kwargs,
            out=readonly_out, baseline=baseline,
            expected_shape=out_shape, expected_dtype=out_dtype,
        )
    )

    if "n_value" in spec:
        n_kwargs = dict(base_kwargs)
        n_kwargs["n"] = spec["n_value"]
        n_baseline = _try_call(func, x, n_kwargs)
        n_out_shape = spec["n_out_shape"]
        out = _sentinel_out(n_out_shape, out_dtype)
        output.append(
            _run(
                func, api, "n_changed_valid", x.copy(), n_kwargs,
                out=out, baseline=n_baseline,
                expected_shape=n_out_shape, expected_dtype=out_dtype,
            )
        )
        out = _sentinel_out(out_shape, out_dtype)
        output.append(
            _run(
                func, api, "n_changed_wrong_shape", x.copy(), n_kwargs,
                out=out, baseline=n_baseline,
                expected_shape=n_out_shape, expected_dtype=out_dtype,
            )
        )

    if spec["kind"] == "1d":
        x1 = _make_input((1, spec["input_shape"][-1]), spec["input_dtype"])
        b1 = _try_call(func, x1, base_kwargs)
        out_bad_shape = (4, out_shape[-1])
        out = _sentinel_out(out_bad_shape, out_dtype)
        output.append(
            _run(
                func, api, "wrong_shape_broadcastable", x1.copy(), base_kwargs,
                out=out, baseline=b1,
                expected_shape=(1, out_shape[-1]), expected_dtype=out_dtype,
                broadcast_baseline=True,
            )
        )
    else:
        restricted = RESTRICTED_AXES_CASES[api]
        xr = _make_input(restricted[0], restricted[1])
        r_kwargs = restricted[2]
        r_out_shape = restricted[3]
        r_out_dtype = restricted[4]
        rb = _try_call(func, xr, r_kwargs)
        out = _sentinel_out(r_out_shape, r_out_dtype)
        output.append(
            _run(
                func, api, "restricted_axes_broadcastable_wrong_shape",
                xr.copy(), r_kwargs,
                out=out, baseline=rb,
                expected_shape=(1, r_out_shape[-1]),
                expected_dtype=r_out_dtype,
                broadcast_baseline=True,
            )
        )

    if api in ALIAS_APIS:
        xa = _make_input((2, 3), "complex128")
        ab = _try_call(func, xa.copy(), base_kwargs)
        output.append(
            _run(
                func, api, "alias_input", xa, base_kwargs,
                out=xa, baseline=ab,
                expected_shape=xa.shape, expected_dtype="complex128",
            )
        )


def _empty_axes_cases(api, func, output):
    input_dtype, shape = EMPTY_AXES_SPECS[api]
    x = _make_input(shape, input_dtype)
    baseline = _try_call(func, x, {"axes": ()})
    output.append(
        _run(
            func, api, "empty_axes_no_out", x.copy(), {"axes": ()},
            baseline=baseline,
        )
    )
    out = _sentinel_out(shape, "complex128")
    output.append(
        _run(
            func, api, "empty_axes_with_out", x.copy(), {"axes": ()},
            out=out, baseline=baseline,
            expected_shape=shape, expected_dtype="complex128",
        )
    )
    s_kwargs = {"axes": (), "s": ()}
    s_baseline = _try_call(func, x, s_kwargs)
    out = _sentinel_out(shape, "complex128")
    output.append(
        _run(
            func, api, "empty_axes_s_empty_with_out", x.copy(), s_kwargs,
            out=out, baseline=s_baseline,
            expected_shape=shape, expected_dtype="complex128",
        )
    )


def _multi_s_cases(api, func, output):
    cfg = MULTI_S_CASES[api]
    x = _make_input(cfg["input_shape"], cfg["input_dtype"])
    out_dtype = cfg["out_dtype"]

    multi_kwargs = cfg["multi_kwargs"]
    multi_baseline = _try_call(func, x, multi_kwargs)
    out = _sentinel_out(cfg["multi_out_shape"], out_dtype)
    output.append(
        _run(
            func, api, "nontrivial_s_out", x.copy(), multi_kwargs,
            out=out, baseline=multi_baseline,
            expected_shape=cfg["multi_out_shape"], expected_dtype=out_dtype,
        )
    )

    single_kwargs = cfg["single_kwargs"]
    single_baseline = _try_call(func, x, single_kwargs)
    out = _sentinel_out(cfg["single_out_shape"], out_dtype)
    output.append(
        _run(
            func, api, "nontrivial_s_single_axis_out", x.copy(), single_kwargs,
            out=out, baseline=single_baseline,
            expected_shape=cfg["single_out_shape"], expected_dtype=out_dtype,
        )
    )

    x1 = _make_input(cfg["size1_input_shape"], cfg["input_dtype"])
    size1_baseline = _try_call(func, x1, multi_kwargs)
    out = _sentinel_out(cfg["size1_out_shape"], out_dtype)
    output.append(
        _run(
            func, api, "nontrivial_s_size1_axis_out", x1.copy(), multi_kwargs,
            out=out, baseline=size1_baseline,
            expected_shape=cfg["size1_out_shape"], expected_dtype=out_dtype,
        )
    )


def main():
    output = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "numpy_file": str(np.__file__),
        "cases": [],
    }
    for spec in SPECS:
        api = spec["api"]
        func = getattr(np.fft, api)
        _generic_cases(api, func, spec, output["cases"])
        if api in MULTIDIM_APIS:
            _empty_axes_cases(api, func, output["cases"])
            _multi_s_cases(api, func, output["cases"])
    output["case_count"] = len(output["cases"])
    output["flagged_cases"] = [
        {
            "api": record["api"],
            "case": record["case"],
            "flags": record["flags"],
            "status": record["status"],
        }
        for record in output["cases"]
        if record["flags"]
    ]
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
