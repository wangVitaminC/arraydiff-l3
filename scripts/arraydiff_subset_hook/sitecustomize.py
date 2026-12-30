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


def _fixed_round_limit():
    raw = os.environ.get("ARRAYDIFF_MAX_ROUNDS", "").strip()
    if not raw:
        return None
    try:
        limit = int(raw)
    except ValueError as exc:
        raise ValueError(f"ARRAYDIFF_MAX_ROUNDS must be a positive integer, got {raw!r}") from exc
    if limit <= 0:
        raise ValueError(f"ARRAYDIFF_MAX_ROUNDS must be a positive integer, got {raw!r}")
    return limit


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


def _bench_trace_path():
    return os.environ.get("ARRAYDIFF_BENCH_TRACE_PATH", "").strip()


def _install_bench_trace(trace_path):
    import json
    import time

    import ga.base as ga_base
    from chromosome.basic import CreateArrayBase

    original = ga_base.GA.write_one_bug_to_report
    if getattr(original, "_arraydiff_bench_trace", False):
        return

    def write_one_bug_to_report(self, ch, rr, error_info):
        try:
            event = {
                "round": getattr(self, "round", None),
                "test_count": getattr(self, "test_count", None),
                "population_size": len(getattr(self, "population", []) or []),
                "elapsed_s": (
                    round(time.time() - self.begin, 3)
                    if getattr(self, "begin", None) is not None
                    else None
                ),
                "file_name": getattr(rr, "file_name", None),
                "error": str(getattr(rr, "error", None)),
                "locate": getattr(rr, "locate", None),
                "error_info": str(error_info)[:2000],
                "handler_classes": [],
                "bug_expression_class": None,
                "bug_expression_code": None,
                "trigger": {},
            }
            try:
                event["code"] = ch.get_code("np")
            except Exception:
                event["code"] = None
            try:
                for stmt in getattr(getattr(ch, "statements", None), "statements", []) or []:
                    rhs = getattr(stmt, "rhs", None)
                    if rhs is not None:
                        event["handler_classes"].append(type(rhs).__name__)
            except Exception:
                pass
            try:
                be = rr.get_bug_expression(ch)
            except Exception:
                be = None
            if be is not None:
                event["bug_expression_class"] = type(be).__name__
                try:
                    if hasattr(be, "get_create_array_code"):
                        event["bug_expression_code"] = be.get_create_array_code("np")
                    elif hasattr(be, "get_code"):
                        event["bug_expression_code"] = be.get_code("np")
                except Exception:
                    pass
                trig = event["trigger"]
                var = getattr(be, "chosen_variable", None)
                if var is not None:
                    trig["chosen_variable"] = getattr(var, "name", None)
                    dtype = getattr(var, "dtype", None)
                    trig["chosen_dtype"] = getattr(dtype, "name", str(dtype))
                    trig["chosen_shapes"] = list(getattr(var, "shapes", ()) or ())
                    creator = getattr(getattr(var, "creation", None), "o", None)
                    trig["chosen_creation"] = type(creator).__name__ if creator is not None else None
                    trig["chosen_creation_is_create_array"] = isinstance(
                        creator, CreateArrayBase
                    )
                if hasattr(be, "params"):
                    trig["params"] = list(getattr(be, "params", []) or [])
                if hasattr(be, "opts"):
                    trig["axis"] = (getattr(be, "opts", {}) or {}).get("axis")
                if hasattr(be, "k"):
                    trig["k"] = getattr(be, "k", None)
                if hasattr(be, "out"):
                    out = getattr(be, "out", None)
                    trig["out_present"] = out is not None
                    out_dtype = getattr(be, "out_dtype", None)
                    if out_dtype is None and out is not None:
                        out_dtype = getattr(out, "dtype", None)
                    trig["out_dtype"] = (
                        getattr(out_dtype, "name", str(out_dtype))
                        if out_dtype is not None
                        else None
                    )
                    trig["out_shapes"] = list(getattr(be, "out_shapes", []) or [])
            with open(trace_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        except Exception as exc:
            print(
                f"[arraydiff-hook] WARN bench trace failed: {exc}",
                file=sys.stderr,
                flush=True,
            )
        return original(self, ch, rr, error_info)

    write_one_bug_to_report._arraydiff_bench_trace = True
    ga_base.GA.write_one_bug_to_report = write_one_bug_to_report
    print(
        f"[arraydiff-hook] bench candidate trace enabled: {trace_path}",
        file=sys.stderr,
        flush=True,
    )


def _install_fft_static_audit(fft_static_audit):
    import json

    import chromosome.runner as runner_mod

    runner_cls = runner_mod.DifferentPythonRunner
    if getattr(runner_cls.run, "_arraydiff_fft_static_audit", False):
        return

    original_run = runner_cls.run
    original_run_batch = runner_cls.run_batch

    def audit_chromosome(chromosome, lib_names):
        lib = "np" if "np" in lib_names else next(iter(lib_names), "np")
        code = chromosome.statements.get_code(lib)
        return lib, fft_static_audit.audit_generated_code(code)

    def record_violations(runner, lib, file_name, rs, sub_dir, violations):
        event = {
            "lib": lib,
            "file_name": file_name,
            "rs": rs,
            "sub_dir": os.path.relpath(sub_dir, runner.run_dir),
            "violations": violations,
        }
        log_path = os.path.join(runner.run_dir, "fft_static_audit.jsonl")
        try:
            with open(log_path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        except Exception as exc:
            print(
                f"[arraydiff-hook] WARN FFT static audit log failed: {exc}",
                file=sys.stderr,
                flush=True,
            )
        print(
            f"[arraydiff-hook] FFT static audit skipped test {rs}: "
            f"{len(violations)} non-finite FFT input call(s)",
            file=sys.stderr,
            flush=True,
        )

    def skipped_result(runner, sub_dir, file_name, rs):
        result = runner_mod.RunnerResult(sub_dir, file_name, True, None, -1, {}, rs, None)
        result.lib_names = dict(runner.lib_names)
        result.create = None
        result.nan_arrays = []
        return result

    def prepare_and_skip(runner, chromosome, rs, lib, violations):
        base_package, create_line_map, file_name, rs2, sub_dir, sub_dir_a, sub_dir_b, var_name_map = (
            runner.prepare_file_to_execute(chromosome, rs)
        )
        record_violations(runner, lib, file_name, rs2, sub_dir, violations)
        return skipped_result(runner, sub_dir, file_name, rs2)

    def audited_run(self, chromosome, dry_run=False, rs=None):
        if dry_run or not hasattr(chromosome, "statements"):
            return original_run(self, chromosome, dry_run=dry_run, rs=rs)
        try:
            lib, violations = audit_chromosome(chromosome, self.lib_names)
        except Exception as exc:
            print(
                f"[arraydiff-hook] WARN FFT static audit failed: {exc}",
                file=sys.stderr,
                flush=True,
            )
            violations = []
        if not violations:
            return original_run(self, chromosome, dry_run=dry_run, rs=rs)
        return prepare_and_skip(self, chromosome, rs, lib, violations)

    def audited_run_batch(self, chromosomes, rss=None):
        if rss is None:
            rss = [None for _ in chromosomes]
        results = [None for _ in chromosomes]
        to_run = []
        to_run_indices = []
        to_run_rss = []
        for index, (chromosome, rs) in enumerate(zip(chromosomes, rss)):
            try:
                lib, violations = audit_chromosome(chromosome, self.lib_names)
            except Exception as exc:
                print(
                    f"[arraydiff-hook] WARN FFT static audit failed: {exc}",
                    file=sys.stderr,
                    flush=True,
                )
                violations = []
            if violations:
                results[index] = prepare_and_skip(self, chromosome, rs, lib, violations)
            else:
                to_run.append(chromosome)
                to_run_indices.append(index)
                to_run_rss.append(rs)
        if to_run:
            clean_results = original_run_batch(self, to_run, to_run_rss)
            for index, result in zip(to_run_indices, clean_results):
                results[index] = result
        return results

    audited_run._arraydiff_fft_static_audit = True
    audited_run_batch._arraydiff_fft_static_audit = True
    runner_cls.run = audited_run
    runner_cls.run_batch = audited_run_batch


def _install_t11_bincount_postcheck(targeted_handlers):
    import chromosome.base as base

    change_cls = base.ChangeOperator
    if getattr(change_cls.mutate_array_create_once, "_arraydiff_t11_bincount_postcheck", False):
        return
    T11BinCount = targeted_handlers.T11BinCount

    def has_invalid_chosen_input(statements):
        for statement in getattr(statements, "statements", ()):
            manipulation = getattr(statement, "manipulation", None)
            if not isinstance(manipulation, T11BinCount):
                continue
            if not getattr(manipulation, "satisfied", False):
                continue
            if not manipulation.chosen_input_valid():
                return True
        return False

    def report_revert(kind, index):
        print(
            f"[arraydiff-hook] T11BinCount post-mutation validation reverted "
            f"{kind} mutation at statement {index}",
            file=sys.stderr,
            flush=True,
        )

    original_create = change_cls.mutate_array_create_once

    def guarded_create(self, statements, i, statement):
        old_create = getattr(statement, "create_array", None)
        old_rhs = getattr(statement, "rhs", None)
        av = getattr(statement, "array_variable", None)
        creation = getattr(av, "creation", None)
        old_creation_o = getattr(creation, "o", None)
        result = original_create(self, statements, i, statement)
        if has_invalid_chosen_input(statements):
            statement.create_array = old_create
            statement.rhs = old_rhs
            if creation is not None:
                creation.o = old_creation_o
            report_revert("create", i)
        return result

    original_manipulation = change_cls.mutate_array_manipulation_once

    def guarded_manipulation(self, statements, i, statement):
        old_manipulation = getattr(statement, "manipulation", None)
        old_rhs = getattr(statement, "rhs", None)
        creation_targets = []
        for candidate in (
            getattr(statement, "lhs", None),
            getattr(old_manipulation, "out_array_variable", None),
        ):
            creation = getattr(candidate, "creation", None)
            if creation is not None and all(candidate is not seen for seen, _ in creation_targets):
                creation_targets.append((candidate, creation.o))
        result = original_manipulation(self, statements, i, statement)
        if has_invalid_chosen_input(statements):
            if getattr(statements, "statements", None) and i < len(statements.statements):
                statements.statements[i] = statement
            statement.manipulation = old_manipulation
            statement.rhs = old_rhs
            for candidate, old_o in creation_targets:
                candidate.creation.o = old_o
            report_revert("manipulation", i)
        return result

    guarded_create._arraydiff_t11_bincount_postcheck = True
    guarded_manipulation._arraydiff_t11_bincount_postcheck = True
    change_cls.mutate_array_create_once = guarded_create
    change_cls.mutate_array_manipulation_once = guarded_manipulation


def _install_hooks():
    tokens = _subset_tokens()
    spec_classes, spec_path = _llm_spec_classes()
    enable_fft = os.environ.get("ARRAYDIFF_ENABLE_FFT", "").strip() == "1"
    enable_targeted11 = os.environ.get("ARRAYDIFF_ENABLE_TARGETED11", "").strip() == "1"
    fix_compare = os.environ.get("ARRAYDIFF_COMPARE_FIX", "").strip() == "1"
    req_semantics = os.environ.get("ARRAYDIFF_REQUIREMENT_SEMANTICS", "").strip() == "1"
    known_diff = os.environ.get("ARRAYDIFF_KNOWN_DIFF_SEMANTICS", "").strip() == "1"
    trace_path = _bench_trace_path()
    max_rounds = _fixed_round_limit()
    if (
        tokens is None
        and not enable_fft
        and not enable_targeted11
        and not fix_compare
        and not spec_path
        and not req_semantics
        and not known_diff
        and not trace_path
        and max_rounds is None
    ):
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

    if known_diff:
        try:
            import known_diff_semantics

            known_diff_semantics.install()
        except Exception as exc:
            print(
                f"[arraydiff-hook] ERROR installing known-diff semantics: {exc}",
                file=sys.stderr,
                flush=True,
            )
            raise
        print(
            "[arraydiff-hook] known-diff trigger-aware sampling enabled",
            file=sys.stderr,
            flush=True,
        )

    if trace_path:
        _install_bench_trace(trace_path)

    if max_rounds is not None:
        import ga.base as ga_base

        original_is_end = ga_base.GA.is_end

        def is_end(self):
            if self.round >= max_rounds:
                return True
            ended = original_is_end(self)
            if ended:
                print(
                    f"[arraydiff-hook] fixed round limit {max_rounds} not reached; "
                    f"stopping at round {self.round} due to time budget",
                    file=sys.stderr,
                    flush=True,
                )
            return ended

        ga_base.GA.is_end = is_end
        print(f"[arraydiff-hook] fixed round limit enabled: {max_rounds}", file=sys.stderr, flush=True)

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
        nonfinite_mode = fft_handlers.fft_nonfinite_mode()
        if nonfinite_mode == "filter":
            try:
                import fft_static_audit
            except ImportError as exc:
                print(
                    f"[arraydiff-hook] ERROR loading FFT static audit: {exc}",
                    file=sys.stderr,
                    flush=True,
                )
                raise
            _install_fft_static_audit(fft_static_audit)

    T11BinCount = T11CorrCoef = T11Divide = T11Histogram = None
    T11RowStack = T11SinC = T11Split = T11SwapAxes = None
    T11TensorDot = T11Eig = T11Svd = None
    if enable_targeted11:
        try:
            import targeted_handlers
        except ImportError as exc:
            print(
                f"[arraydiff-hook] ERROR loading targeted handlers: {exc}",
                file=sys.stderr,
                flush=True,
            )
            raise
        T11BinCount = targeted_handlers.T11BinCount
        T11CorrCoef = targeted_handlers.T11CorrCoef
        T11Divide = targeted_handlers.T11Divide
        T11Histogram = targeted_handlers.T11Histogram
        T11RowStack = targeted_handlers.T11RowStack
        T11SinC = targeted_handlers.T11SinC
        T11Split = targeted_handlers.T11Split
        T11SwapAxes = targeted_handlers.T11SwapAxes
        T11TensorDot = targeted_handlers.T11TensorDot
        T11Eig = targeted_handlers.T11Eig
        T11Svd = targeted_handlers.T11Svd
        _install_t11_bincount_postcheck(targeted_handlers)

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
        if enable_targeted11:
            handlers.extend([
                lambda: T11BinCount(avm),
                lambda: T11CorrCoef(avm),
                lambda: T11Divide(avm),
                lambda: T11Histogram(avm),
                lambda: T11RowStack(avm),
                lambda: T11SinC(avm),
                lambda: T11Split(avm),
                lambda: T11SwapAxes(avm),
                lambda: T11TensorDot(avm),
                lambda: T11Eig(avm),
                lambda: T11Svd(avm),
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
        print(
            f"[arraydiff-hook] FFT non-finite input policy: {nonfinite_mode}",
            file=sys.stderr,
            flush=True,
        )
        if nonfinite_mode == "filter":
            print(
                "[arraydiff-hook] FFT post-generation static audit enabled",
                file=sys.stderr,
                flush=True,
            )
    if enable_targeted11:
        print("[arraydiff-hook] targeted 11-API extension enabled (11 handlers)", file=sys.stderr, flush=True)
    if spec_classes is not None:
        print(
            f"[arraydiff-hook] LLM spec exact handler filter active: {sorted(spec_classes)}",
            file=sys.stderr,
            flush=True,
        )
    if tokens is not None:
        print(f"[arraydiff-hook] API subset active: {tokens}", file=sys.stderr, flush=True)


_install_hooks()
