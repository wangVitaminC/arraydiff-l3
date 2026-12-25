"""Spec-driven requirement semantics for ArrayDiff handler sampling.

The official fuzzer does not read RQ1 requirement YAML at runtime.  This module
uses the frozen pilot spec only when ARRAYDIFF_REQUIREMENT_SEMANTICS=1 is set,
and patches selected handler methods in memory.  The official artifact files
are never modified.
"""
from __future__ import annotations

import copy
import json
import os
import random
import sys

# (handler class, requirement name, requirement type) -> sampling policy.
# Only requirements with a concrete NumPy handler parameter are mapped.
RULES = {
    ("Sum", "dim", "dynamic_range"): "summary_axis",
    ("Mean", "dim", "dynamic_range"): "summary_axis",
    ("All", "dim", "dynamic_range"): "summary_axis",
    ("Max", "dim", "dynamic_range"): "summary_axis",
    ("Sort", "dim", "dynamic_range"): "sort_axis",
    ("Convolve", "shape", "static_range"): "conv_mode",
    ("Diff", "dim", "dynamic_range"): "diff_axis",
    ("Diff", "k", "dynamic_range"): "diff_n",
    ("Diag", "k", "dynamic_range"): "diag_k",
    # Creation handlers already emit dtype and restrict it to numeric classes.
    ("Zeros", "class", "static_range"): "dtype_static",
    ("Ones", "class", "static_range"): "dtype_static",
    ("Eye", "class", "static_range"): "dtype_static",
}

_APPLIED = {}


def _active_policies(spec):
    active = {}
    for entry in spec.get("apis", []):
        reqs = [
            (str(req.get("name")), str(req.get("type")))
            for req in entry.get("requirements", []) or []
            if req.get("type") in {"dynamic_range", "static_range"}
        ]
        for cls_name in entry.get("handler_classes", []) or []:
            for req_name, req_type in reqs:
                policy = RULES.get((str(cls_name), req_name, req_type))
                if policy:
                    active.setdefault(str(cls_name), set()).add(policy)
    return active


def _patch_summary(cls):
    if getattr(cls, "_arraydiff_req_patched", False):
        return
    original = cls.inner_handle

    def inner_handle(self):
        original(self)
        from utils.properties import Properties
        import chromosome.basic as basic

        if not Properties.SEMANTIC_CHECK or not self.satisfied:
            return
        if self.chosen_variable is None or not getattr(self, "support_axis", False):
            return
        shapes = list(self.chosen_variable.shapes)
        if len(shapes) == 0:
            return
        self.axis = random.choice(list(range(len(shapes))))
        if self.keep_dims:
            out_shapes = copy.deepcopy(shapes)
            out_shapes[self.axis] = 1
        else:
            out_shapes = shapes[: self.axis] + shapes[self.axis + 1 :]
        self.out_shapes = out_shapes
        if self.out is not None:
            self.out = basic.ArrayType(self.get_out_dtype(), *out_shapes)

    inner_handle.__name__ = "inner_handle"
    cls.inner_handle = inner_handle
    cls._arraydiff_req_patched = True


def _patch_sort(cls):
    if getattr(cls, "_arraydiff_req_patched", False):
        return
    original = cls.on_variable_chosen

    def on_variable_chosen(self):
        original(self)
        from utils.properties import Properties

        if not Properties.SEMANTIC_CHECK or self.chosen_variable is None:
            return
        shapes = list(self.chosen_variable.shapes)
        if not shapes:
            return
        self.opts["axis"] = random.choice(list(range(len(shapes))))

    on_variable_chosen.__name__ = "on_variable_chosen"
    cls.on_variable_chosen = on_variable_chosen
    cls._arraydiff_req_patched = True


def _patch_convolve(cls):
    if getattr(cls, "_arraydiff_req_patched", False):
        return
    original = cls.on_variable_chosen

    def on_variable_chosen(self):
        original(self)
        from utils.properties import Properties

        if not Properties.SEMANTIC_CHECK or self.chosen_variable is None:
            return
        self.opts["mode"] = random.choice(['"full"', '"valid"', '"same"'])

    on_variable_chosen.__name__ = "on_variable_chosen"
    cls.on_variable_chosen = on_variable_chosen
    cls._arraydiff_req_patched = True


