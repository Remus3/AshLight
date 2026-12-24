"""AL loop constants, small helpers and item records (plan 107 split of
tools/al_loop.py, which re-exports every name here). Stdlib only."""

import contextlib
import datetime as _dt
import json
import os
import re
import subprocess
import time
from pathlib import Path

import eta
import al_lane


INBOX_REL = "moon_sync_inbox"
OUTBOX_REL = "moon_sync_outbox"

CODE = "AL"
CONTROL_REL = Path("ops/loop/control")
HALT_REL = CONTROL_REL / "HALT"
LOCK_REL = CONTROL_REL / "loop.lock"
ROADMAP_REL = Path("ROADMAP.md")  # repo root (AL keeps no docs/plans/ ledger)
BACKOFF_REL = CONTROL_REL / "backoff.json"
ITEMS_REL = CONTROL_REL / "loop_items"
WATCH_REL = CONTROL_REL / "loop_inbox_watch.json"
ORDERS_REL = CONTROL_REL / "loop_orders.json"
LEGACY_LEDGER_REL = CONTROL_REL / "inbox_ledger.jsonl"  # pre-kit-v8 shim (deviation 13)
DELIVERY_REL = CONTROL_REL / "delivery.jsonl"  # plan 093: one line per destination copy
# plan 098: review / fix / merge and push run in detached workers; merges into
# main serialize on MERGE_LOCK_REL; one push worker at a time (PUSH_WORKER_REL)
MERGE_LOCK_REL = CONTROL_REL / "merge.lock"
PUSH_WORKER_REL = CONTROL_REL / "push_worker.json"
# LOOP-ADJ-GATE-RACE: one <ID>.lock per parked item being gated, ruled on or moved
ADJ_LOCKS_REL = CONTROL_REL / "adjudicate_locks"
# LOOP-WAVE-HOLD (F-033, AUTO-06): {wave, prefixes, time} written by the
# session at wave start, removed at wave end (docs/plan/08); a loop merge
# whose diff touches a held prefix parks as wave-hold; a file older than
# WAVE_HOLD_MAX_S is reported (one checklist row) and not obeyed
WAVE_OWNED_REL = CONTROL_REL / "wave_owned.json"
WAVE_HOLD_MAX_S = 48 * 3600
WAVE_HOLD_NOTICE_ID = "wave-hold-file"
PUSH_LAST_REL = CONTROL_REL / "push_last.json"
REVIEW_START_S = 300  # a launched worker that wrote no pid by then never started
TICK_TARGET_S = 60
REVIEW_LOG_KEEP = 10
NOTE_STAMP = "%Y-%m-%d-%H%M"  # the fleet's dashed note stamp (kit batch_note)
# Plan 096 (perf 2.1): one authoritative gate run per tree state. Verdicts are
# cached by the git tree of the gated working tree; a red one only for
# RED_TTL_S (a flake clears), an infrastructure red (suite-gate refusal or slot
# timeout, subprocess timeout / OSError, no ci workflow) never.
GATE_CACHE_REL = CONTROL_REL / "gate_verdicts.json"
GATE_CACHE_MAX = 200
RED_TTL_S = 2 * 3600
# TEST-GATE-CALLERS: a traceback frame in the kit suite gate itself is an
# infrastructure crash: the gate command is retried once and never cached red.
KIT_CRASH_PAT = r'File "[^"\n]*fleet_suite_gate\.py", line \d+'
KIT_CRASH_RX = re.compile(KIT_CRASH_PAT)
GATE_RETRY = "gate retry:"
GATE_RESCUE = "gate rescue:"  # decision 0117: a time-limit red that passed alone
INFRA_RX = re.compile(r"SUITE-GATE:|TimeoutExpired|OSError|SubprocessError|fail closed|"
                      + KIT_CRASH_PAT)
