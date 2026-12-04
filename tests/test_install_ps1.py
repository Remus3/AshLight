"""DEP-09: scripts/install.ps1, the bootstrap of the one pasted line.

Run cases (Windows PowerShell 5.1, a local fake release folder, a runner
script in place of the real hand-over, no network): the script verifies
release.json, the app zip and the pinned CPython zip against their hashes
and hands over to '<python> boot.py server.al.install install' with the
-Zip / -RuntimeDir / -InstallDir / -NoStart choices; a tampered zip or a
missing hash line stops before any extract; AL_INSTALL_DIR is honoured in
piped use and a piped run never exits the caller's window.

Download cases (a fake HttpMessageHandler, no network): an oversized
answer is cut at the cap by its Content-Length or the running count and
the partial file deleted; a redirect off the host list is refused.

Static cases: every web call is the one HttpClient route of
Get-AlDownload, with the 'AshLight/<ver> (installer)' User-Agent, no
cookie and no stored credential; only the four
allowed hosts appear; no elevation call; no game folder path outside the
path-shape guard; no registry read; no ExecutionPolicy change outside the
process.
"""
import base64
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "install.ps1"
PS51 = shutil.which("powershell.exe") if sys.platform == "win32" else None
needs_ps = pytest.mark.skipif(PS51 is None, reason="Windows PowerShell 5.1 only")

VERSION = "1.2.3"
APP_ZIP = f"AshLight-{VERSION}-app.zip"
PY_FILE = "python-3.14.10-embed-amd64.zip"
PY_URL = f"https://www.python.org/ftp/python/3.14.10/{PY_FILE}"
HOSTS = {"github.com", "release-assets.githubusercontent.com",
         "objects.githubusercontent.com", "www.python.org"}
WEB_CMDS = {"invoke-webrequest", "iwr", "invoke-restmethod", "irm", "curl",
            "wget", "start-bitstransfer", "new-webserviceproxy"}


# --- the fake release ------------------------------------------------------

