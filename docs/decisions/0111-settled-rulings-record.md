# 0111 - Settled rulings with no decision doc of their own

Date: 2026-12-04. Created by decision 0110 (CLAUDE-MD-SLIM), adjudicator
ruling 2026-12-04 Q2.

## Decision

Five rulings were recorded only as CLAUDE.md "Settled" entries, each from
a landed package with no decision doc: Durable core stores
(RUN-DURABLE-STORES, F-014), RUN-ZONE-RESET, Cut-over migrate (`installer
migrate`), DOCS-FRESH (tools/docs_fresh.py) and RUN-FEED-TRUTH (F-175,
F-178). When CLAUDE.md's Settled list was cut to one short bullet per
ruling (decision 0110), their full text moved here, verbatim, so this file
is now their record. Each section below is the ruling exactly as it stood
in CLAUDE.md on 2026-12-04, its own reversal condition included. CLAUDE.md
keeps one bullet per ruling that names this decision.

## Alternatives

- Fold each into a related decision (0036, 0059, 0020, 0060, 0054): rejected
  by the adjudicator for the store and migrate rulings (whole subsystems
  buried in unrelated docs) and no topical home exists for the other three.
- Keep these entries full in CLAUDE.md: rejected; the Settled list is one
  short bullet per ruling.

## Why

A ruling must live in a decision doc before its CLAUDE.md text is cut, so
no ruling is lost and the bullet can point somewhere.

## Reverses if

A later decision takes over one of these rulings (then that section moves
there with a note here), or decision 0110 reverses (then the full text goes
back to CLAUDE.md).

## Rulings (verbatim from CLAUDE.md, 2026-12-04)

### Durable core stores

Durable core stores: write_private and _write_config go through jsonfile
(config/local.json and consent.json keep one .bak, private like the main
file; the token file keeps none); config and consent reads restore a damaged
file from its .bak, and a config with no good .bak still raises
ConfigUnreadable; a failed run history, map ladder, price watch, zone visits
or session summary save stays in memory and is retried from the core tick by
a per-store jsonfile.Saver (1, 5, 30, then every 60 s); while one is
unsaved, new changes wait in the state; Clear removes the visits .bak even
when its write fails; plug/stores.py shows one Checks row while a store is
unsaved and one note after a restore, for the life of the core, naming the
store and never a path (RUN-DURABLE-STORES, F-014). Reverses if: back-off
delays hide a lasting save failure from players, or the restore note
misfires on files that were not damaged.

### RUN-ZONE-RESET

RUN-ZONE-RESET: SessionState._enter_zone() is the one per-zone reset
(state.ZONE_FIELDS, listed again in tests/test_bus_state.py), called from
the scene, area-generated, area-entered and log_opened arms. Each zone
entry moves a zone generation counter on: a generation line and its scene
line count as one entry, a scene with no generation line before it counts
as its own, and a game start is "no zone". Zone cards (schedule_zone_card
/ zone_cards, at most 4) and slow producers that pass zone_gen publish
only while the generation is unchanged. restore() counts as a zone entry.
_REPLAY_TYPES is unchanged. The card and event text helpers live in
server/al/text/ (common.py, events.py), and state.py re-exports every
moved name as the same object. Reverses if: a per-zone field must survive
a zone entry, the generation-plus-scene pairing misfires on a real log,
or F-103's later steps reshape server/al/text/.

### Cut-over migrate

Cut-over migrate: `installer migrate` (server/al/install/migrate.py)
copies a checkout's player data into <home>/data using one allow-list
table in code: consent, run history, map ladder, price watch, zone
visits, session summaries, hints, verdicts, worn gear, gen_builds,
ui_layout, theorycraft/weights.json and the build/ tree (plain files
only, no links). A never-list removes the token, token.reuse, pid files,
core.alive, stop.request, keepalive, hot reload, .tmp and .bak files even
if the table names them. From local.json only the settingsio ALLOWED keys
(each validated) plus contact and client_log move. web_data never moves
(decisions 0013 and 0036): the home keeps its own value, and a checkout
that had it on is reported as `offered web_data`, with no path. The dev
keys (loop, loop_push, hot_reload, tc_drift_live_unattended) and port
never move. The contact goes only into the home's local.json. The
checkout is only read. A file the home already has is kept unless
--force. A home local.json that still equals the first-run document
counts as fresh. Every target must be inside the data folder, and a home
that is not laid out is refused. The output names files relative to the
data folder and prints no path. Reverses if: a player-data store is added
outside the table, the cut-over must also carry dev keys, or copying
client_log is ruled out.

### DOCS-FRESH

DOCS-FRESH: tools/docs_fresh.py check is a list of small fact functions
(FACTS); each reads a value from tracked files and matches where docs quote
it (Electron pin in app/main.js and decision 0002; VERSION in
app/package.json and the lockfile; the setup.ps1 Python / Node floors,
AL_PORT / PORT_BLOCK and the scripts named in README; the kit version in
CLAUDE.md while quoted and design 0001; the disclaimer word for word in
README; TEST-DOCS-FACTS-UI: the default item-check and show / hide keys
from server/al/hotkeys.py FALLBACKS (never web/ text) where README quotes
them, the decision 0002 budget numbers from tests/test_budgets.py where
README and decision 0002 quote them, every core-read settings key of
config/local.example.json named in README, and the tab labels where
README names a tab); a stale quote fails tests/test_docs_fresh.py naming the file; no
request, no write. Reverses if: a fact's pattern misfires on a legitimate
rewording, or the later fact packages need a different table shape.

### RUN-FEED-TRUTH (F-175, F-178)

RUN-FEED-TRUTH (F-175, F-178): when the dashboard's EventSource closes for
good (readyState 2), the page asks /api/health with its token. A 401 after a
live feed shows 'AshLight restarted. Open it again from the tray.' and the
page stops retrying. A 401 before any live feed shows the wrong-link word.
Any other answer runs connect() again every 3 s. A feed that is only
reconnecting is left to the browser's "retry: 3000". The SSE keep-alive is a
named "alive" event (http.py SSE_ALIVE_EVENT, every 15 s, checked on its
own, not as an elif after the pushes). The overlay marks a live feed with no
frame for 45 s (render_gate FEED_STALE_MS) with the reconnecting word
"offline". That check runs in paint() and the existing schedule() timer,
with no new timer. The dashboard's render() paints nothing while the page is
hidden and paints the newest snapshot once when it shows again. The 1 s
ticker runs only while the page shows and game_idle is not true (web/app.js
pacer). Reverses if: a core restart that keeps its token is misread as a
restart, the 3 s retry loads the core, the 45 s mark misfires in play, or a
hidden page misses a needed update.

Record 2026-12-20, THEME-RETRY (the ruling is unchanged): web/theme.js read
GET /api/theme once and ignored a failure, so a player who chose Light
stayed on dark until a reload. Found by reading the code, not seen in play.
A failed read is now tried again after the same 3 s, at most 20 times (a
minute), and ends at the first answer, a saved choice or a 401; when the
tries run out, the feed's next open starts them again. An unchanged theme
writes nothing to the page. Alternative: read it in connect() with the
panels' first reads (rejected: connect() runs again only when the feed dies,
so one lost answer beside a live feed would still stick). Reverses if: the
page still shows the wrong theme after the feed is back.
