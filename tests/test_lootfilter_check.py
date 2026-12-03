"""UTIL-FILTER-CHECK (research 0071 gap 5): the loot filter merge also
checks the player's bytes and reports, by line number, BaseType names the
cached base_items snapshot does not list, Class names it does not know and
lines AshLight's filter grammar does not recognise. Report only: the
merged bytes are the same with or without the check."""

import http.client
import json
import threading
from pathlib import Path
from urllib.parse import quote

import pytest

from server.al.theorycraft import basetypes, filtercheck, lootfilter

ROOT = Path(__file__).resolve().parents[1]
BOM = b"\xef\xbb\xbf"

DOC = {
    "Metadata/Items/Rings/Ring1": {"name": "Iron Ring", "item_class": "Ring",
                                   "release_state": "released"},
    "Metadata/Items/Rings/Ring2": {"name": "Ruby Ring", "item_class": "Ring"},
    "Metadata/Items/Armours/Body1": {"name": "Rusted Cuirass", "item_class": "Body Armour"},
    "Metadata/Items/Staves/Staff1": {"name": "Ashen Staff", "item_class": "Staff"},
    "Metadata/Items/Currency/Divine": {"name": "Divine Orb",
                                       "item_class": "StackableCurrency"},
    "Metadata/Items/Hidden/Future": {"name": "Future Ring", "item_class": "Ring",
                                     "release_state": "unreleased"},
}
NAMES = basetypes.names_from_doc(DOC)
CLASSES = basetypes.classes_from_doc(DOC)


def run(text, names=NAMES, classes=CLASSES):
    return filtercheck.check(text.encode("utf-8"), names, classes)


def test_classes_from_doc_are_released_class_words():
    assert CLASSES == {"ring", "body armour", "staff", "stackable currency"}
    assert basetypes.classes_from_doc([]) == set()
    assert basetypes.classes_from_doc({"x": {"item_class": 5, "name": "A"}}) == set()


def test_clean_filter_reports_nothing():
    text = ("# my filter\n"
            "Show # big ones\n"
            '    BaseType == "Iron Ring" "Divine Orb"\n'
            '    Class "Rings" "Body Armours" Staves\n'
            "    Rarity Rare\n"
            "    AreaLevel >= 65\n"
            "    SetFontSize 40\n"
            "    SetBorderColor 255 190 60 200\n"
            "    PlayAlertSound 3 300\n"
            "    MinimapIcon 1 Yellow Diamond\n"
            "    PlayEffect Yellow Temp\n"
            "    Continue\n"
            "\n"
            "Hide\n"
            '    BaseType "Ring"\n'
            '    Class == "Stackable Currency"\n'
            'Import "ashlight.filter" Optional\n'
            "Minimal\n"
            "    ItemLevel < 10\n")
    r = run(text)
    assert r["bases"] == [] and r["classes"] == [] and r["grammar"] == []
    assert r["checked"] == {"bases": True, "classes": True}
    assert r["said"] == filtercheck.CLEAN


def test_unknown_base_class_and_grammar_by_line_number():
    text = ("Show\n"                                   # 1
            '    BaseType == "Iron Ring" "Old Ring"\n'  # 2: Old Ring unknown (exact)
            '    BaseType "Cuirass" "Zzz"\n'            # 3: substring ok, Zzz unknown
            '    BaseType == "Ring"\n'                  # 4: == needs the whole name
            "    Class Wandz\n"                         # 5: unknown class
            "    Fooble 3\n"                            # 6: unknown keyword
            'Import "x.filter" Maybe\n'                 # 7: Import with a stray word
            "Show\n"                                    # 8
            "    SetFontSize 99\n"                      # 9: out of range
            "    MinimapIcon 1 Mauve Diamond\n"         # 10: bad colour
            '    BaseType == "Future Ring"\n')          # 11: unreleased is unknown
    r = run(text)
    assert r["bases"] == [[2, "Old Ring"], [3, "Zzz"], [4, "Ring"], [11, "Future Ring"]]
    assert r["classes"] == [[5, "Wandz"]]
    assert r["grammar"] == [6, 7, 9, 10]
    # every sentence word for word (copy sheet docs/design/copy/filtercheck.md)
    assert r["said"] == (
        'AshLight checked your filter. AshLight does not know 4 base names (line 2 '
        '"Old Ring", line 3 "Zzz", line 4 "Ring", line 11 "Future Ring"). AshLight '
        'does not know 1 class name (line 5 "Wandz"). AshLight can\'t read 4 lines '
        '(lines 6, 7, 9 and 10). Check them in your filter.')
    assert filtercheck.CLEAN == "AshLight checked your filter and found nothing to report."
    assert filtercheck.NOT_CACHED == (
        "AshLight did not check base or class names: the game's item list is not on this "
        "computer yet. Turn on web data in Settings, Reading and web data.")
    one = run("Show\n    Fooble\n", names={}, classes=set())["said"]
    assert one == ("AshLight checked your filter. AshLight can't read 1 line (line 2). "
                   "Check them in your filter. " + filtercheck.NOT_CACHED)


