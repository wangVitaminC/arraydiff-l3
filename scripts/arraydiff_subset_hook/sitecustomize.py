import os
import sys

_SEED_RAW = os.environ.get("ARRAYDIFF_SEED", "").strip()
if _SEED_RAW:
    import random
    _SEED = int(_SEED_RAW)
    random.seed(_SEED)
    print(f"[arraydiff-hook] random seed set: {_SEED}", file=sys.stderr, flush=True)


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


def _handler_names(handler_factory):
    code = getattr(handler_factory, "__code__", None)
    if code is None:
        return set()
    return set(code.co_names) | set(code.co_freevars)


def _llm_spec_classes():
    raw = os.environ.get("ARRAYDIFF_LLM_SPEC_PATH", "").strip()
    if not raw:
        return None, raw
    try:
        import json

        with open(raw, "r", encoding="utf-8") as f:
            spec = json.load(f)
        classes = set()
        for entry in spec.get("apis", []):
            for name in entry.get("handler_classes", []) or []:
                classes.add(str(name))
        print(
            f"[arraydiff-hook] LLM spec loaded: {raw} ({len(classes)} handler classes)",
            file=sys.stderr,
            flush=True,
        )
        return classes, raw
    except Exception as exc:
        print(
            f"[arraydiff-hook] ERROR loading LLM spec {raw}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        return set(), raw


def _install_hooks():
    tokens = _subset_tokens()
    spec_classes, spec_path = _llm_spec_classes()
    enable_fft = os.environ.get("ARRAYDIFF_ENABLE_FFT", "").strip() == "1"
    fix_compare = os.environ.get("ARRAYDIFF_COMPARE_FIX", "").strip() == "1"
    req_semantics = os.environ.get("ARRAYDIFF_REQUIREMENT_SEMANTICS", "").strip() == "1"
    if tokens is None and not enable_fft and not fix_compare and not spec_path and not req_semantics:
        return

    cwd = os.getcwd()
    if cwd not in sys.path and os.path.isdir(os.path.join(cwd, "chromosome")):
        sys.path.insert(0, cwd)

    try:
        import chromosome.base as base
    except ImportError:
        return

    if req_semantics:
        try:
            import requirement_semantics

            requirement_semantics.install_from_env()
        except Exception as exc:
            print(
                f"[arraydiff-hook] ERROR installing requirement semantics: {exc}",
                file=sys.stderr,
                flush=True,
            )
            raise

    if fix_compare:
        import array_compare
        import chromosome.runner as runner

        runner.np = array_compare.NumpyProxy(runner.np)
        print("[arraydiff-hook] non-finite array comparison fix enabled", file=sys.stderr, flush=True)

    FftForward = FftInverse = FftRealForward = FftRealInverse = None
    Fft2Forward = Fft2Inverse = Fft2RealForward = Fft2RealInverse = None
    FftNForward = FftNInverse = FftNRealForward = FftNRealInverse = None
    FftShift = FftInverseShift = FftFreq = FftRealFreq = None
    if enable_fft:
        try:
            import fft_handlers
        except ImportError:
            return
        FftForward = fft_handlers.FftForward
        FftInverse = fft_handlers.FftInverse
        FftRealForward = fft_handlers.FftRealForward
        FftRealInverse = fft_handlers.FftRealInverse
        Fft2Forward = fft_handlers.Fft2Forward
        Fft2Inverse = fft_handlers.Fft2Inverse
        Fft2RealForward = fft_handlers.Fft2RealForward
        Fft2RealInverse = fft_handlers.Fft2RealInverse
        FftNForward = fft_handlers.FftNForward
        FftNInverse = fft_handlers.FftNInverse
        FftNRealForward = fft_handlers.FftNRealForward
        FftNRealInverse = fft_handlers.FftNRealInverse
        FftShift = fft_handlers.FftShift
        FftInverseShift = fft_handlers.FftInverseShift
        FftFreq = fft_handlers.FftFreq
        FftRealFreq = fft_handlers.FftRealFreq

    original = base.AddHandlers

    def hook(dtype, shapes, avm, return_lambda=False):
        handlers = list(original(dtype, shapes, avm, True))
        if enable_fft:
            handlers.extend([
                lambda: FftForward(avm),
                lambda: FftInverse(avm),
                lambda: FftRealForward(avm),
                lambda: FftRealInverse(avm),
                lambda: Fft2Forward(avm),
                lambda: Fft2Inverse(avm),
                lambda: Fft2RealForward(avm),
                lambda: Fft2RealInverse(avm),
                lambda: FftNForward(avm),
                lambda: FftNInverse(avm),
                lambda: FftNRealForward(avm),
                lambda: FftNRealInverse(avm),
                lambda: FftShift(avm),
                lambda: FftInverseShift(avm),
                lambda: FftFreq(),
                lambda: FftRealFreq(),
            ])
        if spec_classes is not None:
            matched = []
            for handler_factory in handlers:
                names = _handler_names(handler_factory)
                is_create = bool(names & _CREATE_HANDLERS)
                is_target = bool(names & spec_classes)
                if is_create or is_target:
                    matched.append(handler_factory)
            handlers = matched
        if tokens is not None:
            matched = []
            for handler_factory in handlers:
                names = _handler_names(handler_factory)
                is_create = bool(names & _CREATE_HANDLERS)
                is_target = any(
                    name == token or name.startswith(token)
                    for name in names
                    for token in tokens
                )
                if is_create or is_target:
                    matched.append(handler_factory)
            handlers = matched
        if return_lambda:
            return handlers
        return [factory() for factory in handlers]

    base.AddHandlers = hook
    if enable_fft:
        print("[arraydiff-hook] FFT extension enabled (16 handlers)", file=sys.stderr, flush=True)
    if spec_classes is not None:
        print(
            f"[arraydiff-hook] LLM spec exact handler filter active: {sorted(spec_classes)}",
            file=sys.stderr,
            flush=True,
        )
    if tokens is not None:
        print(f"[arraydiff-hook] API subset active: {tokens}", file=sys.stderr, flush=True)


_install_hooks()
