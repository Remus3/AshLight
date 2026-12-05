# 0065 - Update policy

Date: 2026-11-19. Source: docs/plan/05-deployment.md (design points 9
and 13, "Checksums and what a client trusts", decision D5), ruling Q-21
(decision 0078 ledger), findings F-055 and F-077, package DEP-16 (the
release check client). Amends decision 0013 (the web-data opt-in now
also covers the update read; the wording text itself lands with
REL-UPDATE-WIRE) and the wording of decision 0018 item 6 (dated
amendment there).

## Decision

1. One read of the project's GitHub `releases/latest` per 24 h, made by
   `server/al/updates.py` (`UpdateClient.tick`). It runs only while all
   three hold: the web-data opt-in is on (decision 0013; with it off the
   transport is never called); the player has acknowledged the opt-in
   wording that names the update check and the automatic apply
   (`WORDING_VERSION`, now 1; an opt-in given before that wording makes
   no update request until the player has seen it once, Q-21); and the
   repository constant is set. The constant is the `repo` value of the
   tracked `config/public_repo.json` written by the go-public address
   package (GP-10); a missing file, an empty value or one that is not
   `<owner>/<name>` in GitHub's character set means off, so nothing is
   requested before the address exists.
2. The read goes through `server/al/webfetch` only: https, host
   allow-list `api.github.com` (a redirect off it is refused, never
   followed), the truthful AshLight User-Agent with no contact value
   (GitHub does not ask for one; nothing personal leaves the machine),
   no cookie, no token, a 1 MB answer cap. Every attempt uses the day's
   one read, whatever its outcome. A 304 against the cached ETag keeps
   the cached answer and parses nothing. Retry-After and a rate-limit
   reset (`X-RateLimit-Remaining: 0` with `X-RateLimit-Reset`) are
   honoured: the next read waits for the later of them and the daily
   slot; a wait past 7 days is capped at 7 days.
3. The trimmed answer (tag, pre-release flag, publish date, release
   page, and per asset its name, size, `digest` and download URL, at
   most 32 assets) is cached as `update_check.json` in the cache folder
   (the sidecar `Cache` in a checkout, `<home>\cache` in an install) for
   the installer process. An answer cached for another repository value
   is never reused.
4. A pre-release never counts as newer than a release: a tag with a
   SemVer pre-release part, or an answer whose `prerelease` flag is
   true, is never offered (SemVer 2.0.0 precedence otherwise).
5. `view()` is the one snapshot shape: installed, latest, newer,
   prerelease, notes (the newest 3 version sections of the shipped
   CHANGELOG.md, the hand-written lead or the bullet lines, 600
   characters each), releases_url (none while the constant is empty),
   checked_at, next_at, error and ack_needed (true only when the
   constant is set, web data is on and the wording is not acknowledged).
6. Verification, staging and apply belong to the installer process
   (DEP-17, server/al/install/update.py), never to the core: size,
   SHA-256 against SHA256SUMS.txt of the same immutable release and the
   API `digest` field; a verified update is staged and applied at the
   next client start after a 24 h hold, the previous version kept and
   restored by itself when the new one fails its self-test; a Settings
   switch gives click-only. The Sigstore build attestation is verified
   by CI and by people (`gh attestation verify`), not by the installed
   updater: the Python standard library cannot verify it, so the
   updater does not claim to.
7. Runtime fetches in an installed copy stay in the installer's own
   process (plan 05 design point 13); the core never fetches a runtime.
   The core's one GitHub read is this release check.

## Alternatives

- Click-only by default (Q-21 option b). Not taken: the operator's
  minimal-interaction order; the hold, the hash checks and the rollback
  bound the risk. Kept as the Settings switch.
- No check, a notice from the release page only. Rejected: a player on
  an old version never learns of fixes.
- Shipping a signature verifier binary for the attestation. Rejected:
  breaks the stdlib-only core (decision 0002) and adds a binary to trust.