# Responder diet (operator 2026-10-05) + kit v8 item 14: an ORDER / FIX /
# RULING note escalates to a lane work item (a lane does the work, the loop
# answers after merge); any other note is classified for free and only what
# classify() cannot settle gets one sonnet low-effort bare triage spawn. At
# most loop.max_notes_per_day (kit OUTBOUND_CAP 12 since v20.1; config may lower it, never
# raise it) outbound notes per local day.
DEFAULT_MAX_NOTES = 12
PROGRESS_TASK = "loop"
TICK_S = 900
HEADROOM = 3
BACKOFF_BASE_S = 1800
BACKOFF_CAP_S = 6 * 3600
MAX_ROUNDS = 3
MAX_ATTEMPTS = 2
DEFAULT_MAX_PLANS = 2
LANE_TIMEOUT_S = 5400
GATE_TIMEOUT_S = 1800
# Plan 099 (perf 2.5): model / effort per run kind. Opus only for implementation
# (plan, order, hand-off); sonnet for data refreshes, resolve-merge, research and
# fix rounds; effort low for the verifier and the order-closing inbox answer.
# Effort always goes through the kit's pick_effort (validated, explicit wins).
# load_config()["routes"] is this table plus valid loop.routes overrides.
ROUTES = {
    "plan": ("opus", "medium"),
    "order": ("opus", "medium"),
    "handoff": ("opus", "medium"),
    "data": ("sonnet", "medium"),
    "resolve": ("sonnet", "medium"),
    "deep-dive": ("sonnet", "medium"),
    "fix": ("sonnet", "medium"),
    "verify": ("sonnet", "low"),
    "inbox": ("sonnet", "low"),
    # AL-W49-1 (ruling 2026-12-04-w49-model-effort item 4): a plan row or
    # hand-off bullet run in the review slot is a reviewer, not a code-writing
    # lane; a row marked HARD: keeps the plan route (opus)
    "review": ("sonnet", "medium"),
    # decision 0113: an idle self-fill pass files one row, read-only (sonnet)
    "self-fill": ("sonnet", "medium"),
}
# AL-W49-1: the marker that keeps a review-slot row on the plan route
HARD_RX = re.compile(r"(?<![A-Za-z0-9-])HARD:")
ROUTE_EFFORTS = ("low", "medium", "high", "xhigh", "max")  # the kit's EFFORTS
_ROUTE_MODEL = re.compile(r"^(?:opus|sonnet|haiku|claude-[a-z0-9][a-z0-9.-]*)(?:\[1m\])?$")
NOTE_HEAD = 600
NOTE_MAX = 20000
# LOOP-FAILED-PARK: superseded = a failed plan record whose ROADMAP row is no
# longer open (tools/loop_steps/failed_supersede.py); failed is not done.
DONE_STATES = ("merged", "no-change", "superseded")
# LOOP-NOCHANGE-OPEN: the checklist state of a no-change record whose row is
# still open (a record from before the review turned that case into refused).
NO_CHANGE_OPEN = "no-change, row still open"
# lane-dirty: the kit refused the claim on a dirty lane worktree; it waits
# until that worktree is clean and unheld, then retries (recover_lane_dirty);
# gave-up: MAX_ATTEMPTS refused / lost dispatches, error kept; failed: red
# gates or a refused commit, WIP kept unmerged, listed until a session rules.
# LOOP-WAVE-HOLD (F-033): wave-hold = a committed item whose diff touches a
# folder a session's wave holds (WAVE_OWNED_REL); it waits on the session, so
# its checklist row carries no estimate. wave-hold-stale is the one checklist
# row of a hold file older than WAVE_HOLD_MAX_S (WAVE_HOLD_NOTICE_ID).
ATTENTION_STATES = ("merge-conflict", "merge-refused", "failed-dirty", "lane-dirty",
                    "gave-up", "failed", "wave-hold", "wave-hold-stale", "electron-hold")
# an item in these states holds its unmerged work in rec["worktree"]; a
# wave-hold record is relaunched by Tick.finished every tick and merges once
# the hold file is gone
HOLD_STATES = ("ran", "committed", "wave-hold", "electron-hold")
IN_FLIGHT = ("dispatched",) + HOLD_STATES
# plan 058: a conflicting lane commit is kept under this ref in the main
# checkout (a re-claimed lane worktree can never orphan it) until it merges
KEEP_REF = "refs/al/keep/"
# a kept record in these states still waits on its commit reaching main
RESOLVABLE = ("merge-conflict", "merge-refused", "refused", "lost", "paused", "no-change")
# one conflict line `<<<<<<< x` / `>>>>>>> x` left in a resolved file
MARKER_RX = re.compile(r"^(<{7}|>{7})(\s|$)", re.M)
DIRTY_WT_RX = re.compile(r"lane worktree (.+?) is dirty")
# LOOP-LIMIT-NOCOUNT: also the proxy's "Server is temporarily limiting requests"
LIMIT_RX = re.compile(r"usage limit|rate[ -]?limit|\b429\b|limit reached|overloaded"
                      r"|temporarily limiting requests", re.I)
