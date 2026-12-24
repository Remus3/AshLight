"""AUTO-07 (W11 of docs/plan/06, F-052): the launch gate source
tools/watch_sources/launch.py and its templates ops/loop/watch_rows/launch.json.

Hermetic: the source file is copied into a tmp folder and run through the
tools/upstream_watch.py frame with a fake clock on a scratch root; the
filing path (tools/watch_file.py) commits into a scratch git repository
under tmp_path with a real git. No socket is opened and nothing touches
the live tree."""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import roadmap  # noqa: E402
import upstream_watch as uw  # noqa: E402
import watch_file  # noqa: E402
import watch_rows  # noqa: E402

from installed_data_util import files, two_homes  # noqa: E402
from launch_watch_util import (  # noqa: E402
    SRC, Budget, _at, _git, _kinds, _ok, _record, _root, _sources, _tick)

DEPENDENTS = ("UTIL-10-DATA", "UTIL-10-NOTES", "UTIL-10-LOG")


def _write(root, rel, doc):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc), encoding="utf-8")


def _run_history(root, keys):
    run = {"started_at": 1000.0, "character": "Someone", "class": "Monk",
           "splits": [{"key": k, "label": f"Act {k[1:]}", "time_s": 600.0} for k in keys],
           "deaths": {}, "finished": False}
    _write(root, "ops/runtime/run_history.json",
           {"schema": 2, "characters": {"Someone": {"runs": [run]}}})


def _ledger(root, hits):
    _write(root, "ops/runtime/logshapes.json",
           {"schema": 1, "hits": {k: [n, "2026-12-11T10:00Z", "2026-12-11T11:00Z"]
                                  for k, n in hits.items()}, "shapes": {}})


# ---------------------------------------------------------------- tests

def test_clock_2026_12_10_flips_nothing(tmp_path):
    root, d = _root(tmp_path), _sources(tmp_path)
    _record(root, "repoe-fork", version="1.0.0.1", title="Version 1.0.0.1",
            preview=False, live_version="1.0.0.1")
    _record(root, "ggg-tree", version="1.0.0", title="1.0.0", preview=False,
            live_version="1.0.0")
    lines = _tick(root, d, _at(2026, 12, 10, 23))
    assert not any("failed" in ln for ln in lines), lines
    assert uw.pending(root) == []
    assert uw.load_state(root)["sources"]["launch"]["last_ok"]


def test_2026_12_11_with_a_1_0_0_record_flips_the_gate_once(tmp_path):
    root, d = _root(tmp_path, git=True), _sources(tmp_path)
    _record(root, "ggg-tree", version="1.0.0", title="tag 1.0.0", preview=False,
            live_version="1.0.0")
    now = _at(2026, 12, 11, 9)
    _tick(root, d, now)
    _tick(root, d, now + 600)
    assert _kinds(root) == [("launch", "gatepoe210", "poe2-10:ggg-tree:1.0.0")]

    # End to end: the queued finding becomes a committed done file.
    head = _ok(["rev-parse", "HEAD"], root).strip()
    lines = watch_file.file_pending(root, now + 900, _git, Budget())
    rel = "docs/roadmap/done/GATE-POE2-10.md"
    assert any(f"filed {rel}" in ln for ln in lines), lines
    assert _ok(["rev-parse", "HEAD^"], root).strip() == head
    assert _ok(["show", "--name-only", "--format=", "HEAD"], root).split() == [rel]
    assert (root / rel).read_text(encoding="ascii") == (
        " -- done 2026-12-11 (watch: launch poe2-10:ggg-tree:1.0.0)\n")
    assert _ok(["log", "-1", "--format=%s"], root).strip() == (
        "chore(roadmap): file GATE-POE2-10 (watch launch)")
    assert _ok(["status", "--short"], root).strip() == ""
    assert uw.pending(root) == []

    # Later ticks, a newer version included, file nothing more.
    _record(root, "repoe-fork", version="1.0.1.0", preview=False, live_version="1.0.1.0")
    _tick(root, d, now + 86400)
    assert uw.pending(root) == []
    assert watch_file.file_pending(root, now + 86400, _git, Budget()) == []
    assert _ok(["rev-list", "--count", "HEAD"], root).strip() == "2"