- Sending the configured contact in the User-Agent as for poe.ninja and
  GGG. Rejected: GitHub does not ask for it and the read needs no
  personal value.
- Treating a newer pre-release as an update for every player. Rejected:
  release candidates are for the private test round (plan 05 DEP-18).

## Why

It mirrors the settled TC-DRIFT daily read (decision 0025) and the single
opt-in of decision 0013: one small, anonymous, rate-limit-respecting read
a day, inside the switch the player already chose, with no request at
all before the address exists or before the player has seen the wording.

## Reverses if

GitHub or GGG terms bar the daily read, a bad release auto-applies in
practice, the operator wants click-only, or a stdlib-verifiable
signature becomes available.

## Amendment 2026-11-22 (REL-UPDATE-APPLY-NOW, F-077)

Decision: one 'Update now' click finishes the update. When the click's
update run ends with a version staged (or the release was staged
already), the core writes <runtime>/apply_now.request holding only the
version (core._ask_apply; an automatic idle run never writes it, so that
update still applies at the next client start after the 24 h hold). The
desktop client's main process takes the file on its 30 s watch
(launcher.takeApplyRequest: at most 4 KB, removed on every read, a plain
SemVer only) and runs launcher.applyNow: it writes stop.request (the
user-stop file of scripts/stop.ps1, so the supervisor exits too), waits
up to 20 s for the hello check to fail and core.alive to go, runs
`installer apply-staged --home <home>` without --if-due (the click skips
the hold, as switch.apply already allowed), then relaunches from the new
marker version (exit 10) or starts the core again through run.ps1. A
core that does not stop is never switched under; the version applies at
the next start. The first health answer still confirms and a failed
start still rolls back (unchanged).

Alternatives: a new preload action from the dashboard button (rejected:
decision 0041 keeps the preload set fixed, and the renderer cannot see
when the staging run ends); the client reading the snapshot over the
token (rejected: the main process holds no feed, and a file in the
private runtime dir is the existing stop.request pattern); the installer
itself stopping the core (rejected: only the client may relaunch the
client, and the installer never kills processes).

Why: the operator's minimal-interaction order; the click already states
the player's consent to update now, so the hold adds nothing.

Reverses if: the stop then apply cuts a press or a calc in play, the
30 s watch delay proves too slow, or the operator wants the click to wait
for the next start again.

## Amendment 2026-11-29 (REL-UPDATE-WITHDRAW, research 0066 F7 / G4)

Decision: a pulled release is not applied. Before the hold is checked,
`installer apply-staged` (switch.withdrawn) reads the answer the core's
daily check cached in <home>/cache/updates/update_check.json, through
install/update.py's existing reader (cache_path, read_cached_release).
When that file was written after the staged file's staged_at and its
release is an older stable version of this repository than the staged
one, the staged file is removed, the run answers "not due" with the
reason "the release was withdrawn" and the report gains one line. No
skip row is written, so a release restored to latest stages again. A
missing or unreadable answer, another repository, a pre-release answer,
a staged pre-release (only staged by hand, for the rc round) or an
answer older than the staged file decide nothing. It holds for Update
now too. No request is added: the one releases read per 24 h stays.
The release runbook pulls a bad release by marking it pre-release on
GitHub, so releases/latest falls back to the release before it
(docs/ops/1.0-launch-runbook.md, "Pull a bad AshLight release").

Alternatives: deleting the release or its tag (rejected: immutable
releases and the guarded push forbid deletes, and a deleted tag breaks
the attestation trail); a separate revocation file read at apply time
(rejected: a second request and a new channel to trust, where the
cached answer already says it); writing a skip row for the withdrawn
version (rejected: a release restored after a false alarm would then
never be offered again); a fresh API read inside apply-staged (rejected:
the installer never asks the API itself, and the launcher step must
stay cheap and offline).

