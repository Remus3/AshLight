"""AL loop idle self-fill (decision 0113, operator autonomy; adjudicator
ruling 2026-12-05 Q1 / Q2). Stdlib only.

When the tick is idle - nothing dispatchable, nothing in flight - and the
idle deep-dive did not dispatch, one self-fill pass may be dispatched as a
lane item `SF-<YYYYMMDD>-<CATEGORY>` (kind self-fill). Its lane looks for ONE
concrete, verifiable improvement in its category and files it as ONE
ROADMAP.md row carrying ZERO-CLICK: and ACCEPT:; it writes no code. The
row then becomes ordinary loop work.

Categories rotate: audit, hardening, ux-review, test-gap, code-health
(docs-fresh / code health), engine (calc bridge, parser, core tick),
upgrade (deps, Electron, pins, data snapshots, upstream watch; decision 0113
amendment 2026-12-17) and research. research IS the existing idle
deep-dive (tools/loop_work.py, weekly, DIVE_BACKOFF_DAYS untouched): the
self-fill never runs a second dive, so the rotation skips it here.

Caps (every one checked before a dispatch; state is the loop's own item
records under ops/loop/control/loop_items/ and the kit usage log):
- HALT, a usage-limit backoff, an unreadable budget or the runs cap stop it
  (spawn_block);
- only when nothing is dispatchable and nothing is in flight;
- at most per_day_cap passes a local day (config/local.json
  loop.selffill_max_per_day, default 6; separate from the dive's
  max_new_plans_per_day), at most one per category a day (the item id);
- self-fill runs (usage lines whose note names an SF- item) at most
  SHARE_OF_120 of every 120 runs in the 24 h window, and none once the
  window's runs pass CUTOFF_OF_120 of 120 (both scale with the tree's cap);
- a category whose last ZERO_STREAK settled passes filed no row rests
  BACKOFF_DAYS days from the last of them.
The review step (selffill_checks) refuses a pass that adds more than one
row, a row without ZERO-CLICK: or ACCEPT:, or a row duplicating an open,
done or archived row."""

import datetime as _dt
import json
import re
from pathlib import Path

from loop_base import CONTROL_REL, DONE_STATES, IN_FLIGHT, read_json
from loop_prompts import GATES
from loop_roadmap import dispatchable, is_duplicate, plan_titles

CATEGORIES = ("audit", "hardening", "ux-review", "test-gap", "code-health", "engine",
              "upgrade", "research")
RESEARCH = "research"  # the idle deep-dive covers it; never a self-fill pass
SELF_CATEGORIES = tuple(c for c in CATEGORIES if c != RESEARCH)
KIND = "self-fill"
DEFAULT_PER_DAY = 6
CAP_KEY = "selffill_max_per_day"
SHARE_OF_120 = 60
CUTOFF_OF_120 = 100
ZERO_STREAK = 3
BACKOFF_DAYS = 3
USAGE_REL = CONTROL_REL / "headless_usage.jsonl"
ID_RX = re.compile(r"^SF-(\d{8})-([A-Z-]+)$")
NOTE_RX = re.compile(r"(?:^|-)SF-\d{8}-[A-Z]")
ROW_OK = ("merged",)  # a merged pass filed its one row (selffill_checks)
ROW_NONE = tuple(s for s in DONE_STATES if s != "merged") + (
    "gave-up", "failed", "failed-dirty", "merge-refused")

BRIEFS = {
    "audit": ("a correctness or ToS-floor audit of one module of server/ or tools/: "
              "one concrete defect (a wrong branch, an unhandled error, a floor gap) "
              "a failing test can prove"),
    "hardening": ("one robustness gap: a missing bound, timeout, input check, "
                  "fail-closed path or .bak on a durable write, that a test can prove"),
    "ux-review": ("one usability problem in the dashboard (web/), overlay or client "
                  "(app/) text or flow, judged against docs/design/0001-design-system.md "
                  "and checkable by a test or a design-reviewer verdict"),
    "test-gap": ("one behaviour of server/ or tools/ that no test covers, or a test "
                 "that cannot fail; name the untested branch"),
    "code-health": ("one stale documented value (run `python tools/docs_fresh.py`) or "
                    "one piece of dead or duplicated code, provable by a test or "
                    "docs_fresh"),
    "engine": ("one measurable improvement to an engine path: the theorycraft calc "
               "bridge (server/al/theorycraft/), the Client.txt parser "
               "(server/al/parser.py) or the core tick (server/al/core.py, "
               "server/al/plug/): a speed, bound or correctness gain a test or a "
               "budget check proves, inside decisions 0004, 0022 and 0024"),
    "upgrade": ("one update or upgrade sweep gap: a dependency, Electron, hash pin "
                "(config/*_pins.json, config/electron_pin.json, requirements-dev.txt), "
                "data snapshot or upstream source that tools/upstream_watch.py does "
                "not watch or that is behind its policy (decisions 0069, 0070); the "
                "row moves a pin only through the existing pin tools"),
}


