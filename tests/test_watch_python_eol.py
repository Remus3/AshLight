"""UPG-CI-PYTHON-LINE-EOL (decision 0069 amendment 2026-12-23): the
'python-eol' watcher source. Every read is an injected fetch or transport
over fixtures in tmp_path: no request."""

import datetime as _dt
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import upstream_watch as uw  # noqa: E402
import watch_gate  # noqa: E402
import watch_rows  # noqa: E402
from watch_sources import python_eol as pe  # noqa: E402

END = _dt.date(2027, 10, 1)  # "2027-10" is read as its first day


def _at(days_before):
    day = END - _dt.timedelta(days=days_before)
    return _dt.datetime(day.year, day.month, day.day, 12, 0).timestamp()


def _root(tmp_path, web_data=True, python="3.11.9"):
    root = tmp_path / "root"
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "local.json").write_text(
        json.dumps({"web_data": web_data}), encoding="ascii")
    (root / pe.TOOLCHAIN_REL).write_text(
        json.dumps({"python": python, "zlib_runtime": "1.3.1"}), encoding="ascii")
    wf = root / ".github" / "workflows"
    wf.mkdir(parents=True, exist_ok=True)
    (wf / "ci.yml").write_bytes(b'          python-version: "3.11"\n')
    return root


def _snapshot(root):
    files = [root / pe.TOOLCHAIN_REL, root / ".github" / "workflows" / "ci.yml"]
    return [p.read_bytes() for p in files]


def _cycle(end="2027-10"):
    return {"3.12": {"branch": "3.12", "status": "security", "end_of_life": "2028-10"},
            "3.11": {"branch": "3.11", "status": "security", "end_of_life": end},
            "3.7": {"branch": "3.7", "status": "end-of-life", "end_of_life": "2023-06-27"}}


class Transport:
    """Serves as the check's fetch(url) and as the gate's transport."""

    def __init__(self, doc=None, status=200):
        self.body = json.dumps(_cycle() if doc is None else doc).encode("utf-8")
        self.status = status
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        return self.status, {}, self.body


def _only(tmp_path):
    folder = tmp_path / "only"
    folder.mkdir(parents=True)
    shutil.copyfile(ROOT / "tools" / "watch_sources" / "python_eol.py",
                    folder / "python_eol.py")
    return folder


def _run(root, now, transport, folder, **kw):
    uw.run_due(root, now, fetch=transport, directory=folder, ctx={"root": root}, **kw)


def _check(fetch, root, now, **ctx):
    return pe.check({}, now, fetch, dict(ctx, root=root))


def test_silent_at_181_days_one_finding_at_180_none_on_the_next_run(tmp_path):
    root, folder, web = _root(tmp_path), _only(tmp_path), Transport()
    before = _snapshot(root)
    _run(root, _at(181), web, folder)
    assert len(web.calls) == 1 and uw.pending(root) == []
    _run(root, _at(181) + 3600, web, folder)
    assert len(web.calls) == 1  # once per 24 h
    _run(root, _at(180) + 60, web, folder)
    assert len(web.calls) == 2
    assert [(f["source"], f["kind"], f["key"]) for f in uw.pending(root)] == [
        ("python-eol", "pythoneol", "eol-3.11")]
    _run(root, _at(178), web, folder)
    assert len(web.calls) == 3 and len(uw.pending(root)) == 1
    for method, url, headers, *_body in web.calls:
        assert (method, url) == ("GET", pe.CYCLE_URL)
        assert "AshLight" in headers["User-Agent"]
        assert "python eol watch" in headers["User-Agent"]
        assert "Cookie" not in headers
    assert _snapshot(root) == before


@pytest.mark.parametrize("days,count", [(181, 0), (180, 1), (0, 1), (-30, 1)])
def test_lead_time_edge(tmp_path, days, count):
    assert len(_check(Transport(), _root(tmp_path), _at(days))) == count


