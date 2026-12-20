"""RUN-BUDGET-LOG-CORE (F-032, OPEN-03, OVL-BUDGET; research 0048 R4):
server/al/budgetlog.py and server/al/plug/budget.py.

A test core writes its budget log under its tmp runtime dir, never the
sidecar. No process is started, listed or opened: the own-process read and
the luajit figures are faked; the client's figures come from a tmp
overlay-state.json in app/metrics.js's schema 1 shape.
"""

import datetime
import json
import os
import subprocess
import sys
import time

import pytest

from ci_timing import skip_if_ci_timing
from server.al import budgetlog, diag, metrics
from server.al.core import Core
from server.al.plug import budget
from srcpaths import ROOT

FAKE_PROC = {"working_set_mb": 48.0, "cpu_s": 2.5, "threads": 9}
FAKE_LUAJIT = {"luajit_mb": 300.0, "luajit_peak_mb": 420.0, "luajit_cpu_s": 4.0}


@pytest.fixture(autouse=True)
def _fake_own(monkeypatch):
    monkeypatch.setattr(metrics, "own_process", lambda: dict(FAKE_PROC))
    monkeypatch.setattr(budgetlog, "luajit_footprint", lambda: None)


@pytest.fixture
def core(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    c = Core(runtime=tmp_path / "rt", log_path=str(log), tail=False)
    yield c
    c.close()


def _utc(ts):
    return (datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)
            .strftime("%Y-%m-%dT%H:%M:%S.000Z"))


def client_doc(updated, shown=True, companion=False, procs=2, ws_kb=150 * 1024,
               priv_kb=90 * 1024, tab_cpu=0.05):
    tabs = 2 if companion else 1
    return {"schema": 1, "updated": _utc(updated), "period_s": 60,
            "processes": procs, "working_set_kb": ws_kb, "private_kb": priv_kb,
            "cpu_pct": 0.3,
            "by_type": {"browser": {"count": 1, "working_set_kb": 60000,
                                    "private_kb": 30000, "cpu_pct": 0.1},
                        "tab": {"count": tabs, "working_set_kb": 50000,
                                "private_kb": 40000, "cpu_pct": tab_cpu}},
            "overlay_shown": shown, "companion_open": companion}


def write_client(runtime, doc):
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / budgetlog.CLIENT_FILE).write_text(json.dumps(doc), encoding="ascii")


def clean_rows(n=5):
    rows = []
    for i in range(n):
        client = budgetlog.client_figures(client_doc(1000.0 + i), 1000.0 + i)[0]
        rows.append(budgetlog.make_row(1000 + 60 * i, FAKE_PROC, None, client,
                                       ["game_active", "overlay_shown"]))
    return rows


def write_log(path, rows):
    log = budgetlog.BudgetLog(path)
    for r in rows:
        assert log.append(r)
    return log


def test_replayed_log_with_a_breach_fails_and_clean_passes(tmp_path):
    clean = tmp_path / "clean.jsonl"
    write_log(clean, clean_rows())
    lines, rc = budgetlog.report(budgetlog.read_rows(clean))
    assert rc == 0, lines
    assert budgetlog.check(budgetlog.read_rows(clean)) == []

    # one replayed row per budget, each over its limit
    over = clean_rows(1)
    fat = budgetlog.client_figures(client_doc(0.0, ws_kb=230 * 1024), 0.0)[0]
    over.append(budgetlog.make_row(2000, FAKE_PROC, None, fat, ["game_active"]))
    busy = budgetlog.client_figures(client_doc(0.0, tab_cpu=0.5), 0.0)[0]
    over.append(budgetlog.make_row(2060, FAKE_PROC, None, busy, ["game_active"]))
    over.append(budgetlog.make_row(2120, FAKE_PROC,
                                   {"luajit_mb": 700.0, "luajit_peak_mb": 800.0},
                                   None, ["game_active", "calc_on"]))
    open_ok = budgetlog.client_figures(client_doc(0.0, companion=True, procs=3,
                                                  ws_kb=250 * 1024), 0.0)[0]
    over.append(budgetlog.make_row(2150, FAKE_PROC, {"luajit_mb": 170.0}, open_ok,
                                   ["game_active", "companion_open"]))
    many = budgetlog.client_figures(client_doc(0.0, companion=True, procs=4), 0.0)[0]
    over.append(budgetlog.make_row(2180, FAKE_PROC, None, many,
                                   ["game_active", "companion_open"]))
    bad = tmp_path / "breach.jsonl"
    write_log(bad, over)
    rows = budgetlog.read_rows(bad)
    lines, rc = budgetlog.report(rows)
    assert rc == 1, lines
    got = {(b["budget"], b["field"]) for b in budgetlog.check(rows)}
    assert ("B10", "ws_mb") in got
    assert ("B18", "total_mb") in got  # 48 + 250 + 170 with the calc tag off
    assert ("B12", "overlay_cpu_pct") in got
    assert ("B17", "luajit_peak_mb") in got
    assert ("B11", "processes") in got
    assert not any(b["row"] == 0 for b in budgetlog.check(rows))
    # B12 is wider inside a map; B9 only for a row that carries it
    inmap = budgetlog.make_row(1, FAKE_PROC, None, busy, ["game_active", "in_map"])
    assert budgetlog.check([inmap]) == []
    assert budgetlog.check([{"tags": [], "supervisor_mb": 36}])[0]["budget"] == "B9"


