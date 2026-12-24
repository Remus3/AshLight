"""AUDIT-BUILDFILE: no code path writes under the game's BuildPlanner folder
(adjudicator ruling 2026-11-17 on TC-BUILDFILE: a `.build` file is offered as
a download the player saves; AshLight never writes into the game's user
folders - CLAUDE.md ToS floor, "never modify any game file").

Static guard: no AshLight source names the BuildPlanner folder or the game's
"My Games" user folder at all, so nothing can build a path there. When
TC-BUILDFILE lands it ships a download only; if a future change must name
the folder in code, it goes in REFUSE_ONLY with a test that the code refuses
that path.

LIVE-FILES-FIX (ruling s83 R1): players could not find the folders, so one
file, web/gamefolders.js, holds them as words to show. It is exempt only
while it stays plain text: the tests below allow it constants and nothing
that fetches, saves, downloads or touches a page.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCANNED = ("server", "web", "app", "tools", "scripts")
SKIP = {"node_modules", "__pycache__", "out", "dist", "test"}
TEXT = {".py", ".js", ".html", ".ps1", ".cmd", ".vbs", ".lua", ".json"}
PATTERN = re.compile(r"build\s*planner|my\s*games", re.I)
DISPLAY_ONLY = "web/gamefolders.js"  # words shown to the player, no code
REFUSE_ONLY = {DISPLAY_ONLY}  # repo-relative files allowed to name it


def _sources():
    for top in SCANNED:
        base = ROOT / top
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if (p.is_file() and p.suffix.lower() in TEXT
                    and not SKIP & set(p.relative_to(ROOT).parts)):
                yield p


def test_no_source_names_the_buildplanner_or_my_games_folder():
    bad = []
    for p in _sources():
        rel = p.relative_to(ROOT).as_posix()
        if rel in REFUSE_ONLY:
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace")
                                 .splitlines(), 1):
            if PATTERN.search(line):
                bad.append(f"{rel}:{i}")
    assert bad == [], bad


def test_the_guard_sees_a_planted_reference(tmp_path):
    assert PATTERN.search('target = docs / "My Games" / "Path of Exile 2" / "BuildPlanner"')
    assert PATTERN.search("path.join(home, 'BuildPlanner')")
    assert not PATTERN.search("build plan for a planner")


def test_the_exempt_file_only_holds_words():
    assert REFUSE_ONLY == {DISPLAY_ONLY}
    src = (ROOT / DISPLAY_ONLY).read_text(encoding="ascii")
    code = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    assert PATTERN.search(code)  # the exemption is still needed
    bare = re.sub(r'"[^"\n]*"', '""', code)  # the code around the words
    for bad in ("fetch", "XMLHttpRequest", "require", "import", "process", "document",
                "window", "navigator", "location", "Blob", "URL", "FileReader", "Picker",
                "createElement", "download", "href", "click", "save", "write", "open",
                "setTimeout", "eval"):
        assert not re.search(bad, bare, re.I), bad
    # the wrapper's own two calls: factory(), and the wrapper itself
    assert set(re.findall(r"([\w.]+)\s*\(", bare)) == {"function", "if", "factory"}, bare


def test_the_folder_words_only_reach_a_text_line():
    """No page code uses the words for anything but setLine (textContent):
    never a download name or a save dialog's folder."""
    uses = []
    for p in _sources():
        rel = p.relative_to(ROOT).as_posix()
        if rel != DISPLAY_ONLY:
            uses += [(rel, ln.strip()) for ln in
                     p.read_text(encoding="utf-8", errors="replace").splitlines()
                     if "ALGameFolders" in ln]
    assert sorted(uses) == [
        ("web/panels/build.js", 'setLine($("buildfile-where"), window.ALGameFolders.BUILD);'),
        ("web/panels/filter.js", 'setLine($("filter-where"), window.ALGameFolders.FILTER);'),
    ], uses
