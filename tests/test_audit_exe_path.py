"""AUDIT-EXE-PATH (audit finding S5, docs/audit/2026-11-17-audit.md).

Windows CreateProcess also searches the current directory for a bare name,
so every Windows tool runs by its System32 absolute path, a PATH tool by an
absolute PATH entry only, and luajit.exe (built locally, no published hash)
runs only when it matches the SHA-256 recorded when setup built it: checked
by tc_pin before a no-op, by bridge.status and before every bridge exec.
"""

import ast
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tc_pin  # noqa: E402

from server.al import exepin, gfx  # noqa: E402
from server.al.theorycraft import bridge  # noqa: E402


# -- absolute Windows tools
def test_system_tool_is_absolute_under_system32():
    p = exepin.system_tool("cmd.exe")
    assert p.is_absolute() and p.name == "cmd.exe"
    assert p.parent.name.lower() == "system32"
    ps = exepin.system_tool("WindowsPowerShell", "v1.0", "powershell.exe")
    assert ps.is_absolute() and ps.parts[-4].lower() == "system32"


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_system_tool_exists_on_windows():
    assert exepin.system_tool("cmd.exe").is_file()
    assert exepin.system_tool("WindowsPowerShell", "v1.0", "powershell.exe").is_file()


def test_gfx_runs_powershell_by_absolute_path(monkeypatch):
    seen = {}

    def fake_run(argv, **kw):
        seen["argv"] = argv
        raise subprocess.TimeoutExpired(argv, 1)
    monkeypatch.setattr(gfx.os, "name", "nt")
    monkeypatch.setattr(gfx.subprocess, "run", fake_run)
    assert gfx.run_query() is None
    exe = Path(seen["argv"][0])
    assert exe.is_absolute() and exe.name.lower() == "powershell.exe"


def test_build_plan_uses_absolute_commands(tmp_path):
    plan = tc_pin.build_plan(lambda n: "cl.exe" if n == "cl" else None)
    assert Path(plan[0]).is_absolute() and Path(plan[0]).name == "cmd.exe"
    tools = tmp_path / "mingw" / "bin"
    tools.mkdir(parents=True)
    for name in ("mingw32-make.exe", "gcc.exe"):
        (tools / name).write_bytes(b"")
    env = {"PATH": os.pathsep.join([".", "relative\\bin", str(tools)]), "PATHEXT": ".EXE"}
    plan = tc_pin.build_plan(environ=env)
    assert Path(plan[0]).is_absolute() and Path(plan[0]).parent == tools


def test_which_abs_ignores_cwd_and_relative_path_entries(tmp_path, monkeypatch):
    (tmp_path / "evil.exe").write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    env = {"PATH": os.pathsep.join([".", "", "sub"]), "PATHEXT": ".EXE"}
    assert exepin.which_abs("evil", env) is None
    env = {"PATH": str(tmp_path), "PATHEXT": ".EXE"}
    assert exepin.which_abs("evil", env) == tmp_path / "evil.exe"


BARE_TOOLS = ("powershell.exe", "cmd.exe", "mingw32-make", "pwsh.exe")
# TEST-EXE-PATH-SLOW: parsing all of server/ and tools/ is the whole cost, so
# only a file that could hold a finding is parsed. The pattern finds each "["
# whose first element starts with a string literal (past whitespace, comments,
# line joins and parentheses) and captures the literal's plain leading
# characters, up to a quote or a backslash. A literal that equals a tool name
# always starts with a prefix of it there, also when the rest is an escape or
# an adjacent literal. A lookahead, so no match hides a later "[".
FIRST_LITERAL = re.compile(
    r"""\[(?=(?:[\s(]|\\\n|#[^\n]*\n)*[rRuU]?["']([A-Za-z0-9.-]*)["'\\])""")


def _may_hold_bare_tool(text):
    return any(tool.startswith(head.lower())
               for head in set(FIRST_LITERAL.findall(text)) for tool in BARE_TOOLS)


