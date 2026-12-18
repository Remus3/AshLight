"""LOOP-ADJUDICATE-DISPATCH: the tick rules on parked items itself (FLEET
item 1: a blocked decision goes to a distinct adjudicator, never waits for a
session; tools/loop_steps seam, AUTO-01).

post_work(tick, ...) picks at most ONE item record in state adjudicate per
pass (fewest adjudicator runs first, then id) and spawns one distinct,
read-only adjudicator run for it through tick.spawn (the kit spawn: usage
line, backoff bookkeeping). The run answers

    RULING: MERGE | REQUEUE | PARK
    WHY: <one line>

and the ruling is applied through tools/loop_merge.py apply_ruling: MERGE
merges the kept commit on green gates (adjudicate_merge, the ruling in the
merge body), REQUEUE sends the kept work back out as a resolve run with the
WHY as its instruction, PARK leaves it for a session. Every run is recorded
on the item (adjudications: ruling, why, commit, time).

Caps: nothing spawns while tick.blocked() names a reason (HALT, backoff,
the runs cap); one run per pass; a commit that got a ruling is never
adjudicated again (a re-queued item that parks again has a new commit); at
most MAX_RUNS runs per item, then it waits for a session, listed as before.

LOOP-ADJ-GATE-RACE: an item whose lock (loop_merge.item_lock) a live run holds
gets no adjudicator. The ruling is recorded and applied under that lock; when
a session took the item or moved its commit while the adjudicator ran, the
ruling is dropped and the record stays as the session left it.

Hermetic: git, spawn and gates only through tick.d / tick seams. Tests opt in
with Deps(adjudicate_dispatch=True) (tests/al_loopkit deps defaults it off);
a real Deps has no such attribute and runs it. Deps(adjudicate_gate_dir=fn)
gives the gate worktree path for an id (default: the AL sidecar Temp).
Never imports al_loop. Python stdlib only.
"""

import contextlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import loop_base  # noqa: E402

STATE = "adjudicate"
MAX_RUNS = 3  # adjudicator runs per item, then a session rules
RULINGS = ("MERGE", "REQUEUE", "PARK")
ADJ_TIMEOUT_S = 1200
LOG_KEEP = 6  # adjudication entries kept on a record
ROUND_TAIL = 3  # round_log entries quoted in the prompt
_RULING_RX = re.compile(r"^\s*RULING:\s*([A-Za-z]+)\s*$", re.M)
_WHY_RX = re.compile(r"^\s*WHY:\s*(.*?)\s*$", re.M)
# read-only: the agent reads files and inspects the kept commit, nothing else
ADJ_EXTRA = ("--allowedTools",
             "Bash(git diff:*),Bash(git log:*),Bash(git show:*),Bash(git status:*)")


def parse_ruling(text):
    """(ruling, why) from the adjudicator's reply: the LAST `RULING:` line
    (upper-cased, one of RULINGS, else None) and the last `WHY:` line, spaces
    folded; (None, "") when there is no valid ruling."""
    found = _RULING_RX.findall(text or "") if isinstance(text, str) else []
    ruling = found[-1].upper() if found else None
    if ruling not in RULINGS:
        return None, ""
    whys = _WHY_RX.findall(text)
    why = " ".join(whys[-1].split()) if whys else ""
    return ruling, loop_base.ascii_text(why, 300)


def _runs(rec):
    runs = rec.get("adjudications")
    return runs if isinstance(runs, list) else []


def _ruled(rec):
    """True when the record's current commit already got a ruling."""
    return any(isinstance(a, dict) and a.get("ruling") in RULINGS
               and a.get("commit") == rec.get("commit") for a in _runs(rec))


def candidates(tick):
    """The adjudicate records still owed a ruling that no live run holds,
    fewest runs first."""
    import loop_merge
    recs = [r for r in tick.items.all().values()
            if r.get("state") == STATE and r.get("commit")
            and len(_runs(r)) < MAX_RUNS and not _ruled(r)
            and not loop_merge.item_locked(tick, r["id"])]
    return sorted(recs, key=lambda r: (len(_runs(r)), str(r.get("id"))))