def _patch_diff(cls, policies):
    if getattr(cls, "_arraydiff_req_patched", False):
        return
    original = cls.on_variable_chosen
    force_axis = "diff_axis" in policies
    force_n = "diff_n" in policies

    def on_variable_chosen(self):
        original(self)
        from utils.properties import Properties

        if not Properties.SEMANTIC_CHECK or self.chosen_variable is None:
            return
        shapes = list(self.chosen_variable.shapes)
        if not shapes:
            return
        if force_axis:
            self.opts["axis"] = random.choice(list(range(len(shapes))))
        if force_n:
            real_axis = self.get_real_axis(self.opts.get("axis"))
            limit = max(1, shapes[real_axis] * 2)
            self.opts["n"] = random.choice(list(range(0, limit)))

    on_variable_chosen.__name__ = "on_variable_chosen"
    cls.on_variable_chosen = on_variable_chosen
    cls._arraydiff_req_patched = True


def _patch_diag(cls):
    if getattr(cls, "_arraydiff_req_patched", False):
        return
    original = cls.inner_handle

    def inner_handle(self):
        original(self)
        from utils.properties import Properties

        if not Properties.SEMANTIC_CHECK or not self.satisfied:
            return
        if self.chosen_variable is None:
            return
        shapes = list(self.chosen_variable.shapes)
        if not shapes:
            return
        max_value = max(shapes)
        self.k = random.choice(list(range(-max_value, max_value + 1)))

    inner_handle.__name__ = "inner_handle"
    cls.inner_handle = inner_handle
    cls._arraydiff_req_patched = True


def install_from_path(spec_path):
    """Load spec and install in-memory handler patches for active requirements."""
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)
    active = _active_policies(spec)
    if not active:
        print(
            f"[arraydiff-hook] requirement semantics loaded from {spec_path} but no mapped active requirements",
            file=sys.stderr,
            flush=True,
        )
        return {}

    import chromosome.manipulation_array as ma

    for cls_name, policies in sorted(active.items()):
        if policies <= {"dtype_static"}:
            # Creation handlers need no patch: they already emit numeric dtype.
            continue
        cls = getattr(ma, cls_name, None)
        if cls is None:
            print(
                f"[arraydiff-hook] WARN requirement semantics: handler class {cls_name} not found",
                file=sys.stderr,
                flush=True,
            )
            continue
        if "summary_axis" in policies:
            _patch_summary(cls)
        if "sort_axis" in policies:
            _patch_sort(cls)
        if "conv_mode" in policies:
            _patch_convolve(cls)
        if "diff_axis" in policies or "diff_n" in policies:
            _patch_diff(cls, policies)
        if "diag_k" in policies:
            _patch_diag(cls)
        # dtype_static requires no patch: creation handlers already emit dtype.

    _APPLIED.clear()
    _APPLIED["spec_path"] = spec_path
    _APPLIED["policies"] = {k: sorted(v) for k, v in sorted(active.items())}
    summary = ", ".join(
        f"{cls}:{'+'.join(sorted(policies))}" for cls, policies in sorted(active.items())
    )
    print(
        f"[arraydiff-hook] requirement semantics active from {spec_path}: {summary}",
        file=sys.stderr,
        flush=True,
    )
    return _APPLIED["policies"]


def install_from_env():
    raw = os.environ.get("ARRAYDIFF_REQUIREMENT_SEMANTICS", "").strip()
    if raw != "1":
        return None
    spec_path = os.environ.get("ARRAYDIFF_LLM_SPEC_PATH", "").strip()
    if not spec_path:
        raise RuntimeError(
            "ARRAYDIFF_REQUIREMENT_SEMANTICS=1 requires ARRAYDIFF_LLM_SPEC_PATH"
        )
    return install_from_path(spec_path)
