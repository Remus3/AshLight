"""FILE-SHA256-ONE-FORM: one chunked file SHA-256 helper.

pinfetch.file_sha256 (the same function as filehash.file_sha256, which the
running core may import; the core never imports pinfetch) returns (hex,
size); bridge, tc_drift, rel_stage and electron_pin call it instead of
keeping their own 1 MiB sha256 loop.
"""

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.al import filehash, pinfetch  # noqa: E402

CALLERS = ("server/al/theorycraft/bridge.py", "tools/tc_drift.py",
           "tools/rel_stage.py", "tools/electron_pin.py")


def test_helper_matches_hashlib(tmp_path):
    blob = bytes(range(256)) * 9000  # spans more than one 1 MiB chunk
    f = tmp_path / "blob.bin"
    f.write_bytes(blob)
    assert pinfetch.file_sha256(f) == (hashlib.sha256(blob).hexdigest(), len(blob))
    assert pinfetch.file_sha256(str(f)) == pinfetch.file_sha256(f)
    empty = tmp_path / "empty.bin"
    empty.write_bytes(b"")
    assert pinfetch.file_sha256(empty) == (hashlib.sha256(b"").hexdigest(), 0)


def test_pinfetch_reexports_the_core_helper():
    assert pinfetch.file_sha256 is filehash.file_sha256
    assert filehash.CHUNK == pinfetch.CHUNK == 1024 * 1024


_LOOP = re.compile(r"\.read\(\s*(1\s*<<\s*20|1024\s*\*\s*1024|CHUNK)\s*\)")


def test_no_listed_module_keeps_its_own_sha256_loop():
    offenders = []
    for rel in CALLERS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        if _LOOP.search(text) and "hashlib.sha256()" in text:
            offenders.append(rel)
        if "file_sha256" not in text:
            offenders.append(rel + " (does not call file_sha256)")
    assert offenders == [], offenders


def test_call_sites_keep_their_shapes(tmp_path):
    blob = b"ashlight pinned bytes\n" * 1000
    f = tmp_path / "x.bin"
    f.write_bytes(blob)
    hx, n = hashlib.sha256(blob).hexdigest(), len(blob)
    from server.al.theorycraft import bridge
    assert bridge._hash_file(f) == (n, hx)
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import electron_pin
        import rel_stage
        import tc_drift
    finally:
        sys.path.remove(str(ROOT / "tools"))
    assert tc_drift._file_sha256(f) == (hx, n)
    assert rel_stage._sha256_file(f) == hx
    assert electron_pin._sha256(f) == hx
