"""UPG-LUAJIT-TOOLCHAIN-WATCH (decision 0069): the 'tc-pins' watcher source
over the config/tc_pins.json luajit and toolchain pins. Every read is an
injected fetch or transport over fixtures in tmp_path: no request."""

import datetime as _dt
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import upstream_watch as uw  # noqa: E402
import watch_file  # noqa: E402
import watch_gate  # noqa: E402
from al_loopkit import isolate_git, real_git  # noqa: E402
import watch_rows  # noqa: E402
from watch_sources import tc_pins  # noqa: E402

DAY = 24 * 3600
NOW = _dt.datetime(2026, 12, 17, 12, 0).timestamp()
TODAY = "2026-12-17"
PIN_SHA = "a" * 40
NEW_SHA = "0123456789abcdef0123456789abcdef01234567"
PIN_TAG = "16.2.0posix-23.1.3-14.0.0-ucrt-r3"
NEW_TAG = "16.2.0posix-23.1.3-14.0.0-ucrt-r4"


def _root(tmp_path, web_data=True):
    root = tmp_path / "root"
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "local.json").write_text(
        json.dumps({"web_data": web_data}), encoding="ascii")
    pins = {"schema": 1,
            "luajit": {"repo": "LuaJIT/LuaJIT", "branch": "v2.1", "commit": PIN_SHA},
            "toolchain": {"repo": "brechtsanders/winlibs_mingw", "tag": PIN_TAG}}
    (root / "config" / "tc_pins.json").write_text(json.dumps(pins), encoding="ascii")
    return root


def _branch(sha):
    return {"name": "v2.1", "commit": {"sha": sha}}


def _rel(tag, draft=False, pre=False):
    return {"tag_name": tag, "draft": draft, "prerelease": pre}


def _releases(*tags):
    rows = [_rel(t) for t in tags]
    # other flavours, a draft, a prerelease and a snapshot never count
    rows += [_rel("17.1.0mcf-14.0.0-ucrt-r1"), _rel("17.1.0posix-14.0.0-msvcrt-r1"),
             _rel("17.2.0posix-14.0.0-ucrt-r1", draft=True),
             _rel("17.3.0posix-14.0.0-ucrt-r1", pre=True),
             _rel("18.0.0-snapshot20261201posix-ucrt")]
    return rows


class Transport:
    """webfetch's transport fetch(method, url, headers, body) for the frame."""

    def __init__(self, sha, releases, status=200):
        self.docs = {tc_pins.LUAJIT_URL: _branch(sha), tc_pins.WINLIBS_URL: releases}
        self.status = status
        self.calls = []

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url, dict(headers)))
        return self.status, {}, json.dumps(self.docs[url]).encode("utf-8")


def _sources(folder):
    folder.mkdir(parents=True)
    shutil.copyfile(ROOT / "tools" / "watch_sources" / "tc_pins.py", folder / "tc_pins.py")
    return folder


def _run(root, d, transport, now=NOW, **kw):
    return uw.run_due(root, now, fetch=transport, directory=d, ctx={"root": root}, **kw)


def _keys(root):
    return [(f["kind"], f["key"]) for f in uw.pending(root)]


def test_tc_pins_moved_pins_file_one_row_per_new_key(tmp_path):
    root = _root(tmp_path)
    d = _sources(tmp_path / "only")
    pins_before = (root / "config" / "tc_pins.json").read_bytes()
    transport = Transport(NEW_SHA, _releases(PIN_TAG, NEW_TAG))
    _run(root, d, transport)
    assert _keys(root) == [("luajitpin", NEW_SHA), ("winlibspin", NEW_TAG)]
    table = watch_rows.load(ROOT)
    rows = [watch_rows.render(table, f["kind"], f["tokens"], TODAY) for f in uw.pending(root)]
    assert [r[0] for r in rows] == ["LUAJIT-PIN-0123456789AB", "WINLIBS-16-2-0-14-0-0-R4"]
    for rid, text in rows:
        assert text.startswith(f"- [ ] {rid} (review) ")
        assert "BLOCKED: session" in text and text.endswith(f"filed {TODAY}.")
    # the next day's identical answers queue nothing new
    _run(root, d, transport, now=NOW + DAY)
    assert len(uw.pending(root)) == 2
    # once per 24 h: an hour later the source is not run
    calls = len(transport.calls)
    _run(root, d, transport, now=NOW + DAY + 3600)
    assert len(transport.calls) == calls == 4
    for method, url, headers in transport.calls:
        assert method == "GET" and url.startswith("https://api.github.com/repos/")
        assert "AshLight" in headers["User-Agent"] and "Cookie" not in headers
    for url in (tc_pins.LUAJIT_URL, tc_pins.WINLIBS_URL):
        watch_gate.check_url(tc_pins.SOURCE, url)
    assert (root / "config" / "tc_pins.json").read_bytes() == pins_before


