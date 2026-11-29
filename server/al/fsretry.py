"""One retried rename for folders AshLight just wrote (REL-46-P2,
REL-REPLACE-RETRY; research 0066 F3).

A virus scanner or the indexer often holds a handle on a just-written
.exe / .dll / .pyd for a second or two, and a folder rename fails while any
file inside is open. The payload extract, the pinned runtime unpack
(pinfetch.ensure_runtime) and the self-test's failed-folder move all finish
through replace_retry, so a transient lock no longer fails an update (and
the automatic update no longer waits a day for its next try).

Standard library only and imports nothing of AshLight, so pinfetch,
install.payload and install.selftest can all import it without a cycle.
"""

import os
import time

# the waits between tries (about 10 s in all); the last try's error is raised
REPLACE_DELAYS = (0.1, 0.25, 0.5, 1.0, 2.0, 3.0, 3.0)


def replace_retry(src, dst, delays=None, sleep=None):
    """os.replace(src, dst), retried after each wait in `delays` (default
    REPLACE_DELAYS) while it raises PermissionError (a sharing violation or
    an open handle); the last try's error is raised. Any other error is
    raised at once."""
    sleep = sleep or time.sleep
    for delay in (REPLACE_DELAYS if delays is None else delays):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            sleep(delay)
    os.replace(src, dst)
