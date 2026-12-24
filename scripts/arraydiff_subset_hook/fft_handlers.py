import random

from chromosome.basic import DType, get_size_of_array_variable
from chromosome.manipulation_array import ExecTransformManipulation


FFT_MAX_INPUT_SIZE = 128


class FftTransformManipulation(ExecTransformManipulation):
    def __init__(self, array_variable_manager, name):
        super().__init__(array_variable_manager, name=name)
        self.support_octave = False

    def semantic_filter(self, vs):
        return [
            v for v in vs
            if len(v.shapes) >= 1
            and 0 < get_size_of_array_variable(v) <= FFT_MAX_INPUT_SIZE
        ]

    def on_variable_chosen(self):
        self.opts = {}
        ndim = len(self.chosen_variable.shapes)
        if random.random() < 0.5:
            self.opts["axis"] = random.choice(list(range(-ndim, ndim)))
        if random.random() < 0.5:
            self.opts["norm"] = random.choice(["backward", "ortho", "forward"])
        if random.random() < 0.35:
            self.opts["n"] = random.randint(1, 8)

    def get_opt_str(self):
        parts = [f"{k}={v!r}" for k, v in self.opts.items() if v is not None]
        if not parts:
            return ""
        return ", " + ", ".join(parts)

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
        if "n" not in self.opts:
            axis = self.opts.get("axis", -1)
            if self.chosen_variable.shapes[axis] < 2:
                self.opts["n"] = 2

    def get_output_dtype(self):
        return DType.Float64

    def __copy__(self):
        v = FftRealInverse(self.array_variable_manager.__copy__())
        return self.copy_after(v)
