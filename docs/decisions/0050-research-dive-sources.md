# 0050 - Research dive sources: no free web tools, one host allow-list

Date: 2026-11-18. Source: package AUTO-04 (DIVE-FLOOR), finding F-171
(docs/plan/02-findings.md, floor audit 2026-11-18); ruling Q-07 and
operator decision A-01 (decision 0078, docs/plan/09); the CLAUDE.md Game
ToS floor (GGG endpoints only if they are in the API Reference or Data
Exports); decisions 0013, 0017 and 0044. No web read was made for this
record.

## Decision

1. No agent or tool reads GGG's forum. The idle deep-dive prompt
   (tools/loop_prompts.py deep_dive_prompt) and step 1 of the 1.0 launch
   runbook name only three sources: text the operator pasted, public
   non-GGG repositories through the documented GitHub API, and GGG's API
   Reference and Data Exports pages. The 1.0 patch notes come from
   operator-pasted text only. Research 0029 carries a dated amendment.
2. A dive is spawned without free web tools: tools/loop_base.py
   DEEP_EXTRA grants no WebFetch and no WebSearch, only the gate tools
   (al_lane.GATE_TOOLS, unchanged) plus `Bash(python tools/webfetch.py:*)`.
   The kit spawns with `--setting-sources project`; the project settings
   allow neither web tool, so a headless dive cannot use them.
3. tools/webfetch.py is the dive's one web path, a CLI over
   server/al/webfetch.py (check_url, is_trade_url, user_agent, the
   transport). One function, `allowed(url)`, is the allow-list:
   - GGG hosts (pathofexile.com, pathofexile2.com, grindinggear.com,
     poecdn.com and their subdomains): only
     https://www.pathofexile.com/developer/docs/reference and
     /developer/docs/data, no query, no encoded or dot segments.
     The forum, the trade site and every other GGG path are refused.
     GGG's other developer-docs pages (index, authorization, changelog,
     game) sit behind the constant A01_OTHER_DOCS_PAGES, False until the
     operator answers A-01.
   - https://api.github.com/repos/<owner>/<repo>... for public non-GGG
     repositories; GGG-named owners are refused.
   - poe2db and every wiki host (wiki, fandom) are refused by name, every
     other host by the list.
4. Every request obeys the web-data opt-in (config/local.json `web_data`
   strictly true, read at call time, as webfetch.require_opt_in): while it
   is off nothing is sent and the dive works from sources in the repo.
   Each request carries the truthful AshLight User-Agent (plus the
   configured contact), never a cookie; each redirect hop is re-checked
   against `allowed`, so a redirect cannot leave the two pages; a 429 or
   503 Retry-After (at least one hour) is kept per host and obeyed.
5. Every hop, fetched or refused, appends one ASCII line (time, host,
   path, status or refusal, User-Agent) to dive_fetch/hosts.log in the AL
   sidecar Logs.

## Alternatives

- Keep WebFetch / WebSearch and rely on the prompt. Rejected: a reminder
  is not enforcement (zero-click rule: the floor is enforced in code and
  in the spawn arguments).
- Add `--disallowedTools WebFetch,WebSearch` to the spawn. Not taken: the
  package's accept line requires the spawn arguments to hold neither
  name, and the project-only setting source already leaves both
  unpermitted in a headless run.
- Allow the developer-docs changelog (ruling Q-07 named it). Rejected
  under the stricter reading (floor audit, A-01 default no); one constant
  turns the other docs pages on if the operator allows them.
- Allow poe.ninja or github.com web pages. Rejected: the package names
  only the three sources above; poe.ninja stays the app's own opt-in
  data source (decision 0026), not a dive source.
- Enforce robots.txt in the tool. Not taken: it would add a request to
  /robots.txt, a GGG path outside the two pages; the two pages and the
  documented GitHub API are fetched one GET at a time.

## Why

- The floor allows GGG endpoints only in the API Reference or Data
  Exports; Q-07 reads that clause as binding every GGG host read, and the
  stricter reading wins.
- One allow-list function in code is testable (tests/test_dive_fetch.py)
  and cannot be talked around by a prompt.
