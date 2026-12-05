"""PUB-README-PLAYERS (F-020) and GP-07: the public documents tell a player
and a stranger today's real steps.

- The README quick start names exactly one setup command, then the
  AshLight shortcut, and has Stop, Update, Uninstall and Troubleshooting
  sub-sections with the steps that exist today.
- The README keeps a "How this repository is run" heading between "How it
  works" and "Disclaimer" that says AI assistants build it and links the
  full text in docs/guide/how-it-works.md (the development files a reader
  may ignore, the gates, the unattended loop reads), with no repository
  address in either (six-lens review R13, 2026-11-27).
- SECURITY.md speaks in the present tense.
- CONTRIBUTING.md states the re-apply policy and what the hooks are.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
SECURITY = ROOT / "SECURITY.md"
CONTRIBUTING = ROOT / "CONTRIBUTING.md"
HOW = ROOT / "docs" / "guide" / "how-it-works.md"


def _section(text, heading):
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + 1)
    return text[start:end if end != -1 else len(text)]


def test_readme_quick_start_update_uninstall_shortcut():
    text = README.read_text(encoding="ascii")
    # README-RELEASE-FIRST: the source quick start is now "Install from
    # source (developers)", below the release install
    qs = _section(text, "## Install from source (developers)")
    setup = re.findall(r"^powershell .*-File scripts\\setup\.ps1.*$", qs, re.M)
    assert len(setup) == 1, setup
    for word in ("Update", "Uninstall", "shortcut"):
        assert word in text, word
    subs = re.findall(r"^### (.+)$", qs, re.M)
    # R9 (2026-11-27): the source steps are named apart from the release ones
    assert subs == ["Stop", "Update from source", "Uninstall from source",
                    "Troubleshooting"], subs
    flat = " ".join(qs.split())
    # the shortcut is the start, written by setup; -NoShortcut skips it
    assert "start AshLight from its shortcut" in flat
    assert "-NoShortcut" in qs
    assert "Start Menu" in qs and "desktop" in qs
    # client / tray wording and the run.ps1 switch meanings
    assert "Quit AshLight" in flat
    assert "X keeps AshLight running in the tray" in flat
    assert re.search(r"-NoOverlay\s+# no client", qs)
    assert re.search(r"-NoBrowser\s+# no window at all", qs)
    # Update / Uninstall / Troubleshooting carry today's steps
    # REVIEW-GH-20261205 (GH-18): a release is out, so Quick start points
    # at the release install and never says there is none
    assert "none yet" not in qs and "no release" not in flat.lower()
    assert "[Install (Windows)](#install-windows)" in qs
    assert "git pull" in qs
    assert "python -m server.al.paths" in qs
    # DEP14-UNINSTALL-LINE: the uninstall step is the checkout script
    # (decision 0066), not the old by-hand list
    assert "There is no uninstall script yet" not in flat
    assert re.search(r"^powershell -ExecutionPolicy Bypass -File "
                     r"scripts\\uninstall\.ps1 -Checkout$", qs, re.M)
    for word in ("-DryRun", "-Purge", "PURGE", "Recycle Bin"):
        assert word in qs, word
    assert "Checks" in qs and "Copy report" in qs
    assert '"port"' in qs and "Windowed Fullscreen" in qs
    assert "http" not in qs


def test_readme_explains_how_the_repository_is_run():
    text = README.read_text(encoding="ascii")
    heads = re.findall(r"^## (.+)$", text, re.M)
    i = heads.index("How this repository is run")
    assert heads[i - 1] == "How it works" and heads[i + 1] == "Disclaimer"
    sec = _section(text, "## How this repository is run")
    assert "AI coding assistants" in sec
    assert "(docs/guide/how-it-works.md#how-this-repository-is-run)" in sec
    assert "install the release with the one line" in " ".join(sec.split())
    assert "none yet" not in sec
    assert "http" not in sec and "github.com" not in sec.lower()
    # the full text moved to the guide page (R13); its facts are kept there
    sec = _section(HOW.read_text(encoding="ascii"), "## How this repository is run")
    for name in ("`CLAUDE.md`", "`ops/`", "`AL-NEXT-SESSION.txt`",
                 "`ROADMAP.md`", "`docs/`"):
        assert name in sec, name
    assert "AI-assisted" in sec and "operator-reviewed" in sec
    for gate in ("test suite", "identity check", "leak sweep"):
        assert gate in sec, gate
    assert "ignore them" in sec
    assert "not the app" in sec and "unattended" in sec
    assert "decision 0025" in sec and "decision 0044" in sec
    assert "install the release" in sec and "none yet" not in sec
    # no repository address yet (GP-10 adds it)
    assert "http" not in sec and "github.com" not in sec.lower()


def test_security_policy_is_present_tense():
    text = SECURITY.read_text(encoding="ascii")
    assert "Once this repository is public" not in text
    assert "Please report security issues privately" in text
    assert "Report a" in text and "vulnerability" in text


def test_contributing_states_the_reapply_policy():
    text = CONTRIBUTING.read_text(encoding="ascii")
    flat = " ".join(text.split())
    assert "A pull request is a proposal" in flat
    assert "Nothing is merged on GitHub" in flat
    assert "re-applies it locally" in flat
    assert "closed with a link" in flat
    assert "credited in the release notes" in flat
    assert "`.githooks/`" in flat
    assert "`.claude/settings.json`" in flat
    assert "only to Claude Code users" in flat and "trust prompt" in flat


def test_contributing_says_what_the_hooks_and_ci_run():
    """AUDIT-61-DEV-SETUP-HINTS (audit 2026-12-03 P3-10): the hooks run no
    tests and CI does not run every hook check, so the page says what each
    runs and that setup.ps1 installs the hooks in a checkout."""
    text = CONTRIBUTING.read_text(encoding="ascii")
    flat = " ".join(text.split())
    # the old, wrong claims are gone
    assert "(tests, identity check, leak sweep)" not in flat
    assert "CI runs the same checks" not in flat
    assert "A clone does not install them" not in flat
    # what the hooks run, and that they run no tests
    assert "The git hooks in `.githooks/` run no tests" in flat
    for word in ("leak sweep", "identity check", "commit subject", "push"):
        assert word in flat, word
    # who installs them
    assert "`scripts\\setup.ps1` installs them" in flat
    assert "`python tools/install_hooks.py`" in flat
    # what CI runs
    assert ("CI runs the tests, the leak sweep and the identity check on every"
            " pull request") in flat
    # the hash-pinned install line stays the one dev install line
    assert "`python -m pip install --require-hashes -r requirements-dev.txt`" in flat
    assert "pip install pytest" not in flat
