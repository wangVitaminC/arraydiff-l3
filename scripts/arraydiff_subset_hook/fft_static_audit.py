"""Static post-generation audit for FFT calls with non-finite inputs.

Only direct ``np.inf`` / ``np.nan`` literals in creation expressions are
reported, matching the ``fft_handlers`` filter heuristic.  Multi-target
``np.atleast_*`` assignments are aligned argument-by-argument so a finite
sibling is not flagged because another sibling contains ``np.inf``.
"""

import ast
import json
import os
import sys


FFT_CALL_NAMES = frozenset({
    "fft",
    "ifft",
    "rfft",
    "irfft",
    "fft2",
    "ifft2",
    "rfft2",
    "irfft2",
    "fftn",
    "ifftn",
    "rfftn",
    "irfftn",
    "fftshift",
    "ifftshift",
})
_ATLEAST_ATTRS = frozenset({"atleast_1d", "atleast_2d", "atleast_3d"})


def _expr_has_nonfinite(node):
    if node is None:
        return False
    for sub in ast.walk(node):
        if (
            isinstance(sub, ast.Attribute)
            and sub.attr in {"inf", "nan"}
            and isinstance(sub.value, ast.Name)
            and sub.value.id == "np"
        ):
            return True
    return False


def _is_atleast_call(node):
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in _ATLEAST_ATTRS
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "np"
    )


def _fft_call_name(node):
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr not in FFT_CALL_NAMES:
        return None
    fft_mod = func.value
    if (
        isinstance(fft_mod, ast.Attribute)
        and fft_mod.attr == "fft"
        and isinstance(fft_mod.value, ast.Name)
        and fft_mod.value.id == "np"
    ):
        return f"fft.{func.attr}"
    return None


def _fft_input_arg(node):
    if node.args:
        return node.args[0]
    for keyword in node.keywords:
        if keyword.arg in {"a", "x"}:
            return keyword.value
    return None


def _target_names(target):
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        names = []
        for element in target.elts:
            names.append(element.id if isinstance(element, ast.Name) else None)
        return names
    return []


def _definition_record(name, line, source_lines):
    code = source_lines[line - 1].strip() if 0 < line <= len(source_lines) else ""
    return {"variable": name, "line": line, "code": code}


class _AuditWalker:
    def __init__(self, code):
        self.code = code
        self.source_lines = code.splitlines()

    def _check_calls(self, node, env, violations):
        if node is None:
            return
        for sub in ast.walk(node):
            api = _fft_call_name(sub)
            if api is None:
                continue
            arg = _fft_input_arg(sub)
            if arg is None:
                continue
            definition = None
            if isinstance(arg, ast.Name):
                definition = env.get(arg.id)
                if definition is None:
                    continue
                input_name = arg.id
            else:
                if not _expr_has_nonfinite(arg):
                    continue
                input_name = ast.unparse(arg)
            call_code = ast.get_source_segment(self.code, sub)
            if not call_code:
                call_code = ast.unparse(sub)
            violations.append({
                "line": getattr(sub, "lineno", None),
                "col": getattr(sub, "col_offset", None),
                "api": api,
                "input": input_name,
                "call": call_code.strip(),
                "input_definition": definition,
            })

    def _record_assignment(self, stmt, env):
        if isinstance(stmt, ast.Assign):
            value = stmt.value
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    if _expr_has_nonfinite(value):
                        env[target.id] = _definition_record(target.id, stmt.lineno, self.source_lines)
                    else:
                        env.pop(target.id, None)
                    continue
                if isinstance(target, (ast.Tuple, ast.List)):
                    names = _target_names(target)
                    if _is_atleast_call(value):
                        args = value.args
                        for index, name in enumerate(names):
                            if name is None:
                                continue
                            arg = args[index] if index < len(args) else None
                            if _expr_has_nonfinite(arg):
                                env[name] = _definition_record(name, stmt.lineno, self.source_lines)
                            else:
                                env.pop(name, None)
                    else:
                        bad = _expr_has_nonfinite(value)
                        for name in names:
                            if name is None:
                                continue
                            if bad:
                                env[name] = _definition_record(name, stmt.lineno, self.source_lines)
                            else:
                                env.pop(name, None)
            return
        if isinstance(stmt, ast.AnnAssign):
            target = stmt.target
            if isinstance(target, ast.Name):
                if _expr_has_nonfinite(stmt.value):
                    env[target.id] = _definition_record(target.id, stmt.lineno, self.source_lines)
                else:
                    env.pop(target.id, None)
            return
        if isinstance(stmt, ast.AugAssign):
            target = stmt.target
            if isinstance(target, ast.Name) and _expr_has_nonfinite(stmt.value):
                env[target.id] = _definition_record(target.id, stmt.lineno, self.source_lines)

    def walk(self, stmts, env, violations):
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.walk(stmt.body, {}, violations)
                continue
            if isinstance(stmt, ast.If):
                self._check_calls(stmt.test, env, violations)
                self.walk(stmt.body, env, violations)
                self.walk(stmt.orelse, env, violations)
                continue
            if isinstance(stmt, ast.Try):
                self.walk(stmt.body, env, violations)
                for handler in stmt.handlers:
                    self.walk(handler.body, env, violations)
                self.walk(stmt.orelse, env, violations)
                self.walk(stmt.finalbody, env, violations)
                continue
            if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
                self._check_calls(getattr(stmt, "iter", None), env, violations)
                self._check_calls(getattr(stmt, "test", None), env, violations)
                self.walk(stmt.body, env, violations)
                self.walk(stmt.orelse, env, violations)
                continue
            if isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    self._check_calls(item.context_expr, env, violations)
                self.walk(stmt.body, env, violations)
                continue
            self._check_calls(stmt, env, violations)
            self._record_assignment(stmt, env)


def audit_generated_code(code):
    """Return violations found in generated Python source code."""
    tree = ast.parse(code)
    violations = []
    _AuditWalker(code).walk(tree.body, {}, violations)
    return violations


def audit_file(path):
    with open(path, "r", encoding="utf-8") as handle:
        code = handle.read()
    return audit_generated_code(code)


def _iter_test_files(paths):
    for path in paths:
        if os.path.isdir(path):
            for root, _dirs, files in os.walk(path):
                for name in sorted(files):
                    if name.startswith("test_") and name.endswith(".py"):
                        yield os.path.join(root, name)
        else:
            yield path


def main(argv=None):
    paths = list(sys.argv[1:] if argv is None else argv)
    if not paths:
        print("usage: fft_static_audit.py <file-or-directory> [...]", file=sys.stderr)
        return 2
    results = []
    total = 0
    for path in _iter_test_files(paths):
        violations = audit_file(path)
        if violations:
            total += len(violations)
            results.append({
                "path": path,
                "violations": violations,
            })
    print(json.dumps({
        "audit": "fft_static_nonfinite",
        "files_with_violations": len(results),
        "violations": total,
        "results": results,
    }, ensure_ascii=True, indent=2, sort_keys=True))
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
