# 0110 - CLAUDE.md slim: one short Settled bullet per ruling (CLAUDE-MD-SLIM)

Date: 2026-12-04. Operator order 2026-12-04: "CLAUDE.md has a lot of
do-not-relitigate etc in its file - the .md's and memories need adjudicated
review and optimized." Adjudicator ruling 2026-12-04 (Q1 to Q7 below).

## Decision

- CLAUDE.md's "Settled - do not re-litigate" list is one short bullet per
  ruling: `<topic>: <rule> (decision NNNN[, amended]). Reverses if: <...>`.
  Most bullets are 3 to 5 lines; security entries (calc confinement, shell
  guards, core hello, private files, supply chain) keep their allow-lists,
  "never" clauses and numeric caps. The decision doc and its dated
  amendments hold the full text and win on any difference.
- Before any detail was cut, each entry was checked against its decision
  docs (a per-sentence word-coverage scan, then a stricter single-doc
  scan). 28 entries whose text a doc did not hold were appended verbatim
  to their home doc as `## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision
  0110): settled text moved from CLAUDE.md`, in 24 docs: 0002, 0005, 0014,
  0018, 0022, 0032, 0033, 0038, 0040, 0041, 0042, 0043, 0046, 0050, 0058,
  0063, 0064, 0065, 0068, 0069, 0081, 0082, 0083, 0084. Five entries with
  no topical home moved verbatim into the new record decision 0111.
- Merged (one bullet each): the two 0037 trade-id entries; price book and
  poe.ninja polling (0026, 0072); Electron pin and supply chain (0068);
  DEP-06 into installed-copy runtimes (0063); REL-UPDATE-TRIGGER into
  Updates; the game-data bundling and build-time snapshot entries (0009,
  0013). The Go public, Wave gate, Loop and wave contract and Versioning
  bullets point at the Public-repo hygiene, Gates and Loop sections, which
  keep the operational rule.
- Stale text dropped from the bullets (the docs keep the history): the
  withdrawn 145 s interim suite bound; the HALT-removal-after-six-checks
  clauses and the "six checks by 2026-12-04" reversal (the loop is armed);
  the Updates entry's 24 h read and hold (now 6 h and 2 h, decision 0102);
  REL-UPDATE-TRIGGER's "applying stays the next start" (superseded by
  REL-UPDATE-APPLY-NOW and 0102); Kindler's "until a gems snapshot exists"
  (DATA-GEMS-SNAP landed); doubled Reverses-if clauses (0005, 0061); the
  web data sentence's "daily" (now "the update check").
- The Session workflow line no longer repeats the status-board rule (the AL
  rules header keeps it). .claude/commands/done.md step 1 cuts the restated
  0060 wave-gate policy to one line and a pointer; step 4 asks for the short
  Settled bullet form.
- Memory: the one auto-memory file (status board renders only on the
  operator's ask) duplicated the CLAUDE.md AL rules line; it went to the
  Recycle Bin and the memory index is empty.

Size: CLAUDE.md 2307 lines / 161219 bytes before, 1026 lines / 69677
bytes after; Settled entries 127 before, 122 after.

## Adjudicator rulings (2026-12-04)

- Q1: move the whole verbatim entry as a dated amendment (not only flagged
  sentences, not keep full).
- Q2: homes as proposed (68 Durable core stores and 87 Cut-over migrate
  too go to the new record 0111 with RUN-ZONE-RESET, DOCS-FRESH and
  RUN-FEED-TRUTH; OVL-SMOKE-DAILY to 0002, which covers the overlay smoke).
- Q3: drop the stale texts a) to f); g) say "the update check".
- Q4: adopt the merges; the sections keep the operational rule and the
  Settled bullet points at them with its reversal.
- Q5: security entries up to about 5 lines, others 2 to 4.
- Q6: delete the duplicate memory file to the Recycle Bin; empty the index
  since it was the sole entry.
- Q7: drop the board repeat; done.md step 4 as worded; done.md keeps the
  wave-gate line shortened to one line plus a pointer.

## Alternatives

- Keep CLAUDE.md as is: rejected by the operator order; 161 KB is read at
  every session and agent start.
- Move every entry wholesale into an archive file: loses the per-ruling
  pointer and leaves rulings outside their decision docs.
- Cut entries to bare pointers ("see decision NNNN"): breaks FLEET item 5
  (each entry states what would reverse it) and hides hard limits from
  agents that never open the doc.

## Why

Agents load CLAUDE.md in full; ninety percent of the Settled text was
package detail that its decision doc already held or now holds. One bullet
keeps every ruling, its decision number and its reversal visible.

## Reverses if

Agents miss a rule that only a decision doc holds, the binding tests
(tests/test_audit_batch4.py, tests/test_desktop_client.py,
tests/test_audit_hygiene.py) need fuller entries, a later audit finds a rule
that lived only in a cut bullet, or the operator orders the full text back.
