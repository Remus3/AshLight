# 0100 - Skill rotation advice from Path of Building numbers (SKILL-ROTATION)

Date: 2026-11-29. Status: accepted as a design (draft for the packages
TC-ROT-XML, TC-ROT-READ, TC-ROT-MODEL, TC-ROT-SITUATION, PLAY-ROT-VIEW,
TC-ROT-LIVE; each package records its landing here as an amendment).
Research: 0068. Adjudicator ruling 2026-11-29 on points P1 to P5 (all go,
P3 narrowed to memory-only waystone lines). Amends nothing yet; builds on
decisions 0003, 0004, 0022, 0024, 0043, 0075, 0083 and 0092.

## Decision

1. Read route (P1). Per-skill numbers come from composed copies of the
   active build's PoB XML, loaded through the existing bridge commands
   `load_build`, `outputs` and `main_skill`; bridge.lua and its lockdown
   are unchanged. A copy differs from the build only in: `<Build
   mainSocketGroup>` (which skill PoB treats as main), one `<Skill>`
   group's `enabled="false"` (an ablation), and `<Config><Input>` lines
   for `enemyIsBoss`, `enemy<Element>Resist` and the flag-gated
   `conditionEnemy<Element>Exposure` options. Each copy is re-parsed to
   check that nothing else changed (the decision 0089 pattern).
2. Caps. One rotation read is at most 16 loads and 8 s, on its own
   daemon worker, started after a build, level-band or situation change,
   never on the item-check press path. A press cancels the run before its
   next call. A partial result is labelled partial and never cached as
   final. Results are cached in memory per (build XML sha256, situation,
   PoB pin). The 8 s cap is measured on the live bridge (TC-ROT-LIVE)
   before the view lands; the calc idle reaper (TC-CALC-IDLE) is unchanged.
3. Numbers (P2). Every number shown or stored is a raw PoB output:
   TotalDPS, Duration, Cooldown or EffectiveCooldown, CastRate or Speed,
   AreaOfEffectRadiusMetres, ChainMax, ProjectileCount, ManaCost. No
   derived figure is ever shown or stored: no uptime percent, no pack
   damage, no casts-per-second plan and no timer.
4. Setup skills. A setup skill is a skill with a PoB Duration or Cooldown
   output, at most 4 per build, lowest own TotalDPS first. Its value is
   the PoB TotalDPS of the top damage skill with the setup skill's group
   enabled minus disabled (the decision 0024 delta). The composed copy
   ticks only the exposure options that PoB itself flag-gates
   (`ifFlag = "Condition:CanApply<Element>Exposure"`, read from PoB's
   ConfigOptions.lua as text under a pob2_files sha256 pin). Shock, chill
   and every other ungated condition keep the build's own config and are
   never ticked.
5. Order. (a) Keep up: setup skills whose value clears decision 0024's 1
   percent sidegrade band, one line each, "Keep <skill> up: recast every
   <N> s", N the PoB Duration (else Cooldown) shown raw. (b) Boss: the
   highest PoB TotalDPS skill under `enemyIsBoss` Boss, or Pinnacle only
   where the cached world_areas snapshot marks the area as one; never
   guessed. (c) Packs: skills with an Area, Chaining or Projectile tag in
   the cached gem snapshot (decision 0083), ordered by PoB TotalDPS under
   `enemyIsBoss` None, ties by skill name. Sorting and the existing band
   are AshLight's only rules.
6. Situation (P3). From published state only: town or hideout shows no
   rotation; a map or a campaign zone with a guide boss entry (decision
   0043) shows the keep-up line, the pack line and the boss line; other
   zones show keep-up and packs. The player judges a swarm; nothing
   detects one. Waystone mod lines from the last item-check press made
   within 10 minutes before a map entry may set `enemy<Element>Resist`
   inputs through the authored rule table server/al/data/rotation_mods.json
   (src and checked per entry; the value read from the line; an unmapped
   line is ignored; never an invented resist), labelled "from your last
   waystone check". Those lines are kept in memory only, never written to
   a file or exported. The table is separate from the stat-id decisions
   0037 and 0091.
