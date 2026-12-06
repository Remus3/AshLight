"""AL loop spawn gates, stall detection and checklist helpers
(LOOP-SPLIT-0113: moved out of tools/al_loop.py, which re-exports every name
here as the same object; behaviour unchanged). Stdlib only.

- backoff_until / backoff_hit / backoff_clear: the usage-limit backoff file
  (item f: 30 min doubling, cap 6 h).
- spawn_block: why spawning must stop now (HALT, backoff, budget, runs cap).
- stall_of: plan 137 silent-lane detection.
- _fire_of / fire_count / handoff_session / render_checklist /
  lane_checklist: the FLEET item 13 checklist helpers."""

import json
import re
from pathlib import Path

import al_lane
from loop_base import (BACKOFF_BASE_S, BACKOFF_CAP_S, BACKOFF_REL, HALT_REL, HEADROOM,
                       ascii_text, atomic_write, epoch_of, iso, read_json)


# ---------------------------------------------------------------- backoff

def backoff_until(root):
    doc = read_json(Path(root) / BACKOFF_REL, {}) or {}
    return float(doc.get("until", 0) or 0)


def backoff_hit(root, now, reason):
    doc = read_json(Path(root) / BACKOFF_REL, {}) or {}
    prev = int(doc.get("delay_s", 0) or 0)
    delay = min(prev * 2, BACKOFF_CAP_S) if prev else BACKOFF_BASE_S
    doc = {"delay_s": delay, "until": now + delay, "reason": ascii_text(reason, 200),
           "since": iso(now)}
    atomic_write(Path(root) / BACKOFF_REL, json.dumps(doc))
    return doc


def backoff_clear(root):
    p = Path(root) / BACKOFF_REL
    if p.exists() and (read_json(p, {}) or {}).get("delay_s"):
        atomic_write(p, json.dumps({"delay_s": 0, "until": 0}))


def spawn_block(root, budget, now):
    """Why spawning must stop now (item f), or None. Shared by the tick and the
    detached lane worker, which re-checks after dispatch."""
    if (Path(root) / HALT_REL).exists():
        return "halted"
    if backoff_until(root) > now:
        return "backoff"
    if not budget.readable():
        return "budget unreadable"
    if budget.used() >= budget.cap - HEADROOM:
        return "runs cap"
    return None


# ---------------------------------------------------------------- plan 137 stalls

STALL_FLOOR_S = 600  # a progress file is never stalled under 10 min of silence


def stall_of(doc, now, floor_s=STALL_FLOOR_S):
    """Seconds a running lane's progress doc has been silent when that exceeds
    max(2 x its eta_s, floor_s) (FLEET item 12), else None. A finished,
    failed or blocked doc never stalls; a missing doc or `updated` is unknown,
    and unknown is not stalled."""
    if not isinstance(doc, dict) or doc.get("status") != "running":
        return None
    updated = epoch_of(doc.get("updated"))
    if updated is None:
        return None
    try:
        eta_s = float(doc.get("eta_s") or 0)
    except (TypeError, ValueError):
        eta_s = 0.0
    silent = now - updated
    return int(silent) if silent > max(2 * eta_s, floor_s) else None


def _fire_of(doc):
    """A loop.json doc's fire count; 0 for a malformed doc or value (plan 149
    TOOLS-08: a bad loop.json never stops the tick write or the checklist)."""
    v = doc.get("fire") if isinstance(doc, dict) else None
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return 0
    try:
        return max(int(v), 0)
    except (ValueError, OverflowError):
        return 0


def fire_count(prev):
    """This tick's fire number: the previous loop.json's plus one."""
    return _fire_of(prev) + 1


def handoff_session(text):
    """The `SESSION: <n>` counter of a hand-off file (CLAUDE.md loop rule 5), or None."""
    m = re.search(r"^SESSION:\s*(\d+)\b", text or "", re.M)  # AUTO-01: `SESSION: 7   (...)`
    return int(m.group(1)) if m else None


def render_checklist(doc, session=None):
    """The item-13 block for a loop.json doc: `Session <n> checklist`, one
    line per remaining task, then the /done line (kit fleet_checklist.render).
    n is the hand-off session counter when given (interactive session, FLEET
    item 13 a), else the tick's fire count (a headless fire uses its run count)."""
    cl = al_lane._load("fleet_checklist", "ops/fleet_kit/fleet_checklist.py")
    rows = doc.get("checklist") if isinstance(doc, dict) else None
    rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
    n = session if session is not None else _fire_of(doc)
    return cl.render(n, rows)


def lane_checklist(rec):
    """LANE-CHECKLIST (FLEET item 13 d): the dispatched item as the lane
    progress file's one remaining row; eta_s None = the lane's live ETA."""
    title = ascii_text(" ".join(str(rec.get("title") or rec.get("label")
                                    or rec["id"]).split()), 70)
    return [{"id": str(rec["id"]), "task": title or str(rec["id"]),
             "state": f"{rec.get('lane') or 'lane'} running", "eta_s": None}]