def test_tc_pins_at_the_pin_or_older_files_nothing(tmp_path):
    root = _root(tmp_path)
    d = _sources(tmp_path / "only")
    older = "16.2.0posix-23.1.3-14.0.0-ucrt-r2"
    _run(root, d, Transport(PIN_SHA, _releases(older, PIN_TAG, "15.1.0posix-13.0.0-ucrt-r9")))
    assert uw.pending(root) == []
    assert uw.load_state(root)["sources"]["tc-pins"]["fails"] == 0


def test_tc_pins_web_data_off_or_halt_makes_no_request(tmp_path):
    d = _sources(tmp_path / "only")
    off = _root(tmp_path / "off", web_data=False)
    transport = Transport(NEW_SHA, _releases(NEW_TAG))
    _run(off, d, transport)
    assert transport.calls == [] and uw.pending(off) == []
    root = _root(tmp_path / "halt")
    halt = root / "ops" / "loop" / "control" / "HALT"
    halt.parent.mkdir(parents=True)
    halt.write_text("halt\n", encoding="ascii")
    _run(root, d, transport, halted=True)
    assert transport.calls == [] and uw.pending(root) == []
    # no root and no live flag: nothing read, nothing requested
    assert tc_pins.check({}, NOW, None, {}) == []
    halt.unlink()
    _run(root, d, transport, now=NOW + DAY)
    assert len(uw.pending(root)) == 2


@pytest.mark.parametrize("sha, releases, status, cause", [
    (NEW_SHA, [], 404, "status"),
    ("not-a-sha", [], 200, "shape"),
    (NEW_SHA, {"message": "x"}, 200, "shape"),
    (NEW_SHA, [_rel("17.1.0mcf-14.0.0-ucrt-r1")], 200, "shape"),
])
def test_tc_pins_bad_answer_fails_the_run(tmp_path, sha, releases, status, cause):
    root = _root(tmp_path)
    _run(root, _sources(tmp_path / "only"), Transport(sha, releases, status=status))
    rec = uw.load_state(root)["sources"]["tc-pins"]
    assert (rec["fails"], rec["cause"]) == (1, cause)
    assert uw.pending(root) == []


class Budget:
    cap = 100

    def readable(self):
        return True

    def used(self):
        return 0


def test_tc_pins_findings_are_filed_as_one_committed_row_each(tmp_path, monkeypatch):
    isolate_git(monkeypatch)
    root = _root(tmp_path)
    (root / "ROADMAP.md").write_text("# rows\n", encoding="ascii", newline="\n")
    (root / ".gitignore").write_text("ops/runtime/\nconfig/local.json\n",
                                     encoding="ascii", newline="\n")
    rows = root / "ops" / "loop" / "watch_rows"
    rows.mkdir(parents=True)
    shutil.copyfile(ROOT / "ops" / "loop" / "watch_rows" / "tc-pins.json",
                    rows / "tc-pins.json")
    for args in (["init", "-q", "-b", "main"], ["config", "core.autocrlf", "false"],
                 ["config", "commit.gpgsign", "false"], ["add", "-A"],
                 ["commit", "-q", "-m", "base"]):
        assert real_git(args, root).returncode == 0, args
    d = _sources(tmp_path / "only")
    transport = Transport(NEW_SHA, _releases(NEW_TAG))
    for day in (0, 1):
        _run(root, d, transport, now=NOW + day * DAY)
        watch_file.file_pending(root, NOW + day * DAY, real_git, Budget())
    filed = sorted(p.name for p in (root / "docs" / "roadmap" / "new").glob("*.md"))
    assert filed == ["LUAJIT-PIN-0123456789AB.md", "WINLIBS-16-2-0-14-0-0-R4.md"]
    assert real_git(["rev-list", "--count", "HEAD"], root).stdout.strip() == "3"
    assert uw.pending(root) == []


def test_tc_pins_reads_the_tracked_pins():
    sha, tag = tc_pins.pins_of(ROOT)
    assert tc_pins.SHA_RX.fullmatch(sha) and tc_pins.tag_of(tag)