def _bare_tool_lines(text):
    """Lines of the list literals whose first element is a bare tool name."""
    return [node.lineno for node in ast.walk(ast.parse(text))
            if isinstance(node, ast.List) and node.elts
            and isinstance(node.elts[0], ast.Constant)
            and isinstance(node.elts[0].value, str)
            and node.elts[0].value.lower() in BARE_TOOLS]


def test_no_bare_windows_tool_in_argv_literals():
    """No subprocess argv in server/ or tools/ starts with a bare .exe name."""
    bad = []
    for base in ("server", "tools"):
        for path in (ROOT / base).rglob("*.py"):
            text = path.read_text(encoding="ascii")
            if _may_hold_bare_tool(text):
                bad += [f"{path.relative_to(ROOT)}:{n}" for n in _bare_tool_lines(text)]
    assert bad == []


@pytest.mark.parametrize("source", [
    'x = ["cmd.exe", "/c"]',
    "x = ['PowerShell.EXE']",
    'x = ["""pwsh.exe"""]',
    'x = [r"mingw32-make"]',
    'x = [u"cmd.exe"]',
    'x = ["power" "shell.exe"]',
    'x = ["" \'cmd.exe\']',
    'x = ["cmd"  # why\n     ".exe"]',
    'x = ["\\x63md.exe"]',
    'x = ["cmd\\N{FULL STOP}exe"]',
    'x = ["cmd\\\n.exe"]',
    'x = [  # why ["\n    (("cmd.exe")), 1]',
    'x = [\\\n"cmd.exe"]',
    'y = "[#"; x = ["cmd.exe"]\n"zzz"',
    'x = [["cmd.exe"]]',
    'x = f"{[\'cmd.exe\']}"',
])
def test_prefilter_keeps_every_spelling_the_parse_finds(source):
    assert _bare_tool_lines(source), "the planted source must be a finding"
    assert _may_hold_bare_tool(source)


# -- luajit.exe hash pin
def test_record_and_verify(tmp_path):
    exe = tmp_path / "luajit.exe"
    assert exepin.verified(exe) is False
    exe.write_bytes(b"built")
    assert exepin.verified(exe) is False  # nothing recorded: untrusted
    exepin.record(exe)
    assert exepin.verified(exe) is True
    exe.write_bytes(b"swapped")
    assert exepin.verified(exe) is False


def test_verified_is_cached_by_mtime_and_size(tmp_path, monkeypatch):
    """TC-CALC-IDLE (F-154): a match is remembered with the exe's size and
    mtime and the recorded hash; the exe is hashed again only when one of
    them changed, and a mismatch is never cached."""
    exe = tmp_path / "luajit.exe"
    exe.write_bytes(b"built")
    exepin.record(exe)
    reads = []
    real = exepin._digest
    monkeypatch.setattr(exepin, "_digest", lambda p: reads.append(1) or real(p))
    assert exepin.verified(exe) is True and len(reads) == 1
    for _ in range(5):
        assert exepin.verified(exe) is True
    assert len(reads) == 1  # unchanged: not read again
    st = exe.stat()
    os.utime(exe, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))  # same size, new mtime
    assert exepin.verified(exe) is True and len(reads) == 2
    exe.write_bytes(b"swapped")  # new size
    assert exepin.verified(exe) is False and len(reads) == 3
    assert exepin.verified(exe) is False and len(reads) == 4  # a mismatch is not cached
    exe.write_bytes(b"built")
    assert exepin.verified(exe) is True and len(reads) == 5
    # a changed record is checked at once, whatever the exe's stat says
    (tmp_path / "luajit.exe.sha256").write_text("0" * 64 + "\n", encoding="ascii")
    assert exepin.verified(exe) is False and len(reads) == 6
    exepin.record(exe)
    assert exepin.verified(exe) is True and len(reads) == 8  # record() hashes too
    exe.unlink()
    assert exepin.verified(exe) is False