def _zip(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in sorted(entries.items()):
            zf.writestr(name, data)
    return buf.getvalue()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def make_release(base, sums_skip=()):
    """A release folder (app zip, release.json, SHA256SUMS.txt) and a
    runtime folder holding a stand-in CPython zip. Returns the paths."""
    rel = base / "release"
    rt = base / "runtimes"
    rel.mkdir(parents=True)
    rt.mkdir(parents=True)
    top = f"AshLight-{VERSION}/"
    app = _zip({top + "boot.py": "# stand-in boot\n",
                top + "server/al/__init__.py": f'VERSION = "{VERSION}"\n',
                top + "MANIFEST.json": "{}\n"})
    py = _zip({"python.exe": "stand-in\n", "python314._pth": "python314.zip\n.\n"})
    (rel / APP_ZIP).write_bytes(app)
    (rt / PY_FILE).write_bytes(py)
    doc = {"name": "AshLight", "version": VERSION, "schema": 1,
           "bootstrap_protocol": 1, "channel": "stable",
           "runtimes": {
               "python": {"version": "3.14.10", "file": PY_FILE, "url": PY_URL,
                          "sha256": _sha(py), "size": len(py), "licence": "PSF-2.0"},
               "electron": {"version": "45.3.3", "file": "electron-v45.3.3-win32-x64.zip",
                            "url": "https://github.com/electron/electron/releases/download/"
                                   "v45.3.3/electron-v45.3.3-win32-x64.zip",
                            "sha256": "0" * 64, "size": 1, "licence": "MIT"}},
           "assets": [{"name": APP_ZIP, "sha256": _sha(app), "size": len(app)}]}
    release = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode("ascii")
    (rel / "release.json").write_bytes(release)
    files = {APP_ZIP: app, "release.json": release}
    sums = "".join(f"{_sha(files[n])}  {n}\n" for n in sorted(files)
                   if n not in sums_skip)
    (rel / "SHA256SUMS.txt").write_bytes(sums.encode("ascii"))
    return {"rel": rel, "zip": rel / APP_ZIP, "rt": rt, "py": rt / PY_FILE}


def make_runner(base, code=0):
    """A runner script: records its arguments (and whether the python and
    boot.py it was handed exist) and exits with code."""
    record = base / "handover.json"
    runner = base / "runner.ps1"
    runner.write_text(
        "$rec = @{ argv = @($args); python = (Test-Path -LiteralPath $args[0]);\n"
        "          boot = (Test-Path -LiteralPath $args[1]) }\n"
        f"$rec | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath '{record}' -Encoding ASCII\n"
        f"exit {code}\n", encoding="ascii", newline="\n")
    return runner, record


def _env(extra=None):
    env = {k: v for k, v in os.environ.items() if k.upper() != "AL_INSTALL_DIR"}
    env.update(extra or {})
    return env


def run_file(*args, env=None):
    r = subprocess.run([PS51, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                        "Bypass", "-File", str(SCRIPT), *map(str, args)],
                       capture_output=True, text=True, timeout=120, env=_env(env))
    return r.returncode, r.stdout + r.stderr


def run_command(command, env=None):
    r = subprocess.run([PS51, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                        "Bypass", "-Command", command],
                       capture_output=True, text=True, timeout=120, env=_env(env))
    return r.returncode, r.stdout + r.stderr


def code_text():
    """The script without its comments (the <# #> block and the full-line
    '#' comments; the script has no trailing comments)."""
    text = re.sub(r"(?s)<#.*?#>", "", SCRIPT.read_text(encoding="ascii"))
    return "\n".join(ln for ln in text.split("\n") if not ln.lstrip().startswith("#"))


def stage_of(home):
    return home / "temp" / f"bootstrap-{VERSION}"


# --- parse -----------------------------------------------------------------

_AST_DUMP = r"""
$errs = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($args[0], [ref]$null, [ref]$errs)
foreach ($e in @($errs)) { 'ERROR ' + $e.Message }
$cmds = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true)
foreach ($c in $cmds) {
    $name = $c.GetCommandName()
    if (-not $name) { continue }
    $fn = '<script>'
    $p = $c.Parent
    while ($p) {
        if ($p -is [System.Management.Automation.Language.FunctionDefinitionAst]) { $fn = $p.Name; break }
        $p = $p.Parent
    }
    $els = @($c.CommandElements | ForEach-Object { $_.Extent.Text }) -join "`n"
    'CMD ' + $name.ToLowerInvariant() + ' ' + $fn + ' ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($els))
}
$fns = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true)
foreach ($f in $fns) { 'FN ' + $f.Name + ' ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($f.Body.Extent.Text)) }
"""


@pytest.fixture(scope="module")
def ast(tmp_path_factory):
    if PS51 is None:
        pytest.skip("Windows PowerShell 5.1 only")
    helper = tmp_path_factory.mktemp("ast") / "dump.ps1"
    helper.write_text(_AST_DUMP, encoding="ascii")
    r = subprocess.run([PS51, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-File", str(helper), str(SCRIPT)], capture_output=True, text=True,
                       timeout=120)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    cmds, fns = [], {}
    for ln in lines:
        if ln.startswith("CMD "):
            _, name, fn, b64 = ln.split(" ", 3)
            cmds.append((name, fn, base64.b64decode(b64).decode("utf-8").split("\n")))
        elif ln.startswith("FN "):
            _, name, b64 = ln.split(" ", 2)
            fns[name] = base64.b64decode(b64).decode("utf-8")
    return {"errors": [ln for ln in lines if ln.startswith("ERROR ")],
            "cmds": cmds, "fns": fns}


def test_parses_with_powershell_5_1(ast):
    assert ast["errors"] == []
    assert ast["cmds"] and "Invoke-AlBootstrap" in ast["fns"]


def test_script_is_ascii_lf_and_self_contained():
    data = SCRIPT.read_bytes()
    assert all(b < 128 for b in data) and b"\r" not in data
    text = data.decode("ascii")
    # no dot-sourcing and no module import: it runs before any payload exists
    assert not re.search(r"(?m)^\s*\.\s+\S", text)
    assert "Import-Module" not in text and "al_env.ps1" not in text


# --- the hand-over from a local fake release ---------------------------------

@needs_ps
def test_verifies_and_hands_over_to_the_installer(tmp_path):
    rel = make_release(tmp_path)
    runner, record = make_runner(tmp_path)
    home = tmp_path / "Programs" / "AshLight"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    assert code == 0, out
    rec = json.loads(record.read_text(encoding="ascii"))
    stage = stage_of(home)
    assert rec["argv"] == [
        str(stage / "python" / "python.exe"),
        str(stage / "app" / f"AshLight-{VERSION}" / "boot.py"),
        "server.al.install", "install", "--zip", str(rel["zip"]), "--home", str(home),
        "--runtime-dir", str(rel["rt"]), "--no-start"]
    # the verified bytes were unpacked before the hand-over ...
    assert rec["python"] is True and rec["boot"] is True
    # ... and the bootstrap folder is gone after it
    assert not stage.exists()
    assert "verified " + APP_ZIP in out and "verified " + PY_FILE in out


# UX-INSTALLER-NEXT-STEP (docs/reviews/ux/2026-11-28.md P2-8): every end
# line says what to do next
DONE_START = ("AshLight installer: AshLight is installed and opening now. Next time,"
              " start it from the AshLight shortcut in the Start Menu.")
DONE_NO_START = ("AshLight installer: AshLight is installed. Start it from the"
                 " AshLight shortcut in the Start Menu.")
NOTHING_ZIP = ("Nothing was installed. Download the release files again and run"
               " the same command.")
NOTHING_WEB = ("Nothing was installed. Check your internet connection and paste"
               " the line again.")
REPAIR_ZIP = "AshLight installer: Run the same command again to retry; it repairs in place."
REPAIR_WEB = "AshLight installer: Paste the line again to retry; it repairs in place."


@needs_ps
def test_a_finished_install_ends_with_the_next_step(tmp_path):
    rel = make_release(tmp_path)
    runner, _record = make_runner(tmp_path)
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir",
                         tmp_path / "h", "-NoStart", "-Runner", runner)
    assert code == 0, out
    assert out.splitlines()[-1] == DONE_NO_START
    assert DONE_START not in out and "AshLight installer: done" not in out
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir",
                         tmp_path / "h2", "-Runner", runner)
    assert code == 0, out
    assert out.splitlines()[-1] == DONE_START


