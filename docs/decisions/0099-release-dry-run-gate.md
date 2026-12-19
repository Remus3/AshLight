# 0099 - Release dry run gate (REL-CI-DRY-GATE)

Date: 2026-11-29. Row: REL-CI-DRY-GATE (research 0066 G6, F10).
Amends decisions 0064 (release artifact) and 0073 (versioning and
release trigger). Adjudicator ruling 2026-11-29 (REL-46-P2, G6): the dry
gate is a separate workflow, never a change to release.yml.

## Context

Decision 0073 item 3 says a refusal changes nothing, and that holds up
to the tag push. After the push nothing gates the CI run of
.github/workflows/release.yml: a red run (tests, rebuild, sums compare,
SBOM) leaves a public, immutable tag with no release, and the version is
burnt (research 0066 G6; v0.2.0-rc.1 was lost this way, session 47).
Research 0066 proposed a dry_run input on release.yml. That workflow
holds contents, id-token and attestations write; a dispatch path into it
would run write-scoped steps from a non-tag ref, so the ruling refused
it.

## Decision

1. A new workflow `.github/workflows/release-dry.yml`. Trigger:
   `workflow_dispatch` only, with two required inputs, `version` (the
   stage's SemVer) and `sums_sha256` (the SHA-256 of the stage's
   SHA256SUMS.txt, the value publish puts in the tag message). Its
   `run-name` carries both, so a run can be matched to one stage by its
   title.
2. Permissions: exactly `contents: read` at the workflow level and no
   job-level widening; no secret; `persist-credentials: false`; every
   action pinned by full commit SHA; web data never on; no GGG or
   poe.ninja host. The toolchain is release.yml's (the Python of
   config/release_toolchain.json, the same Node and the hash-pinned dev
   requirements).
3. Steps: the test suite as release.yml runs it, `tools/release.py
   build` of the input version from the dispatched commit, the SBOM, and
   a compare: the run fails unless the rebuilt SHA256SUMS.txt hashes to
   `sums_sha256`. It makes no release, no draft, no attestation, no
   upload and no gh write, and it never commits, pushes or opens a pull
   request.
4. release.yml is unchanged: trigger (push of a v* tag), its three write
   scopes, its steps and pins.
