"""D25's standard-library AST mutator for Tier B (T-208 S2).

One fault per candidate, inside a function the task's tests reach. The kinds are
D25's: operator swap, off-by-one, removed condition, swapped arguments, wrong
default, removed statement. A mutation re-parses the file, changes one function,
unparses it and splices it back by line range, so the rest of the file keeps its
formatting and comments. The reference fix is the reverse diff.
"""

from __future__ import annotations

import ast
import difflib
import re
from dataclasses import dataclass
from pathlib import Path

KINDS = (
    "operator_swap",
    "off_by_one",
    "removed_condition",
    "swapped_arguments",
    "wrong_default",
    "removed_statement",
)

_BINOP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}
_CMP = {
    ast.Lt: ast.Gt,
    ast.Gt: ast.Lt,
    ast.LtE: ast.GtE,
    ast.GtE: ast.LtE,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
}
_BOOLOP = {ast.And: ast.Or, ast.Or: ast.And}


@dataclass(frozen=True)
class Mutation:
    kind: str
    file: str  # repo-relative
    function: str  # qualified name: func, or Class.method
    line: int  # first line of the replaced range (1-based)
    original: str  # whole original file
    mutated: str  # whole mutated file
    patch: str  # unified diff, original -> mutated
    blocks: tuple[str, ...]  # restored blocks for R31 (h)

    @property
    def fix_patch(self) -> str:
        return unified_diff(self.file, self.mutated, self.original)


def unified_diff(name: str, before: str, after: str) -> str:
    return "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=f"a/{name}",
            tofile=f"b/{name}",
        )
    )


def _functions(tree: ast.Module) -> list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    out: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append((node.name, node))
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.append((f"{node.name}.{sub.name}", sub))
    return out


