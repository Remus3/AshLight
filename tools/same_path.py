"""SAME-PATH-ONE-FORM: the one "are these the same path" answer of tools/.

The loop's steps ask it whether a tick root is the live checkout (only then
may they start a process or make a request), and the two step loaders ask it
whether a loaded module came from the file at hand. A leaf: it imports
nothing of this repo. Python stdlib only.
"""

from pathlib import Path


def same_path(a, b):
    """True when a and b resolve to one path; False for a value that is not
    a path (None included) or cannot be resolved. Never raises for those."""
    try:
        return Path(a).resolve() == Path(b).resolve()
    except (OSError, TypeError, ValueError):
        return False