- The host log makes every dive read auditable after the fact.

## Reverses if

The operator amends the floor, answers A-01 (then only the constant
changes), or GGG documents the forum as a permitted source.

## Addendum 2026-11-27 (adjudicator ruling): GitHub wikis and raw docs

Decision: tools/webfetch.py adds two hosts to HOSTS, GITHUB_WEB
(github.com) and GITHUB_RAW (raw.githubusercontent.com), and allowed()
narrows each to read-only GET pages with no query string:
- github.com: only `/<owner>/<repo>/wiki` and `/<owner>/<repo>/wiki/<page>`
  (3 or 4 path segments, the third exactly `wiki`); every other github.com
  path is refused with "only repository wiki pages are read".
- raw.githubusercontent.com: `/<owner>/<repo>/<ref>/<path...>`, at least 4
  segments, the file ending in `.md` or `.txt`.
- Both refuse GGG_GITHUB_OWNERS and keep the encoded and dot segment
  checks; poe2db and every wiki host (poe2wiki.net, poewiki.net, fandom)
  stay refused by name. Tests: tests/test_dive_fetch.py.

Alternatives: keep the API-only rule (rejected: public tool wikis and
plain READMEs are where community build tools document formats, and the
API's contents route returns base64 JSON a dive cannot read well); allow
all of github.com (rejected: issues, code search and release assets are
not docs, and the trade-site and GGG-owner rules are easier to keep with a
narrow shape); allow any raw file type (rejected: scripts and images are
not research text).

Why: the two shapes are read-only text pages of public non-GGG
repositories, the same sources the API route already reads, so the floor
(no GGG path outside the two docs pages, no forum, no wiki hosts) is
unchanged.

Reverses if: GitHub asks tools not to read wiki or raw pages
automatically, a dive is seen reading a non-docs file through the raw
host, or the operator limits dives to the API again.

## Addendum 2026-11-30 (adjudicator ruling, operator order): one local extra dive host

Decision: tools/webfetch.py reads one optional key, "dive_extra_hosts",
from the gitignored config/local.json at call time (extra_hosts()); it is
never read from a tracked file and the host is never named in one. The key
is a list of at most 1 entry, set only by an interactive session for one
research record (research 0071, a peer Path of Exile 2 tool review) and
removed when that record is accepted. An entry is an exact lower-case
hostname: no subdomain, wildcard, IP literal or port; https only. A value
is dropped, with a note on stderr, when it is or ends with a GGG domain,
contains a REFUSED_WORDS word, is a GitHub host, or is already on HOSTS;
two entries drop the whole list. For that host allowed(url, extra) keeps
every other rule: GET only, the web_data opt-in, the AshLight User-Agent
and configured contact, no cookie, no login, no user info, no encoded or
dot path segments, Retry-After kept and obeyed per host, each redirect hop
re-checked (an off-host hop is refused), the 2 MB cap and a log line per
hop in dive_fetch/hosts.log. A query is refused except one integer "page"
parameter; a fragment is refused. Only text/html and text/plain responses
are read; executables, archives and other binaries are refused by path
extension before the request and by Content-Type after it. The key is
ignored under AL_CI=1 and in any lane or headless spawn (the kit's spawn
environment, FLEET_SUBAGENT_FIRST=off); only an interactive dive uses it,
and the loop's own callers of allowed() never pass an extra host.
tests/test_dive_fetch.py proves: no key means no change; each dropped
value is refused; a second entry is refused; a subdomain is refused; an
off-host redirect is refused; a non-pagination query is refused; binaries
are refused; the key is ignored under CI and lanes; and
config/local.example.json holds no value for the key. The research record
calls the tool "peer tool B".

Alternatives: refuse (rejected: the operator ordered the review and no
floor item is touched); hard-code the host (rejected: the operator's
no-naming rule and public-repo hygiene); an unbounded extra-hosts list
(rejected: it would erase the single allow-list of this decision); pasted
text only (kept as the fallback).

Why: reading a public third-party page touches no GGG endpoint, no game
process or file and no input to the game, so the Game ToS floor is
unchanged; the allow-list stays one function in code, the extra host can
only add one narrow shape and never loosens an existing rule, and the local
key is bounded in count, shape and lifetime.

First use (2026-11-30): the host's robots file disallows named AI training
crawlers and allows every other agent except two sign-in and dashboard
paths, with a content signal that permits AI input and refuses AI
training. The dive read only public pages under the general group, as AI
input for research, never the disallowed paths, and its download page
redirect to another host was refused by the rule above.

Reverses if: the operator withdraws the order, research 0071 is accepted
(the key is removed), the site's terms or robots ask automated readers to
stay away, the host serves login-gated or GGG-derived paid content or
executables through the read path, a dive reads past the stated bounds, or
a second host is wanted (a new ruling).

Amendment 2026-12-17 (adjudicator ruling, DIVE-HOST-KEY): research 0071 is
accepted as complete (10 of 11 filed rows done; UTIL-SEARCHSTR-TABLET stays
BLOCKED on LIVE-SEARCHSTR-FIX and a 0009 amendment and needs no extra host).
The dive_extra_hosts key was removed from config/local.json and read back
absent. Reverses if: the operator rejects 0071, or a new dive row names the
host (then a new addendum).

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: DIVE-ON-DEMAND (AUTO-13, F-171)

DIVE-ON-DEMAND (AUTO-13, F-171): a watcher source asks for a research
dive by writing ops/runtime/watch/dive_request.json through
upstream_watch.request_dive. The tick step tools/loop_steps/dive_request.py
checks every URL with tools/webfetch.py allowed(). A request that is
malformed or has a refused URL is dropped, never retried. A request waits
while a DD-<date> record or a deep-dive research file of today exists (one
dive a day, shared with the idle dive), and while the runs budget is
unreadable or at or over 60 percent of its cap. Otherwise it is dispatched
as a deep-dive DD-<date> even when rows are open: the spawn uses
DEEP_EXTRA (no WebFetch or WebSearch), and the request file is removed
once the record reads dispatched. The idle dive is skipped while the
newest dive, idle or requested, is under 7 days old, whatever it
proposed. Reverses if: requested dives crowd out row work, the 60 percent
share proves wrong in practice, or a source needs more than one dive a
day.

## Amendment 2026-12-22: LANE-SEED-WEBDATA is not a duplicate

Finding (deep-dive 20261222, refute round 1): row LANE-SEED-WEBDATA
"duplicates existing 'Dependabot config file.': drop it".

Decision. The row stays, with its wording changed. The match is a false
positive: GP-08 'Dependabot config file.' added .github/dependabot.yml,
while the new row is about which local settings a lane worktree reads.
tools/loop_roadmap.py is_duplicate() scores shared title words over the
shorter title, and the row held 'config' and 'file' of GP-08's three, 0.67
against a 0.6 threshold. The check reads titles only, so both words are
gone from the row's title; its ACCEPT still names config/local.json. The
work and the row id are unchanged, and is_duplicate() is not touched.

Alternatives. Drop the row (rejected: a lane could keep sending requests
after the operator turned web data off, which decision 0013 forbids).
Keep the wording and rely on this record (rejected: the check does not read
decisions). Change is_duplicate() in this pass (rejected: a dive pass files
rows and writes no code, and the threshold also guards the dive).

Why. Neither row's work does the other's.

Reverses if: the lane seeding stops copying the local settings, or GP-08's
work comes to cover lane worktrees.

## Amendment 2026-12-24 (decision 0117)

- A requested dive waits at 85 percent of the runs cap (was 60). Reverses if:
  row or order work is refused at the cap.
- pob.codes: an interactive session may read robots.txt and then the terms
  page, once, through tools/webfetch.py. It uses the one local extra-host
  slot, one host at a time (pob.codes, then api.pob.codes for its robots file
  only), and clears the slot afterwards. If either text forbids the use, row
  TC-URL-POBCODES closes as rejected. If there are no terms, the record says
  so and does not call it permission. Reverses if: the site objects.
- Peer tool B's host is not read again; its robots file names ClaudeBot. The
  findings already made stay. Reverses if: its robots file or terms permit
  it, or the operator rules so.
