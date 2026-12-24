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
while it stays plain text: the tests below compare it with one exact
skeleton, so any other code in it fails.
"""

import re
from pathlib import Path

import pytest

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


# web/gamefolders.js with comments cut and every run of joined strings read
# as one "": the whole file must be this and nothing else.
SKELETON = """(function (root, factory) { ""; var api = factory();
if (typeof module === "" && module.exports) { module.exports = api; }
else { root.ALGameFolders = api; }
}(typeof self !== "" ? self : this, function () { "";
return { FILTER: "", BUILD: "" }; }));"""
# one pass, so a comment mark inside a string (or a quote inside a comment)
# is never read as the real thing
_TOKEN = re.compile(r'/\*.*?\*/|"(?:[^"\\\n]|\\[^\n])*"', re.S)


def _skeleton(src):
    bare = _TOKEN.sub(lambda m: '""' if m.group(0)[0] == '"' else " ", src)
    bare = re.sub(r'""(?:\s*\+\s*"")+', '""', bare)
    return " ".join(bare.split())


def _display_source():
    return (ROOT / DISPLAY_ONLY).read_text(encoding="ascii")


def test_the_exempt_file_only_holds_words():
    assert REFUSE_ONLY == {DISPLAY_ONLY}
    src = _display_source()
    assert PATTERN.search(src)  # the exemption is still needed
    assert _skeleton(src) == _skeleton(SKELETON)


@pytest.mark.parametrize("extra", [
    'root["fetch"]("/x");',
    'root["fe" + "tch"]("/x");',
    "navigator.sendBeacon`/x`;",
    'self.name = "x";',
    'var a = "/*"; fetch("/x"); var b = "*/";',
    '"/*"; fetch("/x"); "*/";',
    "// x",
    "'x';",
])
@pytest.mark.parametrize("before", ["  return {", "  var api = factory();", "(function (root"])
def test_any_added_code_breaks_the_exemption(before, extra):
    src = _display_source()
    assert src.count(before) == 1
    assert _skeleton(src.replace(before, extra + "\n" + before)) != _skeleton(SKELETON)


def test_a_computed_sentence_breaks_the_exemption():
    src = _display_source()
    for old, new in (('FILTER: "', 'FILTER: root["fetch"]("/x") + "'),
                     ('website."', 'website." + root.name'),
                     ('website."', 'website.", MORE: "x"')):
        assert src.count(old) == 1
        assert _skeleton(src.replace(old, new)) != _skeleton(SKELETON), new


def test_the_guide_names_the_same_folders():
    """docs/guide/common-issues.md repeats the two folders of the display
    file; one moved without the other is a wrong instruction."""
    src = _display_source().replace("\\\\", "\\")
    want = {k: re.search(k + r":.*?(My Games\\Path of Exile 2(?:\\\w+)?)", src, re.S).group(1)
            for k in ("FILTER", "BUILD")}
    assert want["FILTER"] != want["BUILD"]
    guide = (ROOT / "docs" / "guide" / "common-issues.md").read_text(encoding="ascii")
    for key, title in (("FILTER", "## The game does not list my loot filter"),
                       ("BUILD", "## How to use the .build file in the game")):
        part = guide.split(title + "\n", 1)[1].split("\n## ", 1)[0]
        assert re.findall(r"`(My Games[^`]*)`", part) == [want[key]], title
    assert len(re.findall("My Games", guide)) == 2
    assert "`onlinefilters`" in guide and "onlinefilters" in src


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
        ("web/panels/build.js", 'if (window.ALGameFolders) { '
         'setLine($("buildfile-where"), window.ALGameFolders.BUILD); }'),
        ("web/panels/filter.js", 'if (window.ALGameFolders) { '
         'setLine($("filter-where"), window.ALGameFolders.FILTER); }'),
    ], uses