def functions(source: str) -> list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Module-level functions and the methods of module-level classes, in file order."""
    return _functions(ast.parse(source))


def _apply(node: ast.AST, kind: str) -> bool:
    """Change the first eligible site in the function; False when the kind does not fit."""
    if kind == "operator_swap":
        for sub in ast.walk(node):
            if isinstance(sub, ast.BinOp) and type(sub.op) in _BINOP:
                sub.op = _BINOP[type(sub.op)]()
                return True
            if isinstance(sub, ast.Compare) and type(sub.ops[0]) in _CMP:
                sub.ops[0] = _CMP[type(sub.ops[0])]()
                return True
            if isinstance(sub, ast.BoolOp) and type(sub.op) in _BOOLOP:
                sub.op = _BOOLOP[type(sub.op)]()
                return True
        return False
    if kind == "off_by_one":
        for sub in ast.walk(node):
            if (
                isinstance(sub, ast.Constant)
                and isinstance(sub.value, int)
                and not isinstance(sub.value, bool)
            ):
                sub.value += 1
                return True
        return False
    if kind == "removed_condition":
        for sub in ast.walk(node):
            if isinstance(sub, ast.If):
                sub.test = ast.Constant(value=True)
                return True
        return False
    if kind == "swapped_arguments":
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and len(sub.args) >= 2:
                sub.args[0], sub.args[1] = sub.args[1], sub.args[0]
                return True
        return False
    if kind == "wrong_default":
        args = node.args if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else None
        if args is None:
            return False
        for default in [*args.defaults, *[d for d in args.kw_defaults if d is not None]]:
            if isinstance(default, ast.Constant):
                if isinstance(default.value, bool):
                    default.value = not default.value
                elif isinstance(default.value, int):
                    default.value += 1
                elif isinstance(default.value, str):
                    default.value += "_x"
                else:
                    continue
                return True
        return False
    if kind == "removed_statement":
        body = getattr(node, "body", [])
        for k, stmt in enumerate(body):
            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
                continue  # the docstring
            if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Expr)):
                del body[k]
                return True
        return False
    raise ValueError(f"unknown mutation kind {kind!r}")


def _indent(code: str, pad: str) -> str:
    if not pad:
        return code
    return "\n".join(pad + line if line.strip() else line for line in code.splitlines())


def _splice(source: str, node: ast.FunctionDef | ast.AsyncFunctionDef, code: str) -> str:
    start = min([node.lineno, *[d.lineno for d in node.decorator_list]])
    end = node.end_lineno or node.lineno
    lines = source.splitlines(keepends=True)
    if not code.endswith("\n"):
        code += "\n"
    return "".join(lines[: start - 1]) + code + "".join(lines[end:])


def restored_blocks(source: str, start: int, end: int) -> tuple[str, ...]:
    """R31 (h): each restored line with its neighbours, whitespace stripped."""
    lines = [line.strip() for line in source.splitlines()]
    blocks: set[str] = set()
    for i in range(max(start - 1, 0), min(end, len(lines))):
        block = "\n".join(lines[max(i - 1, 0) : i + 2])
        if len(re.sub(r"\s", "", block)) >= 20:
            blocks.add(block)
    return tuple(sorted(blocks))


def candidates(source: str, file: str):
    """Every applicable (function, kind) mutation of one file, in file order."""
    names = functions(source)
    for index, (name, node) in enumerate(names):
        for kind in KINDS:
            tree = ast.parse(source)
            target = _functions(tree)[index][1]
            if not _apply(target, kind):
                continue
            ast.fix_missing_locations(tree)
            code = _indent(ast.unparse(target), " " * node.col_offset)
            mutated = _splice(source, node, code)
            if mutated == source or not _parses(mutated):
                continue
            start = min([node.lineno, *[d.lineno for d in node.decorator_list]])
            yield Mutation(
                kind=kind,
                file=file,
                function=name,
                line=start,
                original=source,
                mutated=mutated,
                patch=unified_diff(file, source, mutated),
                blocks=restored_blocks(source, node.lineno, node.end_lineno or node.lineno),
            )


def _parses(source: str) -> bool:
    try:
        ast.parse(source)
    except SyntaxError:
        return False
    return True


_NON_SOURCE = {"doc", "docs", "example", "examples", "notebooks", "benchmark", "benchmarks"}


def _is_code_path(path: str) -> bool:
    parts = Path(path).parts
    return (
        path.endswith(".py")
        and not _is_test_path(path)
        and not (parts and parts[0].lower() in _NON_SOURCE)
    )


def _is_test_path(path: str) -> bool:
    parts = Path(path).parts
    return (
        any(part in ("test", "tests", "testing") for part in parts[:-1])
        or Path(path).name.startswith("test_")
        or Path(path).name == "conftest.py"
    )


def imported_files(repo: Path, test_files: list[str]) -> list[str]:
    """Source files the test modules import, as a fallback locator."""
    modules: set[str] = set()
    for rel in test_files:
        path = repo / rel
        if not path.is_file():
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        package = list(Path(rel).parts[:-1])
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = package[: len(package) - (node.level - 1)] if node.level else []
                module = ".".join([*base, node.module] if node.module else base)
                if module:
                    modules.add(module)
                    modules.update(
                        f"{module}.{alias.name}" for alias in node.names if alias.name != "*"
                    )
    found = set()
    for module in modules:
        stem = module.replace(".", "/")
        for candidate in (f"{stem}.py", f"{stem}/__init__.py"):
            if (repo / candidate).is_file() and not _is_test_path(candidate):
                found.add(candidate)
    return sorted(found)


def hint_files(patch: str, repo: Path) -> list[str]:
    """Source files the task's own reference patch touched, in patch order."""
    out = []
    for line in patch.splitlines():
        if not line.startswith("+++ ") or line.startswith("+++ /dev/null"):
            continue
        path = line[4:].removeprefix("b/").strip()
        if _is_code_path(path) and (repo / path).is_file():
            out.append(path)
    return out


def locator_files(repo: Path, test_files: list[str], patch: str = "") -> list[str]:
    """Mutation targets: the task's patched source files first, then the tests' imports.

    A static import list is a coverage proxy. It is the strongest locator available
    in images that have no coverage package, and the reference patch's source files
    are certainly exercised by the task's tests.
    """
    files: list[str] = []
    for rel in [*hint_files(patch, repo), *imported_files(repo, test_files)]:
        if rel not in files:
            files.append(rel)
    return files


def repo_candidates(repo: Path, files: list[str]):
    for rel in files:
        try:
            source = (repo / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        try:
            yield from candidates(source, rel)
        except SyntaxError:
            continue
