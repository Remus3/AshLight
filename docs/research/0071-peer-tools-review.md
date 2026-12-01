# 0071 - Peer tools review (peer tool A, peer tool B)

Date: 2026-11-30. Question (operator order, side task): walk two peer Path
of Exile 2 tools page by page and feature by feature, set each feature
against AshLight and its floor, and rank the gaps by player value per
effort. The tools are named here only as "peer tool A" and "peer tool B"
(operator order: no name, owner, repository path or address in any
tracked file). Their real addresses stay in untracked scratch notes under
the AL sidecar.

Verdict: peer tool A is an AI-agent and command-line engine with no
overlay and no live log. Many of its features rest on reads our floor
forbids: unauthenticated trade2 calls, browser impersonation for
third-party hosts, a local Path of Building folder read and a filter write
into the game folder. Seven ideas fit the floor and are proposed as rows
below. The top three are a "config honesty" check of PoB's DPS, a per-slot
gap between worn gear and the build plan, and a check of the player's own
loot filter. Peer tool B could not be reached through the decision 0050
fetch path, so it is not reviewed (section 3).

## 1. Method and sources

- Every fetch went through tools/webfetch.py (decision 0050, addendum
  2026-11-27): raw repository files ending in .md or .txt, and the
  repository wiki path. No WebFetch, no WebSearch, no gh api content read,
  no source-code file, no GGG forum. The allow-list was not widened.
- Nothing was copied. Every sentence below is AshLight's own wording.
  Numbers quoted from the peer's pages are cited as claims of that page and
  were not re-measured.
- AshLight's side was read from this tree on 2026-11-30: CLAUDE.md
  settled entries, docs/decisions/, ROADMAP.md, and the module docstrings
  of server/al/theorycraft/ (health.py, pobout.py, skillsplit.py,
  searchstr.py, waystone.py, lootfilter.py, value.py, potential.py,
  pobconfig.py, rotxml.py).

Source labels used below:

- [A-README] peer tool A README, accessed 2026-11-30.
- [A-README-ZH] peer tool A Chinese README, accessed 2026-11-30 (fetched
  text is non-ASCII; read for structure only, it mirrors [A-README]).
- [A-AGENTS] peer tool A agent engineering guide (AGENTS.md), accessed
  2026-11-30.
- [A-ATTR] peer tool A attribution terms, accessed 2026-11-30.
- [A-CONTRIB] peer tool A contributing guide, accessed 2026-11-30.
- [A-CLA] peer tool A contributor licence agreement, accessed 2026-11-30.
- [A-BENCH] peer tool A benchmark README, accessed 2026-11-30.
- [A-ORACLE] peer tool A fixed-budget upgrade case study, accessed
  2026-11-30.
- [A-ZH-DOCS] peer tool A Chinese setup, agent-setup, playbook, mirror
  and realm guides (5 pages), accessed 2026-11-30 (structure and commands
  only, see [A-README-ZH]).

Not reachable for peer tool A (accessed 2026-11-30): the wiki (redirects
off the wiki path, refused by the allow-list, so most likely no wiki
exists); CHANGELOG, SECURITY, ROADMAP, FEATURES, docs/ARCHITECTURE and
similar (HTTP 404); the agent skill folder and its references (a
dot-segment path, refused by the allow-list, correctly); the LICENSE file
(no .md / .txt suffix, refused; the licence is taken from [A-README],
[A-ATTR] and [A-AGENTS]).

## 2. Peer tool A

### 2.1 What it is

An "agent-native" engine for Path of Exile 2: one typed Python core
exposed two ways, as a JSON command line and as a stdio MCP server with
48 tools in one-to-one parity [A-README] [A-AGENTS]. The intended user is
an AI coding assistant answering a player's question, or a player at a
terminal. It has no overlay, no game-log tail, no hotkey and no dashboard.
A web playground is linked [A-README] (not reviewed: not reachable through
the allow-list). It is pinned to one game patch, ships a bundled SQLite
game-data database built from upstream data, and runs Path of Building
PoE2 headless under LuaJIT through its own JSON-RPC bridge [A-AGENTS].