Why: the hold, the hash checks and the rollback bound the risk only if a
withdrawn release is not applied (G4); the daily read already refreshes
the answer and the launcher already runs apply-staged, so the pull needs
no new request and no player click.

Reverses if: GitHub's latest endpoint starts naming pre-releases, the
pre-release flag cannot be set on an immutable release, or a
withdrawn-then-restored release is lost in practice.

## Amendment 2026-11-29 (REL-CONFIRM-CLIENT, research 0066 F11b / G5)

Decision: an applied update is confirmed only when the new version's core
answers /api/health with its version AND its client heartbeat
<home>/data/client.alive ({schema, version, pid, at}, written by the new
parts file app/parts/45-client-alive.js at the parts' ready hook, after
every part has loaded; never by app/main.js; removed at quit only while
it names that process) names the same version (switch.default_client,
path built in switch.client_alive_path). A switch first rewrites and
reads back the shell entries (shortcuts, uninstall entry, uninstall.ps1,
logon task) for the version that runs now, then writes the marker with
start_attempts 1 (the relaunch is the first start) and removes
client.alive. The entries stay on the previous version until the
confirm, which then moves them to the new version and reads them back; a
failed move leaves them on the previous version (kept by the cleanup) and
the next switch points them at the running version first. So every start
of a pending version is a start of the previous client: its launcher runs
`apply-staged --if-due` (counting), then relaunches from the marker with
AL_UPDATE_COUNTED=<version> so the new client does not count the start
again; the parts' ready hook does the same when a core already answers.
A new client that dies before its startCore is still counted, and the
third start rolls back and goes on in the previous client with no click.
The launcher relaunches whenever the marker names another version than
its own folder.

Alternatives: the core health answer alone (rejected: a client whose main
process or parts throw is confirmed by a core it never started only if
something else starts that core, and a broken client must never be
confirmed); counting inside the new client (rejected: research 0066 F11,
the count dies with the client); the supervisor or a stable home stub as
the runner (see decision 0005 amendment 2026-11-29).

Why: item 6 "restored by itself when the new one fails" held only for a
client that reached startCore (G5); this makes it hold for any client
crash, with the next start rolling back by itself.

Reverses if: the heartbeat misfires on slow starts, the hand-over costs a
start past its budget, or a stable signed launcher makes a home stub the
simpler runner.

## Amendment 2026-11-29 (REL-46-P2: research 0066 F8, F13, F3)

Decision:
1. Clock skew (F8, part). UpdateClient.due treats a stored next_at more
   than DAY_S + WAIT_MAX_S (8 days) ahead of the clock as due now, so a
   clock that ran ahead and was put right no longer freezes the daily
   read. apply-staged --if-due also waits STAGED_MIN (1 h) after the
   staged file's staged_at (both stamps on the local clock), unless that
   point is more than 8 days ahead (written under a clock that ran
   ahead). Update now skips it as it skips the hold. The hold on the
   server's clock (the HTTP Date offset kept at the read) is row
   REL-CLOCK-SKEW.