@needs_ps
def test_a_failed_hand_over_names_the_real_report_and_the_retry(tmp_path):
    rel = make_release(tmp_path)
    runner, _record = make_runner(tmp_path, code=7)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    assert code == 7, out
    report = str(home / "logs" / "reports" / "last-install.json")
    lines = out.splitlines()
    assert ("AshLight installer: the installer stopped with code 7; its report is "
            + report) in lines
    assert "<home>" not in out
    assert lines[-1] == REPAIR_ZIP
    assert DONE_NO_START not in out


def test_the_web_retry_lines_are_in_the_script():
    # the online path (no -Zip) cannot run offline here; its words are pinned
    text = SCRIPT.read_text(encoding="ascii")
    assert NOTHING_WEB in text
    assert REPAIR_WEB.split(": ", 1)[1] in text


@needs_ps
def test_a_finished_install_prints_the_sums_file_sha256(tmp_path):
    # REL-INSTALL-SUMS-PRINT (research 0066 F6): a second hash source a
    # careful player can compare with the release page
    rel = make_release(tmp_path)
    runner, _record = make_runner(tmp_path)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    assert code == 0, out
    want = _sha((rel["rel"] / "SHA256SUMS.txt").read_bytes())
    line = ("AshLight installer: SHA-256 of SHA256SUMS.txt: " + want
            + " (the release page lists the same value)")
    assert line in out.splitlines()
    assert out.index(line) < out.index(DONE_NO_START)
    # a failed hand-over prints no hash: nothing was installed to compare
    (tmp_path / "x").mkdir()
    runner7, _ = make_runner(tmp_path / "x", code=7)
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir",
                         tmp_path / "h2", "-NoStart", "-Runner", runner7)
    assert code == 7 and want not in out