def test_crlf_bom_and_tabs_count_lines_the_same():
    text = 'Show\r\n\tBaseType "Nope"\r\n\tFooble\r\n'
    r = filtercheck.check(BOM + text.encode("ascii"), NAMES, CLASSES)
    assert r["bases"] == [[2, "Nope"]] and r["grammar"] == [3]


def test_ashlight_section_and_generated_file_check_clean():
    build_names = {"iron ring": "Iron Ring"}
    from server.al.theorycraft.model import Build, Item
    build = Build(raw_xml="", class_name="Ranger", ascendancy="Deadeye",
                  gear={"Ring 1": Item(1, "", "RARE", "X", "Iron Ring")})
    gen = lootfilter.generate(build, build_names)
    assert run(gen, names=build_names)["said"] == filtercheck.CLEAN
    merged = lootfilter.merge(b"Show\n    Rarity Rare\n", build, build_names)
    assert filtercheck.check(merged, build_names, CLASSES)["grammar"] == []


def test_no_snapshot_skips_name_checks_but_not_grammar():
    r = run('Show\n    BaseType "Anything"\n    Class "Whatever"\n    Fooble\n',
            names={}, classes=set())
    assert r["bases"] == [] and r["classes"] == []
    assert r["grammar"] == [4]
    assert r["checked"] == {"bases": False, "classes": False}
    assert filtercheck.NOT_CACHED in r["said"]
    r = run("Show\n    Rarity Rare\n", names=None, classes=None)
    assert r["said"] == filtercheck.NOT_CACHED


def test_lists_are_bounded_and_counted():
    text = "Show\n" + '    BaseType "Nope"\n' * 500 + "    Fooble\n" * 500
    r = run(text)
    assert len(r["bases"]) == filtercheck.MAX_LIST
    assert len(r["grammar"]) == filtercheck.MAX_LIST
    assert r["counts"] == {"bases": 500, "classes": 0, "grammar": 500}
    assert r["said"] == (
        'AshLight checked your filter. AshLight does not know 500 base names (line 2 '
        '"Nope", line 3 "Nope", line 4 "Nope", line 5 "Nope", line 6 "Nope" and 495 '
        "more). AshLight can't read 500 lines (lines 502, 503, 504, 505, 506 and 495 "
        "more). Check them in your filter.")
    assert len(filtercheck.header(r)) <= filtercheck.MAX_HEADER


def test_names_that_could_carry_markup_are_not_echoed():
    text = ('Show\n    BaseType "<img src=x>" "' + "L" * 200 + '" "Caf' + chr(0xe9) + '"\n')
    r = run(text)
    assert [b[0] for b in r["bases"]] == [2, 2, 2]
    assert all(b[1] is None for b in r["bases"])
    assert "<" not in r["said"] and "L" * 61 not in r["said"]
    h = filtercheck.header(r)
    assert h.isascii() and "<" not in h and "\n" not in h


def test_check_never_raises_on_odd_text():
    for text in ('Show\n    BaseType "unclosed\n', "Show\n    BaseType\n", "\n\n\n",
                 "Show\n    Class ==\n", "    Rarity Rare\n", "Show\n    SetFontSize x\n",
                 "Show\n    SetTextColor 1 2\n", 'Import\n', "Show\n    MinimapIcon\n"):
        r = run(text)
        assert isinstance(r["said"], str)
    assert run("    Rarity Rare\n")["grammar"] == [1]
    assert run('Show\n    BaseType\n')["grammar"] == [2]
    assert run("Show\n    SetTextColor 1 2\n")["grammar"] == [2]
    assert run("Import\n")["grammar"] == [1]


def test_merge_bytes_do_not_depend_on_the_check():
    own = b'Show\n    BaseType "Nope"\n    Fooble\n'
    a = lootfilter.merge(own, None)
    filtercheck.check(own, NAMES, CLASSES)
    assert lootfilter.merge(own, None) == a
    assert a.endswith(own)


def test_check_code_writes_and_logs_nothing():
    src = (ROOT / "server" / "al" / "theorycraft" / "filtercheck.py").read_text(encoding="ascii")
    for bad in ("open(", "write_text", "write_bytes", ".write(", "os.replace", "shutil",
                "import os", "pathlib", "logging", "print("):
        assert bad not in src, bad


@pytest.mark.server
def test_merge_endpoint_sends_the_report_header(tmp_path):
    from server.al.core import Core
    from server.al.http import serve
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05)
    token = "c" * 48
    server = serve(core, token, port=0, web_root=ROOT / "web",
                   tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                     daemon=True).start()
    try:
        own = b'Show\n    Fooble\n    BaseType "Nope"\n'
        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        conn.request("POST", "/api/filter-merge?name=" + quote("a.filter"), body=own,
                     headers={"Host": f"127.0.0.1:{server.port}", "X-AL-Token": token,
                              "Content-Type": "application/octet-stream"})
        r = conn.getresponse()
        body = r.read()
        raw = r.getheader(filtercheck.HEADER)
        conn.close()
        assert r.status == 200 and body.endswith(own)
        doc = json.loads(raw)
        assert doc["grammar"] == [2]
        assert isinstance(doc["said"], str) and doc["said"]
    finally:
        server.stop()
        core.close()
