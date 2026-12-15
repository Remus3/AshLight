"""RUN-NO-DEAD-ENDS (research 0042 R4, F3, F12, F20; finding F-133): no
player-facing sentence sends the player to a script or to a "settings
file" they cannot find.

Every sentence that sends the player away names the control and its exact
place (Settings, Checks; Settings, Reading and web data; the Start Menu
shortcut). The settings export is the "settings backup". Design 0001
section 8 rule 4 and checklist P2 hold the rule; this test holds the line:
the words "settings file", "scripts" and ".ps1" appear in no player-facing
string. Player-facing strings are the string literals of the modules and
pages listed below (comments, docstrings and log calls are not player
text). A developer note may be allowed by adding its exact text to
DEV_NOTES with the reason; none is allowed today.
"""
import ast
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import htmlscan

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN = (
    ("settings file", re.compile(r"settings\s+file", re.I)),
    ("scripts", re.compile(r"\bscripts\b", re.I)),
    (".ps1", re.compile(r"\.ps1\b", re.I)),
)

# Python modules whose string literals are player text (cards, Checks rows,
# fix lines, empty states, API error replies).
PY_FILES = (
    "server/al/diag.py",
    "server/al/state.py",
    "server/al/acts.py",
    "server/al/settingsio.py",
    "server/al/http.py",
    "server/al/hints.py",
    "server/al/playview.py",
    "server/al/playcards.py",
)
PY_GLOBS = ("server/al/text/*.py", "server/al/plug/*.py")
# JSON data whose values are player text (keys starting "_" are notes).
JSON_FILES = ("server/al/data/status_words.json",)
# Pages and page scripts (comments stripped first).
JS_GLOBS = ("web/*.js", "app/shared/*.js", "app/overlay/*.js")
HTML_FILES = ("web/index.html", "app/client/starting.html")

# exact string -> reason; empty: no developer note is shown to players yet
DEV_NOTES = {}

LOG_NAMES = {"log", "logger", "_log", "logging"}


def _hits(text):
    return [name for name, rx in FORBIDDEN if rx.search(text)]


def _py_files():
    out = [ROOT / p for p in PY_FILES]
    for g in PY_GLOBS:
        out += sorted(ROOT.glob(g))
    return [p for p in out if p.is_file()]


def _docstring_ids(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant) and \
                    isinstance(body[0].value.value, str):
                ids.add(id(body[0].value))
    return ids


def _log_call_ids(tree):
    """String constants inside log.<level>(...) calls: log text, not player
    text."""
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            base = node.func.value
            if isinstance(base, ast.Name) and base.id in LOG_NAMES:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant):
                        ids.add(id(sub))
    return ids


