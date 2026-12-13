# 0102 - Automatic release and self-update

Date: 2026-11-29. Source: operator order 2026-11-29 (verbatim: "i dont
wish to do this each time ... release 0.2.0 ;; i would like the app to
self update when github has been updated , akin to how claude console /
main works. when finished next session should continue via orchestrated
headless background lanes, with quiet session. and making sure that all
features are functioning properly"); adjudicator ruling 2026-11-29.
Amends decisions 0073 (release trigger), 0065 (update policy) and the
wording of 0013 (web data). Rows: REL-AUTO-*, REL-UPDATE-HOLD-2H,
REL-UPDATE-CHECK-6H, REL-UPDATE-IDLE-APPLY, REL-OWN-COPY-WEBDATA and the
FEATURE-VERIFY set (FV-*).

## Decision

1. Standing release authorization. The order meets decision 0073's
   reverses-if ("the operator rules that milestones may publish
   themselves"). An interactive session may publish a release without the
   typed phrase, through the one publish path (tools/release.py publish,
   in an `--auto` mode), when every gate holds: stage PASS and the ci_dry
   run green (decision 0099); one whole green suite through the suite
   gate; a clean main equal to origin/main; the operator committer and
   tagger identity; at least one feat or fix commit (decision 0062 types)
   since the last v* tag; a notes file generated mechanically from the
   commit subjects with no STUB mark left (a leftover STUB refuses).
2. Version: a feat commit since the last tag gives a minor bump, fix only
   gives a patch; a breaking change gives a minor bump while below 1.0.
   1.0.0 keeps the typed phrase `release 1.0.0`.
3. Cadence and kill switch: at most one release per local day, none while
   an earlier tag's release run is red or still running. The file
   ops/loop/control/NO_AUTO_RELEASE, the config/local.json key
   "auto_release": false or ops/loop/control/HALT refuses the auto mode.
4. Lanes, loop ticks and inbox responders still never stage-publish or
   tag: rel_publish keeps its headless gate. The loop may only file a
   "release due" row (REL-DUE-<date>, BLOCKED: session) from a tracked
   template on its existing add-only path; a REL-PREP row is no longer
   required for a release.
5. Self-update timing on installed copies: the release check reads
   releases/latest every 6 h (at most 4 anonymous reads a day) instead of
   24 h; the hold is 2 h after published_at instead of 24 h, the 1 h
   staged floor stays inside it; a due staged version is applied while
   game_idle is true (decision 0029) through the existing applyNow path
   (the core writes apply_now.request, the client stops the core, runs
   apply-staged and relaunches), never while a press or calc is held
   (PRESS_HOLD_S) and never while "update_click_only" is on; the next
   client start stays the fallback. Kept: the withdrawn-release check,
   rollback at the third start without a confirm, confirm via
   client.alive. The web-data wording names the 6 h check and the idle
   apply and is acknowledged again before any new request (decision 0013,
   ruling Q-21).
6. The operator's own installed copy: a session sets web_data true and
   writes the web_data_ack for that one home (through its core's POST
   /api/web-data after the hello proof), citing this order as the owner's
   consent for that copy, and reads both back; it acknowledges again
   whenever that copy's snapshot reads ack_needed true. Player copies keep
   web data default OFF. No separate auto-update consent: web_data stays
   the one opt-in and "update_click_only" is the player's off switch.
7. What stays manual: passwords, OAuth grants and physical acts
   (including the GGG registration send); the 1.0.0 phrase; any change to
   release.yml's permission scopes; lifting the kill switch after a bad
   release. Nothing else.
8. Feature verification: the FEATURE-VERIFY lane rows (FV-*) check every
   shipped feature by area on the isolated demo instance (decision 0049)
   plus the area's test files, record PASS / FAIL in
   docs/ops/feature-verify/, and file a fix row per failure.

## Alternatives

- An unattended loop step or lane publishes. Rejected: a public tag and
  an immutable release cannot be taken back; it would lift 0073's
  headless refusal.
- Keep the typed phrase for every release. Rejected: contradicts the
  order.
- Keep the 24 h hold and daily read. Rejected: defeats "self update when
  github has been updated".
- No hold at all, as in the operator's console. Rejected: AshLight has no
  self-test window before the switch; the 2 h hold is the one brake that
  lets a bad release be pulled (marked pre-release, decision 0065
  amendment REL-UPDATE-WITHDRAW).
- A fixed clock window for applying. Rejected: game_idle from the log is
  the only permitted idle signal (decision 0029).
- A second auto-update opt-in. Rejected: no new network surface; one
  opt-in (decision 0013).
- Asking the operator to tick web data in the installed copy. Rejected:
  the order already covers it (FLEET item 1).

## Why

It honours the order while keeping the irreversible act (a public tag)
inside the one marker-checked publish path with mechanical gates and a
kill switch, and it brings a published release onto the operator's copy
within hours, applied only while the game is idle, with the existing
verification, withdrawal and rollback intact.

## Reverses if

A bad release publishes or auto-applies inside the 2 h hold, a stop at
game_idle cuts a press, game_idle misfires while playing, GitHub
rate-limits or its terms bar the 6 h read, the re-acknowledgement proves
too annoying, the operator withdraws the order or says it did not cover
web data's other uses, NO_AUTO_RELEASE is set, or a headless publish
becomes wanted (then a new ruling).

## Amendment 2026-11-30 (REL-WITHDRAW-RECHECK)

The idle apply of item 5 now needs a releases/latest answer read at or
after the due time that still names the staged version; the core makes
at most one confirming read per staged version for it, inside the web
data opt-in. Full record: decision 0065 amendment 2026-11-30.

## Amendment 2026-11-30 (REL-DUE-ROW)

Item 4's row comes from the existing refresh watch source
(tools/watch_sources/refresh.py, kind reldue, template
ops/loop/watch_rows/refresh.json) and replaces its AUTO-17 rule (10 rows
merged and 30 days since the last tag, asking for a REL-PREP row). The
source queues REL-DUE-<YYYYMMDD> (lane review, BLOCKED: session, token
VERSION) when `release.py next-version --to origin/main` names a version,
the newest v* tag (git for-each-ref creatordate) is at least 24 h old or
absent (an unreadable or future time reads as recent), and no REL-DUE- or
REL-PREP- row is open in ROADMAP.md or the row files. It reads at most once
a local day (the source's own day guard) and the kind may queue once a day,
not once per 7 days, because the open row is the gate. Filing stays
tools/watch_file.py's add-only path (rulings Q-12, Q-13): nothing filed
while HALT, at most 3 row files a local day. The row asks a session to run
`release.py auto`; the source never bumps, stages, tags or pushes.
Alternatives: a new source module (rejected: two templates would mint the
same REL-DUE id; the old rule asked for a REL-PREP row that item 4 no
longer requires); keeping the 7-day refile (rejected: a release done
inside the week would hold the next due row for days). Reverses if: the
daily row proves noisy (a closed row refiled each day while the session
declines), next-version changes its output, or REL-PREP rows return as
the release trigger.

## Amendment 2026-12-13 (W50-AL-1, MAIN order N4d50c2 item 1)

Decision: `release.py auto` runs a source-commits step right after
next-version. Fewer than 3 (MIN_SOURCE_COMMITS) source commits since the
stable tag stops the chain the way nothing due does (exit 3, nothing
changed); an unreadable history stops it with exit 1. A source commit is
a non-merge commit (git log --no-merges) touching at least one path under
server/, app/, web/, scripts/, tools/ or config/ (SOURCE_PREFIXES): the
code and data a release ships or builds with. Docs, ROADMAP, row files,
tests and ops/ alone never count, and a lane merge does not count twice.
Alternatives: counting feat / fix subjects (rejected: subjects already
decide whether a bump is due; the report asked for a size floor);
counting every commit (rejected: the loop's paperwork commits would meet
the floor every day); excluding tools/ (rejected: tools/ builds the
release artifact and runs the installer self-test). Reverses if: a
fix that should ship waits on the floor for more than 7 days, the
prefixes miss a shipped folder, or MAIN withdraws W50-AL-1.
