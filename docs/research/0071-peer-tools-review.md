# 0071 - Peer tools review (peer tool A, peer tool B)

Date: 2026-11-30. Question (operator order, side task): walk two peer Path
of Exile 2 tools page by page and feature by feature, set each feature
against AshLight and its floor, and rank the gaps by player value per
effort. The tools are named here only as "peer tool A" and "peer tool B"
(operator order: no name, owner, repository path or address in any
tracked file). Their real addresses stay in untracked scratch notes under
the AL sidecar.

Verdict: peer tool A is an AI-agent and command-line engine with no
overlay and no live log. Peer tool B is a closed-source, freemium Windows
overlay suite with a companion website. Both lean on reads our floor
forbids. Peer tool A makes unauthenticated trade2 calls, impersonates a
browser on third-party hosts, reads the local Path of Building folder and
writes filters into the game folder. Peer tool B makes trade searches,
can use the player's Path of Exile session, processes screen regions,
offers scroll-click input helpers, edits game filter files, uses
interactive (focusable) overlays and charges for features built on game
data. Eleven ideas fit the floor and are proposed as rows (section 5).
The top three by value per effort are:

1. a "config honesty" check of PoB's DPS;
2. an unmet-requirement note on the item check;
3. a per-slot gap between worn gear and the build plan.

Peer tool B was reached through a narrow decision 0050 addendum
(2026-11-30), with its host kept out of tracked files.

## 1. Method and sources

- Every fetch went through tools/webfetch.py. Peer tool A was read under
  decision 0050's 2026-11-27 addendum: raw repository files ending in .md
  or .txt, and the repository wiki path. Peer tool B was read under its
  2026-11-30 addendum: one exact local extra host, text pages only
  (section 3.1). No WebFetch, no WebSearch, no gh api content read,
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

### 3.1 Reaching it

The operator gave peer tool B's home on 2026-11-30: a project website, not
a code repository. The fetch tool refused the host, so the adjudicator was
asked first. Its ruling, recorded as the decision 0050 addendum of
2026-11-30, allows one exact extra host named only in the gitignored
config/local.json. The dive then read only public text pages through
tools/webfetch.py: https GET, the AshLight User-Agent, no cookie or login,
no query string. The site's robots file disallows named AI training
crawlers and allows every other agent except a sign-in path and a
dashboard path, with a content signal that permits AI input and refuses AI
training [B-ROBOTS]. The dive kept to the general group and never fetched
either disallowed path. The download page redirects to a separate
download host, and the tool refused that hop. No installer or binary was
fetched or run.

Source labels (all accessed 2026-11-30):

- [B-HOME] peer tool B home page: the feature list (37 entries with their
  tiers), the dashboard tile list, the service board summary and the FAQ
  excerpt.
- [B-FAQ] peer tool B FAQ page.
- [B-TERMS] peer tool B terms of use (English part read in full, the
  Polish part checked for the same clauses).
- [B-PRIVACY] peer tool B privacy policy, read for the parts on the
  desktop app, cookies and analytics.
- [B-RULES] peer tool B community rules.
- [B-LICENSES] peer tool B licences and notices page.
- [B-PREMIUM] peer tool B premium tier comparison.
- [B-CHANGELOG] peer tool B changelog (about 50 KB, searched by topic and
  not read line by line).
- [B-ECONOMY] peer tool B public currency price page.
- [B-WEB] peer tool B web tool pages: the app hub, guides, build planner,
  passive tree, atlas tree, atlas masters, community crafts, speedrun
  leaderboard, trial of the sekhemas, expedition, vouchers, streamers and
  service board. These are client-rendered, so the fetch returned only
  their titles, one-line descriptions and navigation (13 pages, each about
  1.5 KB).
- [B-ROBOTS] peer tool B robots file.

Not reached: the tools index (HTTP 404), the download page (its redirect
leaves the allowed host and was refused as ruled), the app's in-app
content and help (behind sign-in or in the desktop app), the Discord
server, and the bodies of the client-rendered web pages. The website
repository named on [B-LICENSES] has no address on the site, so it was not
looked for.

### 3.2 What it is

