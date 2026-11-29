"""TC-ROT-MODEL (decision 0100 item 5): the rotation order of one rotation
read (theorycraft/rotread.py) and the cached gem snapshot tags.

(a) Keep up: setup skills of the read whose with / without TotalDPS of the
    top damage skill clears decision 0024's 1 percent sidegrade band
    (delta.pct and delta.SIDEGRADE_PCT), each with its own PoB Duration,
    else Cooldown, shown raw ("recast every <N> s"). Larger PoB gain first,
    ties by name; the gain itself is never stored.
(b) Boss: the skill with the highest PoB TotalDPS under the read's boss
    inputs (Boss, or Pinnacle where the caller marked the area), ties by
    name; none when the read had no boss inputs.
(c) Packs: skills whose cached gem snapshot entry (decision 0083) carries
    an Area, Chaining or Projectile tag, by PoB packs TotalDPS, ties by
    name. A skill the snapshot does not name is never guessed into the
    list; with no snapshot there is no pack order ("tags": False).

Sorting and the existing band are AshLight's only rules. Every number kept
is a raw PoB output from the read (decision 0100 item 3). The words live in
server/al/text/rotation.py. Nothing is fetched, written or sent; standard
library only.
"""

import json
from pathlib import Path

from .. import hotreload, num
from . import archetypes, delta, gemadvice, rotread

FINAL, PARTIAL, FAILED, PENDING, OFF = (rotread.FINAL, rotread.PARTIAL, rotread.FAILED,
                                        rotread.PENDING, rotread.OFF)
STATES = (FINAL, PARTIAL, FAILED, PENDING, OFF)

# tag ids of repoe-fork's gem export and their shown words (gem_tags.json)
PACK_TAGS = frozenset(("area", "aoe", "chaining", "chain", "chains",
                       "projectile", "projectiles"))
SETUP_SOURCES = ("Duration", "Cooldown")
NAME_MAX = 80

norm = gemadvice.norm


# --- the gem snapshot tags ---------------------------------------------------------

def pack_names(doc):
    """{match key} of the released gems tagged Area, Chaining or Projectile
    in a parsed repoe-fork style gems document; set() for anything else."""
    out = set()
    for entry in doc.values() if isinstance(doc, dict) else ():
        if not isinstance(entry, dict) or not gemadvice._released(entry):
            continue
        name = archetypes._gem_name(entry)
        if not isinstance(name, str) or len(name) > NAME_MAX:
            continue
        if gemadvice._tags(entry) & PACK_TAGS:
            out.add(norm(name))
    out.discard("")
    return out


def _load(path):
    p = Path(path)
    if p.stat().st_size > archetypes.GEMS_MAX_BYTES:
        raise ValueError("gems file too large")
    return pack_names(json.loads(p.read_bytes()))


_watches = {}  # {path: hotreload.Watched}, at most gemadvice.WATCH_MAX


def pack_index(path=None):
    """pack_names() of the cached gems snapshot (re-read on change, the last
    good copy kept), or None when it is missing or unreadable."""
    target = Path(path) if path is not None else archetypes.gems_path()
    with gemadvice._watch_lock:
        watch = _watches.get(target)
        if watch is None:
            if len(_watches) >= gemadvice.WATCH_MAX:
                _watches.pop(next(iter(_watches)))
            watch = _watches[target] = hotreload.Watched(
                target, _load, name="skill gem list", default=None, registry=False)
    return watch.get()


# --- the order -----------------------------------------------------------------------

def _name(row):
    name = row.get("name") if isinstance(row, dict) else None
    if not isinstance(name, str):
        return None
    name = " ".join(name.split())
    return name if name and len(name) <= NAME_MAX else None


def _dps(outputs):
    v = num.finite(outputs.get("TotalDPS")) if isinstance(outputs, dict) else None
    return v if v is not None and v > 0 else None


def _skills(doc):
    """{group: (name, packs outputs, boss outputs or None)} of the read's
    readable skill rows."""
    out = {}
    rows = doc.get("skills")
    for row in rows if isinstance(rows, list) else ():
        name = _name(row)
        group = row.get("group") if isinstance(row, dict) else None
        if name is None or not isinstance(group, int) or isinstance(group, bool):
            continue
        packs = row.get("packs") if isinstance(row.get("packs"), dict) else {}
        boss = row.get("boss") if isinstance(row.get("boss"), dict) else None
        out.setdefault(group, (name, packs, boss))
    return out


def _keep(doc, skills):
    rows = []
    setup = doc.get("setup")
    for s in setup if isinstance(setup, list) else ():
        if not isinstance(s, dict):
            continue
        group = s.get("group")
        if isinstance(group, bool) or group not in skills:
            continue
        name, packs, _ = skills[group]
        on, off = num.finite(s.get("with")), num.finite(s.get("without"))
        if on is None or off is None or off <= 0:
            continue  # no base for the band: never guessed
        change = delta.pct(off, on)
        if change is None or change <= delta.SIDEGRADE_PCT:
            continue
        for source in SETUP_SOURCES:
            every = num.finite(packs.get(source))
            if every is not None and every > 0:
                rows.append((-change, name, {"name": name, "every_s": every,
                                             "source": source}))
                break
    rows.sort(key=lambda r: (r[0], r[1]))
    return [r[2] for r in rows]


def _boss(doc, skills):
    value = doc.get("boss")
    if value not in rotread.BOSS_VALUES:
        return None
    best = None
    for name, _, boss in skills.values():
        dps = _dps(boss)
        if dps is not None and (best is None or (-dps, name) < best):
            best = (-dps, name)
    return None if best is None else {"name": best[1], "value": value}


def _packs(skills, tags):
    rows = []
    for name, packs, _ in skills.values():
        dps = _dps(packs)
        if dps is not None and norm(name) in tags:
            rows.append((-dps, name))
    rows.sort()
    return [{"name": name} for _, name in rows]


def order(read, tags):
    """The rotation order of one read (a rotread.read() document or a
    Reader answer {"state", "key", "result"}) with the pack_names() set
    (None while the gem snapshot is missing). Returns {"state", "why",
    "keep": [{"name", "every_s", "source"}], "boss": {"name", "value"} or
    None, "packs": [{"name"}], "tags": bool}. Never raises."""
    doc = read if isinstance(read, dict) else None
    if doc is not None and "result" in doc and "skills" not in doc:
        doc = doc["result"] if isinstance(doc.get("result"), dict) else {
            "state": doc.get("state")}
    state = doc.get("state") if doc is not None else OFF
    if state not in STATES:
        state = FAILED
    why = doc.get("why") if doc is not None and isinstance(doc.get("why"), str) else ""
    has_tags = isinstance(tags, (set, frozenset))
    model = {"state": state, "why": why, "keep": [], "boss": None, "packs": [],
             "tags": has_tags}
    if state not in (FINAL, PARTIAL):
        return model
    skills = _skills(doc)
    model["keep"] = _keep(doc, skills)
    model["boss"] = _boss(doc, skills)
    model["packs"] = _packs(skills, tags) if has_tags else []
    return model
