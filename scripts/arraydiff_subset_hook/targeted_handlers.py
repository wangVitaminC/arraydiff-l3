import random

import numpy as np

from chromosome.basic import (
    DType,
    get_known_shape_variables_from_sorted,
    get_size_of_array_variable,
)
from chromosome.create_array import (
    Arange,
    AtLeast1D,
    AtLeast2D,
    AtLeast3D,
    CreateArray,
    Eye,
    Full,
    Identity,
    Linspace,
    Ones,
    Tri,
    Zeros,
)
from chromosome.manipulation_array import (
    BinCount,
    ExecTransformManipulation,
    RowStack,
    SinC,
    SwapAxes,
    TransformManipulation,
    TwoVariablesTransformManipulationWithDtypeSuperiority,
    TwoVariablesTransformManipulationWithDtypeSuperiorityAndBroadcast,
)
from utils.properties import Properties


TARGETED_MAX_INPUT_SIZE = 64


def _known_nonempty_variables(vs):
    vs = get_known_shape_variables_from_sorted(vs)
    return [
        v
        for v in vs
        if 0 not in v.shapes
        and 0 < get_size_of_array_variable(v) <= TARGETED_MAX_INPUT_SIZE
    ]


def _literal_nonnegative(value):
    if callable(value):
        try:
            value = value("np")
        except Exception:
            return False
    try:
        return int(value) >= 0
    except (TypeError, ValueError):
        try:
            return float(value) >= 0
        except (TypeError, ValueError):
            return False


def _scalar_tree_nonnegative(value):
    if isinstance(value, (list, tuple)):
        return all(_scalar_tree_nonnegative(item) for item in value)
    return _literal_nonnegative(value)


def _is_known_nonnegative_creator(creator, depth=0):
    if creator is None or depth > 8:
        return False
    if isinstance(creator, (Ones, Zeros, Identity, Eye, Tri, Arange)):
        return True
    if isinstance(creator, Full):
        return _literal_nonnegative(creator.options.get("fill_value"))
    if isinstance(creator, CreateArray):
        value = creator.item if creator.zero_dim else creator.items
        return _scalar_tree_nonnegative(value)
    if isinstance(creator, Linspace):
        return creator.start >= 0 and creator.stop >= 0
    if isinstance(creator, (AtLeast1D, AtLeast2D, AtLeast3D)):
        arrays = getattr(creator, "arrays", [])
        return bool(arrays) and all(
            a.dtype != DType.Int64
            or _is_known_nonnegative_creator(a, depth + 1)
            for a in arrays
        )
    if isinstance(creator, T11BinCount):
        weights = getattr(creator, "opts", {}).get("weights")
        return weights is None
    if isinstance(creator, T11Histogram):
        return creator.component == 0
    if isinstance(creator, T11RowStack):
        variables = getattr(creator, "chosen_variables", None) or []
        return bool(variables) and all(
            _is_known_nonnegative_variable(v, depth + 1) for v in variables
        )
    if isinstance(creator, (T11SwapAxes, T11Split)):
        variable = getattr(creator, "chosen_variable", None)
        return variable is not None and _is_known_nonnegative_variable(
            variable, depth + 1
        )
    if isinstance(creator, T11TensorDot):
        left = getattr(creator, "chosen_variable", None)
        right = getattr(creator, "chosen_variable2", None)
        return (
            left is not None
            and right is not None
            and _is_known_nonnegative_variable(left, depth + 1)
            and _is_known_nonnegative_variable(right, depth + 1)
        )
    return False


def _is_known_nonnegative_variable(variable, depth=0):
    creation = getattr(variable, "creation", None)
    creator = getattr(creation, "o", None)
    return _is_known_nonnegative_creator(creator, depth)