VERDICT_RX = re.compile(r"^\s*VERDICT:\s*(PASS|FAIL)\b", re.I | re.M)
# AL ROADMAP rows (ROADMAP.md at the repo root): a bullet
#   - [ ] ID (lane) title. ACCEPT: ...
# with continuation lines indented two spaces; `(priority)` jumps the queue and
# `[x]` marks a done row. ID: upper-case word(s) joined by '-' (LIVE-1,
# OVL-BUDGET) or three digits. Groups: 1 mark, 2 id, 3 lane hint, 4 rest.
ROW_ID = r"(?:\d{3}|[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*)"
ROW_RX = re.compile(r"^- \[([ xX])\] (" + ROW_ID + r")(?=\s|$)\s*"
                    r"(?:\((build|data|review)\)\s*)?(.*?)\s*$")
ROW_CONT_RX = re.compile(r"^ {2,}\S")
# plan 019: a plan doc's first `Depends on:` line names the plans it builds on
DEPENDS_RX = re.compile(r"^Depends on:\s*(.+)$", re.M)
DEP_ID_RX = re.compile(r"(?<![0-9A-Za-z-])" + ROW_ID + r"(?![0-9A-Za-z-])")
NEED_RX = re.compile(r"^" + ROW_ID + r"$")
# FLEET item 1: physical acts, passwords and OAuth grants wait for the operator;
# per-host values (gitignored config/local.json) are set on the host, not by a lane.
SKIP_TAGS = (("operator", re.compile(r"^(OPERATOR\b|.*\(physical\))|\bphysical\b|"
                                     r"\bpasswords?\b|\boauth\b|\bper-host\b", re.I)),
             ("other-tree", re.compile(r"^MAIN\b")),
             ("info", re.compile(r"^(NOTE|INFO)\s*[:(]", re.I)))
# A ROADMAP row whose text carries the upper-case word BLOCKED waits for an
# operator act (FLEET item 1); the tick lists it and never dispatches it.
# LOOP-BLOCKED-TAG-ONLY: only the row's own tag counts - the word outside
# parentheses (nested), backtick spans and double-quoted spans; a row that
# quotes the tag it files, "(BLOCKED: session)", stays open.
_BLOCKED_WORD_RX = re.compile(r"\bBLOCKED\b")


def mask_quoted(text):
    """text with every character inside parentheses, backticks or double
    quotes (delimiters included) replaced by a space; same length, so match
    positions map back to text. An unclosed opener masks to the end."""
    out = []
    depth = 0
    quote = None
    for ch in text:
        if quote is not None:
            out.append(" ")
            if ch == quote:
                quote = None
            continue
        if ch in "`\"":
            quote = ch
            out.append(" ")
        elif ch == "(":
            depth += 1
            out.append(" ")
        elif ch == ")" and depth:
            depth -= 1
            out.append(" ")
        else:
            out.append(" " if depth else ch)
    return "".join(out)


class _TagMatcher:
    """re-like search / findall for the row's own BLOCKED tag (masked text)."""

    pattern = _BLOCKED_WORD_RX.pattern

    def search(self, text):
        return _BLOCKED_WORD_RX.search(mask_quoted(text or ""))

    def findall(self, text):
        return _BLOCKED_WORD_RX.findall(mask_quoted(text or ""))


BLOCKED_RX = _TagMatcher()
STOP = {"the", "and", "for", "from", "with", "per", "via", "tab", "new", "plan", "into",
        "by", "of", "a", "an", "to", "in", "on", "vs"}
# Plan 096: no pytest - the loop's cached gate run on the same tree is the
# authoritative whole suite; the verifier reviews, it does not re-gate.
VERIFY_EXTRA = ("--allowedTools",
                "Bash(git diff:*),Bash(git status:*),"
                "Bash(npm test:*),Bash(node --test:*),Bash(python tools/leak_sweep.py:*)")
# DIVE-FLOOR (decision 0050): no free web tools; every fetch goes through
# tools/webfetch.py and its one host allow-list (plan 163: no npm / gh).
DIVE_FETCH_TOOL = "Bash(python tools/webfetch.py:*)"
DEEP_EXTRA = ("--permission-mode", "acceptEdits", "--allowedTools",
              al_lane.GATE_TOOLS + "," + DIVE_FETCH_TOOL)
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0)
_BREAKAWAY = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)


# ---------------------------------------------------------------- small helpers

def ascii_text(text, limit=None):
    table = {0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2013: "-",
             0x2014: "-", 0x2026: "...", 0xA0: " ", 0x0D: ""}
    s = str(text).translate(table)
    s = s.encode("ascii", "replace").decode("ascii")
    return s[:limit] if limit else s


def atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(ascii_text(text).encode("ascii"))
    tmp.replace(path)


HOP_RX = re.compile(r"^\s*HOP:\s*\d+\s*$")


def with_hop(body, n):
    """`HOP: n` under the title line (FLEET item 14 d), replacing any HOP line."""
    lines = [ln for ln in (body or "").splitlines() if not HOP_RX.match(ln)]
    at = 1 if lines and lines[0].lstrip().startswith("#") else 0
    lines.insert(at, f"HOP: {n}")
    return "\n".join(lines).rstrip("\n") + "\n"


def read_jsonl(path):
    """Dict lines of a JSON-lines file; [] when absent; bad lines skipped."""
    try:
        raw = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out = []
    for line in raw.splitlines():
        with contextlib.suppress(ValueError):
            doc = json.loads(line)
            if isinstance(doc, dict):
                out.append(doc)
    return out


def read_json(path, default=None):
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    return doc


def iso(epoch):
    return _dt.datetime.fromtimestamp(epoch).astimezone().isoformat(timespec="seconds")


def _norm_path(p):
    return os.path.normcase(os.path.abspath(str(p)))


def epoch_of(text):
    """Epoch seconds of an ISO timestamp (a naive one is local time), or None."""
    try:
        return _dt.datetime.fromisoformat(str(text)).timestamp()
    except (TypeError, ValueError, OverflowError, OSError):  # plan 149 TOOLS-06: out of range
        return None


def eta_label(seconds):
    return eta.fmt(seconds)[1:-1]  # "[~45m]" -> "~45m"


def _cfg_int(loop, key, default, minimum=0):
    """Plan 149 TOOLS-02: an int config value at or above minimum, else the
    default, so a typo in config/local.json never stops every tick."""
    v = loop.get(key, default)
    if isinstance(v, bool):
        return default
    try:
        v = int(v)
    except (TypeError, ValueError, OverflowError):
        return default
    return v if v >= minimum else default


def load_config(root):
    doc = read_json(Path(root) / "config" / "local.json", {})
    doc = doc if isinstance(doc, dict) else {}
    loop = doc.get("loop") if isinstance(doc.get("loop"), dict) else {}
    # Fleet convention: MAIN byte-copies notes into <root>/moon_sync_inbox
    # (gitignored); replies go to <root>/moon_sync_outbox. Config overrides.
    def path_or(key, rel):
        v = loop.get(key)
        return v if isinstance(v, str) and v else str(Path(root) / rel)

    return {"inbox_dir": path_or("inbox_dir", INBOX_REL),
            "outbox_dir": path_or("outbox_dir", OUTBOX_REL),
            # plan 093: where a reply to <CODE> is copied (per-host, gitignored)
            "dest_inboxes": {str(k).upper(): str(v) for k, v in
                             (loop.get("dest_inboxes") or {}).items()
                             if v} if isinstance(loop.get("dest_inboxes"), dict) else {},
            "roster": loop.get("roster") if isinstance(loop.get("roster"), str) else None,
            "max_new_plans_per_day": _cfg_int(loop, "max_new_plans_per_day",
                                              DEFAULT_MAX_PLANS),
            "max_notes_per_day": min(_cfg_int(loop, "max_notes_per_day", DEFAULT_MAX_NOTES),
                                     DEFAULT_MAX_NOTES),
            "lane_timeout_s": _cfg_int(loop, "lane_timeout_s", LANE_TIMEOUT_S, minimum=1),
            "tick_s": _cfg_int(loop, "tick_s", TICK_S, minimum=1),
            "routes": load_routes(loop.get("routes"))}


def load_routes(over):
    """Plan 099: ROUTES with each valid per-kind override merged in. An unknown
    kind, a model that is not an alias / claude-* id, or an effort outside the
    kit's EFFORTS is ignored, so a config typo never stops a lane."""
    routes = dict(ROUTES)
    for kind, val in (over.items() if isinstance(over, dict) else ()):
        if kind not in routes or not isinstance(val, dict):
            continue
        model, effort = routes[kind]
        m, e = val.get("model", model), val.get("effort", effort)
        if isinstance(m, str) and _ROUTE_MODEL.match(m) and e in ROUTE_EFFORTS:
            routes[kind] = (m, e)
    return routes