def test_the_finding_renders_one_session_only_row(tmp_path):
    found = _check(Transport(), _root(tmp_path), _at(180))
    assert found[0]["tokens"] == {"MAJ": "3", "MIN": "11", "eol": "2027-10-01",
                                  "pin": "3.11.9"}
    rid, text = watch_rows.render(watch_rows.load(ROOT), found[0]["kind"],
                                  found[0]["tokens"], "2027-04-04")
    assert rid == "PYTHON-EOL-3-11"
    assert " BLOCKED: session." in text and "2027-10-01" in text


def test_end_date_forms():
    assert pe.end_of(_cycle(), "3.11") == END
    assert pe.end_of(_cycle(), "3.7") == _dt.date(2023, 6, 27)


@pytest.mark.parametrize("doc", [
    {"3.12": {"end_of_life": "2028-10"}}, {"3.11": "2027-10"}, {"3.11": {}},
    _cycle("2027-13"), _cycle("soon"), _cycle(2027), [], "text"])
def test_missing_branch_or_unknown_shape_fails_with_a_shape_cause(tmp_path, doc):
    with pytest.raises(uw.SourceError) as err:
        _check(Transport(doc), _root(tmp_path), _at(180))
    assert err.value.cause == "shape"


def test_missing_branch_is_recorded_by_the_frame(tmp_path):
    root = _root(tmp_path, python="3.99.1")
    _run(root, _at(180), Transport(), _only(tmp_path))
    rec = uw.load_state(root)["sources"]["python-eol"]
    assert rec["cause"] == "shape" and rec["fails"] == 1
    assert uw.pending(root) == []


def test_moved_file_and_no_json_fail_the_run(tmp_path):
    root = _root(tmp_path)
    with pytest.raises(uw.SourceError) as err:
        _check(Transport(status=404), root, _at(180))
    assert err.value.cause == "status"
    web = Transport()
    web.body = b"<html>"
    with pytest.raises(uw.SourceError) as err:
        _check(web, root, _at(180))
    assert err.value.cause == "shape"


def test_no_request_while_web_data_is_off_or_halted(tmp_path):
    web, folder = Transport(), _only(tmp_path)
    off = _root(tmp_path / "off", web_data=False)
    _run(off, _at(180), web, folder)
    assert web.calls == [] and uw.pending(off) == []

    root = _root(tmp_path / "halt")
    halt = root / pe.HALT_REL
    halt.parent.mkdir(parents=True)
    halt.write_text("halt\n", encoding="ascii")
    _run(root, _at(180), web, folder, halted=True)
    assert _check(web, root, _at(180)) == []
    halt.unlink()
    assert _check(web, root, _at(180), halted=True) == []
    assert pe.check({}, _at(180), web, {}) == []
    assert web.calls == [] and uw.pending(root) == []


def test_no_readable_toolchain_pin_makes_no_request(tmp_path):
    root, web = _root(tmp_path), Transport()
    (root / pe.TOOLCHAIN_REL).unlink()
    assert _check(web, root, _at(180)) == [] and web.calls == []
    root = _root(tmp_path, python="3.11")
    with pytest.raises(uw.SourceError) as err:
        _check(web, root, _at(180))
    assert err.value.cause == "shape" and web.calls == []


def test_the_real_tree_names_a_branch():
    assert pe.LINE_RX.fullmatch(pe.pin_of(ROOT))


def test_only_the_one_listed_address_passes_the_gate():
    assert pe.SOURCE["urls"] == [pe.CYCLE_URL]
    watch_gate.check_url(pe.SOURCE, pe.CYCLE_URL)
    with pytest.raises(watch_gate.UrlNotAllowed):
        watch_gate.check_url({"urls": []}, pe.CYCLE_URL)
    other = pe.CYCLE_URL.replace("release-cycle.json", "branches.csv")
    assert other != pe.CYCLE_URL
    with pytest.raises(watch_gate.UrlNotAllowed):
        watch_gate.check_url({"urls": [other]}, other)