def test_rows_are_tagged_from_state_never_a_process_check(core, monkeypatch, tmp_path):
    import subprocess as sp

    def refuse(*a, **k):
        raise AssertionError("the budget log never starts or lists a process")

    monkeypatch.setattr(sp, "Popen", refuse)
    monkeypatch.setattr(sp, "run", refuse)
    monkeypatch.setattr(os, "listdir", refuse)
    monkeypatch.setattr(os, "scandir", refuse)
    sampler = core.budget_sampler

    # no client file, nothing going on
    row = sampler.sample()
    assert row["tags"] == ["game_active"] and row["client"] is None

    # game idle and calc on come from the core's own state and config
    core.state.tailer["consented"] = True
    core.state.tailer["idle"] = True
    monkeypatch.setattr(core, "tc_calc_enabled", lambda: True)
    write_client(core.runtime, client_doc(time.time(), shown=True, companion=True,
                                          procs=3))
    row = sampler.sample()
    assert row["tags"] == ["game_idle", "overlay_shown", "companion_open", "calc_on"]
    assert row["client"]["processes"] == 3
    assert row["client"]["overlay_cpu_pct"] is None  # two renderers: not split

    # in a map: from the map session of the state snapshot
    core.state.tailer["idle"] = False
    real = core.state.snapshot

    def snap():
        s = real()
        s["maps"] = dict(s.get("maps") or {}, current={"inside": True})
        return s

    monkeypatch.setattr(core.state, "snapshot", snap)
    write_client(core.runtime, client_doc(time.time(), shown=False))
    row = sampler.sample()
    assert row["tags"] == ["game_active", "in_map", "calc_on"]
    assert row["client"]["overlay_cpu_pct"] == 0.05

    # a stale or foreign client file is not used
    write_client(core.runtime, client_doc(time.time() - 600))
    assert sampler.sample()["client"] is None
    write_client(core.runtime, dict(client_doc(time.time()), schema=2))
    assert sampler.sample()["client"] is None

    # static: no process scan, list or open in the two modules
    for rel in ("server/al/budgetlog.py", "server/al/plug/budget.py"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for word in ("OpenProcess", "Toolhelp32", "EnumProcesses", "tasklist",
                     "Get-Process", "wmic", "from . import procs", "import procs",
                     "FindWindow", "EnumWindows"):
            assert word not in text, (rel, word)


def test_luajit_figures_need_no_bridge_import(monkeypatch):
    monkeypatch.undo()  # the real luajit_footprint
    before = set(sys.modules)
    assert budgetlog.luajit_footprint() is None or sys.platform == "win32"
    assert set(sys.modules) - before == set()


def test_file_stops_at_1_mb_oldest_dropped(tmp_path):
    path = tmp_path / "budget.jsonl"
    log = budgetlog.BudgetLog(path)
    client = budgetlog.client_figures(client_doc(0.0), 0.0)[0]
    n = 0
    written = 0
    while written < budgetlog.MAX_BYTES * 1.3:
        row = budgetlog.make_row(10_000 + n, FAKE_PROC, FAKE_LUAJIT, client,
                                 ["game_active", "in_map", "overlay_shown"])
        assert log.append(row)
        written += len(json.dumps(row, separators=(",", ":"))) + 1
        n += 1
        assert path.stat().st_size <= budgetlog.MAX_BYTES
    rows = budgetlog.read_rows(path)
    ats = [r["at"] for r in rows]
    assert ats == sorted(ats) and ats[-1] == 10_000 + n - 1
    assert ats[0] > 10_000  # the oldest went first
    assert path.read_bytes().endswith(b"\n")
    assert not path.with_name(path.name + ".tmp").exists()


def test_no_row_holds_a_path_name_or_pid(core, monkeypatch):
    monkeypatch.setattr(budgetlog, "luajit_footprint", lambda: dict(FAKE_LUAJIT))
    core.state.character = "Zzqcharname"
    write_client(core.runtime, client_doc(time.time()))
    core.budget_sampler.next_at = 0.0
    row = core.budget_sampler.due()
    assert row is not None
    text = core.budget_log.path.read_text(encoding="ascii")
    assert text.count("\n") == 1
    stored = json.loads(text)
    assert set(stored) <= set(budgetlog.ROW_KEYS)

    def leaves(v):
        if isinstance(v, dict):
            for x in v.values():
                yield from leaves(x)
        elif isinstance(v, list):
            for x in v:
                yield from leaves(x)
        else:
            yield v

    pid = os.getpid()
    for v in leaves(stored):
        if isinstance(v, str):
            assert v in budgetlog.TAGS, v
        else:
            assert v is None or isinstance(v, (int, float)), v
            assert v != pid
    for bad in ("Zzqcharname", "\\", "/", "Client.txt", str(core.runtime)):
        assert bad not in text, bad
    # the writer refuses any free text
    with pytest.raises(ValueError):
        budgetlog.clean_row(dict(row, tags=["zzq" + "\\" + "x"]))
    with pytest.raises(ValueError):
        budgetlog.clean_row(dict(row, core_mb="x"))
    with pytest.raises(ValueError):
        budgetlog.clean_row(dict(row, pid=pid))
    # a test core writes under its runtime, never the sidecar
    assert core.budget_log.path.parent == core.runtime


@pytest.mark.timing
def test_sampler_cost_under_budget(core):
    """research 0048 R4: the sampler adds under 0.01 percent CPU, i.e.
    under 6 ms of CPU per one-minute row; between rows a tick is a compare."""
    write_client(core.runtime, client_doc(time.time()))
    sampler = core.budget_sampler
    sampler.next_at = time.monotonic() + 3600
    t0 = time.process_time()
    for _ in range(2000):
        assert sampler.due() is None
    idle_ms = (time.process_time() - t0) * 1000 / 2000
    n = 100
    t0 = time.process_time()
    for _ in range(n):
        sampler.next_at = 0.0
        assert sampler.due() is not None
    per_row_ms = (time.process_time() - t0) * 1000 / n
    assert len(budgetlog.read_rows(core.budget_log.path)) == n
    skip_if_ci_timing("budget row CPU ms", round(per_row_ms, 3))
    assert per_row_ms < 6.0, per_row_ms
    assert idle_ms < 0.05, idle_ms


def test_check_command_counts_rows_per_tag_and_exits_1_on_breach(tmp_path, capsys):
    clean = tmp_path / "clean.jsonl"
    rows = clean_rows(3)
    rows.append(budgetlog.make_row(5000, FAKE_PROC, None, None, ["game_idle"]))
    write_log(clean, rows)
    assert budgetlog.main(["check", "--file", str(clean)]) == 0
    out = capsys.readouterr().out
    assert "rows: 4" in out
    assert "tag game_active: 3" in out and "tag game_idle: 1" in out
    assert "tag overlay_shown: 3" in out and "tag calc_on: 0" in out

    bad = tmp_path / "bad.jsonl"
    fat = budgetlog.client_figures(client_doc(0.0, ws_kb=260 * 1024), 0.0)[0]
    write_log(bad, [budgetlog.make_row(1, FAKE_PROC, None, fat, ["game_active"])])
    assert budgetlog.main(["check", "--file", str(bad)]) == 1
    out = capsys.readouterr().out
    assert "breach B10 row 0: ws_mb" in out

    # no row: exit 1
    assert budgetlog.main(["check", "--file", str(tmp_path / "none.jsonl")]) == 1
    assert "no row" in capsys.readouterr().out

    # the -m entry point
    proc = subprocess.run([sys.executable, "-m", "server.al.budgetlog", "check",
                           "--file", str(bad)], cwd=ROOT, capture_output=True,
                          text=True, timeout=60)
    assert proc.returncode == 1 and "breach B10" in proc.stdout


def test_check_since_keeps_rows_from_that_utc_day_on(tmp_path, capsys):
    day = datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc).timestamp()
    fat = budgetlog.client_figures(client_doc(0.0, ws_kb=260 * 1024), 0.0)[0]
    log = tmp_path / "since.jsonl"
    write_log(log, [
        budgetlog.make_row(day - 1, FAKE_PROC, None, fat, ["game_active"]),
        budgetlog.make_row(day, FAKE_PROC, None, None, ["game_active", "in_map"]),
        budgetlog.make_row(day + 60, FAKE_PROC, None, None, ["game_active", "in_map"]),
    ])
    assert budgetlog.main(["check", "--file", str(log)]) == 1  # the old breach
    capsys.readouterr()
    assert budgetlog.main(["check", "--file", str(log), "--since", "2026-12-01"]) == 0
    out = capsys.readouterr().out
    assert "rows: 2" in out and "tag in_map: 2" in out
    assert budgetlog.main(["check", "--file", str(log), "--since", "2027-01-01"]) == 1
    assert "no row" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        budgetlog.main(["check", "--file", str(log), "--since", "yesterday"])


