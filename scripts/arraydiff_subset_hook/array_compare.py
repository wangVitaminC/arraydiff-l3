import numpy as np


def _component_allclose(x, y, rtol, atol, equal_nan):
    x = np.atleast_1d(np.asarray(x))
    y = np.atleast_1d(np.asarray(y))
    x_nan = np.isnan(x)
    y_nan = np.isnan(y)
    if equal_nan:
        if not np.array_equal(x_nan, y_nan):
            return False
    elif x_nan.any() or y_nan.any():
        return False

    x_inf = np.isinf(x)
    y_inf = np.isinf(y)
    if not np.array_equal(x_inf, y_inf):
        return False
    if not np.array_equal(x[x_inf], y[x_inf]):
        return False

    finite = ~(x_nan | x_inf)
    return bool(np.allclose(x[finite], y[finite], rtol=rtol, atol=atol, equal_nan=False))


def non_finite_allclose(a, b, rtol=1e-5, atol=1e-8, equal_nan=False):
    try:
        a = np.asarray(a)
        b = np.asarray(b)
    except (TypeError, ValueError):
        return False
    if a.shape != b.shape:
        return False
    if np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=equal_nan):
        return True
    if not (np.issubdtype(a.dtype, np.number) and np.issubdtype(b.dtype, np.number)):
        return False
    if np.isfinite(a).all() and np.isfinite(b).all():
        return False

    if np.iscomplexobj(a) or np.iscomplexobj(b):
        return (
            _component_allclose(np.real(a), np.real(b), rtol, atol, equal_nan)
            and _component_allclose(np.imag(a), np.imag(b), rtol, atol, equal_nan)
        )
    return _component_allclose(np.real(a), np.real(b), rtol, atol, equal_nan)


class NumpyProxy:
    def __init__(self, module):
        self._module = module

    def __getattr__(self, name):
        return getattr(self._module, name)

    def allclose(self, a, b, rtol=1e-5, atol=1e-8, equal_nan=False):
        return non_finite_allclose(a, b, rtol=rtol, atol=atol, equal_nan=equal_nan)