def py_strings(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = _docstring_ids(tree) | _log_call_ids(tree)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and id(node) not in skip:
            out.append((node.lineno, node.value))
    # adjacent literals ("a " "b") are one Constant already; f-strings keep
    # their literal parts as Constants inside JoinedStr
    return out


def json_strings(doc, out):
    if isinstance(doc, dict):
        for k, v in doc.items():
            if isinstance(k, str) and k.startswith("_"):
                continue
            json_strings(v, out)
    elif isinstance(doc, list):
        for v in doc:
            json_strings(v, out)
    elif isinstance(doc, str):
        out.append(doc)
    return out


def js_strings(text):
    """The string literals of a JavaScript source (quotes and template
    literals), comments skipped. A '/' that does not start a comment is
    taken as code (division or a regex literal)."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif c == "/" and text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in "\"'`":
            j, buf = i + 1, []
            while j < n and text[j] != c:
                if text[j] == "\\" and j + 1 < n:
                    buf.append(text[j:j + 2])
                    j += 2
                    continue
                if text[j] == "\n" and c != "`":
                    break
                buf.append(text[j])
                j += 1
            out.append("".join(buf))
            i = j + 1
        else:
            i += 1
    return out


def html_text(text):
    """text with comments and script elements cut (html.parser, decision
    0087: no tag regex)."""
    return htmlscan.cut(text)


def player_strings():
    """(where, text) for every player-facing string in scope."""
    out = []
    for p in _py_files():
        rel = p.relative_to(ROOT).as_posix()
        out += [(f"{rel}:{ln}", s) for ln, s in py_strings(p)]
    for rel in JSON_FILES:
        doc = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        out += [(rel, s) for s in json_strings(doc, [])]
    for g in JS_GLOBS:
        for p in sorted(ROOT.glob(g)):
            rel = p.relative_to(ROOT).as_posix()
            out += [(rel, s) for s in js_strings(p.read_text(encoding="utf-8"))]
    for rel in HTML_FILES:
        out.append((rel, html_text((ROOT / rel).read_text(encoding="utf-8"))))
    return out


def test_no_player_string_names_settings_file_scripts_or_ps1():
    bad = []
    for where, s in player_strings():
        if s in DEV_NOTES:
            continue
        for name in _hits(s):
            bad.append(f"{where}: {name!r} in {s[:90]!r}")
    assert not bad, "\n".join(bad)


# UX-NO-CORE-WORD (docs/reviews/ux/2026-11-28.md P2-3; design 0001
# principle 5, section 8 rule 4): "core" is an internal word. The card and
# event text package and the desktop client's pages and window code say
# "AshLight" or "itself" instead. Log calls and comments are not player text.
CORE_WORD = re.compile(r"\bcore\b", re.I)
CORE_PY_GLOBS = ("server/al/text/*.py",)
CORE_JS_GLOBS = ("app/client/*.js",)
CORE_HTML_GLOBS = ("app/client/*.html",)
# exact string -> reason: strings in scope that are never shown to a player
CORE_NOT_TEXT = {
    "core.alive": "app/client/launcher.js runtime file name, never shown",
}


def _js_player_strings(text):
    """js_strings minus the arguments of log(...) / say(...) /
    console.*(...) calls (log lines, not player text)."""
    cut = re.sub(r"\b(?:log|say|console\.\w+)\((?:[^()]|\([^()]*\))*\)", "", text)
    return js_strings(cut)


def core_word_strings():
    out = []
    for g in CORE_PY_GLOBS:
        for p in sorted(ROOT.glob(g)):
            rel = p.relative_to(ROOT).as_posix()
            out += [(f"{rel}:{ln}", s) for ln, s in py_strings(p)]
    for g in CORE_JS_GLOBS:
        for p in sorted(ROOT.glob(g)):
            rel = p.relative_to(ROOT).as_posix()
            out += [(rel, s) for s in
                    _js_player_strings(p.read_text(encoding="utf-8"))]
    for g in CORE_HTML_GLOBS:
        for p in sorted(ROOT.glob(g)):
            rel = p.relative_to(ROOT).as_posix()
            out.append((rel, html_text(p.read_text(encoding="utf-8"))))
    return out


def test_no_player_string_says_core():
    found = core_word_strings()
    assert any(w.startswith("app/client/") for w, _ in found)
    assert any(w.startswith("server/al/text/") for w, _ in found)
    bad = [f"{w}: {s[:90]!r}" for w, s in found
           if s not in CORE_NOT_TEXT and CORE_WORD.search(s)]
    assert not bad, "\n".join(bad)


def test_core_scan_skips_log_calls_and_comments():
    src = ('// the core\nlog("client: core down (" + n + ")");\n'
           'var a = "AshLight stopped";\n')
    assert _js_player_strings(src) == ["AshLight stopped"]
    assert CORE_WORD.search("restarted its Core") and \
        not CORE_WORD.search("scores cored")


def test_the_scanner_sees_every_kind_of_source():
    # a scanner that reads nothing would pass the test above
    found = player_strings()
    kinds = {w.split(":")[0].rsplit(".", 1)[-1] for w, _ in found}
    assert {"py", "json", "js", "html"} <= kinds
    assert len(found) > 1000
    # the comment and docstring rules: code-side mentions are not player text
    assert js_strings('/* run scripts\\x.ps1 */ var a = "ok"; // .ps1\n') == ["ok"]
    assert _hits("Run scripts\\setup.ps1") == ["scripts", ".ps1"]
    assert _hits("Import a Settings File") == ["settings file"]
    assert _hits("transcripts.ps1x") == []


def test_export_is_called_settings_backup():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert '<button id="settings-export" type="button">Download settings backup</button>' in page
    assert '<label for="settings-import-file">Import a settings backup</label>' in page
    sio = (ROOT / "web" / "settingsio.js").read_text(encoding="utf-8")
    for name in ("TOO_BIG", "NOT_JSON", "SAVED"):
        m = re.search(r"var %s = (.+?);\n" % name, sio, re.S)
        assert m and "settings backup" in m.group(1), name
    assert '"Download settings backup"' in sio and '"Import a settings backup"' in sio
    from server.al import settingsio
    for doc in ({"kind": "nope"}, {"kind": settingsio.KIND, "schema": 999},
                {"kind": settingsio.KIND, "schema": 1}):
        try:
            settingsio.parse_import(doc, {})
        except settingsio.SettingsError as e:
            assert "settings backup" in str(e), doc
        else:
            raise AssertionError(doc)


def test_calc_pointer_names_the_rows_button():
    # the words that send the player to the calc name the Checks row's
    # button, and the button really carries that label (web/checks.js)
    from server.al import diag
    from server.al.text import explain, itemcheck
    checks = (ROOT / "web" / "checks.js").read_text(encoding="utf-8")
    assert f'var CALC_BUTTON = "{diag.CALC_BUTTON}";' in checks
    quoted = f'"{diag.CALC_BUTTON}" under Settings, Checks'
    assert quoted in diag.FIX_CALC and explain.FIX_CALC_SETUP == diag.FIX_CALC
    assert quoted in itemcheck.CALC_NOTICE_TEXT["off"]
    sio = (ROOT / "web" / "settingsio.js").read_text(encoding="utf-8")
    assert quoted.replace('"', '\\"') in sio
    assert "again" not in diag.FIX_CALC  # F20 c: it may never have been installed


# UX-EMPTY-STATE-COPY: every dashboard card with no data says in one plain
# sentence why it is empty and what fills it; no bare dash, no blank box.
# element id on web/index.html -> the sentence it carries before (and,
# through data-empty, in place of) the core's own words. A sentence the
# core also sends is pinned to the core's constant (one wording).
def _empty_cards():
    from server.al import mapladder, runhistory
    from server.al.text import mapstats, runview
    return {
        # Build card, paste page (web/tc.js sends the same words)
        "build-empty": "No build yet. Paste a Path of Building code or character JSON "
                       "below. It loads as soon as you paste, and it stays loaded when "
                       "AshLight restarts.",
        "eval-empty": None,  # static teaching text, checked for a sentence only
        "summary-empty": "Your last session shows here after 20 minutes with no game "
                         "activity, or when the game closes.",
        "history-empty": runhistory.EMPTY_TEXT,
        "acts-empty": runview.ACT_EMPTY_TEXT,
        "zones-empty": runview.NO_ZONES_TEXT,
        "maps-empty": runview.MAPS_EMPTY_TEXT,
        "maps-summary": runview.MAPS_EMPTY_TEXT,
        "ladder-text": mapladder.EMPTY_TEXT,
        "ladder-all-text": mapladder.EMPTY_TEXT,
        "bymap-text": mapstats.EMPTY_TEXT,
        "deaths-empty": runview.DEATHS_EMPTY_TEXT,
        "events-empty": "Nothing yet. Zones, level-ups, deaths and whispers show up "
                        "here as you play.",
        "chars-empty": "No character yet. Yours shows here after its first level-up "
                       "or death.",
    }


# ids whose words the page script sets later from a live snapshot only;
# the card shows the sentence above until then (data-empty keeps it).
DATA_EMPTY_IDS = ("history-empty", "acts-empty", "zones-empty", "maps-empty",
                  "maps-summary", "ladder-text", "ladder-all-text", "bymap-text",
                  "deaths-empty")


class _IdText(HTMLParser):
    """id -> (attrs, text) of the page's <p> elements (decision 0087: a
    parser, no tag regex)."""

    def __init__(self):
        super().__init__()
        self.found, self._cur = {}, None

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            a = dict(attrs)
            self._cur = a.get("id")
            if self._cur:
                self.found[self._cur] = [a, ""]

    def handle_endtag(self, tag):
        if tag == "p":
            self._cur = None

    def handle_data(self, data):
        if self._cur:
            self.found[self._cur][1] += data


def _page_ps():
    p = _IdText()
    p.feed((ROOT / "web" / "index.html").read_text(encoding="utf-8"))
    return {k: (a, " ".join(t.split())) for k, (a, t) in p.found.items()}


def _plain_sentence(s):
    return (len(s) >= 20 and s[0].isupper() and s.rstrip().endswith(".")
            and s.strip("-: .") != "" and "--" not in s)


def test_every_empty_card_says_why_and_what_fills_it():
    page = _page_ps()
    cards = _empty_cards()
    bad = []
    for cid, want in cards.items():
        if cid not in page:
            bad.append(f"{cid}: not on web/index.html")
            continue
        attrs, text = page[cid]
        if want is not None and text != want:
            bad.append(f"{cid}: page says {text!r}, want {want!r}")
        if not _plain_sentence(text):
            bad.append(f"{cid}: not a plain sentence: {text!r}")
        if cid in DATA_EMPTY_IDS:
            if attrs.get("data-empty") != want:
                bad.append(f"{cid}: data-empty {attrs.get('data-empty')!r}")
            if "hidden" in attrs:
                bad.append(f"{cid}: hidden while the card is empty")
    # each sentence names what fills it, by itself (ZERO-CLICK)
    for cid, want in cards.items():
        if want is not None and not re.search(
                r"\bshows?\b|\bstart\b|\bloads\b|\bshow up\b", want):
            bad.append(f"{cid}: does not say what fills it: {want!r}")
    # no card's empty line is left out of the list: every *-empty <p>
    for pid in page:
        if pid.endswith("-empty") and pid not in cards and \
                pid != "build-stats-empty":  # a row under shown stats
            bad.append(f"{pid}: an empty line not listed in _empty_cards")
    assert not bad, "\n".join(bad)


def test_empty_cards_fall_back_to_the_page_sentence():
    # a snapshot without the card's part keeps the page's own sentence
    # (data-empty) instead of blanking the box
    acts = (ROOT / "web" / "acts.js").read_text(encoding="utf-8")
    assert "function emptyOf(doc, id)" in acts and "emptyOf: emptyOf" in acts
    calls = {"web/acts.js": ("acts-empty", "zones-empty"),
             "web/runs.js": ("maps-empty", "maps-summary", "deaths-empty"),
             "web/history.js": ("history-empty",)}
    for rel, ids in calls.items():
        src = (ROOT / rel).read_text(encoding="utf-8")
        for cid in ids:
            assert re.search(r'emptyOf\(doc, "%s"\)' % cid, src), (rel, cid)
    runs = (ROOT / "web" / "runs.js").read_text(encoding="utf-8")
    assert 'emptyOf(doc, prefix + "-text")' in runs
    assert 'emptyOf(doc, "bymap-text")' in runs


def test_places_named_exist_on_the_page():
    # "Settings, Checks" and "Settings, Reading and web data" are real places
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'id="tab-settings"' in page and ">Settings <span" in page
    assert '<h3 id="checks-title">Checks</h3>' in page
    assert '<h3 id="reading-title" tabindex="-1">Reading and web data</h3>' in page
    reading = page.index('id="reading-title"')
    for control in ('id="webdata-on"', 'id="webdata-contact"', 'id="logpath-in"'):
        assert page.index(control) > reading, control
    assert "Use web data</label>" in page and ">Use</button>" in page