def test_checks_row_says_ashlight_uses_n_mb(core):
    f = core.diag_facts()
    assert f["budget_mb"] is None
    assert not any(r["id"] == budget.ROW_ID for r in diag.checks(f, time.time()))
    write_client(core.runtime, client_doc(time.time()))
    core.budget_sampler.next_at = 0.0
    core.tick_all()
    rows = [r for r in diag.checks(core.diag_facts(), time.time())
            if r["id"] == budget.ROW_ID]
    assert len(rows) == 1
    assert rows[0]["status"] == "pass"
    assert rows[0]["detail"] == "AshLight uses 198 MB."  # 48 core + 150 client
    over = budget.rows({"budget_mb": 400.0, "budget_over": ["B18"]}, 0.0)
    assert over["status"] == "note" and over["detail"].startswith("AshLight uses 400 MB.")


# RUN-BUDGET-TESTS-LIVE (F-108, research 0048 R4 / R6): the real budget log,
# opt-in. AL_BUDGET_LOG_LIVE=1 reads the log the core writes on this host
# (AL_BUDGET_LOG names another file); it is resolved at import, before any
# test points the sidecar at a tmp dir. Only read, never written.
LIVE_BUDGET_LOG = os.environ.get("AL_BUDGET_LOG_LIVE") == "1"
LIVE_BUDGET_FILE = (os.environ.get("AL_BUDGET_LOG") or str(budgetlog.default_file())
                    if LIVE_BUDGET_LOG else None)
