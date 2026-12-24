"""Builds Path of Building refused to load (decision 0022, amendment of
2026-12-24), so one that always fails does not start its process again and
again, and the views can say why there are no numbers.

A refusal over a version is kept as its mark, ("tree", "1_1") or ("target",
""): every build that carries the mark is refused, composed copies of the
same build too, and Path of Building is not asked again while the core runs.
Any other refusal is kept by the build's hash and asked again after RETRY_S.
In memory only, bounded, thread-safe.
"""

import hashlib
import re
import threading
import time
from collections import OrderedDict

NEWER, OTHER = "newer", "other"
KINDS = ("tree", "target")
RETRY_S = 600.0
MAX_KEPT = 32

_ATTR = r'<%s\b[^>]*?\s%s\s*=\s*(?:"([^"]*)"|\'([^\']*)\')'
_TREE_RE = re.compile(_ATTR % ("Spec", "treeVersion"))
_TARGET_RE = re.compile(_ATTR % ("Build", "targetVersion"))

_lock = threading.Lock()
_kept = OrderedDict()  # mark or ("xml", hash) -> (why, clock time)
_component = None


def marks(xml):
    """The version marks a build's XML carries."""
    target = _TARGET_RE.search(xml)
    return {("tree", a or b) for a, b in _TREE_RE.findall(xml)} | {
        ("target", (target.group(1) or target.group(2) or "") if target else "")}


def _hash(xml):
    return "xml", hashlib.sha256(xml.encode("utf-8", "replace")).hexdigest()


def note(xml, why=OTHER, mark=None, clock=time.monotonic):
    """Keep a refusal; `mark`: the (kind, version) Path of Building named."""
    known = mark is not None and tuple(mark) in marks(xml)
    key = tuple(mark) if known else _hash(xml)
    with _lock:
        _kept.pop(key, None)
        _kept[key] = (why if why in (NEWER, OTHER) else OTHER, clock())
        while len(_kept) > MAX_KEPT:
            _kept.popitem(last=False)


def _find(xml):
    if not isinstance(xml, str) or not xml:
        return None, None
    with _lock:
        if not _kept:
            return None, None
        for key in (*marks(xml), _hash(xml)):
            if key in _kept:
                return key, _kept[key]
    return None, None


def blocked(xml, clock=time.monotonic):
    """Why this build is not to be loaded now, or None."""
    key, hit = _find(xml)
    if hit is None or (key[0] == "xml" and clock() - hit[1] >= RETRY_S):
        return None
    return hit[0]


def loaded(xml):
    """The build loaded after all: forget what was kept about it."""
    key, _hit = _find(xml)
    if key is not None:
        with _lock:
            _kept.pop(key, None)


def why(build):
    """NEWER, OTHER or None: why Path of Building has no numbers for it."""
    _key, hit = _find(getattr(build, "raw_xml", None))
    return hit[0] if hit else None


def component(which):
    """The Path of Building in use: another one starts with nothing kept."""
    global _component
    with _lock:
        if which != _component:
            _component = which
            _kept.clear()


def clear():
    with _lock:
        _kept.clear()
