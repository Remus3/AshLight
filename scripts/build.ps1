<#
.SYNOPSIS
  AshLight build (idempotent). Windows PowerShell 5.1 compatible.
.DESCRIPTION
  Runs the Python tests and the overlay's node tests, then writes a build
  stamp (sidecar Build\build-stamp.json). A re-run with unchanged sources and
  a green stamp is a no-op; -Force rebuilds. The whole Python suite goes
  through the fleet suite gate when the vendored kit is present.
.PARAMETER Package
  Build the release package instead (REL-RUNTIME-SCRIPTS): runs only
  tools\release.py build (decision 0064: the app zip and SHA256SUMS from a
  git ref, into the sidecar Build\release folder) and exits with its code:
  0 ok, 1 refused (a dirty tree, a bad tag), 2 while the build sub-command
  is not built. No tests run; the release gate runs them on the ref.
#>
[CmdletBinding()]
param(
    [switch]$Force,
    [switch]$Snapshot,
    [switch]$NoSnapshot,
    [switch]$Icons,
    [switch]$Package
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$Repo = Split-Path -Parent $PSScriptRoot
# REL-RUNTIME-SCRIPTS (F-047): Get-AlPython and Get-AlPaths come from
# scripts\al_env.ps1, the one Python lookup. build.ps1 builds a source
# checkout, so its own calls below keep the checkout form <python> -m.
. (Join-Path $PSScriptRoot 'al_env.ps1')

# TEST-CLEAN-CLONE: under $ErrorActionPreference 'Stop', Windows PowerShell
# 5.1 turns the first stderr line of a redirected native command (a pytest
# plugin warning, an npm notice) into a terminating error. Native tools run
# here with 'Continue' (function scope) and their exit code decides.
function Invoke-AlLogged([string]$LogFile, [string]$Exe, [string[]]$ArgList, [switch]$Append) {
    $ErrorActionPreference = 'Continue'
    if ($Append) {
        & $Exe @ArgList 2>&1 | ForEach-Object { [string]$_ } | Add-Content -Path $LogFile -Encoding ASCII
    } else {
        & $Exe @ArgList 2>&1 | ForEach-Object { [string]$_ } | Set-Content -Path $LogFile -Encoding ASCII
    }
    return $LASTEXITCODE
}

if (Get-AlInstallHome) {
    throw 'build.ps1 builds a source checkout; an installed copy has nothing to build.'
}
$py = Get-AlPython
$paths = Get-AlPaths
foreach ($dir in @($paths.build, $paths.logs, $paths.temp)) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
}
$log = Join-Path $paths.logs 'build.log'

function Write-AlLog([string]$Message) {
    $line = (Get-Date -Format 's') + ' ' + $Message
    Add-Content -Path $log -Value $line -Encoding ASCII
    Write-Host $Message
}

# REL-RUNTIME-SCRIPTS: -Package runs the release build tool alone
# (tools/release.py build; release.py exits 2 while rel_build is not built).
if ($Package) {
    $relLog = Join-Path $paths.logs 'build-release.log'
    Push-Location $Repo
    try {
        $relRc = Invoke-AlLogged $relLog $py @((Join-Path $Repo 'tools\release.py'), 'build')
    } finally {
        Pop-Location
    }
    if ($relRc -eq 0) {
        Write-AlLog "build: release package ok (log $relLog)"
    } elseif ($relRc -eq 2) {
        Write-AlLog "build: release package not built (rc 2: the build sub-command is missing or refused its arguments; log $relLog)"
    } else {
        Write-AlLog "build: release package FAILED (rc $relRc; log $relLog)"
    }
    exit $relRc
}

# TC-SNAP (decision 0009, AUDIT-SNAPSHOT-OPTIN): refresh the game-data
# snapshot in the sidecar Cache ONLY when the user turned web data on
# (config/local.json "web_data": true, decision 0013) or the build is forced
# with -Snapshot / env AL_SNAPSHOT=1. -NoSnapshot / AL_NO_SNAPSHOT=1 always
# skip and win. The tool skips files checked in the last 24 h; offline or a
# failing source never fails the build.
function Test-AlWebData {
    $cfgFile = Join-Path $Repo 'config\local.json'
    if (-not (Test-Path $cfgFile)) { return $false }
    try {
        $cfg = Get-Content -Path $cfgFile -Raw | ConvertFrom-Json
        return ($cfg.PSObject.Properties.Name -contains 'web_data') -and
            ($cfg.web_data -is [bool]) -and ($cfg.web_data -eq $true)
    } catch {
        return $false
    }
}
$forceSnap = $Snapshot -or ($env:AL_SNAPSHOT -and $env:AL_SNAPSHOT -ne '0')
if ($NoSnapshot -or ($env:AL_NO_SNAPSHOT -and $env:AL_NO_SNAPSHOT -ne '0')) {
    Write-AlLog 'build: game-data snapshot skipped (NoSnapshot)'
} elseif (-not ($forceSnap -or (Test-AlWebData))) {
    Write-AlLog 'build: game-data snapshot skipped (web_data off; -Snapshot or AL_SNAPSHOT=1 forces it)'
} else {
    $snapLog = Join-Path $paths.logs 'build-snapshot.log'
    # RUN-CALC-PRIORITY (F-107): server.al.prio starts the snapshot module as
    # a below-normal priority child with this step's streams and exit code.
    $snapArgs = @('-m', 'server.al.prio', 'server.al.theorycraft.snapshot')
    if ($forceSnap) { $snapArgs += '--opt-in' }
    Push-Location $Repo
    try {
        $snapRc = Invoke-AlLogged $snapLog $py $snapArgs
        Write-AlLog "build: game-data snapshot rc $snapRc (log $snapLog)"
    } catch {
        Write-AlLog 'build: game-data snapshot failed (ignored)'
    } finally {
        Pop-Location
    }
}