2. Apply-now edges (F13). A relaunch keeps a tray-only start tray-only:
   launcher.relaunch forwards --tray when the process was started with
   --client and --tray (the logon task, decision 0011). When apply-staged
   switched (exit 10, marker pending_confirm on a version that is not
   this client's) and the relaunch did not start, the launcher runs
   `installer rollback --home <home>` at once, before run.ps1, so an old
   client never runs beside a new core; applyNow then answers
   "rolled-back". A rollback's own exit 10 is never rolled back again.
3. AV locks (F3, part). The folder rename that finishes payload.extract
   goes through payload.replace_retry: retried on PermissionError after
   0.1, 0.25, 0.5, 1, 2, 3 and 3 s. The runtime and self-test renames are
   row REL-REPLACE-RETRY.

Alternatives: keep the old client running under the new marker (the
version mismatch of F13a); a fixed 10 s sleep before every rename (slows
every update); trusting the local clock (F8 as it was).

Why: research 0066 F3, F8 and F13 (P2, before 0.2.1): each is a way a
good update fails or stalls with no player act that can fix it.

Reverses if: a rollback after a failed relaunch drops a version that
would have started on the next try in practice, the 1 h floor delays an
apply players expect, or the retry hides a lasting lock (then fail fast
and report).

## Amendment 2026-11-29 (REL-APPLY-OWN-PAYLOAD, cut-over record)

Decision: `installer apply-staged` refuses (exit 2, one line naming the
home's own command, no path) when the code runs from a payload that is
neither `<home>/app/<version>` nor `<home>/app/<previous>` of the marker
and the marker would move (a staged file, or a confirm pending). With
nothing staged and no confirm pending it answers as before. The launcher
already runs it from its own payload, so no player path changes.

Why: the 2026-11-29 cut-over ran the checkout's apply-staged against a
0.2.0-rc.0 home. The checkout's switch wrote start_attempts 1 (FIRST_START,
REL-CONFIRM-CLIENT), and the home's own rc.0 launcher, whose MAX_ATTEMPTS
is 2, counted its first start as the second and rolled the switch back at
once ("no health answer after 2 starts"; rc.2 went into
update_skip.json). The start count only means something under the rules
of the versions the home holds (docs/ops/cutover-record-2026-11-29.md).

Alternatives: write start_attempts 0 again (breaks REL-CONFIRM-CLIENT's
count for homes on the new rules); a marker schema bump that names the
count rule (larger change, every reader moves); only fix the hand-off's
command (the trap stays for the next manual apply).

Reverses if: a supported path needs apply-staged from outside the home
(then a marker field naming the count rule), or the guard refuses a
launcher start in practice.

## Amendment 2026-11-29 (decision 0102, operator order)

Decision: the release check reads every 6 h (not 24 h); the hold is 2 h
after published_at (not 24 h), the 1 h staged floor kept; a due staged
version is applied while game_idle is true through the applyNow path,
never while a press or calc is held or "update_click_only" is on, with
the next client start as the fallback; withdrawal, rollback and confirm
unchanged; the wording naming the 6 h check and the idle apply is
acknowledged again before any new request. Full record: decision 0102.

Reverses if: decision 0102 reverses.

## Amendment 2026-11-30 (REL-WITHDRAW-RECHECK, research 0070 F1)

Decision: a pulled release must not apply on a copy that already staged
it. Under the 2 h hold of decision 0102 a staged version is due before
the next regular releases/latest read exists, so the cached answer
switch.withdrawn compares is never younger than the staging. Now, when
the core finds a staged version due (tick_idle_apply), it asks the idle
game to apply it only when a releases/latest answer GitHub gave at or
after the due time still names exactly v<version> (stable;
updates.UpdateClient.confirmation, the state file's "ok_at"). With no
such answer it makes one confirming read (UpdateClient.confirm) on the
release check's daemon thread: the same URL, User-Agent, headers, ETag
and host allow-list as the regular read; only while web data is on and
its wording acknowledged; never while a Retry-After or a rate-limit
reset from GitHub still runs ("wait_until"); at most one per staged
version ("confirm", kept in update_check.json across a core restart, so
a failed read is not repeated; the regular 6 h / 24 h reads may still
confirm later). The read leaves the daily slot (next_at) alone. An
answer naming an older release (or 404, or another version) is PULLED:
the idle game applies nothing, and because the read rewrote the cached
answer after staged_at, the installer's apply-staged at the next client
start drops the staged file through the existing switch.withdrawn
(older stable answer; a 404 or a newer release leaves the installer's
rule as before). With web data off nothing is read and the idle game
applies nothing; the next client start's apply-staged --if-due stays
the fallback, as before. The installer still makes no API read, and
'Update now' (the player's click) is unchanged.

Alternatives: (b) apply only after a regular read newer than staged_at
(delays every apply to the 6 h cadence, against decision 0102's 2 h);
(c) a longer hold (against decision 0102); a read by the installer
(rejected by this decision's original text); also confirming the click
path (the click is the player's own act and skips the hold already).

Why: it keeps decision 0102's 2 h hold and makes the runbook pull reach
a copy that already staged, for one bounded extra request per release.

Reverses if: the operator rules the pull window unneeded, GitHub limits
or bars the extra read, or idle applies are seen to stall because the
confirming read keeps failing (then a bounded retry).

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entries below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: Install checks (REL-UPDATE-CHECKS, F-077, DEP-11)

Install checks (REL-UPDATE-CHECKS, F-077, DEP-11): in an installed copy,
Checks shows an "Installed copy" row with the version, the previous
version and the last update result (its age written in from "at"). It
also shows at most one "Update" row: a fail row with the fix after a
rollback to the running version, which clears after 7 days or when the
next update result replaces it, else a note naming the newest staged
version. A checkout has no row. The report puts these rows first, under
the header fields. Core.diag_facts()["install"] reads the marker
(paths.read_marker), <home>/staged, data/update_skip.json and
logs/reports/last-update.json through jsonfile, never restoring a .bak.
It passes on only checked versions, fixed words and times, never the
free-text reason. It never imports server/al/install, never fetches and
never switches. Reverses if: the installer's report or staged format
changes, report.py gains its own install fields, or the 7-day clear
hides a repeated rollback.

### Moved entry: REL-UPDATE-TRIGGER (F-077, DEP-17)

REL-UPDATE-TRIGGER (F-077, DEP-17): with a newer release in the cached
update answer, web data on, the wording acknowledged, "update_click_only"
off and game_idle true (decision 0029, never a process check), the core
starts the installer's `<python> boot.py server.al.install update --yes
--home <home>` hidden, detached and below-normal (updates.maybe_start from
tick_update), at most once a day per version, never beside a run still
going, never for a version already staged, never in a checkout. The
token-gated POST /api/update-now (Host / Origin / Sec-Fetch-Site checks,
empty JSON body only, answers {started, state} with a fixed word) starts it
at once without the idle gate or click-only (core.update_now).
"update_click_only" is on the settings allow-list. The snapshot 'update'
block adds staged and click_only. The core only starts the process and
downloads nothing; applying stays the client's next start (apply-now filed
as REL-UPDATE-APPLY-NOW). Reverses if: the installer's update command
changes, game_idle misfires as idle in play, or the operator rules the
automatic start unwanted.

### Moved entry: REL-AUTOSTART-SETTINGS (F-073, F-077, DEP-17; decisions 0011

REL-AUTOSTART-SETTINGS (F-073, F-077, DEP-17; decisions 0011, 0065):
Settings > Appearance and tools holds one 'Start with Windows' row
(web/autostart.js). It shows the same recorded choice as the tray. It reads
the client's autostartState once when it is wired, and the click goes
through the preload's argument-free autostartOn or autostartOff. After a
click it reads the record again at 1.5, 4 and 10 s, and if the record never
follows, the box goes back and the row says "Not saved". In a plain browser
the box is disabled and the row reads 'Set this in the AshLight app.' The
About and data update block adds three controls, all in an installed copy
only (the "install" Checks row is present). The first is a line naming a
staged version when that version is not the newest. The second is 'Update
now', shown while a newer or staged version exists and web data is on and
acknowledged. It sends one POST /api/update-now with the token header, a
JSON content type and no body, and the answer word is said in plain words
beside it. The third is the click-only switch, saved as a one-key settings
import ({kind, schema 1, settings: {update_click_only}}). The player's value
holds until the snapshot's click_only agrees. Reverses if: the client gains
a completion signal for the autostart script, the core gets its own
click-only route, or the bounded re-reads prove too slow or too eager in
use.