@needs_ps
def test_without_no_start_the_flag_is_not_passed(tmp_path):
    rel = make_release(tmp_path)
    runner, record = make_runner(tmp_path)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-Runner", runner)
    assert code == 0, out
    argv = json.loads(record.read_text(encoding="ascii"))["argv"]
    assert "--no-start" not in argv
    assert argv[2:4] == ["server.al.install", "install"]


@needs_ps
def test_the_installer_exit_code_is_passed_on(tmp_path):
    rel = make_release(tmp_path)
    runner, record = make_runner(tmp_path, code=7)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    assert code == 7, out
    assert record.is_file()
    assert "last-install.json" in out


def _assert_stopped_before_extract(code, out, record, home, needle):
    assert code == 1, out
    assert needle in out, out
    stopped = [ln for ln in out.splitlines() if ln.startswith("AshLight installer: stopped: ")]
    assert len(stopped) == 1 and stopped[0].endswith(". " + NOTHING_ZIP), out
    assert not record.exists()                       # no hand-over
    stage = stage_of(home)
    assert not (stage / "python").exists() and not (stage / "app").exists()


@needs_ps
def test_a_tampered_zip_stops_before_any_extract(tmp_path):
    rel = make_release(tmp_path)
    data = bytearray(rel["zip"].read_bytes())
    data[-30] ^= 0xFF
    rel["zip"].write_bytes(bytes(data))
    runner, record = make_runner(tmp_path)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    _assert_stopped_before_extract(code, out, record, home,
                                   APP_ZIP + " does not match its SHA256SUMS.txt line")


@needs_ps
def test_a_missing_zip_hash_line_stops_before_any_extract(tmp_path):
    rel = make_release(tmp_path, sums_skip=(APP_ZIP,))
    runner, record = make_runner(tmp_path)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    _assert_stopped_before_extract(code, out, record, home,
                                   "SHA256SUMS.txt has no single line for " + APP_ZIP)


@needs_ps
def test_a_release_json_without_a_hash_line_stops(tmp_path):
    rel = make_release(tmp_path, sums_skip=("release.json",))
    runner, record = make_runner(tmp_path)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    _assert_stopped_before_extract(code, out, record, home,
                                   "SHA256SUMS.txt has no single line for release.json")


@needs_ps
def test_a_cpython_zip_off_its_pin_stops_before_any_extract(tmp_path):
    rel = make_release(tmp_path)
    data = rel["py"].read_bytes()
    rel["py"].write_bytes(data[:-1] + bytes([data[-1] ^ 0xFF]))
    runner, record = make_runner(tmp_path)
    home = tmp_path / "h"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner)
    _assert_stopped_before_extract(code, out, record, home,
                                   PY_FILE + " does not match its pinned SHA-256")


@needs_ps
def test_a_game_folder_home_is_refused_before_anything_is_written(tmp_path):
    rel = make_release(tmp_path)
    runner, record = make_runner(tmp_path)
    for home in (tmp_path / "steamapps" / "common" / "AshLight",
                 tmp_path / "Path of Exile 2" / "AshLight"):
        code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                             "-NoStart", "-Runner", runner)
        assert code == 2, out
        assert "refused: the install home may not lie in a" in out
        assert not home.exists() and not record.exists()


@needs_ps
def test_an_unstamped_script_needs_zip_and_fetches_nothing(tmp_path):
    home = tmp_path / "h"
    code, out = run_file("-InstallDir", home, "-NoStart")
    assert code == 2, out
    assert "not from a release" in out
    assert not home.exists()


# --- piped use ---------------------------------------------------------------

@needs_ps
def test_piped_use_honours_al_install_dir_and_never_exits_the_window(tmp_path):
    # the real pipe (Get-Content | iex, as irm | iex): the home guard reads
    # AL_INSTALL_DIR and refuses before any request; the caller keeps running
    bad = tmp_path / "steamapps" / "common" / "AshLight"
    cmd = (f"Get-Content -Raw -LiteralPath '{SCRIPT}' | Invoke-Expression; "
           "'AFTER ' + $LASTEXITCODE")
    code, out = run_command(cmd, env={"AL_INSTALL_DIR": str(bad)})
    assert code == 0, out
    assert "refused: the install home may not lie in a 'steamapps' folder" in out
    assert "AFTER 2" in out
    assert not bad.exists()


