"""LIVE-DATA-INSTALLED: what the live tools and watch sources share to read
the installed copy's data beside the checkout's own.

Play runs on the installed copy, so its data folder holds the newer parse
ledger, run history, snapshot probe report and verdicts. The folder comes
from server/al/paths.py installed_data_dir(); everything here is read only,
and an absent copy is simply not in the list. Used by tools/live1_report.py
and tools/watch_sources/ledger.py and launch.py. Standard library only.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.al import jsonfile, logshapes, paths  # noqa: E402

RUNTIME_REL = Path("ops/runtime")
MAX_LEDGER_BYTES = 2 * logshapes.MAX_BYTES
COPIES = ("checkout", "installed copy")  # the folders of source_dirs, in order

# what one ledger file is (LIVE-DATA-LEFTOVERS); SKIPPED ones add nothing
FOUND, MISSING, UNREADABLE, OTHER_VERSION = (
    "found", "missing", "unreadable", "other version")
SKIPPED = (UNREADABLE, OTHER_VERSION)
STATES = (FOUND, MISSING) + SKIPPED


def read_ledger(path):
    """(state, document) of one parse ledger file; the document is None
    unless the state is FOUND. Never restored, never written."""
    path = Path(path)
    doc = jsonfile.read_json(path, max_bytes=MAX_LEDGER_BYTES, encoding="ascii",
                             kind=dict, default=None)
    if doc is None:
        try:
            return (UNREADABLE if path.exists() else MISSING), None
        except OSError:
            return UNREADABLE, None
    if doc.get("schema") != logshapes.SCHEMA:
        return OTHER_VERSION, None
    return FOUND, doc


def source_dirs(root, ctx):
    """The state folders a watch source reads: the tree's ops/runtime, then
    the installed copy's data folder, that one only on the live root."""
    dirs = [Path(root) / RUNTIME_REL]
    data = paths.installed_data_dir() if ctx.get("live") else None
    return dirs + [data] if data is not None else dirs


def add_records(into, more):
    """Add {key: [n, first hour, last hour, ...]} records to `into`: counts
    summed, first / last widened, a shape's 'ok' flag kept from either."""
    for key, rec in more.items():
        have = into.get(key)
        if have is None:
            into[key] = list(rec)
            continue
        have[0] += rec[0]
        have[1] = min(have[1], rec[1])
        have[2] = max(have[2], rec[2])
        if len(rec) > 3:
            have[3] = have[3] or rec[3]


def merge_ledgers(ledgers):
    """One logshapes.Ledger with the hits, unknown area ids and shapes of
    all. A shape is confirmed only when one ledger confirmed it itself: hour
    stamps cannot prove the two-sighting rule across files."""
    out = logshapes.Ledger()
    for led in ledgers:
        add_records(out.hits, led.hits)
        add_records(out.area_ids, led.area_ids)
        add_records(out.shapes, led.shapes)
    return out
