"""UTIL-SEARCHSTR-TABLET: the mod wording of precursor tablets and relics.

Source: the repoe-fork poe2 export only, as cached by the snapshot tool
(decision 0009, one web_data opt-in): mods.json and base_items.json.
Nothing from it is tracked in this repo.

Two halves, as gemdetail:

- derive() / refresh(): run by the snapshot tool in its own process (never
  by the core). mods.json is about 13 MB, too big for the core to parse in
  play (decision 0002 budgets), so the tool writes the few wording lines to
  <cache>/endgame_mods.json.
- Pool: the core's capped read of that file, re-read when it changes.

A mod rolls on a tablet or a relic when it is a prefix or suffix of that
base's domain and the first spawn weight tag the base carries is above 0.
The base's own domain and tags are used, so no domain or tag name is
written down here. Standard library only; no network code.
"""

import json
import os
import re
from pathlib import Path

from .. import jsonfile

FILE_NAME = "endgame_mods.json"
SCHEMA = 1
# item_class of each pool in base_items.json (tablets: research 0065)
CLASSES = {"tablet": ("TowerAugmentation",), "relic": ("Relic",)}
INPUTS = ("mods", "base_items")
MAX_LINES = 400
MAX_LINE = 200
FILE_MAX_BYTES = 256 * 1024
_MARKUP = re.compile(r"\[(?:[^\]|]*\|)?([^\]]*)\]")  # [Id|Shown words]


def _bases(doc, classes):
    """[(domain, tags)] of the released bases of these item classes."""
    out = []
    for base in doc.values() if isinstance(doc, dict) else ():
        if not isinstance(base, dict) or base.get("item_class") not in classes:
            continue
        domain, tags = base.get("domain"), base.get("tags")
        if base.get("release_state") == "unreleased" or not isinstance(tags, list):
            continue
        out.append((domain, {t for t in tags if isinstance(t, str)} | {"default"}))
    return out


def _rolls_on(mod, bases):
    weights = mod.get("spawn_weights")
    if mod.get("generation_type") not in ("prefix", "suffix") or not isinstance(weights, list):
        return False
    for domain, tags in bases:
        if mod.get("domain") != domain:
            continue
        for w in weights:
            if isinstance(w, dict) and isinstance(w.get("tag"), str) and w["tag"] in tags:
                if isinstance(w.get("weight"), int) and w["weight"] > 0:
                    return True
                break
    return False


def derive(mods, base_items):
    """{"tablet": [wording lines], "relic": [...]}, sorted, no repeats;
    empty lists for documents of another shape."""
    bases = {pool: _bases(base_items, classes) for pool, classes in CLASSES.items()}
    found = {pool: set() for pool in CLASSES}
    for mod in mods.values() if isinstance(mods, dict) else ():
        if not isinstance(mod, dict) or not isinstance(mod.get("text"), str):
            continue
        for pool, own in bases.items():
            if own and _rolls_on(mod, own):
                for line in _MARKUP.sub(r"\1", mod["text"]).split("\n"):
                    line = line.strip()
                    if line and len(line) <= MAX_LINE:
                        found[pool].add(line)
    return {pool: sorted(lines)[:MAX_LINES] for pool, lines in found.items()}


def _stamp(manifest):
    files = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(files, dict):
        return None
    shas = [(files.get(n) or {}).get("sha256") for n in INPUTS]
    return None if not all(isinstance(s, str) and s for s in shas) else [SCHEMA] + shas


def refresh(directory, manifest):
    """Rewrite <directory>/endgame_mods.json when the inputs' sha256 in the
    snapshot manifest changed. Returns "fresh", "written (...)",
    "skipped: <why>" or "error: <why>"; never raises."""
    directory = Path(directory)
    stamp = _stamp(manifest)
    if stamp is None:
        return "skipped: mod list not cached"
    target = directory / FILE_NAME
    old = jsonfile.read_json(target, max_bytes=FILE_MAX_BYTES, kind=dict, default={})
    if old.get("stamp") == stamp:
        return "fresh"
    try:
        docs = [json.loads((directory / f"{n}.json").read_bytes()) for n in INPUTS]
        pools = derive(*docs)
        del docs
        jsonfile.write_json(target, dict(pools, stamp=stamp))
    except (OSError, ValueError, RecursionError, MemoryError) as e:
        return f"error: {type(e).__name__}"
    return f"written ({len(pools['tablet'])} tablet, {len(pools['relic'])} relic lines)"


class Pool:
    """The core's read of endgame_mods.json: {} while missing or unreadable."""

    def __init__(self, path):
        self.path = Path(path)
        self._key = None
        self._doc = {}
        self._seen = None  # the file key changed() last answered for

    def _stat_key(self):
        try:
            st = os.stat(self.path)
        except OSError:
            return None
        return st.st_mtime_ns, st.st_size

    def get(self):
        key = self._stat_key()
        if key != self._key:
            doc = (jsonfile.read_json(self.path, max_bytes=FILE_MAX_BYTES, kind=dict,
                                      default={}) if key else {})
            self._doc = {pool: [s for s in doc[pool][:MAX_LINES]
                                if isinstance(s, str) and len(s) <= MAX_LINE]
                         for pool in CLASSES if isinstance(doc.get(pool), list)}
            self._key = key
        return self._doc

    def changed(self):
        """True once after the file changed since the last call (or since
        this object was made, for a file that appeared later)."""
        key = self._stat_key()
        if key == self._seen:
            return False
        self._seen = key
        return True

    def watch(self):
        """Take the file as it is now as already seen."""
        self._seen = self._stat_key()
        return self
