"""The shared helpers of the launch gate tests (tests/test_watch_launch.py,
tests/test_launch_preview.py): a scratch root with the gate rows and the
real launch template, the launch source copied into a tmp folder, a fake
clock, a transport that refuses every request and a scratch git with no
global config. A non-test module so no test file imports another."""

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import upstream_watch as uw  # noqa: E402

SRC = ROOT / "tools" / "watch_sources" / "launch.py"
TEMPLATE = ROOT / "ops" / "loop" / "watch_rows" / "launch.json"

GATE_ROWS = """# Roadmap

- [ ] GATE-POE2-10 (data) Gate: PoE2 1.0 is live. BLOCKED: gate,
  flipped by the launch watcher (date and one upstream signal).
- [ ] GATE-ACT5-SEEN (data) Gate: the operator's own log shows Act
  5. BLOCKED: gate, flipped by the launch watcher (run history or
  parse ledger).
- [ ] UTIL-10-DATA (data) (priority) PoE2 1.0 data refresh: runbook
  steps 4, 6, 7 and 8. ACCEPT: the zone table has Act 5 and 6 rows;
  id_match passes; read-back per step. DEPENDS: GATE-POE2-10.
  ZERO-CLICK: the loop works it.
- [ ] UTIL-10-NOTES (review) PoE2 1.0 notes: runbook step 1 from
  the allowed sources only (pasted text, public repositories, the
  API Reference and Data Exports pages). ACCEPT: a dated research
  note. DEPENDS: GATE-POE2-10. ZERO-CLICK: a requested dive.
- [ ] UTIL-10-LOG (build) PoE2 1.0 log shapes: runbook steps 2, 3
  and 5 from tools/live1_report.py output. ACCEPT: every new shape
  has a fixture and a passing test. DEPENDS: GATE-POE2-10,
  GATE-ACT5-SEEN. ZERO-CLICK: opens after the first 1.0 session.
"""


def _at(y, m, d, h=12):
    return dt.datetime(y, m, d, h, 0).timestamp()


# ---------------------------------------------------------------- helpers

def _env():
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return env


def _git(args, cwd, input=None):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True,
                          env=_env(), timeout=60)


def _ok(args, cwd):
    r = _git(args, cwd)
    assert r.returncode == 0, (args, r.stdout, r.stderr)
    return r.stdout


class Budget:
    cap = 100

    def readable(self):
        return True

    def used(self):
        return 0


def _root(tmp_path, git=False):
    """A scratch tree: the gate rows, the real launch template, web data off."""
    root = tmp_path / "repo"
    files = {
        "ROADMAP.md": GATE_ROWS,
        "ops/loop/watch_rows/launch.json": TEMPLATE.read_text(encoding="ascii"),
        "config/local.json": json.dumps({"web_data": False}) + "\n",
        ".gitignore": "ops/runtime/\nconfig/local.json\n",
    }
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("ascii"))
    if git:
        _ok(["init", "-q", "-b", "main"], root)
        for k, v in (("user.name", "Operator"), ("user.email", "operator@example.com"),
                     ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            _ok(["config", k, v], root)
        _ok(["add", "-A"], root)
        _ok(["commit", "-q", "-m", "base"], root)
    return root


def _sources(tmp_path):
    d = tmp_path / "sources"
    d.mkdir(exist_ok=True)
    shutil.copyfile(SRC, d / "launch.py")
    return d


def _record(root, name, **data):
    st = uw.load_state(root)
    st["sources"].setdefault(name, uw._entry())["data"] = dict(data)
    uw.save_state(root, st)


def _tick(root, d, now, transport=None):
    def refuse(method, url, headers, body=None):
        raise AssertionError(f"the launch source made a request: {url}")
    return uw.run_due(root, now, fetch=transport or refuse, directory=d, ctx={"root": root})


def _kinds(root):
    return [(f["source"], f["kind"], f["key"]) for f in uw.pending(root)]