def item_id(date, cat):
    return f"SF-{date}-{cat.upper()}"


def parse_id(iid):
    """(date, category) of an SF- item id, else None."""
    m = ID_RX.match(str(iid or ""))
    if not m or m.group(2).lower() not in SELF_CATEGORIES:
        return None
    return m.group(1), m.group(2).lower()


def per_day_cap(root):
    """config/local.json loop.selffill_max_per_day (an int >= 0), else DEFAULT_PER_DAY."""
    doc = read_json(Path(root) / "config" / "local.json", {})
    loop = doc.get("loop") if isinstance(doc, dict) else None
    v = loop.get(CAP_KEY) if isinstance(loop, dict) else None
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        return DEFAULT_PER_DAY
    return v


def passes(recs):
    """[(date, category, record)] of every self-fill record, oldest first
    (by its dispatch time, then id)."""
    out = []
    for iid, rec in recs.items():
        p = parse_id(iid)
        if p and isinstance(rec, dict):
            out.append((p[0], p[1], rec))
    return sorted(out, key=lambda x: (str(x[2].get("dispatched") or x[0]), x[2]["id"]))


def outcome(rec):
    """row / none / pending for one pass record."""
    state = rec.get("state")
    if state in ROW_OK:
        return "row"
    if state in ROW_NONE or (state in ("refused", "lost") and not dispatchable(rec)):
        return "none"
    return "pending"


def category_rest(recs, cat, today):
    """The date (YYYYMMDD) a category rests until, or None: its last
    ZERO_STREAK settled passes all filed no row, and the newest of them is
    under BACKOFF_DAYS days old."""
    settled = [(d, rec) for d, c, rec in passes(recs) if c == cat and outcome(rec) != "pending"]
    tail = settled[-ZERO_STREAK:]
    if len(tail) < ZERO_STREAK or any(outcome(rec) != "none" for _, rec in tail):
        return None
    try:
        last = _dt.datetime.strptime(tail[-1][0], "%Y%m%d").date()
    except ValueError:
        return None
    until = last + _dt.timedelta(days=BACKOFF_DAYS)
    return until.strftime("%Y%m%d") if today < until else None


