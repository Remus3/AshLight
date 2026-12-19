"""UPG-NODE-CI-PIN-WATCH (decision 0069 amendment 2026-12-19): the 'node'
watcher source. Every read is an injected fetch or transport over fixtures in
tmp_path: no request."""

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
from watch_sources import node  # noqa: E402

NOW = _dt.datetime(2026, 12, 19, 12, 0).timestamp()
TODAY = "2026-12-19"
PIN = "22.12.0"
FAR = "2027-04-30"   # more than 90 days after TODAY
NEAR = "2027-02-01"  # less than 90 days after TODAY
WORKFLOWS = ("ci.yml", "release.yml", "release-dry.yml", "watch.yml")


def _root(tmp_path, web_data=True):
    root = tmp_path / "root"
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "local.json").write_text(
        json.dumps({"web_data": web_data}), encoding="ascii")
    wf = root / ".github" / "workflows"
    wf.mkdir(parents=True, exist_ok=True)
    for name in WORKFLOWS:
        lines = ["jobs:", "  first:", "    steps:", "      - with:",
                 f'          node-version: "{PIN}"']
        if name == "ci.yml":
            lines += ["  newest:", "    steps:", "      - with:", '          node-version: "24"']
        text = "\n".join(lines) + "\n"
        (wf / name).write_bytes(text.encode("ascii"))
    return root


def _snapshot(root):
    wf = root / ".github" / "workflows"
    return {p.name: p.read_bytes() for p in sorted(wf.iterdir())}


def _index(*vers):
    return [{"version": "v" + v, "date": "2026-12-01", "lts": False, "files": []}
            for v in vers]


def _schedule(end):
    return {"v20": {"start": "2023-04-18", "end": "2026-04-30"},
            "v22": {"start": "2024-04-24", "end": end},
            "v24": {"start": "2025-05-06", "end": "2028-04-30"}}


class Fetch:
    def __init__(self, vers, end=FAR, status=200):
        self.docs = {node.INDEX_URL: _index(*vers), node.SCHEDULE_URL: _schedule(end)}
        self.status = status
        self.calls = []

    def __call__(self, url, etag=None):
        self.calls.append(url)
        return self.status, {}, json.dumps(self.docs[url]).encode("utf-8")


class Transport:
    def __init__(self, vers, end=FAR):
        self.inner = Fetch(vers, end)
        self.calls = []

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url, dict(headers)))
        return self.inner(url)


def _sources(folder):
    folder.mkdir(parents=True)
    shutil.copyfile(ROOT / "tools" / "watch_sources" / "node.py", folder / "node.py")
    return folder


def _check(fetch, root, ctx=None):
    return node.check({}, NOW, fetch, dict(ctx or {}, root=root))


def test_newer_patch_of_the_pinned_major_is_one_finding(tmp_path):
    root = _root(tmp_path)
    before = _snapshot(root)
    fetch = Fetch(["24.1.0", "22.12.1", "22.13.1", PIN, "22.11.0", "20.99.0"])
    found = _check(fetch, root)
    assert [(f["kind"], f["key"]) for f in found] == [("nodebump", "22.13.1")]
    assert found[0]["tokens"] == {"MAJ": "22", "MIN": "13", "PAT": "1",
                                  "version": "22.13.1", "pin": PIN}
    assert fetch.calls == [node.INDEX_URL, node.SCHEDULE_URL]
    rid, text = watch_rows.render(watch_rows.load(ROOT), "nodebump", found[0]["tokens"], TODAY)
    assert rid == "NODE-22-13-1"
    assert text.startswith("- [ ] NODE-22-13-1 (data) ") and "BLOCKED" not in text
    assert _snapshot(root) == before


def test_end_of_life_inside_90_days_is_one_finding(tmp_path):
    root = _root(tmp_path)
    found = _check(Fetch([PIN], end=NEAR), root)
    assert [(f["kind"], f["key"]) for f in found] == [("nodeeol", "eol-22")]
    assert found[0]["tokens"] == {"MAJ": "22", "eol": NEAR, "pin": PIN}
    rid, text = watch_rows.render(watch_rows.load(ROOT), "nodeeol", found[0]["tokens"], TODAY)
    assert rid == "NODE-EOL-22"
    assert " BLOCKED: session." in text


