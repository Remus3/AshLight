"""ACTIVE-BUILD-PICK (decision 0096): which build is in use, per character.

One bounded player-data file, build/source.json under the core's runtime
dir (ops/runtime, gitignored; beside the per-character build files, so the
installer's migrate carries it with the build/ tree), schema 1, written
atomically with one `.bak` of its last good copy (jsonfile, F-014) and
read with the .bak restore:

    {"schema": 1, "chars": {"<character>": {"tab": "k1", "at": <unix s>}}}

STARTER-PLAN adds an optional "made" map beside "chars", {"k1": {"name":
"<character>", "at": <unix s>}}: the character each Kindler tab's plan was
made for, so Play never offers it to another one. It lives here, not in the
Kindler tabs file, because that file is in the settings export. At most
MAX_MADE entries, the oldest leaves first; a file without it still loads.
A new plan on a tab ends every other character's choice of it, and an
optional "lost" map, {"<character>": {"at": <unix s>}}, keeps who to tell
until that character's next choice.

Only Kindler choices are stored: a character with no entry uses its pasted
build (decision 0045). At most MAX_CHARS characters (decision 0038's
bound); the oldest choice leaves first. A choice whose Kindler tab is gone
is dropped with the tab's maker (prune); one with no result reads as the
pasted build. Not cleared by Clear run history (the build files
are not either) and not in the settings export. Character names stay on
this computer. Thread safe; standard library only; nothing is read from
the game, nothing is sent.
"""

import dataclasses
import re
import threading
from pathlib import Path

from .. import jsonfile, num
from . import kindlerplan, model

DIR_NAME = "build"
FILE_NAME = "source.json"
SCHEMA = 1
MAX_CHARS = 12
MAX_MADE = 12
MAX_NAME = 64
MAX_BYTES = 16 * 1024
_TAB = re.compile(r"^k[0-9]{1,6}$")


@dataclasses.dataclass(frozen=True)
class StageBuild(model.Build):
    """A Kindler plan stage in use as the build. stage_label: the
    template's name for it. current_from: the lowest character level the
    stage is current for; its own level is where it ends. last_stage: no
    stage follows it, so no level is past it (KINDLER-LEVEL-CAP)."""

    stage_label: str = ""
    current_from: int = 1
    last_stage: bool = False


PLACES = (kindlerplan.BY_ZONE, kindlerplan.BY_ACT, kindlerplan.BY_AREA_LEVEL)


def current_from(stages, index, by=None):
    """The level a stage is current from: 1 when the player's place picked
    it (`by`, kindlerplan.current_stage), else the one after the end of
    the stage before it."""
    if by in PLACES or index <= 0:
        return 1
    return stages[index - 1]["level"] + 1


def stage_build(build, stages, index, by=None):
    """`build` (a parsed Kindler stage) as a StageBuild with no gear: the
    weapon base in its XML is there for PoB's scoring only, never an item
    to compare with (STARTER-PLAN, wave 83 ruling 8)."""
    fields = {f.name: getattr(build, f.name) for f in dataclasses.fields(model.Build)}
    fields["gear"] = {}
    return StageBuild(**fields, stage_label=stages[index].get("label") or "",
                      current_from=current_from(stages, index, by),
                      last_stage=index == len(stages) - 1)


def default_path(runtime):
    return Path(runtime) / DIR_NAME / FILE_NAME


def clean_name(name):
    """A character name the file may hold, or None."""
    if not isinstance(name, str) or not 0 < len(name) <= MAX_NAME:
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        return None
    return name


def clean_tab(tab_id):
    return tab_id if isinstance(tab_id, str) and _TAB.match(tab_id) else None