5. `tools/rel_publish.py` gains a gate `ci_dry` (run by publish and by
   --rehearse, after the stage and origin gates). It reads `gh run list
   --workflow release-dry.yml` for the stage commit and passes only on a
   completed run with conclusion success whose head SHA is the stage
   commit and whose title names the stage version and sums. A red or
   foreign run refuses with its reason. With no run for the commit,
   publish (never --rehearse) starts one with `gh workflow run
   release-dry.yml --ref main` and both inputs, then refuses ("dry run
   started; publish again when it is green"). Starting a read-only CI run
   changes nothing in the repository, its tags or its releases, so 0073
   item 3 holds.
6. The row is loop work: a lane builds the workflow, the gate and the
   tests with an injected gh; only the real publish, in an interactive
   session after the operator's phrase, calls gh.

## Build notes (lane ruling 2026-11-29, REL-CI-DRY-GATE)

- The title is exactly `release-dry <version> sums <sums_sha256>`
  (rel_publish.dry_title, held equal to the run-name by
  tests/test_workflows.py). gh lists newest first and the newest run with
  the stage commit and that title decides: queued or in progress refuses
  "publish again when it is green", a completed run other than success
  refuses with its conclusion, and neither starts a new run (a fix means
  a new commit and a new stage; a flake is re-run in the Actions UI).
- "No run for the commit" reads as "no run matching this stage": runs at
  the commit with another version or sums, or listed runs of another
  commit, are named in the refusal and a run is started as for none.
  Alternative: refuse on any foreign run. Rejected: a re-stage at the same
  commit under a new version would then dead-end with no way forward.
  Reverses if: a foreign run ever hides a real red run of the stage.
- A run is started only while origin/main is the stage commit and HEAD
  (`--ref main` would otherwise test another commit); else the gate
  refuses with "push main first". The dry build uses `--ref $GITHUB_SHA`
  (no tag exists yet) and checks the zip carries the input version.
- release.yml is pinned by its sha256 in tests/test_workflows.py; a
  deliberate change moves the value with a decision.

## Alternatives

- A `dry_run` input on release.yml (research 0066's fix). Refused by the
  ruling: it adds a dispatch trigger to the only write-scoped workflow
  and makes the scope rule depend on an input.
- Run the dry build locally only (release.py stage already builds).
  Rejected: the stage runs on the dev host; the failures that burnt rc.1
  were CI-only (toolchain, runner image), which only a CI run shows.
- Let the gate only read and print the dispatch command. Rejected:
  minimal interaction; the operator would type a gh command per release.
- Dispatch on the tag after pushing it. Rejected: the tag is then
  already public, which is the failure this gate prevents.

## Why

A burnt version costs a release number and a public tag that can never
be deleted. A read-only rehearsal of the same CI on the exact stage
commit, matched by version and sums, closes the gap between "tag pushed"
and "CI published" with no new write scope anywhere.

## Reverses if

GitHub drops workflow_dispatch inputs or run-name, the dry run and the
tag run diverge in practice (a green dry run followed by a red tag run on
the same commit), a dispatched run needs a write scope, or the operator
rules publish must not start CI runs (then the gate only reads).

## Amendment 2026-12-11 - the lock ignores action SHAs (adjudicator ruling)

### Decision

The release.yml lock in tests/test_workflows.py is a normalised hash:
the sha256 of release.yml after every `uses: <owner>/<name>@<40-hex>`
pin (and its trailing `# v<tag>` comment) is replaced by `<sha>`
(RELEASE_NORMALISED_SHA256). A SHA-only action bump, such as
actions/setup-node 7.1.0 -> 7.2.0 (SHA
8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce, Dependabot PR 6), no longer
moves it. The pin tests carry the pin guard: every uses: is pinned by a
full commit SHA, release-dry.yml uses the same pins and toolchain as
release.yml, and a test checks that the substitution count equals the
number of uses: lines. Any other release.yml change still needs a
decision and a new hash. The ruling's regex was widened to also mask the
`# v<tag>` comment, because Dependabot moves that comment with the SHA
and the lock would otherwise still move on every bump.

### Alternatives

- (a) Move the byte hash with each bump. Rejected: it repeats every
  Dependabot cycle and makes the reapply tool edit a test.
- (c) Leave release.yml unbumped. Rejected: it splits the pins between
  release.yml and release-dry.yml (their pin tests fail) and blocks the
  re-apply of every grouped actions bump.

### Why

The lock protects the workflow's scope and shape (triggers, permissions,
steps). Action versions are guarded by the SHA-pin and cross-file pin
tests and by the 0099 dry run itself, which runs the bumped toolchain
before any tag.

### Reverses if

A SHA-only change hides a harmful release.yml edit, the regex misses a
pin form (the uses-count test fails), GitHub changes the uses: syntax,
or the operator rules each bump needs its own decision.

## Amendment 2026-12-19 - Node 22.24.0 (NODE-22-24-0)

### Decision

The exact node-version of ci.yml, release.yml, release-dry.yml and
watch.yml moves from 22.12.0 to 22.24.0, and RELEASE_NORMALISED_SHA256
moves with that one release.yml line. The Node floor in setup.ps1,
run.ps1 and the README stays 22.12.0 (the Electron engines field).

### Alternatives

- Mask node-version in the lock like the action SHAs. Rejected: a
  toolchain change is rare and worth a recorded move.
- Keep release.yml on 22.12.0. Rejected: release-dry.yml must use the
  same toolchain as release.yml.

### Why

ROADMAP row NODE-22-24-0 (watch node): a newer patch of the pinned line.

### Reverses if

22.24.0 breaks the dry run, the tag run or the npm tests; then the four
workflows and the hash go back together.