LIVE_BUDGET_IDS = ("B9", "B10", "B11", "B12", "B17", "B18")


def test_log_rows_inside_b9_to_b12_b17_b18(tmp_path):
    """research 0048: every row of the budget log is inside B9 to B12, B17
    and B18. Always: the checker knows exactly those budgets and flags a
    row over each of them (one replayed row per budget). Opt-in
    (AL_BUDGET_LOG_LIVE=1): the host's real log holds a row and no
    breach."""
    assert tuple(sorted(budgetlog.BUDGETS, key=lambda k: int(k[1:]))) == LIVE_BUDGET_IDS
    edge = budgetlog.client_figures(client_doc(0.0, companion=True, procs=3,
                                               ws_kb=383 * 1024), 0.0)[0]
    inside = [{"tags": [], "supervisor_mb": 34.9},
              budgetlog.make_row(1, FAKE_PROC, None, edge, ["game_active", "companion_open"]),
              *clean_rows(2)]
    assert budgetlog.check(inside) == [], budgetlog.check(inside)
    over = {
        "B9": {"tags": [], "supervisor_mb": 35.0},
        "B10": budgetlog.make_row(1, FAKE_PROC, None, budgetlog.client_figures(
            client_doc(0.0, priv_kb=121 * 1024), 0.0)[0], ["game_active"]),
        "B11": budgetlog.make_row(1, FAKE_PROC, None, budgetlog.client_figures(
            client_doc(0.0, companion=True, procs=3, ws_kb=385 * 1024), 0.0)[0],
            ["game_active", "companion_open", "calc_on"]),
        "B12": budgetlog.make_row(1, FAKE_PROC, None, budgetlog.client_figures(
            client_doc(0.0, tab_cpu=1.5), 0.0)[0], ["game_active", "in_map"]),
        "B17": budgetlog.make_row(1, FAKE_PROC, {"luajit_mb": 500.0, "luajit_peak_mb": 768.0},
                                  None, ["game_active", "calc_on"]),
        "B18": budgetlog.make_row(1, FAKE_PROC, None, budgetlog.client_figures(
            client_doc(0.0, ws_kb=199 * 1024, priv_kb=100 * 1024), 0.0)[0],
            ["game_active"]),
    }
    over["B18"]["total_mb"] = 460.0  # a supervisor-free total at the B18 limit
    for bid, row in over.items():
        got = {b["budget"] for b in budgetlog.check([row])}
        assert bid in got, (bid, got, row)
    if not LIVE_BUDGET_LOG:
        pytest.skip("the real budget log is opt-in (AL_BUDGET_LOG_LIVE=1)")
    rows = budgetlog.read_rows(LIVE_BUDGET_FILE)
    if not rows:
        pytest.skip("no budget log row on this host yet")
    lines, rc = budgetlog.report(rows)
    print("\n".join(lines))
    assert rc == 0 and budgetlog.check(rows) == [], "\n".join(lines)


