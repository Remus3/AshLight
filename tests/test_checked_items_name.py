"""CHECKED-ITEMS-ONE-NAME: the Prices card's list has one name, "checked
items", in its button, its sentences, its clear answer and the saved data
status lines. The removed "Price watch" card is named in none of them.

A shown sentence here is a string literal that holds a space: identifiers,
file names, element ids and routes ("price_watch.json", "watch-clear",
"/api/price-watch") never do. Comments and docstrings are not shown."""

import ast
import re
from pathlib import Path

import pytest

import srcpaths
from server.al import pricewatch, settingsio
from server.al.plug import stores
from server.al.text import checkeditems

ROOT = Path(__file__).resolve().parent.parent
PY_SOURCES = ("server/al/pricewatch.py", "server/al/plug/stores.py",
              "server/al/text/checkeditems.py")
SHEET = ROOT / "docs" / "design" / "copy" / "checkeditems.md"


def py_literals(src):
    """Every string constant that is no docstring; an f-string is one
    literal with {} for each field."""
    tree = ast.parse(src)
    skip = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            skip.update(id(v) for v in n.values)
            out.append("".join(v.value if isinstance(v, ast.Constant) else "{}"
                               for v in n.values))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
            out.append(n.value)
    return out


def js_literals(src):
    """Every double-quoted literal outside the block comments."""
    code = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.findall(r'"((?:[^"\\\n]|\\.)*)"', code)


def shown(literals):
    return [t for t in literals if " " in t.strip()]


def test_the_scan_sees_sentences_and_skips_ids():
    py = '"""Watch doc."""\nA = "price_watch.json"\nB = f"Watching {n}"\nC = "price watch list"\n'
    assert shown(py_literals(py)) == ["Watching {}", "price watch list"]
    js = '/* "Watched in a comment" */ var A = "watch-text", B = "Watched items cleared.";'
    assert shown(js_literals(js)) == ["Watched items cleared."]


@pytest.mark.parametrize("name", PY_SOURCES)
def test_no_core_sentence_says_watch(name):
    found = shown(py_literals((ROOT / name).read_text(encoding="ascii")))
    assert [t for t in found if "watch" in t.lower()] == []


def test_no_page_sentence_says_watch():
    found = shown(js_literals(srcpaths.read("pricewatch.js")))
    assert "Checked items cleared." in found
    assert [t for t in found if "watch" in t.lower()] == []


def test_store_words_never_say_watch():
    words = list(stores.UNSAVED_WORDS.values()) + [w for w, _ in stores.RESTORED_WORDS.values()]
    assert [w for w in words if "watch" in w.lower()] == []


def test_the_settings_import_error_names_the_checked_items():
    assert settingsio.LABELS[pricewatch.CONFIG_KEY] == "checked items threshold"


def test_the_status_lines_name_the_checked_items():
    assert stores.unsaved_text(["watch"]) == (
        "AshLight couldn't save your checked items yet. It keeps trying on its own.")
    assert stores.restored_text([pricewatch.FILE_NAME]) == (
        "Your checked items list was damaged and restored from the last good copy.")


def test_every_view_names_the_checked_items(tmp_path):
    w = pricewatch.PriceWatch(tmp_path / pricewatch.FILE_NAME)
    texts = [w.view(False)["text"], w.view(True)["text"]]
    price = {"value": 10.0, "unit": "Divine Orb"}
    w.record({"name": "Headhunter"}, price, at=1.0)
    texts += [w.view(False)["text"], w.view(True)["text"]]
    w.record({"name": "Mageblood"}, price, at=2.0)
    texts.append(w.view(True)["text"])
    assert len(set(texts)) == 5
    for t in texts:
        assert "checked items" in t and "watch" not in t.lower(), t
    assert texts[3].endswith("since you checked (1 item).")
    assert texts[4].endswith("since you checked (2 items).")


def test_the_copy_sheet_lists_every_template():
    sheet = SHEET.read_text(encoding="ascii")
    for t in (checkeditems.OFF_TEXT, checkeditems.OFF_EMPTY_TEXT, checkeditems.EMPTY_TEXT,
              checkeditems.QUIET_TEXT, checkeditems.MOVE_TEXT, "Checked items cleared.",
              "Moved prices are listed first on the card.",
              stores.unsaved_text(["watch"]), stores.restored_text([pricewatch.FILE_NAME])):
        assert "- `%s`" % t in sheet, t