7. Placement (P4). A third holder "Rotation" in Play region I beside the
   item card and Next up, by the decision 0092 item 8 mechanism: it takes
   the region by itself on a zone entry into a map or a guided boss zone,
   an item check under 20 s old holds the swap, no timer, and a new item
   check gives the region back. At most 3 rows of at most 52 characters;
   the fixed tracks and the no-scroll rule of decision 0075 are unchanged.
   Words live in server/al/text/rotation.py (copy sheet
   docs/design/copy/rotation.md). The overlay is unchanged in v1; an
   overlay line waits for an operator ruling (row OVL-ROT-LINE, BLOCKED).
8. ToS. Advice text only. AshLight sends nothing to the game, reads no
   screen or memory outside the hotkey press, and shows no cue timed to
   the player's casts (decision 0003).
9. Calc off: the view shows one sentence that the rotation needs the calc
   component; no unscored order is guessed.

## Alternatives

- A bridge command that loops activeSkillList and calls calcs.perform per
  skill: one call and faster, but it re-implements PoB's environment
  rebuild in our Lua and widens the lockdown and drift-guard surface.
  Rejected.
- An own rotation simulator (casts per second, uptime percentages, pack
  damage): an own calc engine, out under decision 0004.
- Swarm or boss-fight detection from the screen: out under decision 0003.
- Region C: already full with the guide and up to 3 hint rows.
- An overlay card or HUD line: needs decision 0014 / 0075 amendments and
  a moment, while a rotation is a standing instruction; filed BLOCKED.

## Why

PoB already attributes a debuff to its source skill (the exposure flag is
set only while that skill is in the active skill list) and already models
boss defaults and enemy resistances as config inputs, so a rotation can be
built from PoB's own numbers by choosing inputs, with no own math beyond a
sort and the existing band. Composed XML keeps the bridge unchanged.
Region I already swaps holders without a timer.

## Reverses if

PoB's Condition:CanApply flag gating changes; a real build shows the
composed copies disagreeing with the in-PoB view; the 16-load or 8 s cap
breaches R7 on the live bridge; the "recast every" numbers mislead players
in play; the operator wants an overlay line; GGG's tool policy changes; or
a verified Client.txt boss-encounter line appears (then the boss line can
follow the fight, research 0068 Q1).

## Amendment 2026-11-29 (TC-ROT-XML landed)

server/al/theorycraft/rotxml.py compose(xml, main, disable, inputs) makes
item 1's copy by text edits only: `<Build mainSocketGroup>` set or added,
one `<Skill>` of the active skill set (activeSkillSet, else the first set,
else the flat list; model._active_set) set `enabled="false"`, and Input
lines of the active config set (activeConfigSet, else the first ConfigSet,
else the flat Config) replaced in place or appended at its end; a missing
or self-closed Config or ConfigSet is opened. Input names are only
INPUT_NAMES (enemyIsBoss with None / Boss / Pinnacle, enemy<Fire|Cold|
Lightning|Chaos>Resist an int from -200 to 200, conditionEnemy<Fire|Cold|
Lightning>Exposure a bool), written as PoB saves them (string / number /
boolean); which exposures are flag-gated stays the caller's job (item 4).
The copy is re-parsed and compared element by element with the build plus
exactly those edits (whitespace-only text ignored); any mismatch, an
out-of-range group, a doubled or non-empty Input line of the asked name, or
disabling the main group gives None, never a guess. Choices: text edits
over an ElementTree rewrite (keeps every other byte, as decision 0089);
refusing a main-group ablation (PoB would report a disabled main skill,
not a delta). A text-only test checks the pinned PoB ConfigOptions.lua
declares every input and boss value. Reverses if: PoB renames those
inputs, moves config sets or skill sets out of these elements, or a real
export carries a layout the check refuses in normal use.

