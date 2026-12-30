import json
import platform
import sys

import numpy as np


def to_jsonable(value):
    arr = np.asarray(value)
    if np.iscomplexobj(arr):
        return {"real": arr.real.tolist(), "imag": arr.imag.tolist(), "dtype": str(arr.dtype), "shape": list(arr.shape)}
    return {"values": arr.tolist(), "dtype": str(arr.dtype), "shape": list(arr.shape)}


def eig_diag(a, w, v):
    residual = a.astype(np.float64) @ v - v * w
    return {
        "eigenvalues_sorted_real_imag": sorted((float(z.real), float(z.imag)) for z in w),
        "eig_residual_max_abs": float(np.max(np.abs(residual))),
        "eig_imag_max_abs": float(np.max(np.abs(w.imag))),
        "rank_1e12": int(np.linalg.matrix_rank(a, tol=None)),
    }


def case_6p5qar37():
    a118 = np.array([[1, -1, 69, 0, -7], [1, 0, -1, 1, -1]], dtype="int64", order="F")
    a1272 = np.corrcoef(a118)
    w, v = np.linalg.eig(a1272)
    return {
        "input_a118": to_jsonable(a118),
        "input_a1272": to_jsonable(a1272),
        "output_name": "eigvals",
        "output": to_jsonable(w),
        "diagnostics": eig_diag(a1272, w, v),
    }


def case_g3zk4gng():
    a104 = np.tri(5, M=None, k=3, dtype="int64")
    w, v = np.linalg.eig(a104)
    return {
        "input_a104": to_jsonable(a104),
        "output_name": "eigvals",
        "output": to_jsonable(w),
        "diagnostics": eig_diag(a104, w, v),
    }


CASES = {
    "ch_6p5qAr37": case_6p5qar37,
    "ch_G3zk4gNg": case_g3zk4gng,
}


def main():
    result = {
        "numpy": np.__version__,
        "python": platform.python_version(),
        "platform": sys.platform,
        "machine": platform.machine(),
        "cases": {name: fn() for name, fn in CASES.items()},
    }
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
