"""`installer apply-staged [--if-due]` (REL-UPDATE-SWITCH, DEP-11): the
launcher's step before every client start (docs/plan/05-deployment.md
"How an update swaps versions" step 4). The logic is switch.apply; this
module is the command line only.

Exit codes: 0 start as usual (nothing staged, not due, a staged version
dropped because the cached releases/latest answer no longer names it
("the release was withdrawn", REL-UPDATE-WITHDRAW), or a start of a
version still waiting for its confirm counted), 10 the marker moved
(switched, or rolled back at the third start without a confirm):
relaunch from the marker, 3 a core of this home runs (nothing switched),
1 failed, 2 usage or a refused home. With nothing staged it costs one
folder listing and the marker read.

REL-CONFIRM-CLIENT (research 0066 F11b / G5): it runs from outside the
new client. A switch leaves the shortcuts, the uninstall entry and the
logon task on the version that ran it until the new version confirms
(core health answer plus <home>/data/client.alive), so every start of a
pending version is a start of the proven previous client, whose
launcher runs this command and then hands over to the marker's version.
A new client that dies before its startCore is still counted, and the
third start rolls back and goes on in the previous client.

REL-APPLY-OWN-PAYLOAD (cut-over record 2026-11-29): the marker's start
count means what the home's own installed versions say it means
(FIRST_START and MAX_ATTEMPTS changed with REL-CONFIRM-CLIENT), so a
switch, a counted start or a rollback runs only from the payload of the
home's active or previous version (<home>/app/<version>/boot.py, the
launcher's form). A checkout or another home's payload is refused (exit
2, one line naming the command to use) whenever the marker would move:
something staged or a confirm pending. With nothing to do it answers as
before. A checkout's switch on 2026-11-29 wrote start_attempts 1 under
the new rules and the 0.2.0-rc.0 launcher (MAX_ATTEMPTS 2) rolled the
switch back on its first start.
"""

import argparse
import os
import sys
from pathlib import Path

from . import home as homemod
from . import switch

OWN_ROOT = Path(__file__).resolve().parents[3]


def build_parser():
    p = argparse.ArgumentParser(
        prog="python -m server.al.install apply-staged",
        description="switch to a staged AshLight version before the client "
                    "starts; roll back a version that never confirmed")
    p.add_argument("--if-due", action="store_true",
                   help="apply only once the staged version's hold has passed "
                        "(the launcher's form; without it: Update now)")
    p.add_argument("--home", help="the install home (default: AL_HOME, else "
                   "%%LOCALAPPDATA%%\\Programs\\AshLight)")
    p.add_argument("--effect-root", help=argparse.SUPPRESS)  # al_shell -EffectRoot
    return p


def _same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def foreign_payload(home, own_root=None):
    """The refusal line when this code is not the payload of the home's
    active or previous version and the marker would move (a staged file or
    a pending confirm), else None. Reads the marker and one folder listing;
    an unreadable marker is left to switch.apply."""
    own = Path(own_root) if own_root is not None else OWN_ROOT
    try:
        marker = homemod.read_marker(home)
    except Exception:
        return None
    if marker is None:
        return None
    try:
        staged = any(Path(home, "staged").iterdir())
    except OSError:
        staged = False
    if not (marker.get("pending_confirm") or staged):
        return None
    versions = [marker.get("version"), marker.get("previous")]
    for version in versions:
        if version and _same(own, Path(home) / "app" / version):
            return None
    return ("apply-staged: refused: this installer is not one of the home's own "
            "versions, so its start count could disagree with the home's "
            "launcher; run the home's own: runtime\\" + str(marker.get("python")) +
            "\\python.exe app\\" + str(marker.get("version")) +
            "\\boot.py server.al.install apply-staged --home <home>")


def main(argv=None, environ=None, out=None, own_root=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return switch.EXIT_USAGE if exc.code else switch.EXIT_OK
    home = switch.resolve_home(args.home, environ)
    line = foreign_payload(home, own_root) if home is not None else None
    if line:
        print(line, file=out or sys.stdout)
        return switch.EXIT_USAGE
    code, _result = switch.apply(home, if_due=args.if_due,
                                 effect_root=args.effect_root,
                                 out=out or sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