def _lay(tmp_path):
    return tc_pin.layout(tc_pin.load_pins(), environ={"AL_SIDECAR_ROOT": str(tmp_path)})


def test_ensure_luajit_does_not_trust_an_unrecorded_exe(tmp_path):
    lay = _lay(tmp_path)
    (lay["luajit_source"] / "src").mkdir(parents=True)
    lay["luajit_exe"].write_bytes(b"planted")
    runs = []

    def run(cmd, cwd=None, env=None, capture_output=None, timeout=None):
        runs.append(cmd)
        lay["luajit_exe"].write_bytes(b"rebuilt")

        class R:
            returncode = 0
        return R()
    status = tc_pin.ensure_luajit(lay, which=lambda n: "cl.exe" if n == "cl" else None,
                                  run=run, environ={})
    assert status == "ready" and len(runs) == 1
    assert lay["luajit_exe"].read_bytes() == b"rebuilt"
    assert exepin.verified(lay["luajit_exe"])
    # now recorded: a second call is a no-op
    assert tc_pin.ensure_luajit(lay, which=lambda n: None, run=run, environ={}) == "ready"
    assert len(runs) == 1


def test_ensure_luajit_without_compiler_reports_untrusted_exe(tmp_path):
    lay = _lay(tmp_path)
    (lay["luajit_source"] / "src").mkdir(parents=True)
    lay["luajit_exe"].write_bytes(b"planted")
    assert tc_pin.ensure_luajit(lay, which=lambda n: None, run=None,
                                environ={}) == "source-only"


def _component(tmp_path, record=True):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    comp = bridge.component_paths(environ=env)
    comp["luajit"].parent.mkdir(parents=True)
    comp["luajit"].write_bytes(b"lj")
    if record:
        exepin.record(comp["luajit"])
    comp["pob_src"].mkdir(parents=True)
    (comp["pob_src"] / "HeadlessWrapper.lua").write_text("", encoding="ascii")
    return env, comp


def test_bridge_status_requires_a_recorded_hash(tmp_path):
    env, comp = _component(tmp_path, record=False)
    st = bridge.status(environ=env)
    assert st["available"] is False and "luajit" in st["missing"]


def test_bridge_checks_hash_before_every_exec(tmp_path, monkeypatch):
    env, comp = _component(tmp_path)
    b = bridge.Bridge.from_component(environ=env)
    assert b.exe_check == comp["luajit"]
    comp["luajit"].write_bytes(b"swapped after start-up")
    spawned = []
    monkeypatch.setattr(bridge.subprocess, "Popen",
                        lambda *a, **k: spawned.append(a) or pytest.fail("spawned"))
    with pytest.raises(bridge.BridgeUnavailable, match="hash"):
        b._start()
    assert spawned == []


# -- OVL-LAUNCH-ENV (F-110): the launcher and the client start
APP = ROOT / "app"
SPAWN_CALL = re.compile(
    r"\b(?:spawn|spawnSync|execFile|execFileSync|exec|execSync|fork|run)\(\s*"
    r"([\"'`])([^\"'`]*)\1")
# Known open item, not part of this package: setAutostart still names
# powershell.exe bare because app/test/autostart_switch.test.js pins that
# literal. The list may only shrink; a fixed line must be removed from it.
BARE_SPAWN_KNOWN = set()


def _app_js():
    for path in sorted(APP.rglob("*.js")):
        rel = path.relative_to(ROOT).as_posix()
        if "/node_modules/" in rel or rel.startswith("app/test/"):
            continue
        yield rel, path.read_text(encoding="utf-8")


