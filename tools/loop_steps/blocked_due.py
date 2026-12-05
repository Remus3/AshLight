"""AL-W49-4: the loop tick's checklist names the BLOCKED rows that are past
their date (tools/loop_steps seam, AUTO-01).

Every open ROADMAP row that carries its BLOCKED tag also carries one dated
sentence, 'Blocked since <date>, unblocks on <date>.' (tools/roadmap.py
BLOCKED_DATES_RX). checklist(tick) -> at most one kit row, ROW_ID, when one
or more such rows are past their unblocks-on date (re-check the blocker) or
carry no dated sentence (date it): 'Re-check <n> BLOCKED rows past their
date: <ids>', cut at TASK_MAX. The same list prints at session start with
`python tools/roadmap.py blocked --past`.

Hermetic: only on the main checkout (al_loop.ROOT); a scratch tick root reads
nothing. Read-only: no write, no request, no process. Never imports al_loop.
Python stdlib only.
"""

import datetime as _dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import loop_base  # noqa: E402
import roadmap  # noqa: E402

ROW_ID = "blocked-due"
TASK_MAX = 70


def _same(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except (OSError, TypeError, ValueError):
        return False


def due(root, today):
    """[{"id", "since", "unblocks_on", "state"}] of the open BLOCKED rows past
    their date or undated, in row order."""
    return [r for r in roadmap.blocked_report(roadmap.load_rows(root), today)
            if r["state"] != "waiting"]


def task_line(rows):
    n = len(rows)
    ids = ", ".join(r["id"] for r in rows)
    text = f"Re-check {n} BLOCKED row{'s' if n != 1 else ''} past their date: {ids}"
    return loop_base.ascii_text(text, TASK_MAX)


def checklist(tick, root=None):
    if root is None:  # the tick's own call: only on the main checkout
        if not _same(tick.root, ROOT):
            return []
        root = tick.root
    today = _dt.datetime.fromtimestamp(tick.d.clock()).date()
    rows = due(root, today)
    if not rows:
        return []
    task = task_line(rows)
    kit = getattr(tick.d, "checklist", None)
    if kit is not None and callable(getattr(kit, "item", None)):
        return [kit.item(ROW_ID, task, "blocked", None)]
    return [{"id": ROW_ID, "task": task, "state": "blocked", "eta_s": None}]