A closed-source Windows 10 / 11 desktop app with many overlays, plus a
companion website with web planners, guides and a community service board
[B-HOME] [B-FAQ]. It is free to start, and three paid tiers ($3, $5 and $9
a month through Patreon or Patronite) unlock further features [B-PREMIUM].
Access tiers are checked through a Discord sign-in, and the updater binds
access to a device fingerprint [B-FAQ] [B-PRIVACY]. The site's public pages
can carry Google Analytics and a Meta Pixel, each only with the visitor's
consent [B-PRIVACY]. The site states that the app is not affiliated with
or endorsed by GGG [B-HOME].

### 3.3 Licence and terms

- The desktop app is proprietary. Its own terms of use cover it, and paid
  features are tier-gated [B-TERMS] [B-PREMIUM].
- [B-LICENSES] lists its upstream notices:
  - the desktop project's licence file carries an MIT notice and credits
    an MIT-licensed community overlay project;
  - the website repository's licence file is GPL-3.0;
  - the build planner carries the MIT notice of Path of Building Community
    (PoE 2) code and data;
  - an augment artwork package comes from another community tool under
    MIT;
  - the Windows app uses OpenCV and OpenCvSharp (Apache-2.0), plus an
    FFmpeg video plugin (LGPL-2.1 or later).
- The terms have no clause on automated reading of the public site
  [B-TERMS].
- For AshLight: ideas only. No code or text is taken, the app is closed,
  and its website code is GPL-3.0.

### 3.4 ToS posture against AshLight's floor