# RUN-BUDGET-CALIBRATE-B11 (decision 0002 amendment 2026-11-22, research
# 0048 B11 / B18): B11 calibrated from 300 to 384 MB and B18 from 350 to
# 460 MB on the first live log; B10 and B12 stay.
def _live_shaped_rows():
    """Rows shaped like the live log of 2026-11-20 to 22: companion-open
    client working sets 274 to 340.5 MB (median 319), 3 processes, core 45
    to 68 MB, calc on and off; companion-closed rows near 188 MB."""
    rows = []
    at = 1000
    for i, ws in enumerate((273.8, 305.0, 319.2, 322.6, 330.2, 340.5)):
        core = {"working_set_mb": (45.1, 68.2, 64.9, 49.4)[i % 4], "cpu_s": 1.0}
        open_c = budgetlog.client_figures(client_doc(
            0.0, companion=True, procs=3, ws_kb=int(ws * 1024),
            priv_kb=150 * 1024), 0.0)[0]
        tags = ["game_idle", "overlay_shown", "companion_open"]
        rows.append(budgetlog.make_row(at, core, None, open_c, tags))
        rows.append(budgetlog.make_row(at + 60, core, {"luajit_mb": 120.0},
                                       open_c, tags + ["calc_on"]))
        closed = budgetlog.client_figures(client_doc(
            0.0, ws_kb=int(187.6 * 1024), priv_kb=int(106.3 * 1024),
            tab_cpu=0.0), 0.0)[0]
        rows.append(budgetlog.make_row(at + 120, core, None, closed,
                                       ["game_idle", "overlay_shown"]))
        at += 180
    return rows


