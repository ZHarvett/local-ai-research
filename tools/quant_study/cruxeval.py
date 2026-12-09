"""CRUXEval-O prompting, answer extraction and scoring (T-230 S2)."""

from __future__ import annotations

import ast
import json
import pathlib
import re

ANSWER_RE = re.compile(r"\[ANSWER\](.*?)\[/ANSWER\]", re.S | re.I)


def make_direct_output_prompt(code: str, input: str) -> str:
    """The repository's direct output-prediction prompt (prompts.py, make_direct_output_prompt)."""
    head = (
        "You are given a Python function and an assertion containing an input to the "
        "function. Complete the assertion with a literal (no unsimplified expressions, no "
        "function calls) containing the output when executing the provided code on the given "
        "input, even if the function is incorrect or incomplete. Do NOT output any extra "
        "information. Provide the full assertion with the correct output in [ANSWER] and "
        "[/ANSWER] tags, following the examples.\n"
        "\n"
        "[PYTHON]\n"
        "def f(n):\n"
        "    return n\n"
        "assert f(17) == ??\n"
        "[/PYTHON]\n"
        "[ANSWER]\n"
        "assert f(17) == 17\n"
        "[/ANSWER]\n"
        "\n"
        "[PYTHON]\n"
        "def f(s):\n"
        '    return s + "a"\n'
        'assert f("x9j") == ??\n'
        "[/PYTHON]\n"
        "[ANSWER]\n"
        'assert f("x9j") == "x9ja"\n'
        "[/ANSWER]\n"
        "\n"
        "[PYTHON]\n"
    )
    return head + f"{code}\nassert f({input}) == ??\n[/PYTHON]\n[ANSWER]\n"


def answer_literal(text: str):
    """The literal in the [ANSWER] assertion; raises ValueError when there is none."""
    matches = ANSWER_RE.findall(text)
    segment = matches[-1] if matches else text
    segment = segment.strip()
    candidates = [segment]
    if not segment.lstrip().startswith("assert"):
        candidates.append("assert " + segment)
    for candidate in candidates:
        try:
            tree = ast.parse(candidate)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                expr = node.test.comparators[0] if isinstance(node.test, ast.Compare) else node.test
                return ast.literal_eval(expr)
            if isinstance(node, ast.Expr):
                return ast.literal_eval(node.value)
    raise ValueError("no Python literal in the answer")


def score(text: str, expected: str) -> bool:
    """Correct iff both sides parse as literals and are equal; anything else is wrong."""
    try:
        return answer_literal(text) == ast.literal_eval(expected)
    except (SyntaxError, ValueError, TypeError):
        return False


def load_items(path: str | pathlib.Path) -> list[dict]:
    return [
        json.loads(line)
        for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