def test_gate_flip_makes_the_dependents_dispatchable(tmp_path):
    root, d = _root(tmp_path, git=True), _sources(tmp_path)
    before = roadmap.waits(roadmap.load_rows(root))
    assert all(r in before for r in DEPENDENTS), before

    _record(root, "repoe-fork", version="1.0.0.3", title="Version 1.0.0.3",
            preview=False, live_version="1.0.0.3")
    _run_history(root, ["G1", "G2", "G3", "G4", "G5"])
    now = _at(2026, 12, 12)
    _tick(root, d, now)
    assert sorted(k for _s, k, _k in _kinds(root)) == ["gateact5seen", "gatepoe210"]
    lines = watch_file.file_pending(root, now + 60, _git, Budget())
    assert sum("filed docs/roadmap/done/" in ln for ln in lines) == 2, lines

    rows = {r["id"]: r for r in roadmap.load_rows(root)}
    assert not rows["GATE-POE2-10"]["open"] and not rows["GATE-ACT5-SEEN"]["open"]
    after = roadmap.waits(list(rows.values()))
    for rid in DEPENDENTS:
        assert rows[rid]["open"] and rid not in after, (rid, after.get(rid))
        assert not roadmap.is_tagged(rows[rid])


def test_preview_title_flips_nothing(tmp_path):
    root, d = _root(tmp_path), _sources(tmp_path)
    _record(root, "ggg-tree", version="1.0.0", title="1.0.0 Preview", preview=True,
            live_version="0.5.5")
    _record(root, "repoe-fork", version="1.0.0.0", title="Version 1.0.0.0 Preview",
            preview=True, live_version="0.5.5.12")
    _tick(root, d, _at(2026, 12, 11))
    _tick(root, d, _at(2026, 12, 13))
    assert uw.pending(root) == []


def test_act_5_split_in_run_history_flips_gate_act5_seen(tmp_path):
    root, d = _root(tmp_path), _sources(tmp_path)
    _run_history(root, ["G1", "G2", "G3", "G4"])
    _ledger(root, {"area.act.G4": 3})
    _tick(root, d, _at(2026, 12, 11))
    assert uw.pending(root) == []

    _run_history(root, ["G1", "G2", "G3", "G4", "G5"])
    _tick(root, d, _at(2026, 12, 11, 13))
    _tick(root, d, _at(2026, 12, 11, 14))
    assert _kinds(root) == [("launch", "gateact5seen", "act5-seen:run-history")]


def test_ledger_act_5_hit_flips_it_when_run_history_is_off(tmp_path):
    root, d = _root(tmp_path), _sources(tmp_path)
    _ledger(root, {"area.act.G4": 9, "area.act.C5": 0})
    _tick(root, d, _at(2026, 12, 11))
    assert uw.pending(root) == []
    assert not (root / "ops/runtime/run_history.json").exists()

    _ledger(root, {"area.act.G4": 9, "area.act.G5": 1})
    _tick(root, d, _at(2026, 12, 11, 13))
    _tick(root, d, _at(2026, 12, 11, 14))
    assert _kinds(root) == [("launch", "gateact5seen", "act5-seen:ledger")]


@pytest.mark.parametrize("name, key", [("run_history.json", "act5-seen:run-history"),
                                       ("logshapes.json", "act5-seen:ledger")])
