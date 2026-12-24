"""UTIL-SAVED-SEARCHES (decision 0036 amendment 2026-12-02, research 0071
section 5 gap 11): the player's own saved search strings and trade links.

One bounded file in the runtime dir, ops/runtime/saved_searches.json,
schema 1:

    {"schema": 1, "entries": [{"id", "kind", "label", "text"}, ...]}

- at most MAX_ENTRIES (20) entries, in the player's order (oldest first);
- kind "search": an in-game search string, 1 to MAX_SEARCH (250, GGG's
  search box limit, decision 0030) characters, no control character;
- kind "link": an https link of at most MAX_LINK characters to a host of
  config/link_hosts.json or its subdomain (the companion's own rule,
  decision 0041), no port, no user part, no space or control character;
- label: 1 to MAX_LABEL (40) characters, no control character.

A bad entry, an unknown field or a file that is not an object is dropped on
read (decision 0036 bounds); a missing or unreadable file means no entry.
Each save keeps one .bak (jsonfile write_json backup=True) and a damaged
file is restored from it on read (RUN-DURABLE-STORES). Strings are copied
and links opened only on the player's click in the dashboard (decisions
0014, 0041); the core stores text and sends nothing anywhere. Not emptied
by Clear run history (the player's own tool, not a play record); in the
settings backup only when the player ticks it (settingsio
with_saved_searches); in the cut-over migrate table. Standard library only.
"""

import re
import threading
from pathlib import Path
from urllib.parse import urlsplit

from . import jsonfile, paths
from .text import savedsearch as words

SCHEMA = 1
FILE_NAME = "saved_searches.json"
MAX_ENTRIES = 20
MAX_LABEL = 40
MAX_SEARCH = 250
MAX_LINK = 2000
MAX_BYTES = 128 * 1024
KINDS = ("search", "link")
FIELDS = ("id", "kind", "label", "text")
HOSTS_FILE = "link_hosts.json"

_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_ID = re.compile(r"^s[0-9]{1,6}$")
_HOST = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")

# the player's sentences live in the text package (copy sheet
# docs/design/copy/savedsearch.md); re-exported here under the same names
BAD_BODY = words.BAD_BODY
BAD_LABEL = words.BAD_LABEL
BAD_SEARCH = words.BAD_SEARCH
BAD_LINK = words.BAD_LINK
FULL = words.FULL
SAME = words.SAME
GONE = words.GONE


class SearchError(ValueError):
    """A refused change; str() is the player's sentence."""


def default_path(runtime):
    return Path(runtime) / FILE_NAME


def load_hosts(path=None):
    """The lower-case host names of config/link_hosts.json; a missing or
    broken file gives () so every link is refused (fail closed)."""
    p = Path(path) if path is not None else paths.repo_root() / "config" / HOSTS_FILE
    doc = jsonfile.read_json(p, max_bytes=16 * 1024, kind=dict, default=None)
    hosts = doc.get("hosts") if isinstance(doc, dict) else None
    if not isinstance(hosts, list):
        return ()
    return tuple(h for h in hosts if isinstance(h, str) and _HOST.fullmatch(h))


class LazyHosts:
    """The load_hosts() tuple, read on the first iteration and then kept:
    config/link_hosts.json is opened only when a link is checked, never
    when a core attaches (decision 0049)."""

    def __init__(self, loader=None):
        self._loader = loader or load_hosts
        self._hosts = None
        self._lock = threading.Lock()

    def get(self):
        with self._lock:
            if self._hosts is None:
                self._hosts = tuple(self._loader())
            return self._hosts

    def __iter__(self):
        return iter(self.get())


def link_ok(url, hosts):
    """True for an https URL to a listed host or its subdomain, with no
    port, user part, space or control character, at most MAX_LINK long."""
    if not isinstance(url, str) or not url or len(url) > MAX_LINK:
        return False
    if _CTRL.search(url) or " " in url or "\\" in url:
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or port is not None or "@" in parts.netloc:
        return False
    host = (parts.hostname or "").lower()
    if not host or parts.netloc.lower() != host:
        return False
    return any(host == h or host.endswith("." + h) for h in hosts)


def clean_label(value):
    if not isinstance(value, str):
        raise SearchError(BAD_LABEL)
    text = value.strip()
    if not text or len(text) > MAX_LABEL or _CTRL.search(text):
        raise SearchError(BAD_LABEL)
    return text


def clean_text(kind, value, hosts):
    if kind == "search":
        if not isinstance(value, str):
            raise SearchError(BAD_SEARCH)
        text = value.strip()
        if not text or len(text) > MAX_SEARCH or _CTRL.search(text):
            raise SearchError(BAD_SEARCH)
        return text
    if kind == "link":
        text = value.strip() if isinstance(value, str) else ""
        if not link_ok(text, hosts):
            raise SearchError(BAD_LINK)
        return text
    raise SearchError(BAD_BODY)