- Client.txt: read by selected tools, for example the speedrun timer's
  area and act splits and the Discord status [B-PRIVACY] [B-CHANGELOG].
  This matches our floor (decision 0003, after the player's opt-in).
- Clipboard: selected tools use it, and item checks start from a copied
  item [B-PRIVACY] [B-HOME]. [B-CHANGELOG] notes that a hotkey can reopen
  the last imported item "when the clipboard still contains it", which
  reads as a check of the clipboard outside a fresh press. Our floor
  allows a read only on each press of an AshLight key.
- Screen: the app "processes screen regions for overlays" and ships
  OpenCV [B-PRIVACY] [B-LICENSES]. The loot filter editor "scans loot",
  the ritual overlay "detects" rewards, and inventory value runs a "scan"
  [B-HOME] [B-CHANGELOG]. Whether each scan is one per press is not stated
  on the public pages. Under our floor a screen read is allowed only once
  per manual press, and any watcher or continuous capture is FORBIDDEN.
- Input to the game: the app offers scroll-click and stash-tab scroll
  behaviour [B-HOME] [B-PREMIUM]. The stash overlay can track Ctrl+left-click
  transfers, and the keyboard layout overlay shows live keyboard and mouse
  input [B-HOME] [B-CHANGELOG]. Synthesising clicks is FORBIDDEN by our
  floor, and a global input watcher is outside it too (AshLight registers
  only its own hotkeys, decision 0058).
- trade2 and the exchange: the price checker, quick upgrade, exchange
  offers and currency flipping send trade searches to GGG, and the
  changelog speaks of request budgets and pacing [B-PRIVACY]
  [B-CHANGELOG]. FORBIDDEN by our floor (decision 0017).
- Path of Exile session: "If you sign into Path of Exile through the app's
  browser, it can use the Path of Exile session" for connected features
  [B-PRIVACY]. FORBIDDEN by our floor (never require or store a session
  cookie). OAuth character linking also exists on the website
  [B-PRIVACY]; AshLight's OAuth app is dormant (decision 0048).
- Game files: the loot filter editor edits local filter files and reloads
  them, and can reach the player's online filters [B-HOME] [B-CHANGELOG].
  Out by decision 0031 (AshLight never writes a game folder).
- Overlays: several are interactive, not click-through. The whiteboard
  is drawn on with the mouse, the radial wheels take clicks, and notes
  take text [B-HOME] [B-CHANGELOG]. AshLight's overlay must stay
  transparent, click-through and non-focusable (CLAUDE.md floor).
- Revenue: paid tiers gate features built on game data, for example the
  economy overlay and compare item [B-PREMIUM]. Our floor bars any
  commercial revenue from GGG intellectual property.
- Uploads: speedrun checkpoints go to an online leaderboard, and the
  current game area can go to Discord Rich Presence [B-PRIVACY]. AshLight
  uploads nothing (decision 0067).

### 3.5 Feature by feature

Interaction cost is taken from [B-HOME] and [B-CHANGELOG] where stated.
The tier is the one shown on [B-HOME] / [B-PREMIUM].

Overlays (desktop app)

1. Rune rewards overlay (Free): reviews rune rewards during play. Its data
   source is not stated. AshLight: augment data and the what-if stage
   (decisions 0091, 0093). Verdict: out-of-scope until the mechanism is
   known. If it reads the screen continuously, it is forbidden-by-floor.
2. Item info overlay (Free): item details in a compact overlay. AshLight:
   the item info popover (decision 0083) and the overlay card on the item
   press. Verdict: already-have.
3. Selection wheel and class ascendancy picker (Free, default Shift+K):
   radial launchers opened by a hotkey. Verdict: forbidden-by-floor as an
   overlay (it takes focus and clicks). AshLight's companion window is the
   place for menus.
4. Whiteboard overlay (Free): draw over the game. Verdict:
   forbidden-by-floor (the overlay must be click-through and
   non-focusable).
5. In-game notes overlay (Free, Ctrl+Shift+X): own notes and checklists
   on top of the game. AshLight: player notes per zone and character,
   shown on zone entry after the guide rows with no key (decision 0074).
   Verdict: better-here (zone-keyed, zero clicks in play).
6. Keyboard layout overlay (Free): live input view and hotkey editor.
   Verdict: out-of-scope (a global input watcher); AshLight rebinds its own
   keys in the app (decision 0058).
7. Well of Souls overlay (Tier 1): crafting assistance. Verdict:
   out-of-scope (decision 0004 item 1).
8. Price checker (Free; Ctrl+E selects valuable modifiers, history of 10
   checks, seven-day chart): trade search from a copied item [B-HOME]
   [B-CHANGELOG]. Verdict: forbidden-by-floor for the trade search.
   AshLight prices from poe.ninja and offers a trade link (decisions
   0015 to 0017), with price watch history (decision 0036).
9. Stash overlay (Free): stash information, optional Ctrl+click tracking.
   Verdict: out-of-scope (input watching; no stash read is permitted
   without OAuth account:stashes, which decision 0048 does not request).
10. Add item trade link (Free): a direct trade link for an item. AshLight:
    the trade link on the item press (decisions 0017, 0037). Verdict:
    already-have.
11. Custom trade links (Free): save, edit and delete own trade searches.
    AshLight: none. Verdict: adopt-idea, low (row UTIL-SAVED-SEARCHES;
    links open only through the player's click, decision 0041).
12. Economy overlay (Tier 1) and Top 50 early league investment: league
    currency values. AshLight: the price book and movers (decision 0026),
    off in release builds until poe.ninja agrees (decision 0072). Verdict:
    already-have within 0072. The investment list is out-of-scope (advice
    beyond prices).
13. Inventory value overlay (Tier 1): values a stash tab by scanning it.
    Verdict: forbidden-by-floor as a scan. Out-of-scope through OAuth,
    since account:stashes is not requested (decision 0048).
14. poe.ninja heatmap (Tier 2) and currency flipping (Tier 3). Verdict:
    out-of-scope (decision 0072) and forbidden-by-floor (exchange calls).
15. Quick upgrade overlay (Tier 3): trade-aware upgrade search with
    profiles, PoB weights from the equipped item of the imported build, and
    "a better roll of the same unique" [B-CHANGELOG]. Verdict:
    forbidden-by-floor for the trade calls. Already-have: our trade link
    carries build-weighted stat filters (decision 0037). Adopt-idea: a
    same-unique better-roll link, which is only a URL, so it fits the
    floor (row UTIL-UNIQUE-REROLL-LINK).
16. Compare item overlay (Tier 3): copy an item and see how swapping it
    into the loaded build changes stats and requirements; it can insert
    the item into the build [B-HOME] [B-CHANGELOG]. AshLight: the free item
    check with PoB DPS / EHP deltas on one key press (decision 0024).
    Verdict: better-here, except for requirements. A note when the swap
    leaves an attribute requirement unmet is an adopt-idea; peer tool A
    reports the same field (row TC-SWAP-REQS).
17. Instilling and anoint calculator (Free; stash values Tier 1): which
    emotions make which notable. AshLight: none. Verdict: out-of-scope
    until a permitted data source for the recipe table is found (decision
    0009 snapshots; nothing guessed).
18. Loot filter editor (Free; master filter Tier 2, automatic tiers Tier
    3, hourly): scan loot, change tiers, styles and sounds, reload the
    local filter. AshLight: the build snippet with price tiers and the
    merge into the player's filter (decisions 0031 to 0033). Verdict:
    already-have for tiers. Editing and reloading game files is out by
    decision 0031, and the loot scan is forbidden-by-floor if continuous.
    Its exceptional-socket styling matches an idea already on peer tool
    A's list.
19. Ritual loot overlay (Tier 1): detects ritual rewards with icons and
    values. Verdict: forbidden-by-floor as a detector. A per-press screen
    read would be allowed, but it is out-of-scope (cost and OCR upkeep).
20. Crafting simulator (Tier 2) and community crafts (Free browse, Tier 2
    replay). Verdict: out-of-scope (decision 0004 item 1; uploads,
    decision 0067).
21. Regex overlay, regex builder and regex presets: searches for
    waystones, tablets, relics, vendors and campaign items; the builders
    for tablets, waystones and relics are Tier 1 [B-HOME] [B-PREMIUM].
    AshLight: build-aware stash / vendor strings and the waystone risk
    check, free, copied on a click (decision 0030, searchstr.py). Verdict:
    already-have for waystones and vendors; adopt-idea for tablets and
    relics (row UTIL-SEARCHSTR-TABLET, widened); presets folded into
    UTIL-SAVED-SEARCHES.
22. Speedrun timer overlay (Free): campaign, act and area times from
    Client.txt, history, personal best and a world-record reference, with
    an online leaderboard [B-CHANGELOG] [B-PRIVACY]. AshLight: act splits
    and run history, 20 runs, local only (decisions 0020, 0023, 0036).
    Gap: no personal-best delta. Verdict: already-have for splits;
    adopt-idea for a local best-run delta (row RUN-SPLIT-PB); the
    leaderboard upload is out-of-scope (decision 0067).
23. Campaign overlay (Tier 1): routes, area context and progression.
    AshLight: zone guide on HUD line 2, waypoints and quest tracker from
    Client.txt, free and zone-triggered (decisions 0043, 0075). Verdict:
    better-here (free, no click).
24. GGG build planner and PoB import (Free): opens the official planner,
    and imports PoB builds to inspect gear, gems, trees and calculations.
    AshLight: paste, Build card, .build download (decisions 0007, 0014,
    0034). Verdict: already-have.
25. Service board, player card and trust, MT coins, community shop and
    MTX hideout downloads: community and account features [B-HOME]
    [B-RULES]. Verdict: out-of-scope (an account service; AshLight has no
    accounts and uploads nothing).
26. Tips, favourites, customise UI and workspace tabs. AshLight: the key
    hint, card collapse and theme (OVL-KEY-HINT, decisions 0075, 0082).
    Verdict: already-have in part; favourites are out-of-scope.
27. Scroll click and stash-tab scroll (Free). Verdict: forbidden-by-floor
    (input to the game).
28. Discord rich presence with the current area [B-PRIVACY]. Verdict:
    out-of-scope (an upload to a third party, decision 0067).
29. Automatic updates through the updater, tier-bound [B-FAQ]. AshLight:
    verified staged updates with rollback (decision 0065). Verdict:
    already-have; better-here on verification. We never bind to a device
    fingerprint.

Website tools

30. Passive tree planner with allocation order and notable priorities,
    jewels, anoints and weapon sets; it imports PoB codes, .build files and
    tree links, and shares by link [B-WEB] [B-CHANGELOG]. AshLight: the
    Progression view draws the tree read-only from PoB or Kindler
    (decision 0092). Verdict: out-of-scope as a planner (PoB is the
    planner, decision 0004; no own order, decision 0097).
31. Atlas tree planners (atlas, breach, delirium, ritual, expedition,
    abyss, temple, genesis, atlas masters) [B-WEB]. Verdict: out-of-scope
    (UTIL-ATLAS-PROGRESS is listed in research 0031 and waits on live 1.0
    data).
32. Guides with embedded builds, beginner lessons, expedition and
    sekhemas references [B-WEB] [B-CHANGELOG]. AshLight: the zone guide in
    its own words (decision 0043). Verdict: out-of-scope (an authored
    content library).
33. Public currency price page [B-ECONOMY]. AshLight: the price book.
    Verdict: already-have (decision 0072 applies).

### 3.6 Counts

33 entries reviewed (some group several listed features), by main
verdict:

- already-have 10 (items 2, 10, 12, 18, 21, 22, 24, 26, 29, 33);
- better-here 3 (items 5, 16, 23);
- forbidden-by-floor 7 (items 3, 4, 8, 13, 14, 19, 27);
- out-of-scope 12 (items 1, 6, 7, 9, 15, 17, 20, 25, 28, 30, 31, 32);
- adopt-idea 1 (item 11).

Item 15 is counted as out-of-scope for the trade search. Items 15, 16, 21
and 22 also yield adopt-ideas, so peer tool B gives 5 in all. Section 3.4 adds the
floor findings that are not features: screen-region processing, the
Path of Exile session use and paid tiers on game-derived data.

## 4. Ranked gaps across both tools (player value per effort)

1. TC-CONFIG-HONEST (peer tool A). Value high: an inflated PoB config
   skews every DPS number AshLight shows, including the item-check delta
   and Kindler's ranking. Effort medium: rotxml.py already composes copies
   with allow-listed Config edits.
2. TC-SWAP-REQS (both tools). Value medium-high: while levelling, a swap
   that leaves a requirement unmet is a common trap. Effort low: PoB's
   Req* outputs are already read (health.py), and the swap calc already
   runs on the press.
3. TC-WORN-GAP (peer tool A). Value high: it answers "which slot do I
   upgrade first" from what the player actually wears. Effort medium:
   worn gear (decision 0052) and PoB swap deltas (decision 0024) both
   exist.
4. RUN-SPLIT-PB (peer tool B). Value medium for repeat levellers. Effort
   low: the split events and the 20-run history are in place (decisions
   0020, 0036).
5. UTIL-FILTER-CHECK (peer tool A). Value medium: a broken or stale player
   filter costs loot silently. Effort low: the merge route already holds
   the bytes, and base_items is cached.
6. UTIL-UNIQUE-REROLL-LINK (peer tool B). Value medium for traders. Effort
   low: the decision 0037 ids and the link builder exist.
7. TC-SUPPORT-RANK (peer tool A). Value medium-high. Effort medium-high:
   many PoB loads under the R7 budgets (decisions 0024, 0028).
8. UTIL-SEARCHSTR-TABLET (both tools). Value medium for mappers. Effort
   medium: tablet and relic mod wording from the cached snapshot.
9. UTIL-FILTER-CVD (peer tool A). Value low-medium: it helps colour-blind
   players read the snippet's highlights. Effort low.
10. TC-CALC-WHY (peer tool A). Value medium for theorycrafters. Effort
    high: a new bridge read of PoB's breakdown tables.
11. UTIL-SAVED-SEARCHES (peer tool B). Value low. Effort low.

## 5. Proposed rows

Filed 2026-11-30 (PEER-ROWS, integrator): all 11 rows are in ROADMAP.md,
none dropped, as each keeps the ToS floor and the settled list. Open for
the lanes: TC-CONFIG-HONEST, TC-SWAP-REQS, TC-WORN-GAP (Build card only;
Play region I waits on a decision 0092 amendment), RUN-SPLIT-PB,
UTIL-FILTER-CHECK, UTIL-FILTER-CVD, UTIL-SAVED-SEARCHES (build lane) and
UTIL-UNIQUE-REROLL-LINK (data lane). BLOCKED: TC-SUPPORT-RANK (design: its
game_idle run window conflicts with TC-CALC-IDLE's idle stop, and decision
0081's no-optimiser line needs a ruling), TC-CALC-WHY (design: a second
popover kind beside decision 0082 and a new bridge command under 0022) and
UTIL-SEARCHSTR-TABLET (gate: LIVE-SEARCHSTR-FIX, and mods.json is only an
optional snapshot source until a decision 0009 amendment).

The proposals as written follow. Each row keeps
decision 0004 (PoB computes, AshLight never recomputes), the ToS floor and
decision 0002 budgets.

- TC-CONFIG-HONEST (build): with the calc on, load one composed copy of
  the active build with PoB's enemy and self conditions cleared, plus one
  copy per set condition.
  - The copies use rotxml-style allow-listed Config Input edits, are
    re-parsed, and never guess.
  - At most 8 loads, on its own worker, never on the press path.
  - The Build card names the DPS with no conditions and the two
    conditions that add the most.
  - The item check is unchanged until a decision amends 0024.
  - ZERO-CLICK: runs by itself after a build load or spec change and is
    cached per build hash. A press cancels it.
- TC-SWAP-REQS (build): the item-check card adds one line when PoB's
  ReqStr / ReqDex / ReqInt (or a gem requirement) is above the build's
  attribute after the swap. It names the attribute and the shortfall,
  using PoB's own numbers and no own table.
  - ZERO-CLICK: it rides the existing press and its staged calc, with no
    extra key.
- TC-WORN-GAP (build): with worn gear filed (decision 0052) and the calc
  on, put each worn item into the active build's slot through the bridge.
  - A short line, "Biggest gap: <slot>, about N percent DPS / EHP behind
    the plan", shows on the Build card and Play region I, with at most 3
    slots ranked.
  - ZERO-CLICK: recomputed when the worn gear, the build or the level band
    changes, on the calc worker while no press holds it.
- RUN-SPLIT-PB (build): each closed act split shows its delta against the
  same character's fastest completed run of that act in run history
  (decision 0036, local only), else the player's fastest run with any
  character, labelled as such.
  - The line appears on the overlay act card and in the Run tab.
  - Nothing is uploaded and no leaderboard is involved.
  - ZERO-CLICK: computed on the act split event from Client.txt.
- UTIL-FILTER-CHECK (build): the loot filter merge (decision 0033) also
  checks the uploaded bytes. By line number, it lists BaseType names
  missing from the cached base_items snapshot, unknown Class names, and
  lines AshLight's snippet grammar does not recognise.
  - It reports only and never rewrites the player's lines. No path, no
    file, no log.
  - ZERO-CLICK: the report rides the same merge the player already
    starts, with no extra click.
- UTIL-UNIQUE-REROLL-LINK (data): on a unique item press, the trade link
  gains a second link for the same unique with each rolled modifier at
  least the pressed roll.
  - The stat ids come from decision 0037; no trade2 call.
  - It is a URL the player opens in their own browser (decision 0017).
  - ZERO-CLICK: built on the same press; only the open is the player's.
- TC-SUPPORT-RANK (build): for the main skill of the active build, rank
  the supports that KINDLER-SUPPORT-FIT marks as applying, by PoB delta
  when swapped for the build's weakest support.
  - At most delta.MAX_PROBES loads, inside the R7 ceilings.
  - The top 3 show on the Build card.
  - ZERO-CLICK: runs by itself on the calc worker after a build load while
    game_idle is true or the calc is otherwise idle, and is cached per
    build hash.
- UTIL-SEARCHSTR-TABLET (data): extend searchstr.py with precursor tablet
  and relic search strings built from the cached snapshot's mod wording.
  - The strings stay within the in-game box limit (decision 0030) and use
    the same Copy button as the waystone strings.
  - ZERO-CLICK: rebuilt by themselves on build load and snapshot refresh;
    only the paste is the player's.
- UTIL-FILTER-CVD (build): the ashlight.filter snippet's colours become
  one authored palette.
  - A test proves the palette distinguishable under protanopia,
    deuteranopia and tritanopia simulation and at the design system's
    contrast floor.
  - ZERO-CLICK: it is the default palette, so no setting is needed.
- TC-CALC-WHY (build): clicking the DPS or EHP figure on the Build card
  opens one read-only popover with PoB's own breakdown of that stat.
  - The breakdown groups sources as base / increased / more and is read
    through a new bridge.lua command under the current lockdown.
  - ZERO-CLICK: not needed in play. It is computed only on the click and
    cached per build hash.
- UTIL-SAVED-SEARCHES (build): Settings keeps up to 20 player-made search
  strings and trade links in one bounded file under ops/runtime
  (decision 0036 bounds).
  - Strings are copied and links opened only on the player's click
    (decisions 0014, 0041). Links go only to the hosts of
    config/link_hosts.json.
  - The file is not exported unless picked.
  - ZERO-CLICK: nothing runs in play; build-made strings stay first and
    automatic.

## 6. Floor notes for future work

- Peer tool A shows that a build-aware generated trade search finds far
  cheaper upgrades than a broad one [A-ORACLE]. AshLight may only build the
  link (decision 0017), so the lesson is to keep the link's stat filters
  build-weighted (decision 0037), not to fetch listings.
- Browser impersonation of a third-party host is a pattern to keep out
  of AshLight. The truthful User-Agent rule (CLAUDE.md floor) already
  bars it, and decision 0050's fetch path never retries with another
  identity.
