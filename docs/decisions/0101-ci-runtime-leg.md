# 0101 - CI runtime leg under the pinned embeddable CPython (REL-CI-RUNTIME-LEG)

Date: 2026-11-29. Row: REL-CI-RUNTIME-LEG (research 0066 G1; adjudicator
ruling 2026-11-29: ALLOW). Touches `.github/workflows/ci.yml`,
`tools/ci_runtime_leg.py`, `tests/test_workflows.py` and
`tests/test_ci_runtime_leg.py`.

## Context

Installed copies run the embeddable CPython pinned in
`config/runtime_pins.json` (3.14); CI's required `test` job and the checkout
run 3.11, and `test-newest` runs a full 3.14 from setup-python, not the
embeddable build with its `._pth` and trimmed standard library. Only the
install self-test touched the real runtime.

## Decision

1. ci.yml gains one job, `test-runtime` (windows-2025, AL_CI=1, the
   workflow's `contents: read` token and no job-level permissions, no
   secret, checkout with `persist-credentials: false`, every action pinned
   by full SHA with the same pins as the `test` job).
2. Its one runtime fetch is `tools/ci_runtime_leg.py fetch`, run under the
   job's setup-python 3.11: it loads the pin through
   `pinfetch.load_runtime_pin`, refuses a url off `www.python.org`
   (`FETCH_HOSTS`), and fetches through `pinfetch.ensure_runtime` with an
   `http_stream` limited to that one host on every redirect hop, the
   AshLight User-Agent and no cookie; size and SHA-256 are checked before
   the zip is opened, and a mismatch leaves nothing in the target.
3. pytest and its pure-Python dependencies come from the existing
   hash-pinned `requirements-dev.txt` (`pip install --require-hashes
   --no-deps --target`), the same packages and hashes the `test` job
   installs; they are py3-none-any wheels, so the folder serves 3.14.
4. CI-only plumbing: the tool appends the repo root and that folder to the
   runtime's `._pth` (no `import site`), so the embed finds pytest and
   `-m server.al...` children. An installed copy keeps the publisher's
   `._pth` (decision 0063 unchanged).
5. `ci_runtime_leg.py run`, started with the embed's `python.exe`, refuses
   unless the interpreter is the pinned version and has a `._pth` beside
   it, then runs `pytest -q -m "not calc"` over test_select's ungated files
   of the whole tree: every test file that is not timing-marked, not in
   `ALWAYS_GATED` and not calc-only (the selector's per-diff list would be
   empty or arbitrary on a CI push, so the whole-tree ungated set is the
   stable reading of "the ungated subset").
6. The job carries `continue-on-error: true`, like `test-newest`, and is not
   a required check: a first red under 3.14 must not reset decision 0080's
   gate 12 count of green ci runs. ACCEPT's "one green CI run" is read from
   the job's own conclusion.

## Alternatives

- A. setup-python 3.14 only (`test-newest` already does it). Rejected: not
  the embeddable build or its `._pth`, which is what players run.
- B. A plain `Invoke-WebRequest` plus `Get-FileHash` in the workflow.
  Rejected: a second fetch implementation beside the installer's, with no
  per-hop host check; reusing pinfetch tests the installer's own path.
- C. Remove the `._pth` instead of widening it. Rejected: changes how the
  runtime finds its standard library; appending paths keeps its zip and
  folder entries first.
- D. Make the job required at once. Rejected until it has run green; a
  later row may add it to the required checks.

## Why

The leg exercises exactly the interpreter, standard library zip and path
rules an installed copy has, through the same pinned, hash-checked fetch,
while the token, secrets and hosts stay as narrow as the rest of ci.yml.

## Reverses if

The installed copy moves off the embeddable CPython or onto 3.11; the
embeddable zip leaves www.python.org; a dev requirement stops being a
pure-Python wheel (then a 3.14 wheel set); or the job runs green for two
weeks (then drop continue-on-error and make it a required check).