## Amendment 2026-11-29 (TC-ROT-READ landed)

server/al/theorycraft/rotread.py read() runs items 1 to 4 over a
load_read(xml, keys) seam, the new calcwire make_calc `load_read` (one
load_build, one outputs of RAW_KEYS and one main_skill under the calc's
lock; it marks the calc's build dirty so the next item calc reloads its own
XML; Provider tracks it like raw and fit, so TC-CALC-IDLE sees it). Order of
loads: every main-capable group (enabled, an enabled gem whose skillId does
not start with "Support") as main under enemyIsBoss None, then the same
under the situation's boss value when it has one, then up to 4 setup groups
(a PoB Duration or Cooldown above 0, lowest own TotalDPS first) disabled with
the top packs TotalDPS group as main. Choices: the ablation runs under the
packs inputs and its enabled side is the top group's packs load, so a setup
costs one load and both figures stored ("with", "without") are raw PoB
TotalDPS, no difference stored; every copy ticks the gated exposure options
and the situation's resists; a main skill PoB reports disabled or not found
is left out. Reader keeps one run on the daemon worker "al-rotation-read";
want() starts a run for a key neither cached nor running and cancels a run
of another key; cancel() is the press hook (the run stops before its next
load); a cancelled read is retried on the next want(), a failed or capped
read is kept and not retried until the build, situation or pin changes;
only final reads are cached (8 keys, in memory, key = build XML sha256,
situation, PoB pin). Not wired into the core yet: TC-ROT-SITUATION attaches
want() to the build, level-band and situation changes and cancel() to the
press. Reverses if: a real build needs the ablation under the boss inputs,
setup skills beyond 4 matter in play, or TC-ROT-LIVE breaches the caps.

## Amendment 2026-11-29 (TC-ROT-LIVE measured)

tests/test_tc_rotation_live.py (opt-in AL_ROT_LIVE=1, plus the calc
component and the PoB GUI reference; skips otherwise) runs one read() of
the reference build (pobb.in Nqt6FK5lIc6F, level 90) through the real
calcwire load_read over the session's warm bridge, under the worst
situation (enemyIsBoss Boss, Fire / Cold / Lightning resists 30, every
gated exposure: Fire, Cold, Lightning), and checks the daemon Reader caches
it as final with no load on a repeat. The build has 10 main-capable groups,
3 with packs TotalDPS above 0, and 2 setup groups.

Measured as landed (TC-ROT-READ order): 22 loads for a final read, so the
16-load cap made every boss read of the reference build partial; uncapped
it took 8.73 s (loads 0.26 to 0.63 s, every third about 0.6 s, the bridge's
GC ceiling), and the first capped run stopped on time at 15 loads, 8.87 s.
A capped, partial read is never cached nor retried, so the build would
never get a boss rotation. Fix (this package, TDD in
tests/test_tc_rotread.py): the boss load runs only for a group whose packs
TotalDPS is above 0; a 0-DPS group keeps boss None. Item 5(b) orders the
boss line by TotalDPS, and the live read showed each of the 7 zero-DPS
groups reading 0 under Boss too. Measured after the fix: 15 loads, final,
5.84 / 6.05 / 6.25 / 6.96 s over four runs (0.39 to 0.46 s a load),
inside 16 loads and 8 s with 1.0 to 2.2 s spare; a packs-only read (no boss) is 12 loads,
4.95 s. The caps (16 loads, 8 s) are unchanged.

