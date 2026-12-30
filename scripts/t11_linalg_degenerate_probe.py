import json
import platform
import sys

import numpy as np


def to_jsonable(value):
    arr = np.asarray(value)
    if np.iscomplexobj(arr):
        return {"real": arr.real.tolist(), "imag": arr.imag.tolist(), "dtype": str(arr.dtype), "shape": list(arr.shape)}
    return {"values": arr.tolist(), "dtype": str(arr.dtype), "shape": list(arr.shape)}


def svd_diag(a, u, s, vh):
    k = min(a.shape)
    recon = u[:, :k] @ np.diag(s[:k]) @ vh[:k, :]
    scaled = s / s[0] if s.size and s[0] != 0 else s
    groups = {}
    for value in scaled:
        key = round(float(value), 10)
        groups[key] = groups.get(key, 0) + 1
    return {
        "singular_values": s.tolist(),
        "rank_1e12": int(np.sum(s > (s[0] * 1e-12 if s.size and s[0] else 0.0))),
        "multiplicity_groups_1e10": [{"value": k, "count": v} for k, v in sorted(groups.items(), reverse=True)],
        "reconstruction_max_abs": float(np.max(np.abs(recon - a))) if a.size else 0.0,
        "orth_u_max_abs": float(np.max(np.abs(u.T @ u - np.eye(u.shape[1])))) if u.size else 0.0,
        "orth_vh_max_abs": float(np.max(np.abs(vh @ vh.T - np.eye(vh.shape[0])))) if vh.size else 0.0,
    }


def case_cg5vvayn():
    a603 = np.ones((6, 5), dtype="int64", order="C")
    u, s, vh = np.linalg.svd(a603, compute_uv=True, full_matrices=True)
    return {
        "input_a603": to_jsonable(a603),
        "output_name": "U",
        "output": to_jsonable(u),
        "diagnostics": svd_diag(a603.astype(np.float64), u, s, vh),
    }


def case_di8d0m96():
    a849 = np.tri(5, M=None, k=3, dtype="int64")
    u, s, vh = np.linalg.svd(a849, compute_uv=True, full_matrices=True)
    return {
        "input_a849": to_jsonable(a849),
        "output_name": "Vh",
        "output": to_jsonable(vh),
        "diagnostics": svd_diag(a849.astype(np.float64), u, s, vh),
    }


def case_kp1u8m4b():
    a393 = np.array([[0, 1, -1, -1, 1]], dtype="int64", order="C")
    a394 = np.linalg.svd(a393, compute_uv=True, full_matrices=True)[2]
    a1361 = np.swapaxes(a394, 1, 1)
    w, v = np.linalg.eig(a1361)
    residual = a1361 @ v - v * w
    sorted_pairs = sorted((float(z.real), float(z.imag)) for z in w)
    return {
        "input_a393": to_jsonable(a393),
        "input_a1361": to_jsonable(a1361),
        "output_name": "eigvals",
        "output": to_jsonable(w),
        "diagnostics": {
            "eigenvalues_sorted_real_imag": sorted_pairs,
            "eig_residual_max_abs": float(np.max(np.abs(residual))),
            "eig_imag_max_abs": float(np.max(np.abs(w.imag))),
            "a394_max_abs": float(np.max(np.abs(a394))),
        },
    }


def case_5a69dieo():
    a1832 = np.tri(8, M=None, k=6, dtype="int64")
    u, s, vh = np.linalg.svd(a1832, compute_uv=True, full_matrices=True)
    return {
        "input_a1832": to_jsonable(a1832),
        "output_name": "U",
        "output": to_jsonable(u),
        "diagnostics": svd_diag(a1832.astype(np.float64), u, s, vh),
    }


def case_bceqcm6u():
    a188 = np.ones((1, 7), dtype="int64", order="C")
    u1, s1, vh1 = np.linalg.svd(a188, compute_uv=True, full_matrices=True)
    a190 = vh1
    u2, s2, vh2 = np.linalg.svd(a190, compute_uv=True, full_matrices=False)
    return {
        "input_a188": to_jsonable(a188),
        "input_a190": to_jsonable(a190),
        "output_name": "Vh_second_svd",
        "output": to_jsonable(vh2),
        "diagnostics": {
            "first_svd": svd_diag(a188.astype(np.float64), u1, s1, vh1),
            "second_svd": svd_diag(a190, u2, s2, vh2),
        },
    }


def case_pw8svq0y():
    a188 = np.ones((1, 7), dtype="int64", order="C")
    a190 = np.linalg.svd(a188, compute_uv=True, full_matrices=True)[2]
    a405 = np.ones((), dtype="float64", order="F")
    a538 = np.corrcoef(a190)
    a548 = np.divide(a538, a405)
    u, s, vh = np.linalg.svd(a548, compute_uv=True, full_matrices=True)
    return {
        "input_a188": to_jsonable(a188),
        "input_a190": to_jsonable(a190),
        "input_a405": to_jsonable(a405),
        "intermediate_a538": to_jsonable(a538),
        "intermediate_a548": to_jsonable(a548),
        "output_name": "U",
        "output": to_jsonable(u),
        "diagnostics": svd_diag(a548, u, s, vh),
    }


CASES = {
    "ch_Cg5VWAYN": case_cg5vvayn,
    "ch_Di8D0m96": case_di8d0m96,
    "ch_KP1U8M4B": case_kp1u8m4b,
    "ch_5A69dIEo": case_5a69dieo,
    "ch_bCeqCm6u": case_bceqcm6u,
    "ch_pW8SvQ0y": case_pw8svq0y,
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
