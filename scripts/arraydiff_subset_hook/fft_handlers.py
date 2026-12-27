import os
import random
import re

from chromosome.basic import (
    CreateArrayBase,
    CreateFixedMultipleArraysBase,
    DType,
    get_shapes_str,
    get_size_of_array_variable,
)
from chromosome.manipulation_array import ExecTransformManipulation


FFT_MAX_INPUT_SIZE = 128
FFT_NORMS = ["backward", "ortho", "forward"]
FFT_INPUT_DTYPES = [DType.Int64, DType.Float64]
FFT_SHIFT_DTYPES = [DType.Int64, DType.Float64, DType.Complex]
FFT_NONFINITE_MODE_ENV = "ARRAYDIFF_FFT_NONFINITE_MODE"
FFT_NONFINITE_MODES = ("off", "mark", "filter")
FFT_NONFINITE_MARK = "# fft_nonfinite_input"
_NONFINITE_CODE_RE = re.compile(r"\bnp\.(?:inf|nan)\b")


def fft_nonfinite_mode():
    mode = os.environ.get(FFT_NONFINITE_MODE_ENV, "mark").strip().lower()
    if mode not in FFT_NONFINITE_MODES:
        raise ValueError(
            f"{FFT_NONFINITE_MODE_ENV} must be one of {FFT_NONFINITE_MODES}, got {mode!r}"
        )
    return mode


def _fft_size_allowed(v, min_ndim=1):
    return (
        len(v.shapes) >= min_ndim
        and 0 < get_size_of_array_variable(v) <= FFT_MAX_INPUT_SIZE
    )


def _creation_has_nonfinite(v, avm=None):
    creation = getattr(v, "creation", None)
    obj = getattr(creation, "o", None)
    if isinstance(obj, CreateFixedMultipleArraysBase):
        variables = getattr(avm, "variables", None) or []
        siblings = [
            x
            for x in variables
            if getattr(getattr(x, "creation", None), "o", None) is obj
        ]
        for index, sibling in enumerate(siblings):
            if sibling is v:
                obj = obj.get_create_array(index)
                break
        else:
            return False
    if obj is None or not hasattr(obj, "get_create_array_code"):
        return False
    try:
        code = obj.get_create_array_code("np")
    except Exception:
        return False
    return bool(_NONFINITE_CODE_RE.search(code))


def _fft_filter_inputs(vs, min_ndim, avm=None):
    allowed = [v for v in vs if _fft_size_allowed(v, min_ndim)]
    if fft_nonfinite_mode() == "filter":
        allowed = [v for v in allowed if not _creation_has_nonfinite(v, avm)]
    return allowed


class FftNonFinitePolicyMixin:
    fft_min_ndim = 1

    def semantic_filter(self, vs):
        return _fft_filter_inputs(vs, self.fft_min_ndim, self.array_variable_manager)

    def get_code(self, lib_name, vn=None, use_numpy_function_name=False):
        code = super().get_code(lib_name, vn=vn, use_numpy_function_name=use_numpy_function_name)
        if (
            fft_nonfinite_mode() == "mark"
            and self.chosen_variable is not None
            and _creation_has_nonfinite(self.chosen_variable, self.array_variable_manager)
        ):
            return f"{code}  {FFT_NONFINITE_MARK}"
        return code


def _format_opts(opts):
    parts = [f"{k}={v!r}" for k, v in opts.items() if v is not None]
    if not parts:
        return ""
    return ", " + ", ".join(parts)


class FftTransformManipulation(FftNonFinitePolicyMixin, ExecTransformManipulation):
    fft_min_ndim = 1

    def __init__(self, array_variable_manager, name):
        super().__init__(array_variable_manager, name=name)
        self.support_octave = False

    def on_variable_chosen(self):
        self.opts = {}
        ndim = len(self.chosen_variable.shapes)
        if ndim >= 1 and random.random() < 0.5:
            self.opts["axis"] = random.choice(list(range(-ndim, ndim)))
        if random.random() < 0.5:
            self.opts["norm"] = random.choice(FFT_NORMS)
        if ndim >= 1 and random.random() < 0.35:
            self.opts["n"] = random.randint(1, 8)

    def get_opt_str(self):
        return _format_opts(self.opts)

    def get_output_dtype(self):
        return DType.Complex

    def set_out_dtype(self):
        self.out_dtype = self.get_output_dtype()

    def get_code_octave(self):
        raise NotImplementedError("FFT extension only supports NumPy")