@pytest.mark.parametrize("days,expected", [(91, 0), (90, 1), (-5, 1)])
def test_end_of_life_edge(tmp_path, days, expected):
    end = (_dt.date(2026, 12, 19) + _dt.timedelta(days=days)).isoformat()
    assert len(_check(Fetch([PIN], end=end), _root(tmp_path))) == expected


def test_current_pin_finds_nothing(tmp_path):
    root = _root(tmp_path)
    assert _check(Fetch(["24.1.0", PIN, "22.11.0"]), root) == []


def test_web_data_off_and_halt_make_no_request(tmp_path):
    d = _sources(tmp_path / "only")
    off = _root(tmp_path / "off", web_data=False)
    transport = Transport(["22.13.1"], end=NEAR)
    uw.run_due(off, NOW, fetch=transport, directory=d, ctx={"root": off})
    assert transport.calls == [] and uw.pending(off) == []

    root = _root(tmp_path / "halt")
    halt = root / "ops" / "loop" / "control" / "HALT"
    halt.parent.mkdir(parents=True)
    halt.write_text("halt\n", encoding="ascii")
    uw.run_due(root, NOW, halted=True, fetch=transport, directory=d, ctx={"root": root})
    assert transport.calls == [] and uw.pending(root) == []
    fetch = Fetch(["22.13.1"])
    halt.unlink()
    assert _check(fetch, root, ctx={"halted": True}) == [] and fetch.calls == []
    assert node.check({}, NOW, fetch, {}) == [] and fetch.calls == []


def test_frame_reads_two_urls_once_a_day_and_edits_nothing(tmp_path):
    root = _root(tmp_path)
    before = _snapshot(root)
    d = _sources(tmp_path / "only")
    srcs = uw.discover(d)
    assert [s["name"] for s in srcs] == ["node"] and uw.is_network(srcs[0])
    assert srcs[0]["cadence_s"] == 24 * 3600
    for url in node.SOURCE["urls"]:
        watch_gate.check_url(srcs[0], url)
    transport = Transport(["22.13.1", PIN], end=NEAR)
    uw.run_due(root, NOW, fetch=transport, directory=d, ctx={"root": root})
    uw.run_due(root, NOW + 3600, fetch=transport, directory=d, ctx={"root": root})
    assert [u for _m, u, _h in transport.calls] == [node.INDEX_URL, node.SCHEDULE_URL]
    for method, _url, headers in transport.calls:
        assert method == "GET"
        assert "AshLight" in headers["User-Agent"] and "node watch" in headers["User-Agent"]
        assert "Cookie" not in headers
    assert [f["key"] for f in uw.pending(root)] == ["22.13.1", "eol-22"]
    assert _snapshot(root) == before


def test_bad_answers_fail_the_run(tmp_path):
    root = _root(tmp_path)
    with pytest.raises(uw.SourceError) as err:
        _check(Fetch([PIN], status=404), root)
    assert err.value.cause == "status"
    fetch = Fetch([PIN])
    fetch.docs[node.SCHEDULE_URL] = {"v24": {"end": FAR}}
    with pytest.raises(uw.SourceError) as err:
        _check(fetch, root)
    assert err.value.cause == "shape"


def test_the_real_workflows_name_one_exact_pin():
    assert node.pin_of(ROOT) is not None


def test_the_raw_host_exception_is_one_exact_listed_url():
    listed = {"urls": [node.SCHEDULE_URL]}
    watch_gate.check_url(listed, node.SCHEDULE_URL)
    with pytest.raises(watch_gate.UrlNotAllowed):
        watch_gate.check_url({"urls": []}, node.SCHEDULE_URL)
    other = "https://raw.githubusercontent.com/nodejs/Release/main/README.md"
    with pytest.raises(watch_gate.UrlNotAllowed):
        watch_gate.check_url({"urls": [other]}, other)
