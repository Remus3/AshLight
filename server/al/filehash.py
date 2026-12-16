"""FILE-SHA256-ONE-FORM: the one chunked file SHA-256 helper.

Stdlib only and import-light, so the running core (theorycraft/bridge.py)
may use it while it must never import pinfetch (tests/test_pinfetch.py).
pinfetch re-exports file_sha256 as its own; tools import it from there.
supportrank.file_sha256 (stat-cached) and exepin keep their own forms.
"""

import hashlib

CHUNK = 1024 * 1024


def file_sha256(path):
    """(sha256 hex, size in bytes) of the file at path, read in 1 MiB
    blocks. OSError propagates to the caller."""
    h, size = hashlib.sha256(), 0
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
            size += len(block)
    return h.hexdigest(), size
