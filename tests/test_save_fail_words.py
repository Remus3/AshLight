"""SAVE-FAIL-WORDS: one wording for a failed save across the dashboard.

Design 0001 section 9 gives "Not saved. Try again." for a save that did not
land. Every string literal in web/**/*.js that ends "Try again." and reads
as a save failure (it names a save, or says "Nothing changed", or is a
"Not <done>." line) must be one of the allowed sentences below; a noun-free
"Not cleared / reset / dismissed" variant exists only where one card holds
two saves. The sentence is named once in docs/design/copy/save-failure.md.
Static, stdlib only (tests/test_a11y.py style)."""

import re
from pathlib import Path

import pytest

import srcpaths

ROOT = Path(__file__).resolve().parents[1]
COPY_DOC = ROOT / "docs" / "design" / "copy" / "save-failure.md"
DESIGN = ROOT / "docs" / "design" / "0001-design-system.md"

ALLOWED = (
    "Not saved. Try again.",
    "Not cleared. Try again.",
    "Not reset. Try again.",
    "Not dismissed. Try again.",
)

LITERAL = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'')
SAVE_WORDS = re.compile(
    r"\bsav(?:e|ed|es|ing)\b|\bnothing changed\b|^not (?:cleared|reset|dismissed)\b",
    re.IGNORECASE)


def is_save_failure(text):
    """True when a literal is a failed-save line this rule governs."""
    return text.endswith("Try again.") and bool(SAVE_WORDS.search(text))


def literals(src):
    for m in LITERAL.finditer(src):
        yield m.group(1) if m.group(1) is not None else m.group(2)


def offenders():
    out = []
    for p in sorted(srcpaths.WEB.rglob("*.js")):
        rel = p.relative_to(srcpaths.WEB).as_posix()
        for text in literals(p.read_text(encoding="ascii")):
            if is_save_failure(text) and text not in ALLOWED:
                out.append("%s: %r" % (rel, text))
    return out


def test_every_failed_save_line_uses_the_section_9_words():
    bad = offenders()
    assert not bad, "failed-save lines outside the allow list:\n" + "\n".join(bad)


# The wordings that stood on main before this row: each must be caught.
OLD = [
    "Your choice was not saved. Try again.",
    "That didn't save. Try again.",
    "Your note wasn't saved. Try again.",
    "AshLight couldn't save the pin. Try again.",
    "Nothing changed. Try again.",
]


@pytest.mark.parametrize("text", OLD)
def test_old_wordings_are_flagged(text):
    assert is_save_failure(text) and text not in ALLOWED


@pytest.mark.parametrize("text", [
    "Not loaded. Try again.",
    "Couldn't copy the report. Try again.",
    "The build didn't switch. Try again.",
    "Sample card not shown. Try again.",
    "Can't make the file. Try again.",
])
def test_other_failures_are_not_save_failures(text):
    assert not is_save_failure(text)


@pytest.mark.parametrize("text", ALLOWED)
def test_allowed_sentences_are_save_failures(text):
    assert is_save_failure(text)


def test_section_9_gives_the_sentence():
    assert "| Not saved. Try again. |" in DESIGN.read_text(encoding="ascii")


def test_copy_doc_names_the_sentence_once():
    doc = COPY_DOC.read_text(encoding="ascii")
    assert doc.count("`Not saved. Try again.`") == 1
    for text in ALLOWED:
        assert text in doc