def test_no_bare_spawn_names_in_app():
    """A spawn whose program is a bare name (no folder) is also looked up in
    the child's working directory on Windows: a planted exe there would run."""
    bad, known = [], set()
    for rel, text in _app_js():
        for n, line in enumerate(text.splitlines(), 1):
            for m in SPAWN_CALL.finditer(line):
                name = m.group(2)
                if not name or "/" in name or "\\" in name:
                    continue
                if (rel, line.strip()) in BARE_SPAWN_KNOWN:
                    known.add((rel, line.strip()))
                    continue
                bad.append(f"{rel}:{n}: {name}")
    assert bad == []
    assert known == BARE_SPAWN_KNOWN, "a fixed line must leave BARE_SPAWN_KNOWN"


def test_launcher_runs_powershell_and_python_by_absolute_path():
    text = (APP / "client" / "launcher.js").read_text(encoding="utf-8")
    # TC-CALC-OPTIN-BUTTON (ruling W16-2): the calc setup spawn too;
    # AUDIT-61-APPLY-ASYNC: startCore's run.ps1 spawn lives in spawnRun,
    # which startCore chains on the async installer run
    body = text[text.index("function startCore"):]
    body = body[:body.index("\n}\n")]
    assert "spawnRun(h, port, run, env, o)" in body
    for fn in ("function spawnRun", "function stopAll", "function setupCalc",
               "function setAutostart"):
        body = text[text.index(fn):]
        body = body[:body.index("\n}\n")]
        assert "run(psExe(env)," in body, fn
    body = text[text.index("function resolveSidecar"):]
    body = body[:body.index("\n}\n")]
    assert "whichAbs(name, env, fsMod)" in body and "run(py," in body
    assert '"WindowsPowerShell", "v1.0", "powershell.exe"' in text


def test_run_ps1_clears_node_switches_for_the_client():
    run = (ROOT / "scripts" / "run.ps1").read_text(encoding="ascii")
    assert "$clientUnset = @('ELECTRON_RUN_AS_NODE', 'NODE_OPTIONS')" in run
    lines = run.splitlines()
    i = next(k for k, ln in enumerate(lines) if "Start-AlDetached -FilePath $electron" in ln)
    call = lines[i] + lines[i + 1]
    assert "-Unset $clientUnset" in call
    # the core and supervisor starts keep their own environment
    for k, ln in enumerate(lines):
        if "Start-AlDetached -FilePath $exe" in ln:
            assert "-Unset" not in ln + lines[k + 1]
    detach = (ROOT / "scripts" / "al_detach.ps1").read_text(encoding="ascii")
    assert "[string[]]$Unset = @()" in detach
    assert "$vars.Remove($have)" in detach
    assert "OrdinalIgnoreCase" in detach


PS51 = shutil.which("powershell.exe") if sys.platform == "win32" else None


@pytest.mark.skipif(PS51 is None, reason="Windows PowerShell 5.1 only")
@pytest.mark.slow
def test_detached_child_does_not_get_unset_variables(tmp_path):
    out = tmp_path / "child.txt"
    child_py = tmp_path / "child.py"
    child_py.write_text(
        "import os, sys\n"
        "with open(sys.argv[1], 'w') as fh:\n"
        "    fh.write('|'.join(os.environ.get(k, '-') for k in\n"
        "             ('ELECTRON_RUN_AS_NODE', 'NODE_OPTIONS', 'AL_KEEP')))\n",
        encoding="ascii")
    detach = ROOT / "scripts" / "al_detach.ps1"
    script = (f". '{detach}'; "
              "$env:ELECTRON_RUN_AS_NODE = '1'; $env:Node_Options = '--inspect'; "
              f"$p = Start-AlDetached -FilePath '{sys.executable}' "
              f"-ArgumentList @('\"{child_py}\"', '\"{out}\"') "
              f"-WorkingDirectory '{tmp_path}' -Environment @{{AL_KEEP='k'}} "
              "-Unset @('ELECTRON_RUN_AS_NODE', 'NODE_OPTIONS'); \"$p\"")
    r = subprocess.run([PS51, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-Command", script], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    deadline = time.time() + 15
    while not (out.exists() and out.read_text()) and time.time() < deadline:
        time.sleep(0.2)
    assert out.read_text() == "-|-|k"