def route_kind(rec):
    """Plan 099: the ROUTES key for a lane item. A resolve run is `resolve`
    whatever its base kind; a ROADMAP row tagged `(data)` routes as `data`; an
    unknown kind routes as a plan. AL-W49-1: a plan row or hand-off bullet
    dispatched to the review slot routes as `review` (sonnet) unless its text
    carries HARD:; an ORDER keeps its route (FLEET item 10: code orders)."""
    kind = rec.get("kind")
    if kind == "plan" and rec.get("lane_hint") == "data":
        return "data"
    if (kind in ("plan", "handoff") and rec.get("lane") == "review"
            and not HARD_RX.search(str(rec.get("text") or rec.get("title") or ""))):
        return "review"
    return kind if kind in ROUTES else "plan"


# W50-AL-2: an opus lane run names why it is opus on its kit usage row. The
# kit row has no free field, so the reason rides in the note label as
# `<label> reason:<reason>`; tools/usage_ledger.py reasons counts them.
REASON_RX = re.compile(r"(?:^|\s)reason:([a-z][a-z0-9-]*)$")
_OPUS_RX = re.compile(r"^(?:opus|claude-opus-[a-z0-9.-]*)(?:\[1m\])?$")


def is_opus(model):
    return bool(_OPUS_RX.match(str(model or "")))


def opus_reason(rec, kind):
    """The reason tag of an opus lane run of route `kind`: the route key
    (plan, order, handoff, ...), `hard` for a review-slot row kept on the plan
    route by HARD:."""
    if (kind in ("plan", "handoff") and rec.get("lane") == "review"
            and rec.get("kind") in ("plan", "handoff")):
        return "hard"
    return re.sub(r"[^a-z0-9-]", "-", str(kind or "plan").lower()) or "plan"


def tag_reason(note, reason):
    """`note` with its one reason tag (an existing tag is replaced)."""
    base = REASON_RX.sub("", str(note or "")).rstrip()
    return f"{base} reason:{reason}" if base else f"reason:{reason}"


def route_kw(routes, kind, note, pick_effort):
    """{"model", "effort"} for one run: the route's model, its effort passed
    through the kit's pick_effort (validates it; an explicit effort wins)."""
    model, effort = routes.get(kind) or routes["plan"]
    return {"model": model, "effort": pick_effort(note, effort)}


def is_limit(text):
    return bool(text) and bool(LIMIT_RX.search(str(text)))


def next_number(root, rel, pattern, width):
    nums = [int(p.name[:width]) for p in (Path(root) / rel).glob(pattern)
            if p.name[:width].isdigit()]
    return (max(nums) + 1) if nums else 1


# RES-DIVE-NUMBER-COLLISION: the research file a dive prompt names
DIVE_FILE_RX = re.compile(r"docs/research/(\d{4})-deep-dive-")
RESEARCH_GLOB = "[0-9][0-9][0-9][0-9]-*.md"


def claimed_research_numbers(items_root, exclude=None):
    """Research numbers held by open deep-dive records (not merged, no-change
    or superseded), read from the file name in each record's prompt; the
    record `exclude` (the dive being built again) is skipped."""
    out = []
    for iid, rec in Items(items_root).all().items():
        if iid == exclude or rec.get("kind") != "deep-dive" or rec.get("state") in DONE_STATES:
            continue
        m = DIVE_FILE_RX.search(str(rec.get("prompt") or ""))
        if m:
            out.append(int(m.group(1)))
    return out


def next_research_number(main_tree, items_root=None, exclude=None):
    """The next free docs/research number: past every note in the main tree
    and every number an open dive claimed (its note is not merged yet), so
    two dives never claim one number."""
    nums = [next_number(main_tree, "docs/research", RESEARCH_GLOB, 4)]
    nums += [n + 1 for n in claimed_research_numbers(items_root or main_tree, exclude)]
    return max(nums)


# ---------------------------------------------------------------- item records

class Items:
    """One JSON file per work item under ops/loop/control/loop_items/."""

    def __init__(self, root):
        self.dir = Path(root) / ITEMS_REL

    def get(self, iid):
        return read_json(self.dir / f"{iid}.json")

    def put(self, rec):
        rec["updated"] = iso(time.time())
        atomic_write(self.dir / f"{rec['id']}.json", json.dumps(rec, indent=1, sort_keys=True))
        return rec

    def drop(self, iid):
        """Remove one record file; True when it existed (LOOP-WAVE-HOLD notice)."""
        try:
            (self.dir / f"{iid}.json").unlink()
        except FileNotFoundError:
            return False
        return True

    def all(self):
        out = {}
        for p in sorted(self.dir.glob("*.json")):
            rec = read_json(p)
            if isinstance(rec, dict) and rec.get("id"):
                out[rec["id"]] = rec
        return out
