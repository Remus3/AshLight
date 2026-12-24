"""Gate rescues (decision 0117): a timing test that the loop keeps rescuing is
itself a finding.

A local source: no request. It reads the rescue log that
tools/suite_confirm.py writes, under the tree root it is given (ctx["root"];
else this checkout, only when ctx["live"] is true). A test rescued LIMIT
times within WINDOW_S (B1, in FIRST_TIME, at its first rescue, because such a
red counts for decision 0060's split) gives one finding of kind timingrescue: row
TIMING-RESCUE-<TEST>-<YYYYMMDD>. A test is reported once per WINDOW_S (its
last report time is kept in this source's own data). Filing, and the HALT
check, is tools/watch_file.py's. Python stdlib only.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

NAME = "gate-rescue"
KIND = "timingrescue"
LIMIT = 5
FIRST_TIME = ("tests/test_budgets.py::test_real_loop_body_10_s_worst_case_under_half_percent",)
WINDOW_S = 7 * 86400
LEDGER_REL = Path("ops/loop/control/gate_rescues.jsonl")


def _root(ctx):
    root = ctx.get("root")
    if root:
        return Path(root)
    return ROOT if ctx.get("live") else None


def token_of(node):
    """A test id as a row word: its function name, without 'test_'."""
    name = node.rsplit("::", 1)[-1].split("[", 1)[0]
    tok = re.sub(r"[^A-Z0-9]+", "-", re.sub(r"^test_", "", name).upper()).strip("-")
    return tok[:40].strip("-") or "UNNAMED"


def rescues(root, now):
    """{test id: rescues within the window}; a broken line is skipped."""
    import loop_base
    out = {}
    try:
        lines = (root / LEDGER_REL).read_text(encoding="ascii", errors="replace").splitlines()
    except OSError:
        return out
    for ln in lines:
        try:
            doc = json.loads(ln)
            at, node = loop_base.epoch_of(doc["ts"]), doc["test"]
        except (ValueError, KeyError, TypeError):
            continue
        if isinstance(node, str) and at is not None and 0 <= now - at <= WINDOW_S:
            out[node] = out.get(node, 0) + 1
    return out


def check(state, now, fetch, ctx):
    root = _root(ctx or {})
    if root is None:
        return []
    data = dict(state.get("data") or {})
    told = {k: v for k, v in (data.get("told") or {}).items()
            if isinstance(v, (int, float)) and now - v < WINDOW_S}
    found = []
    for node, n in sorted(rescues(root, now).items()):
        if n < (1 if node in FIRST_TIME else LIMIT) or node in told:
            continue
        told[node] = now
        tok = token_of(node)
        found.append({"kind": KIND, "key": f"rescue:{tok}:{int(now)}",
                      "tokens": {"TEST": tok}})
    data["told"] = told
    state["data"] = data
    return found


SOURCE = {
    "name": NAME,
    "home": "loop",
    "cadence_s": 0,
    "window": None,
    "needs_web_data": True,
    "hosts": [],
    "urls": [],
    "purpose": "dev: timing tests rescued too often",
    "check": check,
}