### 2.2 Licence

GPL-3.0-only, with Section 7 additional terms (an attribution line,
origin marking, no use of the project's name) [A-README] [A-ATTR]
[A-AGENTS]. Contributions need a one-time CLA that lets the owner also
license the code under other terms [A-CONTRIB] [A-CLA]. For AshLight
(Apache-2.0, decision 0047) this means ideas only: no code, schema, file
or text may be taken (CLAUDE.md "Third-party code" rule).

### 2.3 ToS posture against AshLight's floor

- Game memory, DLL injection, packet reads: none claimed [A-README]
  [A-AGENTS]. Same as our floor.
- Input to the game: none claimed; no whisper or purchase automation
  [A-AGENTS]. Same as our floor.
- POESESSID: never read or stored; private imports use GGG OAuth with
  PKCE [A-README]. Same as our floor; our OAuth app is prepared and
  dormant (decision 0048).
- trade2: calls GGG's trade2 search and exchange endpoints
  unauthenticated, paced by a rate limiter [A-README] [A-AGENTS].
  FORBIDDEN by our floor: the app never calls the trade site (decision
  0017, ToU 7i).
- Browser impersonation: retries third-party hosts that answer with a
  Cloudflare challenge using a Chrome-impersonating client (not GGG hosts)
  [A-AGENTS]. FORBIDDEN by our floor (truthful User-Agent on every
  request).
- Local Path of Building folder: reads the player's saved PoB builds
  directly [A-README]. Out by ruling (decision 0078: no PoB folder or
  picked-file read).
- Game folder writes: the filter tools can install a filter into the
  game's filter folder [A-README]. Out by decision 0031 (download only).
- Bundled game data: a patch-stamped SQLite database is committed to the
  repository [A-AGENTS]. Out by decision 0009 (sidecar snapshots only, no
  bundled data).
- Overlay: none.
- Clipboard: item text is passed in as text or a file by the player or
  agent [A-README]; no watcher. Compatible in spirit with decision 0003.

### 2.4 Feature by feature

Each entry: what it does; interaction cost; data source; ToS note;
AshLight equivalent; gap; verdict.

Knowledge pillar

1. Full-text knowledge search over keyword popups, mechanics rules, gems,
   uniques, bases, augments and recipes [A-README]. Cost: one command per
   question. Source: bundled database from upstream data. ToS: fine apart
   from bundling. AshLight: the item info popover over cached snapshots
   (decision 0083, GET /api/iteminfo) and gem detail (DATA-GEMS-SNAP).
   Gap: free-text search across everything; meant for an AI agent.
   Verdict: out-of-scope (AshLight is a player app, not an agent server;
   decision 0004 scope).
2. Mechanics facts that correct first-game rules (block cap, chaos versus
   energy shield, and so on) [A-README] [A-BENCH]. Source: hand-written
   rules file. AshLight: no general mechanics text; zone guide and campaign
   hints only from permitted sources (decisions 0039, 0043). Verdict:
   out-of-scope (no permitted source for an authored rules book;
   decision 0043 "unsure facts left out").
3. Gem inspection (tiers, lineage, spirit) [A-README]. AshLight: gem
   detail popover (decision 0083 amendment 2026-11-28). Verdict:
   already-have.
4. Base inspection with affix tiers at an item level [A-README]. AshLight:
   base facts in the popover; no affix tier list. Verdict: out-of-scope
   (affix pools serve crafting, decision 0004 item 1).
5. Unique and augment inspection [A-README]. AshLight: popover uniques
   (decision 0083); augment data (decision 0091). Verdict: already-have.
6. Ascendancy listing and notables [A-README]. AshLight: Progression view
   draws the ascendancy tree from the GGG export (decision 0092). Verdict:
   already-have.
7. Live ladder share by ascendancy and chase-item demand [A-README].
   Source: poe.ninja build data. AshLight: none. Verdict: out-of-scope
   (decision 0072: release builds make no poe.ninja request).
8. Waystone and tablet stash search strings within the 50-character box,
   build-aware, plus a revive schedule by mod count [A-README] [A-BENCH].
   Cost: one command. AshLight: search strings from the loaded build on a
   Copy click (searchstr.py, decision 0030, 250-character limit since
   0.5.0) and the waystone risk check on the item press (waystone.py).
   Gap: tablet strings; the revive count by mod count. Verdict:
   already-have for waystones and better-here (the risk check runs on the
   existing press, zero extra steps); adopt-idea for tablets (row
   UTIL-SEARCHSTR-TABLET). Note: peer tool A cites a 50-character limit,
   our research says 250 since 0.5.0 (decision 0030 amendment); not
   re-checked here.

Path of Building pillar

9. Load builds from share codes, several build-site URLs, XML or the
   game's .build JSON into named slots [A-README]. AshLight: paste of
   share codes and XML (decision 0007); share-URL fetch deferred (TC-URL);
   .build is export only (decision 0034). Verdict: already-have for codes;
   URL fetch stays deferred by decision 0007.
10. Export a build as a code, XML or .build [A-README]. AshLight: Copy code
    (decision 0014) and the .build download (decision 0034). Verdict:
    already-have.
11. Stats extract (DPS, EHP, resists, max hits, spirit, movement speed)
    [A-README]. AshLight: build health (health.py: resists, attribute needs,
    SpiritUnreserved, weakest element by MaximumHitTaken), skill split
    (skillsplit.py), defence outputs (pobout.py). Verdict: already-have.
12. "Dewater" audit: strips PoB configuration that inflates DPS (for
    example a rage stack or a permanent shock) and reports sustainable
    numbers, the top culprits and the next bottlenecks [A-README]
    [A-BENCH]. Their benchmark question quotes a near doubling from config
    alone on one sample build [A-BENCH]. AshLight: none. The item check
    and Kindler rank against whatever config the pasted build holds
    (decision 0024). The tools to build it exist: rotxml.py already edits
    allow-listed Config Input lines in a composed copy (decision 0100
    amendment 2026-11-29). Gap: real. Verdict: adopt-idea (row
    TC-CONFIG-HONEST). AshLight would not write its own culprit rules:
    every number comes from a PoB load of a composed copy (decision 0004).
13. Compare two saved builds (DPS / EHP, gear, skills, passives, gold
    respec cost) [A-README]. AshLight: one active source (pasted or a
    Kindler tab, decision 0096); no side-by-side. Gap: the most useful
    compare for a player in play is what they wear against the plan, which
    AshLight already knows (worn gear, decision 0052). Verdict: adopt-idea
    in that form (row TC-WORN-GAP). Gold respec cost: no permitted source,
    left out.
14. Hardcore audit (max hits, damage that bypasses energy shield, top
    defensive passives) [A-README] [A-BENCH]. AshLight: weakest element
    warning and resist checks (health.py). Gap: defensive passive ranking.
    Verdict: already-have for max hits; passive ranking out-of-scope
    (decision 0081: no own tree search or optimiser).
15. Non-destructive item swap delta [A-README]. AshLight: the item check
    press, staged PoB DPS / EHP and per-mod stages (decision 0024), on the
    overlay card within one hotkey press. Verdict: better-here (zero
    commands; the press does it).
16. Marginal stat weights plus trade filter JSON [A-README]. AshLight:
    PoB per-mod weights (pobweights.py, decision 0024) and a trade search
    link the player opens (decisions 0017, 0037). Gap: none within the
    floor. Verdict: already-have; the trade query half is forbidden-by-floor
    if it calls trade2 (we only build the ?q= URL).
17. Passive notable, anoint and multi-notable jewel ranking [A-README].
    Verdict: out-of-scope (decision 0081: no tree search or optimiser;
    decision 0097: AshLight never orders nodes itself).
18. Radius-jewel socket ranking [A-README]. Verdict: out-of-scope (same,
    decision 0081).
19. Rune and soul core optimisation with resist balancing [A-README]
    [A-BENCH]. AshLight: the augment what-if stage on the item press
    (decision 0093: best augment for a free socket, PoB-ranked). Gap:
    whole-build socket balancing. Verdict: already-have for the per-item
    case; the whole-build solver is out-of-scope (an optimiser, decision
    0081).
20. Calculation breakdown: base / increased / more sources of one stat,
    grouped by source [A-README]. AshLight: none. Verdict: adopt-idea, low
    rank (row TC-CALC-WHY; PoB's own breakdown read through the bridge,
    never recomputed).
21. Support gem ranking for a skill group by PoB delta, with lineage
    conflicts [A-README] [A-BENCH]. AshLight: KINDLER-SUPPORT-FIT says
    only whether a support applies (PoB effectList / supportList); no
    ranking for the pasted build. Verdict: adopt-idea (row
    TC-SUPPORT-RANK).
22. What-if sandbox (equip, edit mods, quality, allocate nodes, config,
    borrow a slot, roll back) [A-README]. AshLight: the item press and
    augment stage cover the common item case. Verdict: out-of-scope
    (Path of Building itself is the sandbox; decision 0004 says interop,
    not a second PoB).
23. Local PoB folder import [A-README]. Verdict: out by ruling (decision
    0078, no PoB folder read).
24. OAuth character import [A-README]. AshLight: prepared and dormant
    until GGG opens registration (decision 0048). Verdict: already-have
    (dormant).

Economy and trade pillar

25. Currency price normalised to one currency, trend and volume, from two
    community price sites [A-README] [A-AGENTS]. AshLight: poe.ninja price
    book behind web_data (decision 0026), off in release builds until
    poe.ninja says yes (decision 0072). Verdict: already-have (within
    0072); a second price site is out-of-scope without its own decision.
26. Market movers and cross-source spreads [A-README]. AshLight: movers
    from the cached book (decision 0026). Verdict: already-have for movers.
27. Boss entry cost against chase drops; farming strategy ranking
    [A-README]. Verdict: out-of-scope (decision 0083: no drop rates or drop
    lists, no permitted source).
28. Currency arbitrage over exchange order books [A-README] [A-AGENTS].
    Source: trade2 exchange endpoints. Verdict: forbidden-by-floor.
29. Item text parse (normal and advanced copy) [A-README]. AshLight: the
    per-press parser (item.py, decision 0003). Verdict: already-have;
    better-here on cost (one hotkey, no paste).
30. Price check from trade listings with price-fixer warnings [A-README].
    Verdict: forbidden-by-floor (trade2); AshLight prices from poe.ninja
    and offers a trade link (decisions 0015 to 0017).
31. Multi-item triage of a pasted dump into sell / craft / identify /
    vendor [A-README] [A-BENCH]. AshLight: keep-or-vendor per press with no
    build (decision 0057) and the price card. Gap: batch input. Verdict:
    out-of-scope for now (low play value: the game copies one item per
    press, and our floor allows one read per press).
32. Upgrade search: queries trade2 with PoB weights, simulates quality
    and runes, ranks by real gain; multi-slot budget plans [A-README]
    [A-ORACLE]. The case study reports that a generated, build-aware
    search found far cheaper upgrades than a broad search [A-ORACLE].
    Verdict: forbidden-by-floor (trade2 calls). The idea that survives:
    our trade link already carries the build's weighted stat filters
    (decision 0037); nothing new to adopt without calling trade.

Crafting pillar

33. Exact mod-pool odds, Monte Carlo craft plans, craft profit scan
    [A-README] [A-BENCH]. Verdict: out-of-scope (decision 0004 item 1:
    crafting simulation is out of scope).

Build discovery pillar

34. Build index search with intent presets ("sleeper", "zoom mapper"),
    negation and history stepping stones, synced daily from poe.ninja
    build data [A-README] [A-AGENTS]. AshLight: Kindler generates from
    own templates (decision 0081). Verdict: out-of-scope (decision 0072,
    and the source decodes undocumented build endpoints).

Loot filter pillar

35. Filter generator with build priorities and live economy tiers
    [A-README]. AshLight: the ashlight.filter snippet from the loaded build
    (lootfilter.py, decision 0031) with poe.ninja tiers, Show only
    (decision 0032). Verdict: already-have.
36. Restyle of a popular community base filter, with visual presets
    [A-README]. AshLight: merge into the player's own filter (decision
    0033). Verdict: already-have in the merge form; restyling a third-party
    filter is out-of-scope (its licence and upkeep).