def clean(doc):
    """{name: {"tab", "at"}} of a loaded document; bad entries dropped, at
    most MAX_CHARS (the newest)."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return {}
    chars = doc.get("chars")
    if not isinstance(chars, dict):
        return {}
    out = {}
    for name, entry in chars.items():
        if clean_name(name) is None or not isinstance(entry, dict):
            continue
        tab = clean_tab(entry.get("tab"))
        at = num.finite(entry.get("at"))
        if tab is None or at is None or at < 0 or isinstance(entry.get("at"), bool):
            continue
        out[name] = {"tab": tab, "at": int(at)}
    return _bound(out)


def _bound(chars, cap=MAX_CHARS):
    if len(chars) <= cap:
        return chars
    keep = sorted(chars.items(), key=lambda kv: kv[1]["at"])[-cap:]
    return dict(keep)


def clean_made(doc):
    """{tab id: {"name", "at"}} of a loaded document; bad entries dropped."""
    made = doc.get("made") if isinstance(doc, dict) and doc.get("schema") == SCHEMA else None
    out = {}
    for tab, entry in made.items() if isinstance(made, dict) else ():
        if clean_tab(tab) is None or not isinstance(entry, dict):
            continue
        name, at = clean_name(entry.get("name")), num.finite(entry.get("at"))
        if name is None or at is None or at < 0 or isinstance(entry.get("at"), bool):
            continue
        out[tab] = {"name": name, "at": int(at)}
    return _bound(out, MAX_MADE)


def clean_lost(doc):
    """{name: {"at"}} of a loaded document; bad entries dropped."""
    lost = doc.get("lost") if isinstance(doc, dict) and doc.get("schema") == SCHEMA else None
    out = {}
    for name, entry in lost.items() if isinstance(lost, dict) else ():
        at = num.finite(entry.get("at")) if isinstance(entry, dict) else None
        if clean_name(name) is None or at is None or at < 0 or isinstance(entry["at"], bool):
            continue
        out[name] = {"at": int(at)}
    return _bound(out)


class SourceStore:
    """The choices, kept in memory and written on every change. A failed
    write raises OSError with the change kept in memory (the plug marks its
    Saver, which writes it again with back-off)."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        doc = jsonfile.read_json(self.path, max_bytes=MAX_BYTES, kind=dict,
                                 default=None, backup=True)
        self._chars = clean(doc)
        self._made = clean_made(doc)
        self._lost = clean_lost(doc)

    def get(self, name):
        """{"tab", "at"} of the character's Kindler choice, or None."""
        with self._lock:
            got = self._chars.get(name) if isinstance(name, str) else None
            return dict(got) if got else None

    def set(self, name, tab_id, at):
        """Make the Kindler tab the character's build in use. ValueError on
        a bad name or tab id."""
        name, tab_id = clean_name(name), clean_tab(tab_id)
        if name is None or tab_id is None:
            raise ValueError("bad build choice")
        with self._lock:
            self._chars.pop(name, None)
            self._chars[name] = {"tab": tab_id, "at": max(0, int(at))}
            self._chars = _bound(self._chars)
            self._lost.pop(name, None)
        self.save()

    def maker(self, tab_id):
        """The character the tab's plan was made for, or None (unknown)."""
        with self._lock:
            got = self._made.get(tab_id) if isinstance(tab_id, str) else None
            return got["name"] if got else None

    def note_made(self, tab_id, name, at):
        """Record the character the tab's new plan was made for and end
        every other character's choice of the tab. ValueError on a bad name
        or tab id."""
        name, tab_id = clean_name(name), clean_tab(tab_id)
        if name is None or tab_id is None:
            raise ValueError("bad plan owner")
        with self._lock:
            self._made[tab_id] = {"name": name, "at": max(0, int(at))}
            self._made = _bound(self._made, MAX_MADE)
            self._replaced(tab_id, name, at)
        self.save()

    def _replaced(self, tab_id, name, at):
        """End the choice of the tab of everyone but `name`. Locked."""
        for other in [n for n, c in self._chars.items() if c["tab"] == tab_id and n != name]:
            del self._chars[other]
            self._lost.pop(other, None)
            self._lost[other] = {"at": max(0, int(at))}
        self._lost = _bound(self._lost)

    def forget_made(self, tab_id, at):
        """The tab holds a new plan of unknown maker: nobody's choice."""
        with self._lock:
            self._made.pop(tab_id, None)
            self._replaced(tab_id, None, at)
        self.save()

    def lost(self, name):
        """When another plan took the place of the one the character had in
        use (unix s), until its next choice; else None."""
        with self._lock:
            got = self._lost.get(name) if isinstance(name, str) else None
            return got["at"] if got else None

    def forget_lost(self, name):
        with self._lock:
            if self._lost.pop(name, None) is None:
                return
        self.save()

    def tabs(self):
        """The Kindler tab ids a choice or a maker names."""
        with self._lock:
            return {c["tab"] for c in self._chars.values()} | set(self._made)

    def prune(self, gone):
        """Forget the choices and makers of the closed tabs `gone`. True
        when something was removed (and the file written)."""
        with self._lock:
            names = [n for n, c in self._chars.items() if c["tab"] in gone]
            made = [t for t in self._made if t in gone]
            for n in names:
                del self._chars[n]
            for t in made:
                del self._made[t]
        if names or made:
            self.save()
        return bool(names or made)

    def drop(self, name):
        """Back to the pasted build for the character. True when a choice
        was removed (and the file written)."""
        with self._lock:
            had = isinstance(name, str) and self._chars.pop(name, None) is not None
            told = isinstance(name, str) and self._lost.pop(name, None) is not None
        if had or told:
            self.save()
        return had

    def save(self):
        with self._lock:
            doc = {"schema": SCHEMA, "chars": {k: dict(v) for k, v in self._chars.items()}}
            if self._made:
                doc["made"] = {k: dict(v) for k, v in self._made.items()}
            if self._lost:
                doc["lost"] = {k: dict(v) for k, v in self._lost.items()}
        jsonfile.write_json(self.path, doc, backup=True)