def prompt(rec):
    """The adjudicator's brief: the parked item, why it parked, what the
    refute rounds found, and the one answer shape."""
    tail = []
    for e in (rec.get("round_log") or [])[-ROUND_TAIL:]:
        if isinstance(e, dict):
            found = " | ".join(str(f) for f in (e.get("findings") or []))
            tail.append(f"round {e.get('round')} {e.get('source')}: "
                        f"{loop_base.ascii_text(found, 1200)}")
    parked = rec.get("error") or rec.get("verdict") or "no verifier PASS after the refute rounds"
    lines = [
        "You are the AshLight (AL) loop's adjudicator (.claude/agents/adjudicator.md; "
        "read it, then CLAUDE.md). Read-only: change no file, run nothing but git diff, "
        "git log, git show and git status.",
        f"Loop item {rec['id']} ({loop_base.ascii_text(rec.get('label') or rec.get('title') or '', 160)}) "
        f"is parked unmerged. Its work is commit {rec['commit']}"
        + (f" (kept under {rec['keep_ref']})" if rec.get("keep_ref") else "")
        + f"; inspect it with `git show {rec['commit']}` and "
        f"`git diff main...{rec['commit']}`.",
        f"Why it parked: {loop_base.ascii_text(str(parked), 400)}.",
    ]
    if rec.get("park_test"):
        lines.append(f"First failing test outside the lane diff: {rec['park_test']}.")
    if tail:
        lines.append("Last refute rounds:\n" + "\n".join(tail))
    lines.append(
        "Rule on it. MERGE: the work is right and the gates should pass on it as it is "
        "(the loop re-runs the gates and merges only on green). REQUEUE: the work needs "
        "a change a lane can make; WHY is that lane's instruction. PARK: it needs the "
        "operator (a password, a physical act, a ToS-floor question) or you cannot tell. "
        "The game ToS floor in CLAUDE.md is absolute. End your reply with exactly two "
        "lines:\nRULING: MERGE|REQUEUE|PARK\nWHY: <one line: decision, alternative, why>")
    return "\n".join(lines)


def _record(tick, iid, entry):
    cur = tick.items.get(iid)
    if not isinstance(cur, dict):
        return
    cur["adjudications"] = (_runs(cur) + [entry])[-LOG_KEEP:]
    tick.items.put(cur)


def _gate_dir(tick, iid):
    fn = getattr(tick.d, "adjudicate_gate_dir", None)
    return fn(iid) if callable(fn) else None


def post_work(tick, rows, work, skipped):
    if not getattr(tick.d, "adjudicate_dispatch", True):
        return None
    todo = candidates(tick)
    if not todo:
        return None
    why = tick.blocked()
    if why:
        return f"adjudicator waits: {why} ({len(todo)} parked)"
    rec = todo[0]
    iid = rec["id"]
    note = f"adjudicate-{iid}"
    line = tick.spawn(prompt(rec), note=note, kind="build", writes_code=False,
                      cwd=tick.d.main_tree, extra=ADJ_EXTRA, timeout=ADJ_TIMEOUT_S,
                      **tick.route("review", note))
    if not line:
        return f"{iid}: adjudicator not run (refused or usage limit)"
    import loop_merge
    with contextlib.ExitStack() as held:
        try:
            held.enter_context(loop_merge.item_lock(tick, iid))
        except tick.d.watch.LockBusy:
            return f"{iid}: ruling dropped, an adjudicate run is already running on it"
        return _settle(tick, rec, line)


def _settle(tick, rec, line):
    """Record and apply the adjudicator's answer; the item's lock is held."""
    import loop_merge
    iid = rec["id"]
    cur = tick.items.get(iid)
    if not isinstance(cur, dict) or cur.get("state") != STATE \
            or cur.get("commit") != rec["commit"]:
        return f"{iid}: ruling dropped, the item moved while the adjudicator ran"
    ruling, reason = (parse_ruling(line.get("result"))
                      if line.get("rc") == 0 else (None, ""))
    entry = {"at": loop_base.iso(tick.d.clock()), "commit": rec["commit"],
             "ruling": ruling or "none", "why": reason}
    if ruling is None:
        entry["error"] = loop_base.ascii_text(
            f"rc={line.get('rc')} {line.get('error') or 'no RULING line'}", 200)
        _record(tick, iid, entry)
        return f"{iid}: adjudicator gave no ruling ({len(_runs(rec)) + 1}/{MAX_RUNS})"
    _record(tick, iid, entry)
    rc, msg = loop_merge.apply_ruling(tick, iid, ruling, reason, gate_dir=_gate_dir(tick, iid))
    cur = tick.items.get(iid)
    if isinstance(cur, dict) and _runs(cur):
        cur["adjudications"][-1]["applied"] = loop_base.ascii_text(f"rc={rc} {msg}", 200)
        tick.items.put(cur)
    return loop_base.ascii_text(f"{iid}: adjudicator ruled {ruling}: {msg}", 200)
