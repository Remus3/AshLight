"""FV-DOWNLOADS (decision 0102, operator order 2026-11-29): feature verify of
the filter and .build downloads end to end on the demo instance (decision
0049).

One real `python -m server.al --demo tests/fixtures/demo --port 0` core for
the module, under a tmp sidecar (never the live core, config/local.json or
the live Client.txt), proven by the hello handshake. Each test is one
feature row of docs/ops/feature-verify/FV-DOWNLOADS.md; the downloads are
read back with the area tests' own readers (test_lootfilter.check_grammar,
buildfile.validate, settingsio.notes_of).
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from demo_kit import Demo  # noqa: E402
from filter_grammar import check_grammar  # noqa: E402

from server.al import hello, ports, settingsio  # noqa: E402
from server.al.theorycraft import buildfile, codec, lootfilter  # noqa: E402

pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_downloads")]

PLAYER_FILTER = (b"# my own filter\r\nShow\r\n    BaseType == \"Gold\"\r\n"
                 b"    SetFontSize 40\r\n\r\nHide\r\n    Rarity Normal\r\n")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    d = Demo(tmp_path_factory.mktemp("fv_downloads") / "sidecar")
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        tailing = d.wait_for(lambda: d.call("GET", "/api/health")[1].get("tailing"), 60)
        assert tailing, "the demo core never tailed: " + " | ".join(d.seen[-20:])
        yield d
    finally:
        d.stop()


def raw_post(demo, path, data, ctype):
    req = urllib.request.Request(
        f"http://{ports.LOOPBACK}:{demo.port}{path}", data=data, method="POST",
        headers={"X-AL-Token": demo.token, "Content-Type": ctype})
    try:
        with hello.NO_PROXY_OPENER.open(req, timeout=20) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def state(demo):
    return demo.call("GET", "/api/state")[1]


def test_demo_core_proves_itself_with_hello(demo):
    """Brief step 2: the demo core is proven by the hello handshake
    (decision 0054) before any download is read."""
    hello.forget(demo.port)
    assert hello.verify(demo.port, demo.token, timeout=10) is True
    assert hello.verify(demo.port, "0" * len(demo.token), timeout=10) is False


def test_filter_snippet_download_parses(demo):
    """F1: GET /api/filter is an attachment named ashlight.filter whose body
    passes the loot filter tests' grammar reader."""
    status, body, hdr = demo.call("GET", "/api/filter", raw=True)
    assert status == 200
    assert hdr.get("Content-Disposition") == (
        f'attachment; filename="{lootfilter.FILE_NAME}"')
    check_grammar(body.decode("ascii"))
    assert demo.call("GET", "/api/filter", token=False, raw=True)[0] in (401, 403)


def test_filter_without_web_data_has_no_value_tiers(demo):
    """F3: with web data off (always in the demo) the snippet carries no
    value tier block and never a Hide (decision 0032)."""
    body = demo.call("GET", "/api/filter", raw=True)[1].decode("ascii")
    assert "Hide" not in body.split("\n")
    assert "Divine" not in body


@pytest.fixture(scope="module")
def built(demo):
    from tc_eval_fixtures import EVAL_BUILD_XML
    assert demo.wait_for(lambda: state(demo).get("level")), "demo never levelled"
    status, doc, _ = demo.call("POST", "/api/build-code", {"code": codec.encode(EVAL_BUILD_XML)})
    assert status == 200, doc
    assert demo.wait_for(lambda: state(demo)["build"].get("loaded")), "build never loaded"
    return demo


def test_filter_with_build_names_its_bases_and_parses(built):
    body = built.call("GET", "/api/filter", raw=True)[1].decode("ascii")
    check_grammar(body)
    assert "BaseType ==" in body


def test_filter_merge_keeps_player_bytes(built):
    """F2: POST /api/filter-merge returns the player's file with AshLight's
    marked section in front and every player byte after it unchanged."""
    status, out, hdr = raw_post(built, "/api/filter-merge?name=mine.filter",
                                PLAYER_FILTER, "application/octet-stream")
    assert status == 200, out[:300]
    assert hdr.get("Content-Disposition", "").startswith("attachment; filename=")
    assert out.endswith(PLAYER_FILTER)
    head = out[:-len(PLAYER_FILTER)].decode("ascii")
    assert head.startswith(lootfilter.MERGE_BEGIN)
    assert lootfilter.MERGE_END in head
    check_grammar(head.replace("\r\n", "\n"))
    # a merged file merged again keeps one section and the same player bytes
    again = raw_post(built, "/api/filter-merge", out, "application/octet-stream")[1]
    assert again.count(lootfilter.MERGE_BEGIN.encode("ascii")) == 1
    assert again.endswith(PLAYER_FILTER)
    bad = raw_post(built, "/api/filter-merge", PLAYER_FILTER, "text/plain")[0]
    assert bad == 415


def test_buildfile_download_validates(built):
    """F4: GET /api/buildfile answers the game's .build JSON as an
    attachment that buildfile.validate accepts."""
    status, body, hdr = built.call("GET", "/api/buildfile", raw=True)
    assert status == 200, body[:300]
    disp = hdr.get("Content-Disposition", "")
    assert disp.startswith('attachment; filename="ashlight-') and disp.endswith('.build"')
    text = body.decode("ascii")
    assert buildfile.validate(json.loads(text)) == []
    assert built.call("GET", "/api/buildfile", token=False, raw=True)[0] in (401, 403)


def test_player_note_save_and_export_import(built):
    """F6 and F5: a note saved through POST /api/player-note shows in the
    snapshot, leaves in the settings export only with ?notes=1, and the
    export imports back (decisions 0036, 0074)."""
    area = built.wait_for(lambda: state(built).get("area_id"))
    assert area
    status, out, _ = raw_post(built, f"/api/player-note?area={area}",
                              b"take the left path", "text/plain; charset=utf-8")
    assert status == 200, out
    assert json.loads(out)["note"]["text"] == "take the left path"
    assert built.wait_for(lambda: (state(built).get("player_note") or {}).get("text")) \
        == "take the left path"

    status, plain, hdr = built.call("GET", "/api/settings-export", raw=True)
    assert status == 200
    assert hdr.get("Content-Disposition") == (
        f'attachment; filename="{settingsio.FILE_NAME}"')
    plain = json.loads(plain.decode("ascii"))
    assert settingsio.notes_of(plain) is None
    with_notes = built.call("GET", "/api/settings-export?notes=1")[1]
    rows = settingsio.notes_of(with_notes)
    assert rows and any("take the left path" in json.dumps(r) for r in rows)

    status, report, _ = built.call("POST", "/api/settings-import", with_notes)
    assert status == 200, report
    assert report.get("notes_added", 0) == 0  # the local note is kept, not doubled
    status, report, _ = built.call("POST", "/api/settings-import", plain)
    assert status == 200, report
    # a note is removed by an empty Save
    status, out, _ = raw_post(built, f"/api/player-note?area={area}", b"",
                              "text/plain")
    assert status == 200 and json.loads(out)["note"] is None
