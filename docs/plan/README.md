# AshLight plan (ultraplan, 2026-11-17)

The operator ordered (2026-11-17) a deep review of AshLight and one
complete, sequenced plan, which sessions then ran in waves. This
directory holds the plan. The research it rests on lives in
`docs/research/`.

## State: complete (2026-11-18)

Every file listed below is at HEAD with `Status: verified` (research
notes) or `Status: final` (plan sections), read back 2026-11-18. Nothing
here is redone. The plan of record is `docs/plan/packages.json`, checked
by `python tools/plan_check.py check` (396 packages, 39 waves; decision
0077); `07-execution-plan.md` is its readable form, `08-orchestration.md`
says how a session runs a wave, `09-operator-acts.md` names what only the
operator can do. The rulings behind the plan are ledgered in decision 0078.

To change the plan: patch `packages.json` (07, How the two files are
kept), keep 07 in step, then run `python tools/plan_check.py check` and
`python -m pytest -q tests/test_plan_check.py`.

## Where the plan stands (2026-12-24)

Waves 0 to 66 are done and no next wave is planned. Wave 99 holds the
parked packages. New work is rows in ROADMAP.md, taken by the loop or a
session; a wave is planned only when a group of session rows needs one.
`08-orchestration.md` says how to run it.

## Work list - research notes

- [x] docs/research/0035-data-sources-ggg-api.md - B1 GGG OAuth character API, API Reference, Data Exports, developer docs
- [x] docs/research/0036-data-sources-poe-ninja.md - B1 poe.ninja PoE2 contract
- [x] docs/research/0037-data-sources-pob-repoe-tree.md - B1 PoB-PoE2 releases, repoe-fork, GGG passive tree export
- [x] docs/research/0038-features-review.md - B2 features: gaps vs player value, cut or merge
- [x] docs/research/0039-utilities-review.md - B3 utilities: gaps vs player value, cut or merge
- [x] docs/research/0040-visual-design-review.md - B4 visual design
- [x] docs/research/0041-typography-review.md - B5 typography
- [x] docs/research/0042-usability-review.md - B6 usability
- [x] docs/research/0043-glanceability-zero-click-audit.md - B7 glanceability and every remaining click or paste
- [x] docs/research/0044-accessibility-review.md - B8 accessibility
- [x] docs/research/0045-security-local-surface.md - B9 token, CSP, Host / Origin, local API surface
- [x] docs/research/0046-security-electron-supply-chain.md - B9 Electron hardening and supply chain
- [x] docs/research/0047-file-structure-review.md - B10 file structure
- [x] docs/research/0048-performance-budgets-review.md - B11 speed, RAM, FPS budgets
- [x] docs/research/0049-test-suite-speed.md - B12 test suite speed
- [x] docs/research/0050-reliability-review.md - B13 reliability
- [x] docs/research/0051-observability-review.md - B14 observability
- [x] docs/research/0052-deployment-reference-pattern.md - B15 / F reference install, build, release, update, uninstall pattern
- [x] docs/research/0053-packaging-release-options.md - B15 / F packaging and release options
- [x] docs/research/0054-competitive-poe-tools.md - B16 competitive review: PoE trade and overlay tools
- [x] docs/research/0055-competitive-companions-overlays.md - B16 competitive review: other games' companions and overlays
- [x] docs/research/0056-third-party-repo-review.md - C a reviewed third-party repo set
- [x] docs/research/0057-go-public-readiness.md - E go-public readiness
- [x] docs/research/0058-automation-watchers.md - G no-reminder automation and upstream watchers

## Work list - plan sections

- [x] docs/plan/01-open-items.md - D every open item with its unblock condition
- [x] docs/plan/02-findings.md - one consolidated ranked findings list (machine-readable source: docs/plan/findings.json)
- [x] docs/plan/03-target-design.md - target design: Play tab, tab set, overlay, type scale, colour tokens
- [x] docs/plan/04-go-public.md - E go-public plan
- [x] docs/plan/05-deployment.md - F deployment plan
- [x] docs/plan/06-automation.md - G automation plan
- [x] docs/plan/07-execution-plan.md and docs/plan/packages.json - waves and work packages
- [x] docs/plan/08-orchestration.md - orchestration script outline for the executing sessions
- [x] docs/plan/09-operator-acts.md - the one batched operator ask

## Then - landed 2026-11-18

- [x] decisions for the settled calls: 0046 (go public), 0077 (execution
  model), 0078 (rulings ledger); numbers 0047 to 0076 went to the
  packages that wrote them (07, Reserved decision numbers);
- [x] ROADMAP rows for every package (`python tools/plan_check.py rows`;
  read back: every package id is in ROADMAP.md exactly once);
- [x] the CLAUDE.md public-repo section (decision 0046);
- [x] the pre-push flip: `.githooks/pre-push` is the guarded push (only
  `main` and `v*` release tags, `tools/push_guard.py`, the identity check
  and the leak sweep over every pushed object; no override);
- [x] `AL-NEXT-SESSION.txt` rewritten so a plain "continue" starts wave 1.

What is still open of the landing itself is carried in
`AL-NEXT-SESSION.txt` (its `DEFERRED:` lines), never here.

## Loop

HALT was removed on 2026-11-19 by AUTO-21 after the six checks; pause
again with ops/loop/control/HALT. Since then the loop
takes the rows `packages.json` marks `owner: loop` and the other rows 08
section 8 lists, never a row tagged BLOCKED.