def test_calibrated_b11_b18_live_shaped_log_is_clean_and_overs_still_breach():
    assert budgetlog.BUDGETS["B11"] == {"processes": 3, "ws_mb": 384.0}
    assert budgetlog.BUDGETS["B18"] == {"total_mb": 460.0}
    assert budgetlog.BUDGETS["B10"] == {"processes": 2, "ws_mb": 200.0,
                                        "private_mb": 120.0}
    assert budgetlog.BUDGETS["B12"] == {"idle_pct": 0.2, "map_pct": 1.0}
    rows = _live_shaped_rows()
    assert max(r["client"]["ws_mb"] for r in rows) == 340.5
    assert max(r["total_mb"] for r in rows if "calc_on" not in r["tags"]) >= 400.0
    lines, rc = budgetlog.report(rows)
    assert rc == 0 and budgetlog.check(rows) == [], lines

    # a row above the new B11 still breaches (and only B11 on the client)
    fat = budgetlog.client_figures(client_doc(
        0.0, companion=True, procs=3, ws_kb=int(384.1 * 1024)), 0.0)[0]
    row = budgetlog.make_row(1, {"working_set_mb": 45.0, "cpu_s": 1.0}, None,
                             fat, ["game_idle", "companion_open", "calc_on"])
    got = [(b["budget"], b["field"]) for b in budgetlog.check([row])]
    assert got == [("B11", "ws_mb")], got
    lines, rc = budgetlog.report(rows + [row])
    assert rc == 1 and any(line.startswith("breach B11") for line in lines), lines
    # the old ceiling no longer breaches
    old = budgetlog.client_figures(client_doc(
        0.0, companion=True, procs=3, ws_kb=int(330.0 * 1024)), 0.0)[0]
    assert budgetlog.check([budgetlog.make_row(
        1, FAKE_PROC, None, old, ["game_idle", "companion_open"])]) == []

    # B18 breaches above 460 MB with the calc off, not at 459.9 or calc on
    ok = budgetlog.client_figures(client_doc(
        0.0, companion=True, procs=3, ws_kb=380 * 1024), 0.0)[0]
    big = budgetlog.make_row(1, {"working_set_mb": 81.0, "cpu_s": 1.0}, None,
                             ok, ["game_idle", "companion_open"])
    assert big["total_mb"] == 461.0
    assert [(b["budget"], b["field"]) for b in budgetlog.check([big])] == [
        ("B18", "total_mb")]
    under = dict(big, total_mb=459.9)
    assert budgetlog.check([under]) == []
    assert budgetlog.check([dict(big, tags=big["tags"] + ["calc_on"])]) == []


def test_calibrated_budgets_are_quoted_in_decision_0002_and_research_0048():
    """The amendment and research 0048 quote the numbers the checker uses."""
    dec = (ROOT / "docs" / "decisions" / "0002-stack.md").read_text(encoding="ascii")
    res = (ROOT / "docs" / "research" / "0048-performance-budgets-review.md"
           ).read_text(encoding="ascii")
    head = "## Budget log calibration (RUN-BUDGET-CALIBRATE-B11, 2026-11-22)"
    assert head in dec
    amend = dec.split(head, 1)[1].split(chr(10) + "## ", 1)[0]
    b11 = int(budgetlog.BUDGETS["B11"]["ws_mb"])
    b18 = int(budgetlog.BUDGETS["B18"]["total_mb"])
    assert f"B11 {b11} MB" in amend and f"B18 {b18} MB" in amend
    assert f"B11 {b11} MB" in res and f"B18 {b18} MB" in res
    for figure in ("median 319.2", "p95 330.2", "max 340.5", "400 rows"):
        assert figure in amend, figure


# BUDGET-LOG-B10-B12 (research 0077): what the first long log showed.
def test_a_repeated_client_sample_is_judged_once():
    """The client stopped: its last overlay-state.json stays fresh for
    CLIENT_FRESH_S, so up to three rows carry one sample. One sample is one
    finding; the next real sample is judged again."""
    doc = client_doc(1000.0, shown=False, tab_cpu=0.47, ws_kb=220 * 1024)
    rows = [budgetlog.make_row(at, FAKE_PROC, None, budgetlog.client_figures(doc, at)[0],
                               ["game_idle"]) for at in (1005.9, 1065.2, 1125.6)]
    got = [(b["row"], b["budget"]) for b in budgetlog.check(rows)]
    assert got == [(0, "B10"), (0, "B12")], got
    # equal figures from a new sample a period later are a new finding
    again = budgetlog.make_row(1185, FAKE_PROC, None, budgetlog.client_figures(
        client_doc(1180.0, shown=False, tab_cpu=0.47, ws_kb=220 * 1024), 1185.0)[0],
        ["game_idle"])
    assert [b["row"] for b in budgetlog.check(rows + [again])] == [0, 0, 3, 3]
    # two samples close in time with other figures both count
    near = budgetlog.make_row(1006, FAKE_PROC, None, budgetlog.client_figures(
        client_doc(1000.0, shown=False, tab_cpu=0.9, ws_kb=220 * 1024), 1006.0)[0],
        ["game_idle"])
    assert {b["row"] for b in budgetlog.check([rows[0], near])} == {0, 1}


