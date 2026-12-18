# server/al modules with only structure mentions in tests (2026-12-17)

ROADMAP TEST-GAP-STRUCTURE-ONLY.

Method: each server/al/*.py (top level only) was searched for in tests/*.py
by its path, its import forms and its file name. A module is listed when
every mention is a structure, one-form or import-shape check, or when there
is no mention at all. Line counts are from the day of the survey.

A listed module may still run under tests of its caller. The list says that
no test names it for its own error and edge paths.

## Listed, smallest first

- clock.py (14 lines): only tests/test_clock_one_form.py. Now tests/test_clock.py.
- filehash.py (22): only tests/test_file_sha256_one_form.py. Now tests/test_filehash.py.
- state_trades.py (114): no mention; run through SessionState. Now tests/test_state_trades.py.
- state_idle.py (117): only the mixin-location check in tests/test_live_exit.py. Open.
- state_cards.py (133): no mention; run through SessionState. Open.
- state_views.py (258): no mention; run through SessionState. Open.
- state_chars.py (353): no mention; run through SessionState. Open.

## Not listed

- num.py: named by tests/test_structure.py, and tests/test_jsonfile.py
  tests num.finite on bad values.
- static.py: tests/test_http_security.py tests StaticMap, a missing root included.
