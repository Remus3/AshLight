"""PLURAL-ONE-FORM: one shared count-and-noun helper.

server/al/text/plural.py holds the one plural() that writes '<n> <word>'
with an s (or a given many form); no other server/al module defines its
own _plural returning an f-string count. buildfile.py's bare-word
_plural (no count) is a different shape and stays.
"""

import ast
from pathlib import Path

from server.al.text.plural import plural

ROOT = Path(__file__).resolve().parent.parent
AL = ROOT / "server" / "al"
SHARED = AL / "text" / "plural.py"


def test_plural_forms():
    assert plural(1, "map") == "1 map"
    assert plural(0, "map") == "0 maps"
    assert plural(2, "death") == "2 deaths"
    assert plural(1, "body", "bodies") == "1 body"
    assert plural(3, "body", "bodies") == "3 bodies"
    assert plural(2, "item", None) == "2 items"


def test_plural_is_a_leaf():
    tree = ast.parse(SHARED.read_text(encoding="ascii"))
    for node in ast.walk(tree):
        assert not isinstance(node, (ast.Import, ast.ImportFrom)), (
            "text/plural.py must import nothing")


def _returns_fstring(fn):
    for node in ast.walk(fn):
        if isinstance(node, ast.Return) and node.value is not None:
            for sub in ast.walk(node.value):
                if isinstance(sub, ast.JoinedStr):
                    return True
    return False


def test_no_private_plural_with_count():
    bad = []
    for path in sorted(AL.rglob("*.py")):
        if path == SHARED:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.FunctionDef) and node.name == "_plural"
                    and _returns_fstring(node)):
                bad.append(str(path.relative_to(ROOT)))
    assert not bad, "own _plural count helper (use text/plural.py): %s" % bad
