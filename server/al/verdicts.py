"""RUN-VERDICTS-CORE (finding F-062, OPEN-27; decision 0040 amendment
2026-11-18): the 'Tried in game' verdict store.

Some checks only the player can make in game: does an AshLight-made
.build load, does a search string do what it says, does the filter
snippet or a merged filter import, does the overlay keep its FPS budget.
The player records each try with one dashboard click, Worked or Refused,
plus an optional short note. The record is one bounded local file,
ops/runtime/verdicts.json (gitignored); nothing is sent to the game or
anywhere else, and nothing is read from the game.

- Check ids are a fixed list (CHECKS); any other id is refused.
- A result is "worked" or "refused".
- A note is printable ASCII (0x20 to 0x7e) of at most MAX_NOTE
  characters after trimming; anything else is refused, never cut. It is
  optional for "worked" and required for a new "refused" verdict (AL-1,
  W48: a refusal with no reason tells nobody what to fix; the card names
  REASONS as example words to type). Rows already in the file keep loading
  with an empty note.
- The file keeps the newest MAX_ROWS rows; the newest row of a check is
  its verdict. Written through jsonfile (atomic, durable, one .bak).

tools/live_verdicts.py reads the file back and drafts the ROADMAP flips.
Standard library only.
"""

import threading
import time
from pathlib import Path

from . import jsonfile

FILE_NAME = "verdicts.json"
SCHEMA = 1
MAX_ROWS = 50
MAX_NOTE = 200
MAX_BYTES = 64 * 1024  # 50 rows of a 200-char note fit with room to spare

# (check id, what the player tried). Order is the card's order.
CHECKS = (
    ("TC-BUILDFILE-LIVE", "An AshLight-made .build file loaded in game"),
    ("LIVE-SEARCHSTR", "A copied search string pasted into a game search box"),
    ("LIVE-FILTER", "The downloaded AshLight filter snippet imported in game"),
    ("LIVE-FILTER-MERGE", "A merged filter (your filter plus AshLight's blocks) loaded in game"),
    ("OVL-FPS", "One map played with the overlay shown, FPS as usual"),
)
CHECK_IDS = tuple(c for c, _ in CHECKS)
LABELS = dict(CHECKS)
RESULTS = ("worked", "refused")
# AL-1: example reasons the card names for a refusal; any reason may be typed.
REASONS = ("did not import", "wrong text", "game error")
REASON_NEEDED = "say why it was refused in the note"
REASK_DONE = "this check has no refusal waiting for a reason"


class VerdictError(ValueError):
    """A verdict the store refuses; str() is the reason, safe to show."""


def clean_note(note):
    """The trimmed note ('' for None), or VerdictError."""
    if note is None:
        return ""
    if not isinstance(note, str):
        raise VerdictError("note must be text")
    note = note.strip()
    if len(note) > MAX_NOTE:
        raise VerdictError(f"note is longer than {MAX_NOTE} characters")
    if any(not (0x20 <= ord(ch) <= 0x7e) for ch in note):
        raise VerdictError("note must be plain ASCII letters, digits and punctuation")
    return note


def make_row(check, result, note=None, now=None, need_reason=True):
    """A clean verdict row, or VerdictError. A refused verdict needs a
    note unless need_reason is False (rows read back from the file)."""
    if not isinstance(check, str) or check not in LABELS:
        raise VerdictError("unknown check id")
    if result not in RESULTS:
        raise VerdictError("result must be worked or refused")
    at = int(time.time() if now is None else now)
    note = clean_note(note)
    if need_reason and result == "refused" and not note:
        raise VerdictError(REASON_NEEDED)
    return {"check": check, "result": result, "note": note, "at": at}


def _clean_row(raw):
    """A row read from the file, cleaned, or None."""
    if not isinstance(raw, dict):
        return None
    at = raw.get("at")
    if isinstance(at, bool) or not isinstance(at, int) or at < 0:
        return None
    try:
        return make_row(raw.get("check"), raw.get("result"), raw.get("note"), now=at,
                        need_reason=False)
    except VerdictError:
        return None


def load(path, restore=True):
    """The clean rows of the file, oldest first, at most MAX_ROWS ([] when
    missing, oversized or broken; a broken file falls back to its .bak).
    restore=False: the .bak is only read, the broken file left as it is
    (another copy's store, LIVE-DATA-INSTALLED)."""
    doc = jsonfile.read_json(path, max_bytes=MAX_BYTES, kind=dict, backup=restore)
    if doc is None and not restore and Path(path).is_file():
        doc = jsonfile.read_json(jsonfile.bak_path(path), max_bytes=MAX_BYTES, kind=dict)
    raw = doc.get("rows") if isinstance(doc, dict) else None
    if not isinstance(raw, list):
        return []
    rows = [r for r in (_clean_row(x) for x in raw[-MAX_ROWS:]) if r is not None]
    return rows[-MAX_ROWS:]


def latest(rows):
    """{check id: its newest row} over `rows` (oldest first)."""
    out = {}
    for r in rows:
        out[r["check"]] = r
    return out


def reask_ids(rows):
    """AL-W49-3: the checks whose newest verdict is a refusal with no reason
    (recorded before AL-1 made the reason required), in card order. The card
    asks each one once for its reason; a saved reason ends the ask."""
    last = latest(rows)
    return [cid for cid in CHECK_IDS
            if last.get(cid, {}).get("result") == "refused" and not last[cid].get("note")]


def view(rows):
    """The API / read-back document: every check with its newest verdict
    (None when untried), the checks to re-ask for a reason and the rows,
    newest first."""
    last = latest(rows)
    return {"schema": SCHEMA,
            "reask": reask_ids(rows),
            "checks": [{"id": cid, "label": label, "verdict": last.get(cid)}
                       for cid, label in CHECKS],
            "results": list(RESULTS),
            "reasons": list(REASONS),
            "max_note": MAX_NOTE,
            "rows": list(reversed(rows))}


class VerdictStore:
    """The verdict file of one runtime dir. Thread safe: HTTP handler
    threads call add() and snapshot()."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self.rows = load(self.path)

    def add(self, check, result, note=None, now=None):
        """Record one verdict and write the file. Returns the row.
        VerdictError for a refused verdict (nothing changed); OSError when
        the file could not be written (nothing changed in memory)."""
        row = make_row(check, result, note, now)
        with self._lock:
            rows = (self.rows + [row])[-MAX_ROWS:]
            jsonfile.write_json(self.path, {"schema": SCHEMA, "rows": rows},
                                backup=True)
            self.rows = rows
        return dict(row)

    def add_reason(self, check, note):
        """AL-W49-3: record the reason for a refusal saved with none. The new
        row repeats the refusal with its first date ("at") and the reason, so
        the read-back keeps when the game refused it. VerdictError when the
        check's newest verdict is not a reasonless refusal (asked once) or
        the note is empty or bad; OSError as add()."""
        if not isinstance(check, str) or check not in LABELS:
            raise VerdictError("unknown check id")
        note = clean_note(note)
        if not note:
            raise VerdictError(REASON_NEEDED)
        with self._lock:
            if check not in reask_ids(self.rows):
                raise VerdictError(REASK_DONE)
            row = make_row(check, "refused", note, now=latest(self.rows)[check]["at"])
            rows = (self.rows + [row])[-MAX_ROWS:]
            jsonfile.write_json(self.path, {"schema": SCHEMA, "rows": rows},
                                backup=True)
            self.rows = rows
        return dict(row)

    def snapshot(self):
        with self._lock:
            rows = [dict(r) for r in self.rows]
        return view(rows)


def default_path(runtime):
    return Path(runtime) / FILE_NAME
