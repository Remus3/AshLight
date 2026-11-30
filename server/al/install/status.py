"""`installer status` (REL-INSTALL-HOME): mode, version and previous, and
(FIX-FV-UPDATE-INSTALL-1) the last update result in the Checks row's words.

Prints `key: value` lines and no path at all, so nothing outside the home
(or the home itself) is named. In a checkout: mode, the code's version and
previous none, exit 0. In an install: the marker's fields, exit 0; a
refused home or a missing / invalid marker prints one line and exits 1.
"""

import sys

from .. import VERSION, paths
from . import home as homemod


def lines(environ=None):
    """(exit code, the status lines)."""
    mode = paths.install_mode(environ)
    if mode != "installed":
        return 0, ["mode: checkout", f"version: {VERSION}", "previous: none"]
    try:
        home = paths.install_home(environ)
    except paths.HomeRefused as exc:
        return 1, ["mode: installed", f"home: refused, {exc}"]
    doc = homemod.read_marker(home)
    if doc is None:
        return 1, ["mode: installed", "marker: missing or invalid"]
    return 0, [
        "mode: installed",
        f"version: {doc['version']}",
        f"previous: {doc['previous'] or 'none'}",
        f"channel: {doc['channel']}",
        f"pending_confirm: {'true' if doc['pending_confirm'] else 'false'}",
        f"start_attempts: {doc['start_attempts']}",
        f"old_versions: {len(homemod.cleanup_plan(home, doc))}",
        f"last_update: {last_update(home)}",
    ]


# FIX-FV-UPDATE-INSTALL-1: the last update result under the rules of
# Core._install_facts (the Checks Installed copy row): a known action, a
# short letters-only status word, checked versions, a fixed stage word and
# the stamp; never the free-text reason, the lines or a path
_UPDATE_ACTIONS = ("update", "apply", "rollback", "confirm")
_UPDATE_STAGES = ("space", "download")
_REPORT_MAX_BYTES = 256 * 1024
_STAMP_CHARS = set("0123456789-:TZ")


def last_update(home):
    """The last update result in the Checks row's words (diag._last_text),
    with its time stamp; 'none' with no report or an unknown result."""
    from .. import diag, jsonfile  # late: only an installed copy reads it
    rep = jsonfile.read_json(home / "logs" / "reports" / "last-update.json",
                             max_bytes=_REPORT_MAX_BYTES, kind=dict)
    if not isinstance(rep, dict):
        return "none"
    sw = rep.get("switch")
    last = dict(sw) if isinstance(sw, dict) else dict(rep, action="update")
    word = last.get("status")
    if last.get("action") not in _UPDATE_ACTIONS or not isinstance(word, str) \
            or not 0 < len(word) <= 24 or not word.replace(" ", "").isalpha():
        return "none"
    clean = {"action": last["action"], "status": word,
             "version": diag._version(last.get("version")),
             "from": diag._version(last.get("from"))}
    if last.get("stage") in _UPDATE_STAGES:
        clean["stage"] = last["stage"]
    text = diag._last_text(clean)
    if not text:
        return "none"
    at = last.get("at")
    if isinstance(at, str) and 0 < len(at) <= 25 and set(at) <= _STAMP_CHARS:
        text += f", at {at}"
    return text


def main(argv=None, environ=None, out=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = out or sys.stdout
    if argv:
        print("usage: python -m server.al.install status", file=sys.stderr)
        return 2
    code, text = lines(environ)
    for line in text:
        out.write(line + "\n")
    return code
