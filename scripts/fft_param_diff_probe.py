import json
import platform

import numpy as np

CASES = [
    {
        "id": "out_fft",
        "api": "np.fft.fft",
        "param": "out=",
        "code": """
a = np.array([1.0, 2.0, 3.0])
out = np.full(3, -99.0, dtype=np.complex128)
r = np.fft.fft(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_ifft",
        "api": "np.fft.ifft",
        "param": "out=",
        "code": """
a = np.array([1.0, 2.0, 3.0])
out = np.full(3, -99.0, dtype=np.complex128)
r = np.fft.ifft(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_rfft",
        "api": "np.fft.rfft",
        "param": "out=",
        "code": """
a = np.array([1.0, 2.0, 3.0])
out = np.full(2, -99.0, dtype=np.complex128)
r = np.fft.rfft(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_irfft",
        "api": "np.fft.irfft",
        "param": "out=",
        "code": """
a = np.array([1.0, 2.0, 3.0], dtype=np.complex128)
out = np.full(4, -99.0, dtype=np.float64)
r = np.fft.irfft(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_fft2",
        "api": "np.fft.fft2",
        "param": "out=",
        "code": """
a = np.ones((2, 3))
out = np.full((2, 3), -99.0, dtype=np.complex128)
r = np.fft.fft2(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_ifft2",
        "api": "np.fft.ifft2",
        "param": "out=",
        "code": """
a = np.ones((2, 3))
out = np.full((2, 3), -99.0, dtype=np.complex128)
r = np.fft.ifft2(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_rfft2",
        "api": "np.fft.rfft2",
        "param": "out=",
        "code": """
a = np.ones((2, 3))
out = np.full((2, 2), -99.0, dtype=np.complex128)
r = np.fft.rfft2(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_irfft2",
        "api": "np.fft.irfft2",
        "param": "out=",
        "code": """
a = np.ones((2, 2), dtype=np.complex128)
out = np.full((2, 2), -99.0, dtype=np.float64)
r = np.fft.irfft2(a, s=(2, 2), out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_fftn",
        "api": "np.fft.fftn",
        "param": "out=",
        "code": """
a = np.ones((2, 3))
out = np.full((2, 3), -99.0, dtype=np.complex128)
r = np.fft.fftn(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_ifftn",
        "api": "np.fft.ifftn",
        "param": "out=",
        "code": """
a = np.ones((2, 3))
out = np.full((2, 3), -99.0, dtype=np.complex128)
r = np.fft.ifftn(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_rfftn",
        "api": "np.fft.rfftn",
        "param": "out=",
        "code": """
a = np.ones((2, 3))
out = np.full((2, 2), -99.0, dtype=np.complex128)
r = np.fft.rfftn(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_irfftn",
        "api": "np.fft.irfftn",
        "param": "out=",
        "code": """
a = np.ones((2, 2), dtype=np.complex128)
out = np.full((2, 2), -99.0, dtype=np.float64)
r = np.fft.irfftn(a, s=(2, 2), out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "out_fft_wrong_shape",
        "api": "np.fft.fft",
        "param": "out= (wrong shape)",
        "code": """
a = np.array([1.0, 2.0, 3.0])
out = np.full(2, -99.0, dtype=np.complex128)
r = np.fft.fft(a, out=out)
result = _out_result(r, out)
""",
    },
    {
        "id": "device_fftfreq",
        "api": "np.fft.fftfreq",
        "param": "device=",
        "code": """
r = np.fft.fftfreq(4, d=1.0, device="cpu")
result = {"shape": list(r.shape), "dtype": str(r.dtype), "values": [round(float(x), 6) for x in r]}
""",
    },
    {
        "id": "device_rfftfreq",
        "api": "np.fft.rfftfreq",
        "param": "device=",
        "code": """
r = np.fft.rfftfreq(4, d=1.0, device="cpu")
result = {"shape": list(r.shape), "dtype": str(r.dtype), "values": [round(float(x), 6) for x in r]}
""",
    },
]


def _out_result(r, out):
    return {
        "shape": list(r.shape),
        "dtype": str(r.dtype),
        "returned_is_out": bool(r is out),
        "shares_memory": bool(np.shares_memory(r, out)),
        "out_changed": bool(not np.all(out == -99.0)),
    }


def main():
    output = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "cases": [],
    }
    for case in CASES:
        record = {key: case[key] for key in ("id", "api", "param", "code")}
        namespace = {"np": np, "_out_result": _out_result}
        try:
            exec(case["code"], namespace)
            record["status"] = "ok"
            record["result"] = namespace.get("result")
        except Exception as exc:
            record["status"] = "error"
            record["error_type"] = type(exc).__name__
            record["error_message"] = str(exc)
        output["cases"].append(record)
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
