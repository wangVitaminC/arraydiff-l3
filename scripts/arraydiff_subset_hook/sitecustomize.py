import os
import sys


_CREATE_HANDLERS = {
    "CreateArray",
    "Ones",
    "Zeros",
    "Full",
    "Identity",
    "Eye",
    "Tri",
    "Arange",
    "Linspace",
    "Logspace",
    "AtLeast1D",
    "AtLeast2D",
    "AtLeast3D",
}


def _subset_tokens():
    raw = os.environ.get("ARRAYDIFF_API_SUBSET", "").strip()
    if not raw:
        return None
    return [token.strip() for token in raw.split(",") if token.strip()]


def _install_subset_filter():
    tokens = _subset_tokens()
    if tokens is None:
        return

    cwd = os.getcwd()
    if cwd not in sys.path and os.path.isdir(os.path.join(cwd, "chromosome")):
        sys.path.insert(0, cwd)

    import chromosome.base as base

    original = base.AddHandlers

    def filtered(dtype, shapes, avm, return_lambda=False):
        handlers = original(dtype, shapes, avm, True)
        matched = []
        for handler_factory in handlers:
            code = getattr(handler_factory, "__code__", None)
            names = set(code.co_names) if code is not None else set()
            is_create = bool(names & _CREATE_HANDLERS)
            is_target = any(
                name == token or name.startswith(token)
                for name in names
                for token in tokens
            )
            if is_create or is_target:
                matched.append(handler_factory)
        if return_lambda:
            return matched
        return [factory() for factory in matched]

    base.AddHandlers = filtered
    print(f"[arraydiff-subset-hook] API subset active: {tokens}", flush=True)


_install_subset_filter()
