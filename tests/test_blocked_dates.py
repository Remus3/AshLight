"""AL-W49-4: each BLOCKED row carries 'Blocked since <date>, unblocks on
<date>.'; tools/roadmap.py blocked lists the rows past their date (or
undated), and the loop step tools/loop_steps/blocked_due.py puts one
checklist row on the tick for them. Scratch roots only."""

import datetime as dt
import importlib
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import loop_base  # noqa: E402
import roadmap  # noqa: E402

step = importlib.import_module("loop_steps.blocked_due")

TODAY = dt.date(2026, 12, 4)
TEXT = """# Roadmap

- [ ] A-ONE (build) Do a. ACCEPT: a. BLOCKED: operator act.
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] B-TWO (build) Do b. ACCEPT: b.
  BLOCKED: gate. Blocked since 2026-10-20, unblocks on 2026-11-19.
- [ ] C-THREE (data) Do c. ACCEPT: c. BLOCKED: session (watch).
- [ ] D-FOUR (build) Do d, it files "(BLOCKED: session)" rows. ACCEPT: d.
- [x] E-FIVE (build) Done e. BLOCKED: x. -- done 2026-11-01 (session)
- [ ] F-SIX (build) Do f. ACCEPT: f. BLOCKED: gate.
  Blocked since 2026-11-31, unblocks on 2026-12-31.
"""


def make(tmp_path, text=TEXT):
    (tmp_path / "ROADMAP.md").write_text(text, encoding="ascii")
    return tmp_path


def test_dated_sentence_is_not_a_tag():
    # mixed case: the upper-case tag matcher never reads the sentence as BLOCKED
    assert not loop_base.BLOCKED_RX.search("Blocked since 2026-11-20, unblocks on 2026-12-20.")
    row = {"text": "x. BLOCKED: y. Blocked since 2026-11-20, unblocks on 2026-12-20."}
    assert roadmap.blocked_dates(row) == (dt.date(2026, 11, 20), dt.date(2026, 12, 20))
    assert roadmap.blocked_dates({"text": "BLOCKED: y."}) == (None, None)
    assert roadmap.blocked_dates({"text": "Blocked since 2026-02-30, unblocks on "
                                          "2026-03-01."}) == (None, None)


def test_report_states(tmp_path):
    rows = roadmap.load_rows(make(tmp_path))
    rep = roadmap.blocked_report(rows, TODAY)
    assert rep == [
        {"id": "A-ONE", "since": "2026-11-20", "unblocks_on": "2026-12-20", "state": "waiting"},
        {"id": "B-TWO", "since": "2026-10-20", "unblocks_on": "2026-11-19", "state": "past"},
        {"id": "C-THREE", "since": None, "unblocks_on": None, "state": "undated"},
        {"id": "F-SIX", "since": None, "unblocks_on": None, "state": "undated"},
    ]
    # the unblocks-on day itself is not past yet
    assert roadmap.blocked_report(rows, dt.date(2026, 12, 20))[0]["state"] == "waiting"
    assert roadmap.blocked_report(rows, dt.date(2026, 12, 21))[0]["state"] == "past"


def test_cli_lists_past_and_undated(tmp_path):
    root = make(tmp_path)
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert roadmap.main(["--root", str(root), "blocked", "--past",
                             "--today", "2026-12-04"]) == 0
    assert buf.getvalue().splitlines() == [
        "B-TWO: past (since 2026-10-20, unblocks on 2026-11-19)",
        "C-THREE: undated (since ?, unblocks on ?)",
        "F-SIX: undated (since ?, unblocks on ?)"]
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert roadmap.main(["--root", str(root), "blocked", "--json",
                             "--today", "2026-12-04"]) == 0
    assert [r["id"] for r in json.loads(buf.getvalue())] == ["A-ONE", "B-TWO", "C-THREE",
                                                            "F-SIX"]
    buf = io.StringIO()
    with redirect_stdout(buf):
        roadmap.main(["--root", str(make(tmp_path, "- [ ] A-ONE (build) a.\n")), "blocked",
                      "--past"])
    assert buf.getvalue() == "roadmap blocked: none past their date\n"
    assert roadmap.main(["--root", str(root), "blocked", "--today", "soon"]) == 1


class _D:
    def __init__(self, day):
        self.clock = lambda: dt.datetime(day.year, day.month, day.day, 12).timestamp()


class _T:
    def __init__(self, root, day=TODAY):
        self.root = root
        self.d = _D(day)


def test_step_one_checklist_row(tmp_path):
    root = make(tmp_path)
    t = _T(root)
    assert step.checklist(t) == []  # a scratch tick root reads nothing (hermetic)
    rows = step.checklist(t, root=root)
    assert rows == [{"id": "blocked-due", "task": step.task_line(step.due(root, TODAY)),
                     "state": "blocked", "eta_s": None}]
    assert rows[0]["task"].startswith("Re-check 3 BLOCKED rows past their date: B-TWO, ")
    assert len(rows[0]["task"]) <= step.TASK_MAX
    one = make(tmp_path, "- [ ] B-TWO (build) b. BLOCKED: gate.\n"
                         "  Blocked since 2026-10-20, unblocks on 2026-11-19.\n")
    assert step.checklist(t, root=one)[0]["task"] == \
        "Re-check 1 BLOCKED row past their date: B-TWO"
    dated = make(tmp_path, "- [ ] A-ONE (build) a. BLOCKED: x.\n"
                           "  Blocked since 2026-11-20, unblocks on 2026-12-20.\n")
    assert step.checklist(t, root=dated) == []


def test_step_on_the_main_checkout_reads_root(monkeypatch, tmp_path):
    root = make(tmp_path)
    monkeypatch.setattr(step, "ROOT", root)
    assert [r["id"] for r in step.checklist(_T(root))] == ["blocked-due"]


def test_claude_md_start_line_names_blocked_past():
    """AL-W49-4 (decision 0112): the CLAUDE.md Session workflow Start bullet
    lists dated BLOCKED rows past their date at session start."""
    text = (ROOT / "CLAUDE.md").read_text(encoding="ascii")
    sec = text.split("## Session workflow", 1)[1].split("\n## ", 1)[0]
    start = sec.split("- Start:", 1)[1].split("\n- ", 1)[0]
    assert "`python tools/roadmap.py blocked --past`" in " ".join(start.split())