class T11BinCount(BinCount):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager)

    def semantic_filter(self, vs):
        return [
            v
            for v in super().semantic_filter(vs)
            if _is_known_nonnegative_variable(v)
        ]

    def chosen_input_valid(self):
        return (
            self.chosen_variable is not None
            and _is_known_nonnegative_variable(self.chosen_variable)
        )

    def __copy__(self):
        v = T11BinCount(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class T11CorrCoef(ExecTransformManipulation):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "corrcoef")
        self.support_octave = False

    def semantic_filter(self, vs):
        return [
            v
            for v in _known_nonempty_variables(vs)
            if len(v.shapes) in (1, 2) and all(dim >= 2 for dim in v.shapes)
        ]

    def get_out_shapes(self):
        if not Properties.SEMANTIC_CHECK:
            return list(self.chosen_variable.shapes)
        shapes = list(self.chosen_variable.shapes)
        if len(shapes) == 1:
            return []
        return [shapes[0], shapes[0]]

    def set_out_dtype(self):
        self.out_dtype = DType.Float64

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11CorrCoef(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class T11Divide(TwoVariablesTransformManipulationWithDtypeSuperiorityAndBroadcast):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager, "divide", forbid_too_large=False)
        self.support_octave = False

    def choose_variables_semantic(self, vs):
        vs = _known_nonempty_variables(vs)
        if len(vs) == 0:
            return True, False
        return super().choose_variables_semantic(vs)

    def set_out_dtype(self):
        self.out_dtype = DType.Float64

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11Divide(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class T11Histogram(ExecTransformManipulation):
    def __init__(self, array_variable_manager):
        self.component = 0
        self.bin_count = 3
        super().__init__(array_variable_manager, "histogram")
        self.support_octave = False

    def semantic_filter(self, vs):
        return _known_nonempty_variables(vs)

    def on_variable_chosen(self):
        self.component = random.choice([0, 1])
        self.bin_count = random.randint(1, 5)
        self.opts = {"bins": self.bin_count}

    def get_code(self, lib_name, vn=None, use_numpy_function_name=False):
        code = super().get_code(
            lib_name, vn=vn, use_numpy_function_name=use_numpy_function_name
        )
        return f"{code}[{self.component}]"

    def get_out_shapes(self):
        if not Properties.SEMANTIC_CHECK:
            return list(self.chosen_variable.shapes)
        return [self.bin_count + (1 if self.component == 1 else 0)]

    def set_out_dtype(self):
        self.out_dtype = DType.Int64 if self.component == 0 else DType.Float64

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11Histogram(self.array_variable_manager.__copy__())
        v = self.copy_after(v)
        v.component = self.component
        v.bin_count = self.bin_count
        return v


class T11RowStack(RowStack):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager)
        self.func_name = "row_stack"
        self.numpy_func_name = "row_stack"

    def get_out_shapes(self):
        if not Properties.SEMANTIC_CHECK or not self.chosen_variables:
            if self.chosen_variable is None:
                return []
            return list(self.chosen_variable.shapes)
        arrays = [
            np.ones(tuple(v.shapes), dtype="float64") for v in self.chosen_variables
        ]
        return list(np.vstack(arrays).shape)

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11RowStack(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class T11SinC(SinC):
    def __init__(self, array_variable_manager, from_copy=False):
        super().__init__(array_variable_manager, from_copy=from_copy)

    def inner_handle(self):
        # NumPy's sinc does not accept an out parameter.
        self.support_out = False
        super().inner_handle()

    def __copy__(self):
        v = T11SinC(self.array_variable_manager.__copy__(), from_copy=True)
        return self.copy_after(v)


class T11Split(TransformManipulation):
    def __init__(self, array_variable_manager):
        self.split_sections = 1
        self.component = 0
        self.split_axis = 0
        super().__init__(array_variable_manager, name="split")
        self.support_octave = False

    def semantic_filter(self, vs):
        return [v for v in _known_nonempty_variables(vs) if len(v.shapes) >= 1]

    def on_variable_chosen(self):
        shapes = list(self.chosen_variable.shapes)
        even_axes = [
            index for index, dim in enumerate(shapes) if dim >= 2 and dim % 2 == 0
        ]
        if even_axes:
            self.split_axis = random.choice(even_axes)
            self.split_sections = 2
            self.component = random.choice([0, 1])
        else:
            self.split_axis = random.randrange(len(shapes))
            self.split_sections = 1
            self.component = 0
        self.params = [self.split_sections]
        self.opts = {"axis": self.split_axis}

    def get_code(self, lib_name, vn=None, use_numpy_function_name=False):
        code = super().get_code(
            lib_name, vn=vn, use_numpy_function_name=use_numpy_function_name
        )
        return f"{code}[{self.component}]"

    def get_out_shapes(self):
        if not Properties.SEMANTIC_CHECK:
            return list(self.chosen_variable.shapes)
        shapes = list(self.chosen_variable.shapes)
        if self.split_sections > 1:
            shapes[self.split_axis] //= self.split_sections
        return shapes

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11Split(self.array_variable_manager.__copy__())
        v = self.copy_after(v)
        v.split_sections = self.split_sections
        v.component = self.component
        v.split_axis = self.split_axis
        return v


class T11SwapAxes(SwapAxes):
    def __init__(self, array_variable_manager):
        super().__init__(array_variable_manager)

    def __copy__(self):
        v = T11SwapAxes(self.array_variable_manager.__copy__())
        return self.copy_after(v)


class T11TensorDot(TwoVariablesTransformManipulationWithDtypeSuperiority):
    def __init__(self, array_variable_manager):
        self.axes_mode = 0
        super().__init__(array_variable_manager, "tensordot", forbid_too_large=False)
        self.support_octave = False

    def choose_variables_semantic(self, vs):
        vs = [
            v
            for v in _known_nonempty_variables(vs)
            if len(v.shapes) >= 1
        ]
        if not vs:
            return True, False
        self.axes_mode = random.choice([0, 1])
        v1 = random.choice(vs)
        if self.axes_mode == 0:
            candidates = vs
        else:
            candidates = [v for v in vs if v.shapes[0] == v1.shapes[-1]]
        if not candidates:
            return True, False
        self.chosen_variable = v1
        self.chosen_variable2 = random.choice(candidates)
        self.opts = {"axes": self.axes_mode}
        return True, True

    def get_out_shapes(self):
        if not Properties.SEMANTIC_CHECK:
            return list(self.chosen_variable.shapes)
        shapes1 = list(self.chosen_variable.shapes)
        shapes2 = list(self.chosen_variable2.shapes)
        mode = self.opts.get("axes", self.axes_mode)
        if mode == 0:
            return shapes1 + shapes2
        return shapes1[:-1] + shapes2[1:]

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11TensorDot(self.array_variable_manager.__copy__())
        v = self.copy_after(v)
        v.axes_mode = self.axes_mode
        return v


class T11Eig(TransformManipulation):
    def __init__(self, array_variable_manager):
        self.component = 0
        super().__init__(array_variable_manager, name="linalg.eig")
        self.support_octave = False

    def semantic_filter(self, vs):
        return [
            v
            for v in _known_nonempty_variables(vs)
            if len(v.shapes) == 2 and v.shapes[0] == v.shapes[1]
        ]

    def on_variable_chosen(self):
        self.component = random.choice([0, 1])
        self.params = []
        self.opts = {}

    def get_code(self, lib_name, vn=None, use_numpy_function_name=False):
        code = super().get_code(
            lib_name, vn=vn, use_numpy_function_name=use_numpy_function_name
        )
        return f"{code}[{self.component}]"

    def get_out_shapes(self):
        if not Properties.SEMANTIC_CHECK:
            return list(self.chosen_variable.shapes)
        n = self.chosen_variable.shapes[-1]
        if self.component == 0:
            return [n]
        return [n, n]

    def set_out_dtype(self):
        self.out_dtype = DType.Complex

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11Eig(self.array_variable_manager.__copy__())
        v = self.copy_after(v)
        v.component = self.component
        return v


class T11Svd(TransformManipulation):
    def __init__(self, array_variable_manager):
        self.compute_uv = True
        self.full_matrices = True
        self.component = 1
        super().__init__(array_variable_manager, name="linalg.svd")
        self.support_octave = False

    def semantic_filter(self, vs):
        return [v for v in _known_nonempty_variables(vs) if len(v.shapes) == 2]

    def on_variable_chosen(self):
        self.compute_uv = random.choice([True, False])
        self.full_matrices = random.choice([True, False])
        self.component = random.choice([0, 1, 2]) if self.compute_uv else None
        self.opts = {"compute_uv": self.compute_uv}
        if self.compute_uv:
            self.opts["full_matrices"] = self.full_matrices

    def get_code(self, lib_name, vn=None, use_numpy_function_name=False):
        code = super().get_code(
            lib_name, vn=vn, use_numpy_function_name=use_numpy_function_name
        )
        if self.compute_uv:
            return f"{code}[{self.component}]"
        return code

    def get_out_shapes(self):
        if not Properties.SEMANTIC_CHECK:
            return list(self.chosen_variable.shapes)
        rows, cols = self.chosen_variable.shapes
        k = min(rows, cols)
        if not self.compute_uv or self.component == 1:
            return [k]
        if self.component == 0:
            return [rows, rows] if self.full_matrices else [rows, k]
        return [cols, cols] if self.full_matrices else [k, cols]

    def set_out_dtype(self):
        self.out_dtype = DType.Float64

    def get_code_octave(self):
        raise NotImplementedError("targeted extension only supports NumPy")

    def __copy__(self):
        v = T11Svd(self.array_variable_manager.__copy__())
        v = self.copy_after(v)
        v.compute_uv = self.compute_uv
        v.full_matrices = self.full_matrices
        v.component = self.component
        return v