class FftForward(FftTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.fft")

    def __copy__(self):
        v = FftForward(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftInverse(FftTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.ifft")

    def __copy__(self):
        v = FftInverse(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftRealForward(FftTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.rfft")

    def __copy__(self):
        v = FftRealForward(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftRealInverse(FftTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.irfft")

    def on_variable_chosen(self):
        super().on_variable_chosen()
        shapes = self.chosen_variable.shapes
        if not shapes:
            return
        if "n" not in self.opts:
            axis = self.opts.get("axis", -1)
            if shapes[axis] < 2:
                self.opts["n"] = 2

    def get_output_dtype(self):
        return DType.Float64

    def __copy__(self):
        v = FftRealInverse(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class Fft2TransformManipulation(FftNonFinitePolicyMixin, ExecTransformManipulation):
    fft_min_ndim = 2

    def __init__(self, array_variable_manager, name):
        super().__init__(array_variable_manager, name=name, accept_dtypes=FFT_INPUT_DTYPES)
        self.support_octave = False

    def on_variable_chosen(self):
        self.opts = {}
        ndim = len(self.chosen_variable.shapes)
        if ndim > 2 and random.random() < 0.6:
            self.opts["axes"] = tuple(random.sample(range(ndim), 2))
        if random.random() < 0.5:
            self.opts["norm"] = random.choice(FFT_NORMS)
        if random.random() < 0.35:
            self.opts["s"] = tuple(random.randint(1, 8) for _ in range(2))

    def get_opt_str(self):
        return _format_opts(self.opts)

    def get_output_dtype(self):
        return DType.Complex

    def set_out_dtype(self):
        self.out_dtype = self.get_output_dtype()

    def get_code_octave(self):
        raise NotImplementedError("FFT extension only supports NumPy")


class Fft2Forward(Fft2TransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.fft2")

    def __copy__(self):
        v = Fft2Forward(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class Fft2Inverse(Fft2TransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.ifft2")

    def __copy__(self):
        v = Fft2Inverse(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class Fft2RealForward(Fft2TransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.rfft2")

    def __copy__(self):
        v = Fft2RealForward(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class Fft2RealInverse(Fft2TransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.irfft2")

    def on_variable_chosen(self):
        super().on_variable_chosen()
        shapes = self.chosen_variable.shapes
        if len(shapes) < 2:
            return
        if "s" not in self.opts:
            axes = self.opts.get("axes", (-2, -1))
            if shapes[axes[-1]] < 2:
                self.opts["s"] = tuple([shapes[a] for a in axes[:-1]] + [2])

    def get_output_dtype(self):
        return DType.Float64

    def __copy__(self):
        v = Fft2RealInverse(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftNTransformManipulation(FftNonFinitePolicyMixin, ExecTransformManipulation):
    fft_min_ndim = 2

    def __init__(self, array_variable_manager, name):
        super().__init__(array_variable_manager, name=name, accept_dtypes=FFT_INPUT_DTYPES)
        self.support_octave = False

    def on_variable_chosen(self):
        self.opts = {}
        ndim = len(self.chosen_variable.shapes)
        axes = None
        if ndim >= 1 and random.random() < 0.6:
            k = random.randint(1, ndim)
            axes = tuple(random.sample(range(ndim), k))
            self.opts["axes"] = axes
        if random.random() < 0.5:
            self.opts["norm"] = random.choice(FFT_NORMS)
        if ndim >= 1 and random.random() < 0.35:
            if axes is None:
                axes = tuple(range(ndim))
                self.opts["axes"] = axes
            self.opts["s"] = tuple(random.randint(1, 8) for _ in range(len(axes)))

    def get_opt_str(self):
        return _format_opts(self.opts)

    def get_output_dtype(self):
        return DType.Complex

    def set_out_dtype(self):
        self.out_dtype = self.get_output_dtype()

    def get_code_octave(self):
        raise NotImplementedError("FFT extension only supports NumPy")


class FftNForward(FftNTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.fftn")

    def __copy__(self):
        v = FftNForward(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftNInverse(FftNTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.ifftn")

    def __copy__(self):
        v = FftNInverse(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftNRealForward(FftNTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.rfftn")

    def __copy__(self):
        v = FftNRealForward(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftNRealInverse(FftNTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.irfftn")

    def on_variable_chosen(self):
        super().on_variable_chosen()
        shapes = self.chosen_variable.shapes
        if not shapes:
            return
        if "s" not in self.opts:
            axes = self.opts.get("axes")
            if axes is None:
                axes = tuple(range(len(shapes)))
            if shapes[axes[-1]] < 2:
                if "axes" not in self.opts:
                    self.opts["axes"] = axes
                self.opts["s"] = tuple([shapes[a] for a in axes[:-1]] + [2])

    def get_output_dtype(self):
        return DType.Float64

    def __copy__(self):
        v = FftNRealInverse(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftShiftTransformManipulation(FftNonFinitePolicyMixin, ExecTransformManipulation):
    fft_min_ndim = 1

    def __init__(self, array_variable_manager, name):
        super().__init__(array_variable_manager, name=name, accept_dtypes=FFT_SHIFT_DTYPES)
        self.support_octave = False

    def on_variable_chosen(self):
        self.opts = {}
        ndim = len(self.chosen_variable.shapes)
        if ndim >= 1 and random.random() < 0.5:
            k = random.randint(1, ndim)
            self.opts["axes"] = tuple(random.sample(range(ndim), k))

    def get_opt_str(self):
        return _format_opts(self.opts)

    def get_code_octave(self):
        raise NotImplementedError("FFT extension only supports NumPy")


class FftShift(FftShiftTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.fftshift")

    def __copy__(self):
        v = FftShift(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftInverseShift(FftShiftTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "fft.ifftshift")

    def __copy__(self):
        v = FftInverseShift(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class FftFreq(CreateArrayBase):
    def __init__(self):
        self.n = random.randint(1, 16)
        self.d = random.choice([0.1, 0.5, 1.0, 2.0])
        super().__init__(DType.Float64, self.n)

    def get_create_array_code(self, lib_name):
        return f"{lib_name}.fft.fftfreq({self.n}, d={self.d!r})  # ({get_shapes_str(self.shapes)})"

    def get_create_array_code_octave(self, need_comment=True):
        raise NotImplementedError("FFT extension only supports NumPy")

    def __copy__(self):
        v = FftFreq()
        v.n = self.n
        v.d = self.d
        v.dtype = self.dtype
        v.shapes = tuple(self.shapes)
        return v


class FftRealFreq(FftFreq):
    def __init__(self):
        super().__init__()
        self.shapes = (self.n // 2 + 1,)

    def get_create_array_code(self, lib_name):
        return f"{lib_name}.fft.rfftfreq({self.n}, d={self.d!r})  # ({get_shapes_str(self.shapes)})"

    def __copy__(self):
        v = FftRealFreq()
        v.n = self.n
        v.d = self.d
        v.dtype = self.dtype
        v.shapes = tuple(self.shapes)
        return v
