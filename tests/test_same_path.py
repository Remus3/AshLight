"""SAME-PATH-ONE-FORM: one resolved-path equality under tools/, used by every
loop step that asks whether it runs on the live checkout."""

import ast
import importlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

CALLERS = ("loop_depbot", "loop_steps", "loop_steps.blocked_due",
           "loop_steps.driver_restart", "loop_steps.overlay_smoke",
           "loop_steps.upstream_watch", "watch_sources")

FORM = """
def f(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except (OSError, TypeError, ValueError):
        return False
"""


def _body(fn):
    """The function's statements without its docstring, as comparable text."""
    body = fn.body
    if ast.get_docstring(fn) is not None:
        body = body[1:]
    return [ast.dump(node) for node in body]


def test_exactly_one_function_under_tools_has_the_form():
    want = _body(ast.parse(FORM).body[0])
    found = [f"{path.relative_to(TOOLS).as_posix()}:{node.name}"
             for path in sorted(TOOLS.rglob("*.py"))
             for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
             and _body(node) == want]
    assert found == ["same_path.py:same_path"]


@pytest.mark.parametrize("name", CALLERS)
def test_every_caller_uses_the_one_form(name):
    leaf = importlib.import_module("same_path")
    assert importlib.import_module(name).same_path is leaf.same_path


def test_the_leaf_imports_only_pathlib():
    """The overlay smoke step's import allow-list names this module, so it
    must bring nothing else in."""
    tree = ast.parse((TOOLS / "same_path.py").read_text(encoding="utf-8"))
    found = [ast.unparse(n) for n in ast.walk(tree)
             if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert found == ["from pathlib import Path"]


def test_same_path_answers(tmp_path):
    same_path = importlib.import_module("same_path").same_path
    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir()
    two.mkdir()
    assert same_path(one, os.path.join(str(two), "..", "one")) is True
    assert same_path(one, two) is False
    assert same_path(None, one) is False
    assert same_path(one, None) is False
    assert same_path(None, None) is False
