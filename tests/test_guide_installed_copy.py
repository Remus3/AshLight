"""GUIDE-INSTALLED-COPY-PATHS (REVIEW-GH-20261205 GH-24): every fix in
docs/guide/common-issues.md names a step that exists for an installed copy
and for a source copy. A section whose fix needs a source-only step (a
config\\local.json edit, a scripts\\ run, a `python -m` command, "the
AshLight folder" of a checkout) carries two bullets, '- Installed copy:'
and '- Source copy:'; the installed one names only steps the installer
lays out (decision 0059: state in data\\, code in app\\<version>\\, the
Start Menu shortcut, the tray, Settings, the install line that repairs in
place)."""

import re
from pathlib import Path

from server.al import paths
from server.al.install import home as homemod

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "guide" / "common-issues.md"

# steps only a source checkout has
SOURCE_ONLY = ("config\\local.json", "scripts\\", "python -m", "in the AshLight folder")
INSTALLED = "- Installed copy:"
SOURCE = "- Source copy:"
# the installed home as the page names it (paths.default_home)
HOME_TEXT = "%LOCALAPPDATA%\\Programs\\AshLight"
# steps that exist in an installed copy
INSTALLED_STEPS = ("data\\local.json", "Start Menu shortcut", "tray icon",
                   "Settings", "install line")


def _sections():
    text = PAGE.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^## ", text)[1:]
    out = {}
    for part in parts:
        head, _, body = part.partition("\n")
        out[head.strip()] = body
    return out


def _bullet(body, label):
    """The text of the bullet starting with label, joined over its
    indented continuation lines; None when absent."""
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(label):
            got = [line[len(label):].strip()]
            for nxt in lines[i + 1:]:
                if nxt.startswith("  ") and nxt.strip():
                    got.append(nxt.strip())
                else:
                    break
            return " ".join(got)
    return None


def _source_sections():
    return {h: b for h, b in _sections().items()
            if any(m in b for m in SOURCE_ONLY)}


def test_the_source_only_fixes_are_found():
    # the five fixes GH-24 named, less the Client.txt one: since
    # SEC-STEAM-SCAN-A03 its fix is the Settings field alone, no file edit;
    # a rewrite that drops them all is caught
    assert len(_source_sections()) >= 4


def test_every_source_only_fix_has_both_forms():
    for head, body in _source_sections().items():
        inst = _bullet(body, INSTALLED)
        src = _bullet(body, SOURCE)
        assert inst, f"{head}: no installed-copy step"
        assert src, f"{head}: no source-copy step"
        for marker in SOURCE_ONLY:
            assert marker not in inst, f"{head}: installed step uses {marker!r}"
        assert any(s in inst for s in INSTALLED_STEPS), head


def test_no_source_only_step_outside_the_source_bullet():
    for head, body in _source_sections().items():
        rest = []
        lines = body.splitlines()
        skip = False
        for line in lines:
            if line.startswith(SOURCE):
                skip = True
                continue
            if skip and line.startswith("  ") and line.strip():
                continue
            skip = False
            rest.append(line)
        flat = "\n".join(rest)
        for marker in SOURCE_ONLY:
            assert marker not in flat, f"{head}: {marker!r} outside '- Source copy:'"


def test_installed_paths_match_the_real_layout(tmp_path):
    lay = homemod.layout(tmp_path)
    rel = lay["local_config"].relative_to(lay["home"])
    assert "\\".join(rel.parts) == "data\\local.json"
    home = paths.default_home({"LOCALAPPDATA": "%LOCALAPPDATA%"})
    assert "\\".join(home.parts[-3:]) == HOME_TEXT
    text = PAGE.read_text(encoding="utf-8")
    assert HOME_TEXT in text
    # a config edit names the installed file next to the source one
    for head, body in _source_sections().items():
        if "config\\local.json" in (_bullet(body, SOURCE) or ""):
            assert "data\\local.json" in _bullet(body, INSTALLED), head


def test_installed_steps_exist():
    # the shortcut and the repair-in-place re-run are the installer's own words
    ps1 = (ROOT / "scripts" / "install.ps1").read_text(encoding="utf-8")
    assert "AshLight shortcut in the Start Menu" in ps1
    assert "repairs in place" in ps1
    # the Checks calc button runs in an installed copy (installer calc)
    launcher = (ROOT / "app" / "client" / "launcher.js").read_text(encoding="utf-8")
    assert "installer calc --opt-in" in launcher
    # the core makes data\ private at every start (decision 0051)
    main = (ROOT / "server" / "al" / "__main__.py").read_text(encoding="utf-8")
    assert "acl.make_private(runtime)" in main
