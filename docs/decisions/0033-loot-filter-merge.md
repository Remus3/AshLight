# 0033 - Loot filter merge into the player's own filter (UTIL-FILTER-MERGE)

Date: 2026-11-17. Lane AREA-UTIL batch 7. Row UTIL-FILTER-2 (merge part).
Inputs: CLAUDE.md "Game ToS floor", decision 0003 (per-press reads), 0014
(player-click delivery), 0031 (filter download), 0032 (tiers), research
0022 section 3.

## Adjudicator ruling (2026-11-17)

Within the floor. The player explicitly picks the file in the browser; the
browser reads it and sends the bytes; the core never opens a file or learns
a path, which is no more than the clipboard text it already takes per press
(decision 0003): a user-initiated, one-shot read of the player's own data,
not GGG content. Delivery is a download the player places (0031, 0014). No
game file, process, packet or input is touched. Constraints: no watcher,
polling or auto-reload (one merge per pick); 2 MB cap and UTF-8 / no-NUL
checks, refusals in plain words that never echo the content; token, Host
and Origin checks kept; the body, file name and any path are never logged
or stored (memory only, no cache, no temp file); the output name comes from
the posted name, sanitised, plus `-ashlight.filter`; the player's bytes are
otherwise identical (CRLF kept, BOM kept first) after a marked section.

## Decision

- `lootfilter.merge(data, build, base_names, prices)`: bytes in, bytes out.
  It prepends the same Show blocks as `ashlight.filter` (build bases and
  value tiers, `_body_lines`) between `# ===== AshLight section start =====`
  and `# ===== AshLight section end =====`, with a comment saying nothing is
  hidden and how to undo it. A leading UTF-8 BOM stays first; the section
  uses CRLF when the file has CRLF; everything after the end line is the
  player's bytes unchanged. The only part of the player's file read past
  the text checks: an AshLight section from an earlier merge at the very
  start is replaced, so merging again does not stack sections.
- `check_text` refuses (`MergeRefused`, REFUSED_TEXT): empty, over
  MAX_MERGE_BYTES (2 MiB), a NUL byte (UTF-16 reads as "not UTF-8"),
  invalid UTF-8, C0 controls other than tab / LF / CR, and DEL.
- `POST /api/filter-merge?name=<picked name>` (token header, Host / Origin
  as every API call): raw `application/octet-stream` body, 415 otherwise,
  413 on the length alone; 400 with the plain reason; 200 is the merged
  bytes as an attachment named `lootfilter.out_name(name)` (no folders;
  ASCII letters, digits, space . _ ( ) - only; at most 80 characters). The
  request log drops the query string, so the name is not logged.
- Dashboard: a labelled file input under "Loot filter add-on"; picking a
  file is the only act (the browser refuses over 2 MB before sending);
  web/filtermerge.js posts it and saves the answer as a download. The
  answer text shows next to the input and rides on the focused input's
  name (as for the Download button), no new live region (design-reviewer
  pass; texts reworded per its findings).
- AshLight's blocks come first and carry no `Continue`, so they win for
  the items they match and never hide anything; every other item gets the
  player's own rules.

## Alternatives

- Keep the download-only snippet and the Import line (0031): stays as the
  fallback next to the merge.
- Read or write the filter in the game folder by path, or accept a path
  from the player: rejected, game-file access and a path in the core.
- Parse the player's filter to insert blocks in a "better" place or drop
  conflicting rules: rejected, AshLight never rewrites the player's rules.
- `Continue` on AshLight's blocks: rejected, the player's later block would
  override the highlight (and a later Hide would hide it).

## Why

One pick and one save gives the player a combined filter with no Import
line to edit by hand (ZERO-CLICK as far as the floor allows), while the
core stays read-nothing / write-nothing on disk.

## Reverses if

GGG states in writing that filter tools may not read or rewrite user
filters, or that a merged filter counts as game-file modification; the
operator rules otherwise; the core ever needs a file path or a persisted
copy; the game stops loading UTF-8 filters (then revisit the text checks).

## Note 2026-12-02 (UTIL-FILTER-CHECK, research 0071 section 5 gap 5)

Adjudicated by the build lane. A note on this decision rather than a new
one: it adds one report to the merge answer and changes nothing else.
Lanes may not edit CLAUDE.md, so the Settled line (and a dated-amendment
heading, if the integrator wants one) is the integrator's to add.

1. The merge also checks the uploaded bytes in memory
   (server/al/theorycraft/filtercheck.py) and lists, by line number of the
   picked file:
   - BaseType names the cached base_items snapshot does not list (released
     bases only; `==` needs a whole name, any other form a part of one, as
     the game matches);
   - Class names no snapshot class can match (the snapshot's class ids in
     words, "Body Armour", plus their plural, "Body Armours", since the
     game's filter words are plural; "Staff" also as "Staves");
   - lines AshLight's filter grammar does not recognise: a first word that
     is not a block, condition or action keyword of GGG's filter reference
     (research 0025; one fixed table), a condition or action before any
     block, an Import of another shape, and AshLight's own action shapes
     (SetFontSize 1-45, Set*Color 0-255 with optional alpha, PlayEffect and
     MinimapIcon words) out of range.
2. Report only. The merged bytes never depend on the check; no player line
   is changed. No path, no file, no log; the module writes nothing (a test
   scans it).
3. Delivery: the same 200 answer carries one header, X-AL-Filter-Check,
   compact ASCII JSON (at most 12 entries per kind, counts kept, under
   4 KB) with one plain "said" text. web/filtermerge.js appends it to the
   saved line as text, only when it is one printable ASCII line of at most
   1500 characters. ZERO-CLICK: it comes with the merge the player starts.
   Words in server/al/text/filtercheck.py, copy sheet
   docs/design/copy/filtercheck.md.
4. A name is echoed only when it is plain words (letters, digits, space
   ' , -; at most 60 characters), else only its line number shows.
5. No snapshot: the name checks are skipped and the text says the game's
   item list is not on this computer yet; the grammar check still runs.
6. Class words come from one read of the cached base_items file on the
   merge click only (basetypes.load_classes), not a new hot-reload watch:
   no tick cost, nothing kept.

Alternatives: only the words AshLight writes as "the snippet grammar"
(every real filter would flood the report with ItemLevel, AreaLevel and
sound lines; rejected, the row's grammar is read as AshLight's keyword
table plus its own action shapes); a second request for the report (an
extra click or upload; rejected, ZERO-CLICK); comments in the merged file
(the player must open it; rejected); a hot-reload class watch (a stat per
tick for a click-only value; rejected).

Reverses if: GGG documents keywords the table lacks and players see false
"can't read" lines (then extend the table), the plural rule misreads a
real class name in play, the snapshot stops carrying item_class, or the
operator rules the report unwanted.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: Loot filter merge

Loot filter merge: the player picks their own filter in the browser; the
core gets the bytes only (token API, 2 MB, UTF-8 text), prepends
AshLight's Show blocks in a marked section, keeps the rest byte-identical
and returns a download; no path, no file, no log (decision 0033).
Reverses if: GGG forbids tools reading or rewriting user filters, or the
core ever needs a path or a stored copy.
