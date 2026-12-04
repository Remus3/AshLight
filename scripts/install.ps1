<#
AshLight bootstrap installer (DEP-09, finding F-050; docs/plan/05-deployment.md
"DEP-09 Installer and bootstrap", decisions 0059, 0063 and 0064).

The one pasted PowerShell 5.1 line (the release notes and README carry it):

    irm -UserAgent 'AshLight/<version> (installer)' <release address>/download/v<version>/install.ps1 | iex

or, as a file (the reviewer's and the offline route):

    powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1 [-Zip <app zip>] [-RuntimeDir <folder>] [-InstallDir <folder>] [-NoStart]

What it does, in this fixed order, and nothing else:
1. home: -InstallDir, else AL_INSTALL_DIR (the piped route's switch), else
   %LOCALAPPDATA%\Programs\AshLight. A home in a Steam library or the
   game's own folder is refused by its path text alone, before anything
   is read, fetched or written.
2. release files: SHA256SUMS.txt, release.json and AshLight-<version>-app.zip,
   from the project's GitHub release of the stamped version, or from the
   folder of -Zip. release.json and the zip must each match their line in
   SHA256SUMS.txt; a missing line or a wrong hash stops here, before any
   extract.
3. CPython: the embeddable zip pinned in release.json, fetched from
   www.python.org (or taken from -RuntimeDir) and checked against the
   pinned size and SHA-256 before it is unpacked.
4. hand-over: '<python> boot.py server.al.install install' from the
   verified bytes, unpacked under <home>\temp. The installer package
   checks everything again, fetches Electron, lays out the home, writes
   the first-run config (web data off, no Client.txt consent: both stay
   the player's clicks on the first window), self-tests, writes the
   marker and the shortcuts and starts the client. A re-run upgrades or
   repairs in place.

Every web request goes through Get-AlDownload: https only, the hosts in
$AlHosts only (checked on every redirect hop), the User-Agent
'AshLight/<version> (installer)', no cookie, no stored credential; the
body is streamed and cut past its size limit, the partial file deleted
(AUDIT-61-INSTALL-STREAM-CAP). No elevation is asked for; every location is per-user. It never
looks for the game, reads no registry and no game folder, and sends no
input anywhere. Self-contained: it runs before any payload exists.
ASCII and LF; Windows PowerShell 5.1.
#>
param(
    [string]$Zip = '',
    [string]$RuntimeDir = '',
    [string]$InstallDir = '',
    [switch]$NoStart,
    # the project's repository '<owner>/<name>'; empty takes $AlRepo below
    [string]$Repo = '',
    # test seam: a script given the hand-over command line in place of
    # running it (tests/test_install_ps1.py)
    [string]$Runner = ''
)

# release.py build stamps the version here (tools/rel_assets.py)
$AlVersion = '__AL_VERSION__'
# config/public_repo.json 'repo' (the go-public address); -Repo overrides
$AlRepo = 'Remus3/AshLight'
$AlName = 'AshLight'
$AlHosts = @('github.com', 'release-assets.githubusercontent.com',
             'objects.githubusercontent.com', 'www.python.org')
$AlVersionPattern = '^\d+\.\d+\.\d+(-[0-9A-Za-z]+(\.[0-9A-Za-z]+)*)?$'
$AlMaxSums = 64KB
$AlMaxRelease = 256KB
$AlMaxAppZip = 16MB
$AlMaxRuntime = 512MB
$AlMaxHops = 5
$AlTimeoutMs = 600000

function Write-AlLine([string]$Text) {
    Write-Host ('AshLight installer: ' + $Text)
}

function Get-AlUserAgent([string]$Version) {
    return ('AshLight/' + $Version + ' (installer)')
}

function Test-AlVersion([string]$Text) {
    return ($Text -match $AlVersionPattern)
}

function Get-AlHomeRefusal([string]$HomePath) {
    # path text only: no stat, no listing, no registry, no library file
    foreach ($part in ($HomePath -split '[\\/]+')) {
        $word = $part.TrimEnd('.', ' ').ToLowerInvariant()
        if ($word -eq 'steamapps' -or $word -eq 'path of exile 2') {
            return ("the install home may not lie in a '" + $part + "' folder " +
                    "(a Steam library or the game's own folder); install " +
                    "AshLight in its own folder")
        }
    }
    return $null
}

function Resolve-AlHome([string]$Given) {
    $text = $Given
    if (-not $text) { $text = [string]$env:AL_INSTALL_DIR }
    $text = $text.Trim().Trim('"')
    if (-not $text) {
        $base = ([string]$env:LOCALAPPDATA).Trim().Trim('"')
        if (-not $base) { $base = Join-Path $HOME 'AppData\Local' }
        $text = Join-Path (Join-Path $base 'Programs') $AlName
    }
    return $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($text)
}

function Assert-AlUrl([string]$Url) {
    $uri = $null
    if (-not [Uri]::TryCreate($Url, [UriKind]::Absolute, [ref]$uri)) {
        throw ('not an absolute address: ' + $Url)
    }
    if ($uri.Scheme -ne 'https' -or -not $uri.IsDefaultPort -or $uri.UserInfo) {
        throw ('only plain https addresses are fetched: ' + $uri.Host)
    }
    if ($AlHosts -notcontains $uri.Host.ToLowerInvariant()) {
        throw ('host not allowed: ' + $uri.Host)
    }
    return $uri
}

function New-AlHttpClient {
    # the one request client: redirects are followed by Get-AlDownload only
    # (each hop host-checked), no cookie, no stored credential
    Add-Type -AssemblyName System.Net.Http
    $handler = New-Object System.Net.Http.HttpClientHandler
    $handler.AllowAutoRedirect = $false
    $handler.UseCookies = $false
    $handler.UseDefaultCredentials = $false
    $client = New-Object System.Net.Http.HttpClient -ArgumentList $handler, $true
    $client.Timeout = [TimeSpan]::FromMilliseconds($AlTimeoutMs)
    return $client
}

function Save-AlCapped([IO.Stream]$Source, [string]$OutFile, [long]$MaxBytes, [Diagnostics.Stopwatch]$Clock) {
    # AUDIT-61-INSTALL-STREAM-CAP (audit 2026-12-03 P3-12): the body is
    # streamed and the read stops one buffer past MaxBytes; a partial file
    # is deleted, so an oversized answer cannot fill the disk
    $tooLarge = 'a download is larger than its limit: ' + (Split-Path -Leaf $OutFile)
    try { if ($Source.CanTimeout) { $Source.ReadTimeout = 60000 } } catch { }
    $out = New-Object IO.FileStream -ArgumentList $OutFile, ([IO.FileMode]::Create), ([IO.FileAccess]::Write), ([IO.FileShare]::None)
    $ok = $false
    try {
        $buf = New-Object byte[] 65536
        $total = [long]0
        while ($true) {
            $n = $Source.Read($buf, 0, $buf.Length)
            if ($n -le 0) { break }
            $total += $n
            if ($total -gt $MaxBytes) { throw $tooLarge }
            if ($Clock.ElapsedMilliseconds -gt $AlTimeoutMs) { throw 'a download took too long' }
            $out.Write($buf, 0, $n)
        }
        $ok = $true
    } finally {
        $out.Dispose()
        if (-not $ok) { try { [IO.File]::Delete($OutFile) } catch { } }
    }
}

function Get-AlDownload([string]$Url, [string]$OutFile, [string]$UserAgent, [long]$MaxBytes) {
    # the ONE web call site; every redirect hop is checked against $AlHosts;
    # the body streams from the headers on and stops past MaxBytes (the
    # declared Content-Length before any byte, else the running count)
    $uri = Assert-AlUrl $Url
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $client = New-AlHttpClient
    try {
        for ($hop = 0; $hop -le $AlMaxHops; $hop++) {
            $req = New-Object System.Net.Http.HttpRequestMessage -ArgumentList ([System.Net.Http.HttpMethod]::Get), $uri
            $resp = $null
            try {
                $req.Headers.TryAddWithoutValidation('User-Agent', $UserAgent) | Out-Null
                try {
                    $resp = $client.SendAsync($req, [System.Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult()
                } catch {
                    $why = 'no answer'
                    if ($_.Exception) { $why = [string]$_.Exception.GetBaseException().Message }
                    throw ($uri.Host + ': ' + $why)
                }
                $code = [int]$resp.StatusCode
                if ($code -ge 300 -and $code -lt 400) {
                    $loc = $resp.Headers.Location
                    if ($null -eq $loc) { throw ('a redirect without a target from ' + $uri.Host) }
                    $next = [Uri]::new($uri, $loc.OriginalString)
                    $uri = Assert-AlUrl $next.AbsoluteUri
                    continue
                }
                if ($code -ne 200) { throw ('HTTP ' + $code + ' from ' + $uri.Host) }
                $declared = $resp.Content.Headers.ContentLength
                if ($null -ne $declared -and [long]$declared -gt $MaxBytes) {
                    throw ('a download is larger than its limit: ' + (Split-Path -Leaf $OutFile))
                }
                $body = $resp.Content.ReadAsStreamAsync().GetAwaiter().GetResult()
                try {
                    Save-AlCapped $body $OutFile $MaxBytes $clock
                } finally { $body.Dispose() }
                return
            } finally {
                if ($resp) { $resp.Dispose() }
                $req.Dispose()
            }
        }
        throw ('too many redirects from ' + $uri.Host)
    } finally {
        $client.Dispose()
    }
}

function Get-AlSha256([string]$Path) {
    # .NET, not Get-FileHash: a powershell.exe started from PowerShell 7
    # inherits a PSModulePath whose Utility module 5.1 cannot load
    $fs = [IO.File]::OpenRead($Path)
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { $bytes = $sha.ComputeHash($fs) } finally { $sha.Dispose() }
    } finally { $fs.Dispose() }
    return ([BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
}

function Read-AlCapped([string]$Path, [long]$MaxBytes, [string]$Label) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw ($Label + ' is missing') }
    if ((Get-Item -LiteralPath $Path).Length -gt $MaxBytes) { throw ($Label + ' is too large') }
    return [IO.File]::ReadAllText($Path)
}

function Get-AlSumLine([string]$SumsText, [string]$Name) {
    # the one '<sha256>  <name>' line of a file, or a refusal
    $found = @()
    foreach ($line in ($SumsText -split "`n")) {
        $line = $line.TrimEnd("`r")
        if ($line -match '^([0-9a-f]{64})  (.+)$' -and $Matches[2] -ceq $Name) {
            $found += $Matches[1]
        }
    }
    if ($found.Count -ne 1) { throw ('SHA256SUMS.txt has no single line for ' + $Name) }
    return $found[0]
}

function Assert-AlSum([string]$Path, [string]$SumsText, [string]$Name) {
    $want = Get-AlSumLine $SumsText $Name
    if ((Get-AlSha256 $Path) -cne $want) {
        throw ($Name + ' does not match its SHA256SUMS.txt line')
    }
}

function Get-AlPythonPin($Release) {
    $pin = $null
    if ($Release.runtimes) { $pin = $Release.runtimes.python }
    if ($null -eq $pin) { throw 'release.json has no python runtime pin' }
    $url = [string]$pin.url
    $sha = [string]$pin.sha256
    $size = $pin.size
    $file = [string]$pin.file
    $uri = Assert-AlUrl $url
    if ($uri.Host -ne 'www.python.org') { throw 'the python pin is not on www.python.org' }
    $leaf = $uri.AbsolutePath.Substring($uri.AbsolutePath.LastIndexOf('/') + 1)
    if ($leaf -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*\.zip$') { throw 'the python pin names no zip file' }
    if ($file -and $file -cne $leaf) { throw 'the python pin file differs from its url' }
    if ($sha -cnotmatch '^[0-9a-f]{64}$') { throw 'the python pin sha256 is not 64 lower-case hex' }
    if (-not ($size -is [int] -or $size -is [long]) -or $size -le 0 -or $size -gt $AlMaxRuntime) {
        throw 'the python pin size is not a positive integer'
    }
    return @{ url = $uri.AbsoluteUri; file = $leaf; sha256 = $sha; size = [long]$size }
}

function Assert-AlPin([string]$Path, $Pin) {
    if ((Get-Item -LiteralPath $Path).Length -ne $Pin.size) {
        throw ($Pin.file + ' does not have the pinned size')
    }
    if ((Get-AlSha256 $Path) -cne $Pin.sha256) {
        throw ($Pin.file + ' does not match its pinned SHA-256')
    }
}

function Clear-AlStage([string]$Stage, [string]$TempRoot) {
    # only AshLight's own bootstrap folder under <home>\temp is removed
    $full = [IO.Path]::GetFullPath($Stage)
    $root = [IO.Path]::GetFullPath($TempRoot).TrimEnd('\') + '\'
    if (-not $full.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or
            (Split-Path -Leaf $full) -notlike 'bootstrap-*') {
        throw 'refusing to clear a folder that is not the bootstrap folder'
    }
    if (Test-Path -LiteralPath $full) { Remove-Item -LiteralPath $full -Recurse -Force }
}

function Expand-AlZip([string]$ZipPath, [string]$Dest) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($ZipPath, $Dest)
}

function Invoke-AlHandOver([string]$Python, [string[]]$Arguments) {
    if ($Runner) {
        & $Runner $Python @Arguments | Out-Host
    } else {
        & $Python @Arguments | Out-Host
    }
    return [int]$LASTEXITCODE
}

function Invoke-AlBootstrap {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'

    # 1. home, by its text alone
    $homeDir = Resolve-AlHome $InstallDir
    $refusal = Get-AlHomeRefusal $homeDir
    if ($refusal) {
        Write-AlLine ('refused: ' + $refusal)
        return 2
    }
    Write-AlLine ('home ' + $homeDir)

    $stamped = Test-AlVersion $AlVersion
    if (-not $Zip -and -not $stamped) {
        Write-AlLine 'refused: this copy of install.ps1 is not from a release; pass -Zip <app zip>'
        return 2
    }
    $repoName = $Repo
    if (-not $repoName) { $repoName = $AlRepo }
    if (-not $Zip -and $repoName -notmatch '^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$') {
        Write-AlLine 'refused: no repository address (-Repo <owner>/<name>)'
        return 2
    }

    $tempRoot = Join-Path $homeDir 'temp'
    $stage = $null
    $code = 1
    $handedOver = $false
    $stopReason = 'unknown error'
    $sumsHash = ''
    try {
        # 2. the release files
        if ($Zip) {
            $zipPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Zip)
            if (-not (Test-Path -LiteralPath $zipPath -PathType Leaf)) { throw 'the -Zip file is missing' }
            $folder = Split-Path -Parent $zipPath
            $sumsPath = Join-Path $folder 'SHA256SUMS.txt'
            $releasePath = Join-Path $folder 'release.json'
            $sumsText = Read-AlCapped $sumsPath $AlMaxSums 'SHA256SUMS.txt'
            Assert-AlSum $releasePath $sumsText 'release.json'
            $release = (Read-AlCapped $releasePath $AlMaxRelease 'release.json') | ConvertFrom-Json
            $version = [string]$release.version
            if (-not (Test-AlVersion $version)) { throw 'release.json names no version' }
            $stage = Join-Path $tempRoot ('bootstrap-' + $version)
            Clear-AlStage $stage $tempRoot
        } else {
            $version = $AlVersion
            $stage = Join-Path $tempRoot ('bootstrap-' + $version)
            Clear-AlStage $stage $tempRoot
            $download = Join-Path $stage 'download'
            New-Item -ItemType Directory -Force -Path $download | Out-Null
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            $base = 'https://github.com/' + $repoName + '/releases/download/v' + $version + '/'
            $ua = Get-AlUserAgent $version
            $sumsPath = Join-Path $download 'SHA256SUMS.txt'
            $releasePath = Join-Path $download 'release.json'
            $zipPath = Join-Path $download ($AlName + '-' + $version + '-app.zip')
            Write-AlLine ('fetching release ' + $version)
            Get-AlDownload ($base + 'SHA256SUMS.txt') $sumsPath $ua $AlMaxSums
            Get-AlDownload ($base + 'release.json') $releasePath $ua $AlMaxRelease
            $sumsText = Read-AlCapped $sumsPath $AlMaxSums 'SHA256SUMS.txt'
            Assert-AlSum $releasePath $sumsText 'release.json'
            $release = (Read-AlCapped $releasePath $AlMaxRelease 'release.json') | ConvertFrom-Json
            if ([string]$release.version -cne $version) { throw ('release.json is not for ' + $version) }
            Get-AlDownload ($base + (Split-Path -Leaf $zipPath)) $zipPath $ua $AlMaxAppZip
        }
        if ($release.name -and [string]$release.name -cne $AlName) { throw ('release.json is not for ' + $AlName) }
        $zipName = $AlName + '-' + $version + '-app.zip'
        if ((Split-Path -Leaf $zipPath) -cne $zipName) { throw ('the app zip is not named ' + $zipName) }
        if ((Get-Item -LiteralPath $zipPath).Length -gt $AlMaxAppZip) { throw 'the app zip is too large' }
        Assert-AlSum $zipPath $sumsText $zipName
        Write-AlLine ('verified ' + $zipName)
        $sumsHash = Get-AlSha256 $sumsPath

        # 3. the pinned CPython zip
        $pin = Get-AlPythonPin $release
        if ($RuntimeDir) {
            $rtDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($RuntimeDir)
            $pyZip = Join-Path $rtDir $pin.file
            if (-not (Test-Path -LiteralPath $pyZip -PathType Leaf)) { throw ($pin.file + ' is not in the -RuntimeDir folder') }
        } else {
            $download = Join-Path $stage 'download'
            New-Item -ItemType Directory -Force -Path $download | Out-Null
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            $uaVersion = $version
            if ($stamped) { $uaVersion = $AlVersion }
            $pyZip = Join-Path $download $pin.file
            Write-AlLine ('fetching ' + $pin.file)
            Get-AlDownload $pin.url $pyZip (Get-AlUserAgent $uaVersion) $pin.size
        }
        Assert-AlPin $pyZip $pin
        Write-AlLine ('verified ' + $pin.file)

        # 4. unpack the verified bytes and hand over
        $pyDir = Join-Path $stage 'python'
        $appDir = Join-Path $stage 'app'
        New-Item -ItemType Directory -Force -Path $pyDir | Out-Null
        New-Item -ItemType Directory -Force -Path $appDir | Out-Null
        Expand-AlZip $pyZip $pyDir
        Expand-AlZip $zipPath $appDir
        $python = Join-Path $pyDir 'python.exe'
        $boot = Join-Path (Join-Path $appDir ($AlName + '-' + $version)) 'boot.py'
        if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'the CPython zip holds no python.exe' }
        if (-not (Test-Path -LiteralPath $boot -PathType Leaf)) { throw 'the app zip holds no boot.py' }
        $handArgs = @($boot, 'server.al.install', 'install', '--zip', $zipPath, '--home', $homeDir)
        if ($RuntimeDir) { $handArgs += @('--runtime-dir', $rtDir) }
        if ($NoStart) { $handArgs += '--no-start' }
        Write-AlLine 'handing over to the installer'
        $handedOver = $true
        $code = Invoke-AlHandOver $python $handArgs
    } catch {
        $stopReason = ([string]$_.Exception.Message).TrimEnd('.', ' ')
        $code = 1
    }
    if ($stage) {
        try { Clear-AlStage $stage $tempRoot } catch { Write-AlLine 'the bootstrap folder was left in place' }
    }
    # UX-INSTALLER-NEXT-STEP (review 2026-11-28 P2-8): every end line names
    # the next step; console output is not app text, so the real home shows
    if (-not $handedOver) {
        if ($Zip) {
            $next = 'Nothing was installed. Download the release files again and run the same command.'
        } else {
            $next = 'Nothing was installed. Check your internet connection and paste the line again.'
        }
        Write-AlLine ('stopped: ' + $stopReason + '. ' + $next)
        return 1
    }
    if ($code -ne 0) {
        $report = Join-Path (Join-Path (Join-Path $homeDir 'logs') 'reports') 'last-install.json'
        Write-AlLine ('the installer stopped with code ' + $code + '; its report is ' + $report)
        if ($Zip) {
            Write-AlLine 'Run the same command again to retry; it repairs in place.'
        } else {
            Write-AlLine 'Paste the line again to retry; it repairs in place.'
        }
        return $code
    }
    # REL-INSTALL-SUMS-PRINT (research 0066 F6): a second hash source; the
    # release page body ends with the same value (release.yml)
    Write-AlLine ('SHA-256 of SHA256SUMS.txt: ' + $sumsHash + ' (the release page lists the same value)')
    if ($NoStart) {
        Write-AlLine 'AshLight is installed. Start it from the AshLight shortcut in the Start Menu.'
    } else {
        Write-AlLine 'AshLight is installed and opening now. Next time, start it from the AshLight shortcut in the Start Menu.'
    }
    return 0
}

$alCode = Invoke-AlBootstrap
if ($MyInvocation.MyCommand.CommandType -eq 'ExternalScript') {
    exit $alCode
}
# piped use (irm | iex): never exit the player's own PowerShell window
$global:LASTEXITCODE = $alCode