@needs_ps
def test_piped_use_hands_over_with_the_al_install_dir_home(tmp_path):
    rel = make_release(tmp_path)
    runner, record = make_runner(tmp_path)
    home = tmp_path / "Piped" / "AshLight"
    cmd = (f"$t = Get-Content -Raw -LiteralPath '{SCRIPT}'; "
           f"& ([scriptblock]::Create($t)) -Zip '{rel['zip']}' -RuntimeDir '{rel['rt']}' "
           f"-NoStart -Runner '{runner}'; 'AFTER ' + $LASTEXITCODE")
    code, out = run_command(cmd, env={"AL_INSTALL_DIR": str(home)})
    assert code == 0, out
    assert "AFTER 0" in out
    argv = json.loads(record.read_text(encoding="ascii"))["argv"]
    assert argv[argv.index("--home") + 1] == str(home)


@needs_ps
def test_install_dir_wins_over_al_install_dir(tmp_path):
    rel = make_release(tmp_path)
    runner, record = make_runner(tmp_path)
    home = tmp_path / "Given"
    code, out = run_file("-Zip", rel["zip"], "-RuntimeDir", rel["rt"], "-InstallDir", home,
                         "-NoStart", "-Runner", runner,
                         env={"AL_INSTALL_DIR": str(tmp_path / "steamapps" / "x")})
    assert code == 0, out
    argv = json.loads(record.read_text(encoding="ascii"))["argv"]
    assert argv[argv.index("--home") + 1] == str(home)


# --- the streamed download cap (AUDIT-61-INSTALL-STREAM-CAP, P3-12) ---------

# A fake HttpMessageHandler: answers every request from a non-seekable
# stream of Size bytes (Content-Length only when Declare), or a redirect
# to Location; Served counts the body bytes handed out.
_FAKE_CS = r"""
using System;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
public class AlFakeBody : Stream {
    long size; long pos; public long Served;
    public AlFakeBody(long size) { this.size = size; }
    public override bool CanRead { get { return true; } }
    public override bool CanSeek { get { return false; } }
    public override bool CanWrite { get { return false; } }
    public override long Length { get { throw new NotSupportedException(); } }
    public override long Position { get { return pos; } set { throw new NotSupportedException(); } }
    public override void Flush() {}
    public override long Seek(long o, SeekOrigin s) { throw new NotSupportedException(); }
    public override void SetLength(long v) { throw new NotSupportedException(); }
    public override void Write(byte[] b, int o, int c) { throw new NotSupportedException(); }
    public override int Read(byte[] b, int o, int c) {
        long left = size - pos;
        int n = (int)Math.Min((long)c, left);
        for (int i = 0; i < n; i++) { b[o + i] = 0x41; }
        pos += n; Served += n;
        return n;
    }
}
public class AlFakeHandler : HttpMessageHandler {
    public long Size; public bool Declare; public string Location;
    public AlFakeBody Body; public string Agent; public int Calls;
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage r, CancellationToken t) {
        Calls++;
        Agent = r.Headers.UserAgent.ToString();
        HttpResponseMessage resp;
        if (Location != null) {
            resp = new HttpResponseMessage(HttpStatusCode.Found);
            resp.Headers.Location = new Uri(Location);
            return Task.FromResult(resp);
        }
        resp = new HttpResponseMessage(HttpStatusCode.OK);
        Body = new AlFakeBody(Size);
        StreamContent c = new StreamContent(Body);
        if (Declare) { c.Headers.ContentLength = Size; }
        resp.Content = c;
        return Task.FromResult(resp);
    }
}
"""