def test_live_tick_reads_act_5_from_the_installed_copy(tmp_path, monkeypatch, name, key):
    """LIVE-DATA-INSTALLED: play runs on the installed copy, so on the live
    root its run history and ledger count too, read only."""
    root, d = _root(tmp_path), _sources(tmp_path)
    _run_history(root, ["G1"])
    _ledger(root, {"area.act.G1": 3})
    src = tmp_path / "src"
    _run_history(src, ["G1", "G5"])
    _ledger(src, {"area.act.G5": 1})
    _repo, _runtime, data = two_homes(tmp_path, monkeypatch)
    shutil.copyfile(src / "ops/runtime" / name, data / name)
    before = files(data)

    _tick(root, d, _at(2026, 12, 11))  # not live: the copy is not looked at
    assert uw.pending(root) == []
    for hour in (13, 14):
        uw.run_due(root, _at(2026, 12, 11, hour), directory=d,
                   ctx={"root": root, "live": True})
    assert _kinds(root) == [("launch", "gateact5seen", key)]
    assert files(data) == before


def test_three_days_past_with_no_signal_files_launch_check_once(tmp_path):
    root, d = _root(tmp_path, git=True), _sources(tmp_path)
    _record(root, "repoe-fork", version="0.5.5.12", preview=False, live_version="0.5.5.12")
    for day in (11, 12, 13):
        _tick(root, d, _at(2026, 12, day, 23))
    assert uw.pending(root) == []

    now = _at(2026, 12, 14, 8)
    _tick(root, d, now)
    _tick(root, d, now + 3600)
    assert _kinds(root) == [("launch", "launchcheck", "no-signal")]
    lines = watch_file.file_pending(root, now + 3700, _git, Budget())
    rel = "docs/roadmap/new/LAUNCH-CHECK-20261214.md"
    assert any(f"filed {rel}" in ln for ln in lines), lines
    text = (root / rel).read_text(encoding="ascii")
    assert text.startswith("- [ ] LAUNCH-CHECK-20261214 (review) The 1.0 date passed")
    assert "BLOCKED: session. SOURCE: watch launch no-signal, filed 2026-12-14." in text

    for day in (15, 16):
        _tick(root, d, _at(2026, 12, day))
    assert uw.pending(root) == []
    assert watch_file.file_pending(root, _at(2026, 12, 16, 13), _git, Budget()) == []


def test_source_makes_no_request(tmp_path):
    src = uw.normalize(uw.discover(_sources(tmp_path))[0])
    assert src["name"] == "launch" and src["hosts"] == [] and src["urls"] == []
    assert src["local"] and not uw.is_network(src)
    text = SRC.read_text(encoding="ascii")
    for word in ("http://", "https://", "import urllib", "import socket",
                 "import subprocess", "webfetch", "fetch("):
        assert word not in text, word

    # Web data off: the local source still runs every tick, the transport is
    # never called, and a fetch it might try is refused by the frame.
    root, d = _root(tmp_path), _sources(tmp_path)
    calls = []

    def transport(method, url, headers, body=None):
        calls.append(url)
        return 200, {}, b"[]"

    _record(root, "repoe-fork", version="1.0.0.1", preview=False, live_version="1.0.0.1")
    _tick(root, d, _at(2026, 12, 11), transport)
    assert calls == []
    assert [k for _s, k, _k in _kinds(root)] == ["gatepoe210"]

    # Without a root (and not live) it reads nothing and finds nothing.
    mod = __import__("importlib").import_module("watch_sources.launch")
    state = {"data": {}}
    assert mod.check(state, _at(2026, 12, 20), None, {}) == []


def test_launch_templates_render():
    table = watch_rows.load(ROOT)
    for kind in ("gatepoe210", "gateact5seen", "launchcheck"):
        assert table[kind]["source"] == "launch"
    assert watch_rows.render_samples(table)["launchcheck"][0] == "LAUNCH-CHECK-20260101"
    assert table["gatepoe210"]["id"] == "GATE-POE2-10"
    assert table["gateact5seen"]["id"] == "GATE-ACT5-SEEN"
