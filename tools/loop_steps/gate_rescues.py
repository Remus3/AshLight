"""Decision 0117: every tick names the tests that the loop's suite rescued in
the last 7 days (red on a time limit, then green alone 3 times), so that a
rescue never hides a condition that would reopen a budget or a stream split.

work(tick) -> one line with each test and its count, or None. It reads only
tools/suite_confirm.py's log under tick.root. A test rescued 5 times also gets
a row (tools/watch_sources/gate_rescue.py). Never imports al_loop. Python
stdlib only.
"""

from watch_sources import gate_rescue


def work(tick):
    found = gate_rescue.rescues(tick.root, tick.d.clock())
    if not found:
        return None
    return "gate rescues, 7 days: " + ", ".join(
        f"{node.rsplit('::', 1)[-1]} x{n}" for node, n in sorted(found.items()))