# Loads the script's functions and $AlHosts / $AlMaxHops from its AST (the
# script body itself never runs), swaps New-AlHttpClient for one over the
# fake handler and calls Get-AlDownload once.
_DOWNLOAD_HARNESS = r"""
param([string]$Script, [string]$Cs, [string]$Out, [long]$Size, [long]$Max,
      [string]$Declare, [string]$Location)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Net.Http
Add-Type -TypeDefinition ([IO.File]::ReadAllText($Cs)) -ReferencedAssemblies System.Net.Http
$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null, [ref]$null)
$defs = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)
foreach ($f in $defs) { . ([scriptblock]::Create($f.Extent.Text)) }
$sets = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.AssignmentStatementAst] }, $false)
foreach ($s in $sets) {
    if (@('$AlHosts', '$AlMaxHops', '$AlTimeoutMs') -contains $s.Left.Extent.Text) { . ([scriptblock]::Create($s.Extent.Text)) }
}
$handler = New-Object AlFakeHandler
$handler.Size = $Size
$handler.Declare = ($Declare -eq '1')
if ($Location) { $handler.Location = $Location }
function New-AlHttpClient { return (New-Object System.Net.Http.HttpClient -ArgumentList $handler, $false) }
$err = ''
try {
    Get-AlDownload 'https://github.com/o/r/releases/download/v1.2.3/x.zip' $Out 'AshLight/1.2.3 (installer)' $Max
} catch { $err = [string]$_.Exception.Message }
$served = -1
if ($handler.Body) { $served = $handler.Body.Served }
$len = -1
if (Test-Path -LiteralPath $Out) { $len = (Get-Item -LiteralPath $Out).Length }
@{ err = $err; served = $served; exists = (Test-Path -LiteralPath $Out); len = $len;
   agent = [string]$handler.Agent; calls = $handler.Calls } | ConvertTo-Json -Compress
"""