37. Filter validator and "doctor" that repairs stale syntax and old base
    names [A-README]. AshLight: the merge keeps the player's bytes and does
    not check them. Gap: real and cheap (the merge already holds the
    bytes; the cached base_items snapshot names the live bases). Verdict:
    adopt-idea for checking and reporting only, never rewriting the
    player's lines (row UTIL-FILTER-CHECK).
38. Colour-vision-deficiency-safe themes and contrast-checked presets
    [A-README] [A-AGENTS]. AshLight: one style set in lootfilter.py, not
    checked for colour-vision deficiency. Verdict: adopt-idea (row
    UTIL-FILTER-CVD).
39. Synthesised sound packs and voice callouts [A-README]. Verdict:
    out-of-scope (sound files would have to go next to the filter in the
    game folder, which decision 0031 keeps the player's act; little value
    over the game's built-in sounds).
40. Install a filter into the game folder [A-README]. Verdict: out by
    decision 0031.

Platform and upkeep

41. Update check every 12 h plus a warning when a new game patch is live
    [A-README]. AshLight: one releases check (decision 0065, every 6 h per
    0102), PoB drift trial (decision 0025), GGG docs watch (decision
    0044). Verdict: already-have.
42. Doctor and uninstall commands [A-README]. AshLight: Checks tool
    (decision 0040) and uninstall.ps1 (decision 0066). Verdict:
    already-have.
43. Chinese realm support and bilingual names [A-README] [A-ZH-DOCS].
    AshLight: English only with the language guard (decision 0040);
    LANG-PACKS listed in research 0032. Verdict: out-of-scope now.
44. Accuracy benchmark: the same model with and without the tool on 22
    fixed questions [A-BENCH]. Verdict: out-of-scope (an agent-tool
    measure; AshLight's correctness lives in its tests).
45. MCP and multi-assistant manifests [A-README] [A-AGENTS]. Verdict:
    out-of-scope (decision 0004 scope: a player companion).

### 2.5 Counts

45 features reviewed, by main verdict: already-have 18 (items 8 and 29
are also better-here on interaction cost), better-here 1 (item 15),
adopt-idea 6 (items 12, 13, 20, 21, 37, 38) plus the tablet half of item
8, so 7 proposed rows; out-of-scope or out by an earlier decision 17;
forbidden-by-floor 3 (items 28, 30, 32, plus the trade2 half of item 16).
Section 2.3 adds two floor findings that are not features: browser
impersonation and unauthenticated trade2 use.

## 3. Peer tool B

Not reachable. The operator gave a name but no address. No host on the
decision 0050 allow-list offers a search: github.com is read only at a
known owner's wiki path, raw.githubusercontent.com only at a known
owner/repository/ref path, and api.github.com only under /repos/<owner>/<repo>
(and this order limited GitHub reads to wiki and raw pages anyway). Twelve
guessed owner and repository spellings were tried on the raw host for a
README on main and master; all answered HTTP 404 (2026-11-30, logged in
the sidecar dive_fetch host log). No guess beyond that set was made, and
the allow-list was not widened. Peer tool B's licence is unknown.
To review it, a session needs its owner/repository (then its README and
wiki go through the same path).

## 4. Ranked gaps (player value per effort)

1. TC-CONFIG-HONEST. Value high: an inflated PoB config skews every DPS
   number AshLight shows, including the item-check delta and Kindler's
   ranking. Effort medium: rotxml.py already composes copies with
   allow-listed Config edits; one extra load per build plus a few
   per-condition loads.
2. TC-WORN-GAP. Value high: answers "which slot do I upgrade first" from
   what the player actually wears. Effort medium: worn gear (decision 0052)
   and PoB swap deltas (decision 0024) both exist.
3. UTIL-FILTER-CHECK. Value medium: a broken or stale player filter costs
   loot silently. Effort low: the merge route already holds the bytes, and
   base_items is cached.
4. TC-SUPPORT-RANK. Value medium-high. Effort medium-high: many PoB loads,
   needs the R7 budgets (decision 0024, 0028).
5. UTIL-FILTER-CVD. Value low-medium (helps colour-blind players read
   the snippet's highlights). Effort low.
6. UTIL-SEARCHSTR-TABLET. Value medium for mappers. Effort medium: tablet
   mod wording from the cached snapshot.
7. TC-CALC-WHY. Value medium for theorycrafters. Effort high: a new bridge
   read of PoB's breakdown tables.

## 5. Proposed rows

Proposals only. ROADMAP.md is not edited by this task. Each row keeps
decision 0004 (PoB computes, AshLight never recomputes), the ToS floor and
decision 0002 budgets.

- TC-CONFIG-HONEST (build) With the calc on, load one composed copy of the
  active build with PoB's enemy and self conditions cleared
  (rotxml-style allow-listed Config Input edits, re-parsed, never a
  guess), plus one copy per set condition (at most 8 loads, own worker,
  never on the press path). The Build card then names the DPS with no
  conditions and the two conditions that add the most. The item check is
  unchanged until a decision amends 0024. ZERO-CLICK: runs by itself after
  a build load or spec change, cached per build hash. A press cancels it.
- TC-WORN-GAP (build) With worn gear filed (decision 0052) and the calc
  on, put each worn item into the active build's slot through the bridge.
  A short "Biggest gap: <slot>, about N percent DPS / EHP behind the plan"
  line then shows on the Build card and Play region I, with at most 3
  slots ranked. ZERO-CLICK: recomputed when the worn gear, the build or
  the level band changes, on the calc worker while no press holds it.
- UTIL-FILTER-CHECK (build) The loot filter merge (decision 0033) also
  checks the uploaded bytes and lists, by line number, BaseType names
  missing from the cached base_items snapshot, unknown Class names and
  lines AshLight's snippet grammar does not recognise. It only reports and
  never rewrites the player's lines. No path, no file, no log. ZERO-CLICK:
  the report rides the same merge the player already starts, with no extra
  click.
- TC-SUPPORT-RANK (build) For the main skill of the active build, rank
  the supports that KINDLER-SUPPORT-FIT marks as applying, by PoB delta
  when swapped for the build's weakest support. At most delta.MAX_PROBES
  loads and inside the R7 ceilings. Shows the top 3 on the Build card.
  ZERO-CLICK: runs by itself on the calc worker after a build load while
  game_idle is true, or when the calc is otherwise idle. Results are
  cached per build hash.
- UTIL-FILTER-CVD (build) The ashlight.filter snippet's colours become one
  authored palette that a test proves distinguishable under protanopia,
  deuteranopia and tritanopia simulation and at the design system's
  contrast floor. ZERO-CLICK: it is the default palette, so no setting is
  needed.
- UTIL-SEARCHSTR-TABLET (data) Extend searchstr.py with precursor tablet
  search strings built from the cached snapshot's tablet mod wording,
  within the in-game box limit (decision 0030), using the same Copy button
  as the waystone strings. ZERO-CLICK: the strings are rebuilt by
  themselves on build load and snapshot refresh, and only the paste is the
  player's.
- TC-CALC-WHY (build) Clicking the DPS or EHP figure on the Build card
  opens one read-only popover with PoB's own breakdown of that stat
  (sources grouped as base / increased / more), read through a new
  bridge.lua command under the current lockdown. ZERO-CLICK: not needed in
  play. The breakdown is computed only on the click and cached per build
  hash.

## 6. Floor notes for future work

- Peer tool A shows that a build-aware generated trade search finds far
  cheaper upgrades than a broad one [A-ORACLE]. AshLight may only build the
  link (decision 0017), so the lesson is to keep the link's stat filters
  build-weighted (decision 0037), not to fetch listings.
- Browser impersonation of a third-party host is a pattern to keep out
  of AshLight. The truthful User-Agent rule (CLAUDE.md floor) already
  bars it, and decision 0050's fetch path never retries with another
  identity.