def test_overlay_cpu_of_a_short_window_is_not_recorded():
    """An overlay state change writes a sample at once (noteState); its CPU
    percent covers only the seconds since the last read, so B12 skips it."""
    def overlay_pct(window):
        doc = dict(client_doc(0.0, tab_cpu=0.47), cpu_window_s=window)
        return budgetlog.client_figures(doc, 0.0)[0]["overlay_cpu_pct"]

    assert overlay_pct(2.0) is None
    assert overlay_pct(budgetlog.MIN_CPU_WINDOW_S - 0.1) is None
    assert overlay_pct(budgetlog.MIN_CPU_WINDOW_S) == 0.47
    assert overlay_pct(60.0) == 0.47
    # a client before this field, or a broken value, is judged as before
    assert overlay_pct(None) == 0.47
    assert budgetlog.client_figures(client_doc(0.0, tab_cpu=0.47), 0.0)[0][
        "overlay_cpu_pct"] == 0.47


def test_check_counts_overlay_cpu_samples_dropped_for_a_short_window():
    """B12-SHORT-WINDOW-COUNT (research 0077): a flapping overlay writes many
    short-window samples; the check prints how many were dropped, one per
    sample (a repeated sample counts once), and no budget moves."""
    def row(at, window, updated=None, companion=False):
        doc = client_doc(at if updated is None else updated, companion=companion,
                         tab_cpu=0.47)
        if window is not None:
            doc["cpu_window_s"] = window
        client = budgetlog.client_figures(doc, at)[0]
        tags = ["game_active"] + (["companion_open"] if companion else ["overlay_shown"])
        return budgetlog.make_row(at, FAKE_PROC, None, client, tags)

    short = row(1000, 2.0)
    assert short["client"]["overlay_cpu_window_s"] == 2.0
    assert short["client"]["overlay_cpu_pct"] is None
    rows = [short,
            row(1060, 2.0, updated=1000),  # the same sample, repeated
            row(1120, budgetlog.MIN_CPU_WINDOW_S - 0.1),
            row(1180, budgetlog.MIN_CPU_WINDOW_S),  # kept, judged by B12
            row(1240, None),  # an older client: no window, not counted
            row(1300, 2.0, companion=True)]  # no overlay sample to drop
    assert budgetlog.short_window_count(rows) == 2
    lines, rc = budgetlog.report(rows)
    assert "overlay cpu samples dropped (window under 30 s): 2" in lines, lines
    assert rc == 1  # the 30 s and the no-window rows still breach B12 at 0.47
    assert [b["row"] for b in budgetlog.check(rows)] == [3, 4]
    lines, rc = budgetlog.report(clean_rows(2))
    assert rc == 0 and "overlay cpu samples dropped (window under 30 s): 0" in lines
    assert budgetlog.BUDGETS["B12"] == {"idle_pct": 0.2, "map_pct": 1.0}


def test_a_row_splits_client_memory_by_process_type():
    """A B10 breach names the process that grew: browser or renderer."""
    client = budgetlog.client_figures(client_doc(0.0), 0.0)[0]
    assert (client["browser_ws_mb"], client["browser_private_mb"]) == (58.6, 29.3)
    assert (client["tab_ws_mb"], client["tab_private_mb"]) == (48.8, 39.1)
    budgetlog.make_row(1, FAKE_PROC, None, client, ["game_idle"])  # clean_row takes it
    bare = client_doc(0.0)
    del bare["by_type"]
    client = budgetlog.client_figures(bare, 0.0)[0]
    assert client["browser_ws_mb"] is None and client["tab_private_mb"] is None


def test_report_names_the_newest_row():
    """A stopped log is seen at once: the check prints its newest row."""
    rows = clean_rows(2)
    rows[1]["at"] = 1796083200
    lines, rc = budgetlog.report(rows)
    assert rc == 0 and "newest row: 2026-12-01 00:00 UTC" in lines, lines
    for bad in (None, "x", 1e300):
        lines, rc = budgetlog.report([{"at": bad, "tags": []}])
        assert rc == 0 and not any(ln.startswith("newest row") for ln in lines)