@pytest.fixture(scope="module")
def download(tmp_path_factory):
    if PS51 is None:
        pytest.skip("Windows PowerShell 5.1 only")
    base = tmp_path_factory.mktemp("dl")
    cs = base / "fake.cs"
    cs.write_text(_FAKE_CS, encoding="ascii")
    harness = base / "harness.ps1"
    harness.write_text(_DOWNLOAD_HARNESS, encoding="ascii")

    def run(name, size, cap, declare=False, location=""):
        out = base / name
        r = subprocess.run([PS51, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-File", str(harness), "-Script", str(SCRIPT), "-Cs", str(cs),
                            "-Out", str(out), "-Size", str(size), "-Max", str(cap),
                            "-Declare", "1" if declare else "0", "-Location", location],
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stdout + r.stderr
        return json.loads(r.stdout.strip().splitlines()[-1]), out
    return run


CAP = 64 * 1024
TOO_LARGE = "a download is larger than its limit: "


def test_an_oversized_answer_is_cut_at_the_cap_and_deleted(download):
    # no Content-Length: the running count stops the read just past the cap
    size = CAP * 200
    res, out = download("big.bin", size, CAP)
    assert res["err"] == TOO_LARGE + "big.bin", res
    assert res["exists"] is False and not out.exists()
    assert CAP < res["served"] <= CAP + 128 * 1024 < size, res


def test_a_declared_oversized_answer_is_refused_before_any_byte(download):
    res, out = download("declared.bin", CAP * 200, CAP, declare=True)
    assert res["err"] == TOO_LARGE + "declared.bin", res
    assert res["served"] == 0 and res["exists"] is False and not out.exists()


def test_an_answer_at_the_cap_is_saved_whole(download):
    for name, declare in (("exact.bin", False), ("exact-d.bin", True)):
        res, out = download(name, CAP, CAP, declare=declare)
        assert res["err"] == "", res
        assert res["len"] == CAP and out.read_bytes() == b"A" * CAP
        assert res["agent"] == "AshLight/1.2.3 (installer)" and res["calls"] == 1


def test_a_redirect_off_the_host_list_is_refused(download):
    res, out = download("hop.bin", 10, CAP, location="https://example.com/x.zip")
    assert res["err"] == "host not allowed: example.com", res
    assert res["calls"] == 1 and not out.exists()


def test_redirects_are_bounded(download):
    res, _out = download("loop.bin", 10, CAP,
                         location="https://objects.githubusercontent.com/x.zip")
    assert res["err"].startswith("too many redirects from "), res


# --- static: requests, hosts, elevation, game folder, policy ----------------

def test_every_web_call_passes_the_installer_user_agent(ast):
    # no cmdlet request: the one route is HttpClient inside Get-AlDownload
    assert not [(n, fn) for n, fn, _els in ast["cmds"] if n in WEB_CMDS]
    fns = ast["fns"]
    users = [name for name, body in fns.items()
             if re.search(r"HttpClient|SendAsync|HttpRequestMessage", body)]
    assert sorted(users) == ["Get-AlDownload", "New-AlHttpClient"], users
    get = fns["Get-AlDownload"]
    assert "Assert-AlUrl" in get and "New-AlHttpClient" in get
    assert "HttpCompletionOption]::ResponseHeadersRead" in get
    assert "TryAddWithoutValidation('User-Agent', $UserAgent)" in get
    # one client: no auto redirect (every hop is host-checked), no cookie,
    # no stored credential
    new = fns["New-AlHttpClient"]
    for line in ("$handler.AllowAutoRedirect = $false", "$handler.UseCookies = $false",
                 "$handler.UseDefaultCredentials = $false"):
        assert line in new, line
    assert "Credentials =" not in new.replace("UseDefaultCredentials =", "")
    # its User-Agent argument comes from Get-AlUserAgent at every call site
    ua_fn = fns["Get-AlUserAgent"]
    assert "'AshLight/' + $Version + ' (installer)'" in ua_fn
    downloads = [els for n, _fn, els in ast["cmds"] if n == "get-aldownload"]
    assert downloads
    for els in downloads:
        assert els[3] == "$ua" or els[3].startswith("(Get-AlUserAgent "), els
    text = code_text()
    assert "$ua = Get-AlUserAgent $version" in text
    # no other request route and no cookie
    lowered = text.lower().replace("$handler.usecookies = $false", "")
    for word in ("WebClient", "HttpWebRequest", "DownloadString", "DownloadFile",
                 "BitsTransfer", "Net.Sockets", "Cookie", "POESESSID",
                 "Invoke-Expression"):
        assert word.lower() not in lowered, word


def test_only_the_allowed_hosts_appear():
    text = SCRIPT.read_text(encoding="ascii")
    found = set(m.lower() for m in re.findall(r"https?://([^/\s'\"<>)]+)", text))
    assert found and found <= HOSTS, found - HOSTS
    assert "http://" not in text
    m = re.search(r"\$AlHosts = @\(([^)]*)\)", text)
    assert set(re.findall(r"'([^']+)'", m.group(1))) == HOSTS


def test_the_repository_default_is_the_public_address():
    repo = json.loads((ROOT / "config" / "public_repo.json").read_text(encoding="utf-8"))["repo"]
    assert f"$AlRepo = '{repo}'" in SCRIPT.read_text(encoding="ascii")


def test_no_elevation_call(ast):
    text = SCRIPT.read_text(encoding="ascii")
    assert not re.search(r"runas", text, re.I)
    assert not re.search(r"-Verb\b", text, re.I)
    names = {n for n, _fn, _els in ast["cmds"]}
    assert not names & {"start-process", "saps", "start", "invoke-command", "icm",
                        "new-pssession", "enter-pssession", "set-executionpolicy"}


def test_no_game_folder_path_outside_the_shape_guard(ast):
    text = code_text().lower()
    guard = ast["fns"]["Get-AlHomeRefusal"].lower()
    for word in ("steamapps", "path of exile"):
        assert text.count(word) == guard.count(word) >= 1, word
    for word in ("client.txt", "hklm", "hkcu", "registry", "get-itemproperty",
                 "microsoft.win32", "reg.exe", "get-process", "get-ciminstance",
                 "get-wmiobject", "libraryfolders"):
        assert word not in text, word


def test_no_execution_policy_change_outside_the_process(ast):
    for name, _fn, els in ast["cmds"]:
        if name == "set-executionpolicy":
            joined = " ".join(els).lower()
            assert "-scope process" in joined, els


def test_release_build_stamps_the_version_in():
    spec = importlib.util.spec_from_file_location("rel_assets_t", ROOT / "tools" / "rel_assets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = mod.stamp_installer(SCRIPT.read_bytes(), VERSION).decode("ascii")
    assert mod.VERSION_TOKEN not in out
    assert f"$AlVersion = '{VERSION}'" in out