# BRAND-ICON (docs/design/0005-brand-mark.md): the icon set and README
# hero are tracked renders of assets/brand/*.svg. Every build checks them
# (no Electron needed); -Icons re-renders with the pinned Electron, and
# tools/make_icons.py rewrites only files whose bytes changed.
$iconLog = Join-Path $paths.logs 'build-icons.log'
$iconMode = 'check'
if ($Icons) { $iconMode = 'render' }
Push-Location $Repo
try {
    $iconRc = Invoke-AlLogged $iconLog $py @('tools\make_icons.py', $iconMode)
} finally {
    Pop-Location
}
if ($iconRc -ne 0) {
    throw "build: brand icons $iconMode failed (log $iconLog; -Icons re-renders)"
}
Write-AlLog "build: brand icons $iconMode ok"

# Source fingerprint: every authored file the build depends on.
function Get-AlSourceHash {
    $roots = @('server', 'web', 'app', 'tests', 'scripts')
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $sb = New-Object System.Text.StringBuilder
    foreach ($r in $roots) {
        $dir = Join-Path $Repo $r
        if (-not (Test-Path $dir)) { continue }
        $files = Get-ChildItem -Path $dir -Recurse -File |
            Where-Object { $_.FullName -notmatch '\\(node_modules|__pycache__|out|dist)\\' } |
            Sort-Object FullName
        foreach ($f in $files) {
            $h = (Get-FileHash -Path $f.FullName -Algorithm SHA256).Hash
            [void]$sb.Append($f.FullName.Substring($Repo.Length)).Append('=').Append($h).Append("`n")
        }
    }
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($sb.ToString())
    return ([System.BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-', '')
}

$sourceHash = Get-AlSourceHash
$stampFile = $paths.build_stamp
if ((Test-Path $stampFile) -and -not $Force) {
    try {
        $old = Get-Content -Path $stampFile -Raw | ConvertFrom-Json
        if ($old.ok -and $old.source_hash -eq $sourceHash) {
            Write-AlLog 'build: sources unchanged since the last green build (no-op)'
            exit 0
        }
    } catch {
        Write-AlLog 'build: unreadable stamp, rebuilding'
    }
}

$env:TEMP = $paths.temp
$env:TMP = $paths.temp

$pyLog = Join-Path $paths.logs 'build-pytest.log'
# TEST-CLEAN-CLONE: a clear message, not a traceback, when pytest is missing.
$ErrorActionPreference = 'Continue'
& $py -c "import pytest" 2>$null
$hasPytest = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = 'Stop'
if (-not $hasPytest) {
    Write-AlLog 'build: FAILED - pytest is not installed; run: python -m pip install --require-hashes -r requirements-dev.txt'
    exit 1
}
$gate = Join-Path $Repo 'ops\fleet_kit\fleet_suite_gate.py'
Push-Location $Repo
try {
    # TEST-GATE-CALLERS: the one whole-suite command (tools\suite_run.py picks
    # xdist or serial and runs the timing tests alone). It refuses to run
    # outside the suite gate, so the no-kit branch keeps the plain serial call.
    if (Test-Path $gate) {
        $owner = 'al-build.' + $PID
        $runner = Join-Path $Repo 'tools\suite_run.py'
        $pyRc = Invoke-AlLogged $pyLog $py @($gate, 'run', '--owner', $owner, '--', $py, $runner)
    } else {
        $pyRc = Invoke-AlLogged $pyLog $py @('-m', 'pytest', '-q', 'tests')
    }
} finally {
    Pop-Location
}
Write-AlLog "build: python tests rc $pyRc (log $pyLog)"

$nodeRc = $null
$node = Get-Command node -ErrorAction SilentlyContinue
if ($node) {
    $nodeLog = Join-Path $paths.logs 'build-node.log'
    Push-Location (Join-Path $Repo 'app')
    try {
        $nodeRc = Invoke-AlLogged $nodeLog 'npm.cmd' @('test')
    } finally {
        Pop-Location
    }
    Write-AlLog "build: node tests rc $nodeRc (log $nodeLog)"
} else {
    Write-AlLog 'build: Node not found - overlay tests skipped'
}

$ok = ($pyRc -eq 0) -and (($nodeRc -eq $null) -or ($nodeRc -eq 0))
$version = (& $py -c "import sys; sys.path.insert(0, r'$Repo'); from server.al import VERSION; print(VERSION)").Trim()
$stamp = [ordered]@{
    ok          = $ok
    version     = $version
    source_hash = $sourceHash
    python_rc   = $pyRc
    node_rc     = $nodeRc
    built_at    = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
}
$stamp | ConvertTo-Json | Set-Content -Path $stampFile -Encoding ASCII
if (-not $ok) {
    Write-AlLog 'build: FAILED'
    exit 1
}
Write-AlLog "build: ok (stamp $stampFile)"
exit 0
