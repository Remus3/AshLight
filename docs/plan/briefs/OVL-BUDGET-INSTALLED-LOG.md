# OVL-BUDGET-INSTALLED-LOG

Source: BUDGET-LOG-B10-B12 (filed 2026-12-19), research 0077.

Since the cut-over of 2026-11-29 play runs on the installed copy, which logs
to its own home (<home>/logs/budget.jsonl), not the checkout's sidecar log.
RUN-OVL-BUDGET-CLOSE therefore waited for in-map rows that never arrive.

## Done

- ROADMAP.md RUN-OVL-BUDGET-CLOSE: ACCEPT and BLOCKED now run the check with
  --file on the installed copy's logs/budget.jsonl and --since 2026-12-01.
- server/al/budgetlog.py: new `check --since YYYY-MM-DD` (rows on or after
  that UTC day; bad day is an argparse error), tested in
  tests/test_budget_log.py.
- The installed home is resolved by the host: the installed copy's AL_HOME /
  install dir (server/al/paths.py install_home), or the home the host's
  gitignored config/local.json names. No machine path is written in a
  tracked file; ACCEPT keeps the <installed home> placeholder.
