"""Support swap words (TC-SUPPORT-RANK, decision 0103).

The Build card's rows for the support ranking
(server/al/theorycraft/supportrank.py, published by
server/al/plug/supportrank.py): a short head line, then at most 3 swap
rows, best first, and a note when the run stopped early. The numbers are
Path of Building's own blended percent changes (decision 0024); this
module only words them. Templates: docs/design/copy/supportrank.md, edited
in both places together; tests/test_tc_support_rank.py pins every sentence
exactly. Pure functions and constants; stdlib only.
"""

from .common import _signed

NAME_MAX = 20  # characters of a gem name kept in a row (the pager's one line)

HEAD_TEXT = "Swaps: PoB estimate, not advice"
ROW_TEXT = "Swap {weak} for {name}: {score}"
DETAIL_TEXT = " (DPS {dps}, EHP {ehp})"
PARTIAL_TEXT = "Partial: {tried} of {total} supports checked."


def _gem(value):
    if not isinstance(value, str):
        return None
    name = " ".join(value.split())
    if not name or not name.isascii():
        return None
    return name if len(name) <= NAME_MAX else name[:NAME_MAX - 3].rstrip() + "..."


def _pct(n):
    if isinstance(n, bool) or not isinstance(n, (int, float)):
        return None
    return _signed(round(float(n), 1)) + "%"


def rows(doc):
    """The Build card lines of one ranking run (supportrank.rank()): the
    head and the swap rows, or [] when there is nothing to show (no rows,
    a failed run, a bad name)."""
    if not isinstance(doc, dict) or doc.get("state") not in ("final", "partial"):
        return []
    weak = _gem(doc.get("weakest"))
    if weak is None:
        return []
    got = doc.get("rows") if isinstance(doc.get("rows"), list) else []
    out = []
    for r in got[:3]:
        if not isinstance(r, dict):
            continue
        name, score = _gem(r.get("name")), _pct(r.get("score"))
        if name is None or score is None:
            continue
        line = ROW_TEXT.format(weak=weak, name=name, score=score)
        dps, ehp = _pct(r.get("dps")), _pct(r.get("ehp"))
        if dps is not None and ehp is not None:
            line += DETAIL_TEXT.format(dps=dps, ehp=ehp)
        out.append(line)
    return [HEAD_TEXT] + out if out else []


def note(doc):
    """The partial note of a run that stopped early, else None."""
    if not rows(doc) or doc.get("state") != "partial":
        return None
    tried, total = doc.get("tried"), doc.get("candidates")
    if isinstance(tried, bool) or isinstance(total, bool):
        return None
    if isinstance(tried, int) and isinstance(total, int) and 0 <= tried <= total:
        return PARTIAL_TEXT.format(tried=tried, total=total)
    return None