def selffill_runs(usage_path, now, window_s=86400):
    """Headless runs in the window whose note names an SF- item (the lane run,
    its verifier and fix rounds)."""
    import usage_ledger
    n = 0
    try:
        text = Path(usage_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or not NOTE_RX.search(str(row.get("note") or "")):
            continue
        t = usage_ledger._epoch(row.get("ts"))
        if t is not None and now - t < window_s:
            n += 1
    return n


def scaled(cap, of_120):
    return int(cap) * of_120 // 120


def next_category(recs, today):
    """The next category in rotation after the newest pass's, skipping one
    already run today and one at rest; (category, None) or (None, why)."""
    day = today.strftime("%Y%m%d")
    hist = passes(recs)
    used = {c for d, c, _ in hist if d == day}
    start = (SELF_CATEGORIES.index(hist[-1][1]) + 1) if hist else 0
    resting = []
    for k in range(len(SELF_CATEGORIES)):
        cat = SELF_CATEGORIES[(start + k) % len(SELF_CATEGORIES)]
        if cat in used:
            continue
        if category_rest(recs, cat, today):
            resting.append(cat)
            continue
        return cat, None
    if resting:
        return None, "every category ran today or rests (" + ", ".join(resting) + ")"
    return None, "every category ran today"


def gate(root, budget, now, recs, open_work, in_flight, block=None, usage_path=None):
    """Why no self-fill pass may start now, or None."""
    if block:
        return block
    if open_work or in_flight:
        return "work open or in flight"
    if any(parse_id(i) and r.get("state") in IN_FLIGHT for i, r in recs.items()):
        return "a pass is in flight"
    cap = getattr(budget, "cap", 120)
    if budget.used() > scaled(cap, CUTOFF_OF_120):
        return f"runs {budget.used()}/{cap} past {scaled(cap, CUTOFF_OF_120)}"
    path = usage_path or getattr(budget, "usage_path", None) or Path(root) / USAGE_REL
    own = selffill_runs(path, now)
    if own >= scaled(cap, SHARE_OF_120):
        return f"self-fill share {own}/{scaled(cap, SHARE_OF_120)} runs in 24 h"
    day = _dt.datetime.fromtimestamp(now).strftime("%Y%m%d")
    today_n = sum(1 for d, _, _ in passes(recs) if d == day)
    if today_n >= per_day_cap(root):
        return f"{today_n}/{per_day_cap(root)} passes today"
    return None


def selffill_prompt(iid, cat, titles):
    names = "; ".join(f"{k} {v}" for k, v in sorted(titles.items()))
    return ("You are the AshLight (AL) self-fill lane (idle mode, decision 0113, "
            f"category {cat}) in a detached git worktree. Read CLAUDE.md first. No "
            "loop row is open. Find ONE concrete, verifiable improvement: "
            + BRIEFS[cat] + ". Read only: write no code, no test and no doc. If you "
            "find one, append exactly ONE row to ROADMAP.md under the matching "
            "'## Lane:' section, one bullet line: '- [ ] ID (lane) title. "
            "ZERO-CLICK: <how it runs with no player click>. ACCEPT: <the test or "
            "check that proves it>.' (ID upper-case words joined by '-', lane "
            "build / data / review; add HARD: only when the work needs deep design). "
            "The row stays inside the game ToS floor and decision 0113 (no input to "
            "the game, no clipboard or screen read without a press, no install, no "
            "release or tag). Do not duplicate an existing row (open, done or "
            "archived): " + names + ". If nothing is worth a row, change nothing "
            "and say so in one line. " + GATES.format(task=iid))


def selffill_checks(main_root, wt, load_rows=None):
    """Review findings for a self-fill pass (empty = fine): exactly one new
    row; it carries ZERO-CLICK: and ACCEPT:; it duplicates no open, done or
    archived row of main."""
    if load_rows is None:
        import roadmap
        load_rows = roadmap.load_rows
    main_titles = plan_titles(main_root)
    new = [r for r in load_rows(Path(wt)) if r["id"] not in main_titles]
    if len(new) != 1:
        return [f"{len(new)} new ROADMAP rows: a self-fill pass files exactly one"]
    row, out = new[0], []
    for tag in ("ZERO-CLICK:", "ACCEPT:"):
        if tag not in row.get("text", ""):
            out.append(f"row {row['id']} has no {tag} line")
    dup = is_duplicate(row["title"], main_titles.values())
    if dup:
        out.append(f"row {row['id']} '{row['title']}' duplicates existing '{dup}': drop it")
    return out


class SelfFillMixin:
    """Mixed into al_loop.Tick: the idle self-fill item (decision 0113)."""

    selffill_note = ""

    def self_fill_item(self, open_work, in_flight):
        """One SF- item for dispatch, or None (selffill_note says why)."""
        if not getattr(self.d, "self_fill", True):
            self.selffill_note = ""
            return None
        now = self.d.clock()
        recs = self.items.all()
        day = _dt.datetime.fromtimestamp(now).strftime("%Y%m%d")
        again = [r for d, _, r in passes(recs) if d == day and r.get("state") != "dispatched"
                 and outcome(r) == "pending" and dispatchable(r)]
        why = gate(self.root, self.d.budget, now, recs, open_work, in_flight,
                   block=self.blocked())
        today = _dt.datetime.fromtimestamp(now).date()
        cat = None
        if not why and again:  # a paused pass of today goes out again first
            self.selffill_note = f"idle: self-fill {again[0]['category']} again"
            return {k: again[0][k] for k in ("id", "kind", "category", "date", "title",
                                             "label", "prompt") if k in again[0]}
        if not why:
            cat, why = next_category(recs, today)
        if why:
            self.selffill_note = f"idle: self-fill waits: {why}"
            return None
        date = today.strftime("%Y%m%d")
        iid = item_id(date, cat)
        self.selffill_note = f"idle: self-fill {cat}"
        return {"id": iid, "kind": KIND, "category": cat, "date": date,
                "title": f"idle self-fill: {cat}", "label": f"self-fill {iid}",
                "prompt": selffill_prompt(iid, cat, plan_titles(self.d.main_tree))}
