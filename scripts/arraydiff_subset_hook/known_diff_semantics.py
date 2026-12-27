"""In-memory trigger-aware sampling rules for the known-difference benchmark.

The three target APIs have already-confirmed version differences between
NumPy 2.2.2 and 1.26.4, but each requires a specific input shape/dtype:

* np.diagflat: NumPy scalar (not a 0-D ndarray) input.
* np.delete: NumPy scalar (not a 0-D ndarray) input.
* np.trunc: integer input with an integer ``out=`` array.

This module only changes handler sampling; it never changes the official
artifact files. Enable it with ARRAYDIFF_KNOWN_DIFF_SEMANTICS=1.
"""
from __future__ import annotations

from chromosome import manipulation_array as ma
from chromosome.basic import ArrayType, CreateArrayBase, is_int_dtype
from utils.properties import Properties

_INSTALLED = False


def _is_trigger_scalar(var) -> bool:
    if var is None or len(getattr(var, "shapes", ()) or ()) != 0:
        return False
    creation = getattr(var, "creation", None)
    creator = getattr(creation, "o", None)
    # 0-D ndarrays created by np.array(...) / np.zeros(()) do not trigger.
    return not isinstance(creator, CreateArrayBase)


def _reselect(handler, chosen) -> None:
    handler.chosen_variable = chosen
    handler.chosen_variable_index = handler.array_variable_manager.variables.index(chosen)


def _is_trigger_diagflat(handler) -> bool:
    return _is_trigger_scalar(handler.chosen_variable)


def _is_trigger_delete(handler) -> bool:
    return (
        _is_trigger_scalar(handler.chosen_variable)
        and list(getattr(handler, "params", [])) == [0]
        and handler.opts.get("axis") is None
    )


def _is_trigger_trunc(handler) -> bool:
    return (
        handler.chosen_variable is not None
        and is_int_dtype(handler.chosen_variable.dtype)
        and getattr(handler, "out", None) is not None
        and getattr(handler, "out_dtype", None) == handler.chosen_variable.dtype
    )


def _install_diagflat() -> None:
    original = ma.DiagFlat.inner_handle

    def inner_handle(self):
        original(self)
        if not Properties.SEMANTIC_CHECK or not self.is_satisfied():
            return
        if self.chosen_variable is None or _is_trigger_diagflat(self):
            return
        avs = ma.get_known_shape_variables_from_sorted(self.array_variable_manager.size_variables)
        avs = ma.get_variables_from_sorted_b_open(
            avs, Properties.DIAG_FLAT_SIZE, ma.size_variable_key
        )
        candidates = [v for v in avs if _is_trigger_scalar(v)]
        if not candidates:
            return
        _reselect(self, ma.random.choice(candidates))

    inner_handle._arraydiff_known_diff_patch = True
    ma.DiagFlat.inner_handle = inner_handle


def _install_delete() -> None:
    original = ma.Delete.inner_handle

    def inner_handle(self):
        original(self)
        if not Properties.SEMANTIC_CHECK or not self.is_satisfied():
            return
        if self.chosen_variable is None or _is_trigger_delete(self):
            return
        matched = self.get_matched_variables()
        matched = [v for v in matched if v.dtype in self.accept_dtypes]
        candidates = [v for v in matched if _is_trigger_scalar(v)]
        if not candidates:
            return
        chosen = ma.random.choice(candidates)
        _reselect(self, chosen)
        self.opts.pop("axis", None)
        self.on_variable_chosen()
        self.out_shapes = self.get_out_shapes()
        self.set_out_dtype()

    inner_handle._arraydiff_known_diff_patch = True
    ma.Delete.inner_handle = inner_handle


def _install_trunc() -> None:
    original = ma.Trunc.inner_handle

    def inner_handle(self):
        original(self)
        if not Properties.SEMANTIC_CHECK or not self.is_satisfied():
            return
        if self.chosen_variable is None or _is_trigger_trunc(self):
            return
        candidates = [
            v
            for v in self.semantic_filters_from_all_vars()
            if is_int_dtype(v.dtype)
        ]
        if not candidates:
            return
        if not is_int_dtype(self.chosen_variable.dtype):
            chosen = ma.random.choice(candidates)
            _reselect(self, chosen)
        self.out_shapes = list(self.chosen_variable.shapes)
        self.out_dtype = self.get_out_dtype()
        self.out = ArrayType(self.out_dtype, *self.out_shapes)

    inner_handle._arraydiff_known_diff_patch = True
    ma.Trunc.inner_handle = inner_handle


def install() -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    _install_diagflat()
    _install_delete()
    _install_trunc()
    _INSTALLED = True