Alternatives: raise the caps to 24 loads / 12 s (a read keeps the calc busy
twice as long and a press waits up to one load behind it; the boss loads it
pays for answer 0 for a 0-DPS group); drop the boss pass (item 5(b) needs
it); read the boss pass only for the top packs group (a boss can reorder
damage skills: the gains differ per skill, x1.30 to x1.37 on the
reference build). The test carries
the calc mark (tc_live_util.CALC_FILES) but no timing mark: it runs only by
hand on an idle host with the variable set, never in the gated suite, so
the suite_run timing streams are unchanged. Reverses if: a build with more
than about 12 damage groups or 4 setups breaches the caps live (then a
damage-group cap or a larger time cap), a 0-DPS group gains boss TotalDPS
in a real build (a boss-only damage skill), or the per-load time grows past
about 0.5 s on the reference build (then 15 loads no longer fit 8 s).

## Amendment 2026-11-29 (TC-ROT-MODEL landed)

server/al/theorycraft/rotation.py order(read, tags) turns one rotread
read (or a Reader answer) into {state, why, keep, boss, packs, tags}.
Keep up: a setup row clears the band when delta.pct(without, with) is
above delta.SIDEGRADE_PCT (exactly 1 percent does not clear; a without of
0 or a non-number is never guessed); N is the setup skill's own PoB
Duration, else Cooldown, above 0; larger gain first, ties by name; the
gain is used only to decide and sort, never stored. Boss: highest
TotalDPS under the read's boss inputs, ties by name, value Boss or
Pinnacle as the read carried it. Packs: pack_names() of the cached gems
snapshot (released entries whose tags, ids or shown words, hold area /
aoe, chaining / chain / chains or projectile / projectiles; matched by
gemadvice.norm on PoB's main_skill name), skills with a TotalDPS above 0,
by TotalDPS then name; no snapshot gives no pack order and tags False.
pack_index(path) hot reloads the snapshot as gemadvice.index does. Words:
server/al/text/rotation.py rows(model, boss=True): at most 3 rows of 52
characters, keep-up rows then "Pack skills:" then "Boss skill:" (design
review: "Boss:" would clash with the campaign hint's boss element), pack
and boss rows keep their place and keep-up rows fill the rest, a partial
read labelled first, long names clipped with "...", seconds written with
at most 2 decimals and no trailing zeros; the calc-off sentence of item 9.
Choices: the boss row is dropped by the caller's boss=False (the situation
of item 6 is TC-ROT-SITUATION's); a setup skill may also show in the pack
row when tagged (item 5 orders by tag, not by role). Reverses if: real
snapshot tag ids differ from these words, PoB's main_skill names stop
matching gem names, or the 3-row priority hides a keep-up line players
need in play.

## Amendment 2026-11-29 (TC-ROT-SITUATION landed)

server/al/plug/rotation.py (ORDER 125) wires items 2 and 6 into the core.
situation() reads published state only: no zone gives "none"; town,
hideout (state flags or parser.is_town_area / is_hideout_area) gives
"town", no rotation; a Map area id gives "map", boss Boss; a campaign zone
whose guide entry carries a boss (new zoneguide.boss_for, a skipped entry
has none) gives "boss", boss Boss; any other zone "zone", no boss row.
The tick asks the Reader (rotread.want) only when the build object, the
zone or the situation moves, polls a running read without restarting it,
re-asks an off calc every 2 s and retries a press-cancelled read; the
order (rotation.order with the cached gem tags) and its rows
(text/rotation.rows, boss row only with a boss) are published as the
snapshot's "rotation" view {key, kind, show, state, rows, boss, waystone,
note}; GET /api/rotation (token-gated plug route) adds the model and the
resists in use. The item-check press reaches the plug through a new
core.press_hooks list (Core._press_hooks, called after a build-code check
and before the item is scored; a failing hook is logged, never fails the
press): it cancels a read in flight and keeps a waystone press's mod lines
(theorycraft/waystone.mod_lines, at most 24) with the press time, in
memory only. On a map entry made 0 to 600 s after that press the lines
pass the authored table server/al/data/rotation_mods.json (schema 1, src
and checked per rule, `#` a signed whole number read from the line,
`{element}` or `elements`, one rule per line, totals per element, outside
-200 to 200 dropped, a malformed file refused and the last good copy kept
by the hot reload) into enemy<Element>Resist; a hideout trip back into the
same map keeps them, another map drops them; the view's note reads "Enemy
resistances from your last waystone check." (copy sheet rotation.md).

Choices: (a) Pinnacle is never set: no world_areas field marking a
pinnacle area is checked in this tree, so it is not guessed (item 5(b)
"only where the snapshot marks it"); the boss value is Boss. (b) "The last
waystone press" counts, not the last press of any item: a ring checked
between the waystone and the map does not drop it (the ROADMAP row's
wording; the 10 min window still binds). (c) No new read within 30 s of a
press (the TC-CALC-IDLE PRESS_HOLD_S), so a press's PoB stages never wait
behind rotation loads (each load marks the calc's build dirty). (d) A core
press seam (press_hooks) instead of wrapping LastEval: decision 0056 has
no press hook, and one list is the smallest shared-file change. (e) The
three rule wordings ("monsters have #% to {element} resistance", "...to
all elemental resistances", "#% monster elemental resistances") are
AshLight-authored and not yet checked against the cached mods snapshot's
waystone pool (no cache access from the lane); a wording no waystone
carries matches nothing, so the failure mode is no resist, never an
invented one. Reverses if: a checked snapshot field marks pinnacle areas
(then Pinnacle there), the snapshot check shows none of the wordings in
the waystone pool (then reword from the pool), the 30 s hold delays the
rotation players expect after a press, or a plug press hook ever gets the
text outside the one per-press read.

## Amendment 2026-11-29 (PLAY-ROT-VIEW landed)

web/panels/rotation.js and rotation.css draw item 7's holder in Play
region I from the snapshot's "rotation" view only (no route read): a
heading `Rotation`, a situation word (`In a map`, `Boss zone`), the core's
rows (at most 3) and the view's waystone note beside one `Item check`
button. It takes the region by itself when the published zone_entered_at
moves on and the view is a map or boss view with show true and rows; the
entry stays armed until such a view arrives (the plug's tick may publish
one push after the zone line), a town or no-zone view, or an item check.
A map or boss view while the snapshot says in_hideout or in_town never
takes it. An item check under 20 s old (Next up's HOLD_S) holds the swap
until the first push after the hold; a new item check, a view that stops
being a map or boss view, a Next up move made after the take, or the
button gives the region back. The first paint and a hidden page's return
never swap. Each push runs ALProgression.step first (idempotent per
snapshot), so the order of the two push hooks does not matter; taking the
region calls the new ALProgression.give(), which puts Next up back in its
item mode. While it shows, #play-i[data-rot="on"] hides the item card,
the Next up view and its offer button; the box sits inside the region
like Next up's, so the fixed tracks and the no-scroll rule hold
(tests/test_play_rotation.py measures every cockpit and flow size of
tests/test_play_fit.py with 3 rows of 52 wide characters and the note).

Choices: (a) rows at the body size and wrapping, not Next up's one-line
title rows: a 52-character row cut at its end would hide the recast
number (design 0001 rule 6; the design review measured it), and three
wrapped rows still keep the region's slack at every size. (b) No offer
button on the item card for the rotation: decision 0100 item 7 names only
the zone-entry swap; a manual way in waits for a need seen in play. (c)
A Next up move after the take wins (the newer move), as decision 0092's
"a change gives the region" reads. Reverses if: players want to open the
rotation by hand, wrapped rows read badly in play, or the swap misfires on
the plug's one-push lag in a real log.

## Amendment 2026-12-24 (decision 0117 point 9): no overlay line

Item 7 left an overlay rotation line to a later ruling. The ruling is no: the
overlay keeps 2 HUD lines and one card (decision 0075) and the dashboard shows
the rotation. Row OVL-ROT-LINE is closed. Reverses if: the operator asks for
the line.