def clean_row(row, hosts, with_id=True):
    """One checked entry (dict), or raises SearchError."""
    want = set(FIELDS) if with_id else set(FIELDS) - {"id"}
    if not isinstance(row, dict) or set(row) != want:
        raise SearchError(BAD_BODY)
    kind = row["kind"]
    if kind not in KINDS:
        raise SearchError(BAD_BODY)
    out = {"kind": kind, "label": clean_label(row["label"]),
           "text": clean_text(kind, row["text"], hosts)}
    if with_id:
        if not isinstance(row["id"], str) or not _ID.fullmatch(row["id"]):
            raise SearchError(BAD_BODY)
        out = dict({"id": row["id"]}, **out)
    return out


def clean(doc, hosts):
    """The entries of a parsed document: good rows only, unique ids and
    (kind, text) pairs, at most MAX_ENTRIES; anything else is dropped."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return []
    rows = doc.get("entries")
    if not isinstance(rows, list):
        return []
    out, ids, seen = [], set(), set()
    for row in rows:
        try:
            got = clean_row(row, hosts)
        except SearchError:
            continue
        if got["id"] in ids or (got["kind"], got["text"]) in seen:
            continue
        ids.add(got["id"])
        seen.add((got["kind"], got["text"]))
        out.append(got)
        if len(out) >= MAX_ENTRIES:
            break
    return out


def check_block(block, hosts):
    """The rows of a settings backup block ({"entries": [entry without
    id]}), each checked; raises SearchError for a block the store would
    not keep (not a list, over MAX_ENTRIES, a bad or repeated row)."""
    if not isinstance(block, dict) or set(block) != {"entries"}:
        raise SearchError(BAD_BODY)
    rows = block["entries"]
    if not isinstance(rows, list) or len(rows) > MAX_ENTRIES:
        raise SearchError(BAD_BODY)
    out, seen = [], set()
    for row in rows:
        got = clean_row(row, hosts, with_id=False)
        if (got["kind"], got["text"]) in seen:
            raise SearchError(BAD_BODY)
        seen.add((got["kind"], got["text"]))
        out.append(got)
    return out


class SavedSearches:
    """The saved entries, kept in memory and written on every change. A
    failed write raises OSError with the change kept in memory (the caller
    marks its Saver)."""

    def __init__(self, path, hosts=None):
        self.path = Path(path)
        # UTIL-SAVED-SEARCHES (decision 0036 amendment 2026-12-02): nothing is
        # read at attach; the file on first use, the host list on the first
        # link check (decision 0049: an isolated core opens no config file)
        self.hosts = tuple(hosts) if hosts is not None else LazyHosts()
        self._lock = threading.RLock()
        self._loaded = None

    @property
    def _rows(self):
        with self._lock:
            if self._loaded is None:
                self._loaded = clean(jsonfile.read_json(
                    self.path, max_bytes=MAX_BYTES, kind=dict, default=None,
                    backup=True), self.hosts)
            return self._loaded

    @_rows.setter
    def _rows(self, rows):
        with self._lock:
            self._loaded = rows

    def view(self):
        with self._lock:
            rows = [dict(r) for r in self._rows]
        return {"schema": SCHEMA, "max": MAX_ENTRIES, "entries": rows}

    def _next_id(self):
        n = 0
        for r in self._rows:
            n = max(n, int(r["id"][1:]))
        return f"s{n + 1}"

    def add(self, kind, label, text):
        """Add one entry at the end; returns it. Raises SearchError for a
        bad entry, a full list or one already saved."""
        if kind not in KINDS:
            raise SearchError(BAD_BODY)
        row = {"kind": kind, "label": clean_label(label),
               "text": clean_text(kind, text, self.hosts)}
        with self._lock:
            if any(r["kind"] == kind and r["text"] == row["text"] for r in self._rows):
                raise SearchError(SAME)
            if len(self._rows) >= MAX_ENTRIES:
                raise SearchError(FULL)
            row = dict({"id": self._next_id()}, **row)
            self._rows.append(row)
        self.save()
        return dict(row)

    def remove(self, entry_id):
        with self._lock:
            keep = [r for r in self._rows if r["id"] != entry_id]
            if len(keep) == len(self._rows):
                raise SearchError(GONE)
            self._rows = keep
        self.save()

    def import_rows(self, rows):
        """Add checked backup rows after the player's own while there is
        room; a row already saved is kept as it is. Returns (added, full).
        The write happens once at the end (OSError is the caller's)."""
        added = full = 0
        with self._lock:
            for row in rows:
                if any(r["kind"] == row["kind"] and r["text"] == row["text"]
                       for r in self._rows):
                    continue
                if len(self._rows) >= MAX_ENTRIES:
                    full += 1
                    continue
                self._rows.append(dict({"id": self._next_id()}, **row))
                added += 1
        if added:
            self.save()
        return added, full

    def export_block(self):
        """{"entries": [entry without id]} or None when nothing is saved."""
        with self._lock:
            rows = [{k: r[k] for k in FIELDS if k != "id"} for r in self._rows]
        return {"entries": rows} if rows else None

    def save(self):
        with self._lock:
            doc = {"schema": SCHEMA, "entries": [dict(r) for r in self._rows]}
        jsonfile.write_json(self.path, doc, backup=True)
