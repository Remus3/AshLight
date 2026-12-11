"""DEP-15 (F-076, F-148): the tag-triggered release workflow, linted.

Text parse only (stdlib, no YAML library) of .github/workflows/release.yml:
every action pinned by a 40-hex commit with a version comment (the same pin
as ci.yml for a shared action); the only trigger is a pushed v* tag; the
token holds exactly contents write, id-token write and attestations write;
the steps run in the order checkout (full history), pytest, node tests,
release.py build --tag, the sums-sha256 comparison with the tag message,
tools/sbom.py, the attestation, a draft release with the notes file as
body, the asset upload and the publish (--prerelease for an -rc. tag); no
step merges, commits, pushes or turns web data on; Python is one exact
version. The live half (a real -rc. tag) is REL-RC-LIVE.

REL-CI-RUNTIME-LEG (research 0066 G1): ci.yml's test-runtime job runs the
ungated subset under the pinned embeddable CPython; its only fetch host is
www.python.org, the token stays read-only, no secret, credentials not kept,
actions pinned, no GGG or poe.ninja host.
"""

import hashlib
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF_DIR = ROOT / ".github" / "workflows"
RELEASE = WF_DIR / "release.yml"
CI = WF_DIR / "ci.yml"

USES_RX = re.compile(r"(?m)^\s*(?:-\s+)?uses:\s*(\S+)(.*)$")
PINNED_RX = re.compile(r"^([\w.-]+/[\w./-]+)@([0-9a-f]{40})$")
COMMENT_RX = re.compile(r"^\s*# v\d+(?:\.\d+)*\s*$")


def _text(path=RELEASE):
    return path.read_bytes().decode("ascii")


def _top_block(text, key):
    """The lines under a top-level `key:` (indented lines up to the next
    top-level key), comments and blank lines dropped."""
    lines = text.split("\n")
    start = lines.index(key + ":")
    out = []
    for line in lines[start + 1:]:
        if line and not line.startswith((" ", "#")):
            break
        if line.strip() and not line.lstrip().startswith("#"):
            out.append(line.rstrip())
    return out


def _steps(text):
    """The step blocks of the one job, in order (each starts at '      - ')."""
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if l == "    steps:")
    steps, cur = [], None
    for line in lines[start + 1:]:
        if line.startswith("      - "):
            cur = [line]
            steps.append(cur)
        elif cur is not None and (not line.strip() or line.startswith("        ")):
            cur.append(line)
        elif line.strip():
            break
    return ["\n".join(s) for s in steps]


def _pins(text):
    pins = {}
    for ref, _rest in USES_RX.findall(text):
        m = PINNED_RX.match(ref)
        if m:
            pins[m.group(1)] = m.group(2)
    return pins


def test_ascii_lf():
    raw = RELEASE.read_bytes()
    raw.decode("ascii")
    assert b"\r" not in raw
    assert raw.endswith(b"\n")


def test_every_uses_is_pinned_by_commit():
    uses = USES_RX.findall(_text())
    assert uses, "no uses: lines found"
    for ref, rest in uses:
        assert PINNED_RX.match(ref), ref
        assert COMMENT_RX.match(rest), (ref, rest)


def test_shared_actions_carry_the_ci_pin():
    ours, ci = _pins(_text()), _pins(_text(CI))
    for action, sha in ours.items():
        if action in ci:
            assert ci[action] == sha, action


def test_only_trigger_is_v_tags():
    assert _top_block(_text(), "on") == [
        "  push:",
        "    tags:",
        '      - "v*"',
    ]
    text = _text()
    for word in ("pull_request", "workflow_dispatch", "schedule:",
                 "workflow_run", "branches:", "repository_dispatch"):
        assert word not in text, word


def test_permissions_exactly_three_writes():
    text = _text()
    assert _top_block(text, "permissions") == [
        "  contents: write",
        "  id-token: write",
        "  attestations: write",
    ]
    assert len(re.findall(r"(?m)^\s*permissions:", text)) == 1


def test_steps_in_order():
    steps = _steps(_text())
    markers = [
        ("checkout", lambda s: "actions/checkout@" in s
         and re.search(r"(?m)^\s*fetch-depth:\s*0\s*$", s)),
        ("pytest", lambda s: "python -m pytest -q" in s),
        ("node tests", lambda s: "npm test --prefix app" in s),
        ("build", lambda s: "tools/release.py build --tag" in s),
        ("sums", lambda s: "sums-sha256" in s and "SHA256SUMS.txt" in s
         and "git tag -l --format='%(contents)'" in s),
        ("sbom", lambda s: "python tools/sbom.py --commit" in s),
        ("attest", lambda s: "actions/attest-build-provenance@" in s),
        ("draft", lambda s: "gh release create" in s and "--draft" in s
         and "--notes-file" in s and "-notes.md" in s),
        ("upload", lambda s: "gh release upload" in s),
        ("publish", lambda s: "gh release edit" in s and "--draft=false" in s),
    ]
    at = []
    for name, hit in markers:
        idx = [i for i, s in enumerate(steps) if hit(s)]
        assert len(idx) == 1, (name, idx)
        at.append(idx[0])
    assert at == sorted(at), dict(zip([m[0] for m in markers], at))


def test_the_release_body_carries_the_sums_file_sha256():
    # REL-INSTALL-SUMS-PRINT (research 0066 F6): the same value install.ps1
    # prints, kept out of the uploaded folder (the body is not an asset)
    draft = [s for s in _steps(_text()) if "gh release create" in s]
    assert len(draft) == 1
    step = draft[0]
    assert "Get-FileHash -Algorithm SHA256" in step and "'SHA256SUMS.txt'" in step
    assert "SHA-256 of SHA256SUMS.txt: $sumsHash" in step
    assert "Join-Path $env:RUNNER_TEMP 'release-body.md'" in step
    assert "--notes-file $body" in step


def test_publish_marks_rc_tags_prerelease():
    pub = [s for s in _steps(_text()) if "gh release edit" in s]
    assert len(pub) == 1
    assert "-match '-rc\\.'" in pub[0]
    assert "--prerelease" in pub[0]
    rc_branch = pub[0].split("} else {")[0]
    assert "--prerelease" in rc_branch


def test_checkout_keeps_no_credentials():
    co = [s for s in _steps(_text()) if "actions/checkout@" in s]
    assert len(co) == 1
    assert re.search(r"(?m)^\s*persist-credentials:\s*false\s*$", co[0])


def test_no_merge_commit_push_or_web_data():
    text = "\n".join(l for l in _text().split("\n")
                     if not l.lstrip().startswith("#"))
    low = text.lower()
    for bad in ("git push", "git commit", "git merge", "gh pr", "pull-requests",
                "web_data", "web-data", "secrets.", "--force"):
        assert bad not in low, bad
    assert "merge" not in low, "no step may merge"


def test_python_is_one_exact_version():
    vals = re.findall(r"(?m)^\s*python-version:\s*(.*?)\s*$", _text())
    assert len(vals) == 1, vals
    assert re.fullmatch(r'"\d+\.\d+\.\d+"', vals[0]), vals[0]


def test_tag_shape_matches_rel_version():
    """The workflow's tag pattern accepts X.Y.Z and X.Y.Z-rc.N only, like
    tools/rel_version.py."""
    m = re.search(r"-notmatch '([^']+)'", _text())
    assert m
    rx = re.compile(m.group(1))
    for ok in ("v0.1.0", "v1.20.3", "v0.2.0-rc.1"):
        assert rx.match(ok), ok
    for bad in ("v01.0.0", "v1.0", "v1.0.0-beta", "1.0.0", "v1.0.0-rc.01"):
        assert not rx.match(bad), bad


def _job(text, name):
    """The lines of one job under `jobs:` (4-space indented and deeper, up to
    the next 2-space job key), joined."""
    lines = text.split("\n")
    start = lines.index(f"  {name}:")
    out = [lines[start]]
    for line in lines[start + 1:]:
        if line.startswith("  ") and not line.startswith("   ") and line.strip():
            break
        if line and not line.startswith(" "):
            break
        out.append(line)
    return "\n".join(out)


RUNTIME_JOB = "test-runtime"
URL_HOST_RX = re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://([^/\s'\"`)]+)")


def test_runtime_leg_job_exists_with_ci_shape():
    # REL-CI-RUNTIME-LEG (research 0066 G1, adjudicator ruling 2026-11-29)
    job = _job(_text(CI), RUNTIME_JOB)
    assert f"    name: {RUNTIME_JOB}" in job
    assert "runs-on: windows-" in job
    assert re.search(r'(?m)^\s+AL_CI:\s*"1"\s*$', job)
    assert "AL_SIDECAR_ROOT" in job


def test_runtime_leg_permissions_read_only_and_no_secret():
    text = _text(CI)
    assert _top_block(text, "permissions") == ["  contents: read"]
    job = _job(text, RUNTIME_JOB)
    assert "permissions:" not in job
    low = job.lower()
    for bad in ("secrets.", "write", "github_token", "git push", "git commit",
                "gh pr", "gh release", "web_data", "web-data"):
        assert bad not in low, bad


def test_runtime_leg_actions_pinned_and_no_credentials():
    job = _job(_text(CI), RUNTIME_JOB)
    uses = USES_RX.findall(job)
    assert uses
    for ref, rest in uses:
        assert PINNED_RX.match(ref), ref
        assert COMMENT_RX.match(rest), (ref, rest)
    co = [s for s in job.split("\n      - ") if "actions/checkout@" in s]
    assert len(co) == 1
    assert re.search(r"(?m)^\s*persist-credentials:\s*false\s*$", co[0])
    ci = _pins(_text(CI))
    for action, sha in _pins(job).items():
        assert ci[action] == sha, action


def test_runtime_leg_only_fetch_host_is_www_python_org():
    import json
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import ci_runtime_leg
    job = _job(_text(CI), RUNTIME_JOB)
    hosts = {h.lower() for h in URL_HOST_RX.findall(job)}
    assert hosts <= {"www.python.org"}, hosts
    low = job.lower()
    for fetcher in ("invoke-webrequest", "iwr ", "curl", "wget",
                    "start-bitstransfer", "webclient", "urlretrieve"):
        assert fetcher not in low, fetcher
    assert "python tools/ci_runtime_leg.py fetch" in job
    assert ci_runtime_leg.FETCH_HOSTS == ("www.python.org",)
    pin = json.loads((ROOT / "config" / "runtime_pins.json").read_text("ascii"))
    url = pin["runtimes"]["python"]["url"]
    assert url.startswith("https://www.python.org/"), url


def test_runtime_leg_runs_the_ungated_subset_under_the_embed():
    job = _job(_text(CI), RUNTIME_JOB)
    run = [s for s in job.split("\n      - ") if "ci_runtime_leg.py run" in s]
    assert len(run) == 1
    assert "python.exe" in run[0]
    # the dev requirements go into a target folder by hash, never a fetch
    # of the runtime through pip
    assert "--require-hashes" in job and "--target" in job


def test_runtime_leg_no_ggg_or_ninja_host():
    job = _job(_text(CI), RUNTIME_JOB).lower()
    for bad in ("pathofexile", "poe.ninja", "poe2db", "poewiki", "grindinggear"):
        assert bad not in job, bad


def test_a_rerun_reuses_the_draft_and_never_a_published_release():
    # REL-RELEASE-DRAFT-IDEMPOTENT (research 0066 F10, adjudicator ruling
    # 2026-11-29): the draft step looks for a release of the tag first and
    # reuses a draft, refuses a published one, and creates otherwise; the
    # upload replaces half-uploaded assets; trigger and permissions unchanged
    steps = _steps(_text())
    draft = [s for s in steps if "gh release create" in s]
    assert len(draft) == 1
    step = draft[0]
    view = step.index('gh release view "$env:AL_REL_TAG" --json isDraft')
    assert view < step.index("gh release create")
    assert "-ne 'true') { throw" in step
    assert "gh release edit" not in step and "gh release delete" not in step
    upload = [s for s in steps if "gh release upload" in s]
    assert len(upload) == 1 and "--clobber" in upload[0]
    assert "delete" not in _text().lower()


# --- REL-CI-DRY-GATE (research 0066 G6, decision 0099) ---------------------
# release-dry.yml: workflow_dispatch only with the inputs version and
# sums_sha256, a run-name carrying both (the ci_dry gate matches it), exactly
# contents: read, release.yml's toolchain and checks, and no write of any
# kind. release.yml itself stays byte-for-byte what it was.

DRY = WF_DIR / "release-dry.yml"
# sha256 of release.yml with every action SHA (and its trailing "# v<tag>"
# comment) replaced by "<sha>" (decision 0099 amendment 2026-12-11). The
# lock covers everything except the 40-hex action SHAs, which the pin tests
# guard (every uses: pinned by full SHA, release-dry.yml on the same pins).
# Any other release.yml change records a new decision and moves this value.
PIN_SUB_RX = re.compile(
    rb"(uses:\s*[\w.-]+/[\w./-]+)@[0-9a-f]{40}(?:[ \t]+#[ \t]*v[0-9][\w.+-]*)?")
RELEASE_NORMALISED_SHA256 = (
    "b856f8401b784478ef57639b79a2ce90bb4cc18dd82edd5a0819d35424251a07")


def _release_normalised():
    return PIN_SUB_RX.subn(rb"\1@<sha>", RELEASE.read_bytes())


def _dry():
    return _text(DRY)


def _load_rel_publish():
    spec = importlib.util.spec_from_file_location(
        "wf_rel_publish", str(ROOT / "tools" / "rel_publish.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_release_yml_is_unchanged_by_the_dry_gate():
    normalised, _count = _release_normalised()
    assert (hashlib.sha256(normalised).hexdigest()
            == RELEASE_NORMALISED_SHA256)
    assert "workflow_dispatch" not in _text()


def test_release_yml_lock_masks_every_uses_line():
    _normalised, count = _release_normalised()
    uses = re.findall(rb"(?m)^\s*(?:-\s*)?uses:", RELEASE.read_bytes())
    assert count == len(uses) > 0


def test_dry_ascii_lf():
    raw = DRY.read_bytes()
    raw.decode("ascii")
    assert b"\r" not in raw and raw.endswith(b"\n")


def test_dry_only_trigger_is_dispatch_with_two_required_inputs():
    assert _top_block(_dry(), "on") == [
        "  workflow_dispatch:",
        "    inputs:",
        "      version:",
        '        description: "the stage version X.Y.Z or X.Y.Z-rc.N"',
        "        required: true",
        "        type: string",
        "      sums_sha256:",
        '        description: "SHA-256 of the stage\'s SHA256SUMS.txt"',
        "        required: true",
        "        type: string",
    ]
    text = _dry()
    for word in ("pull_request", "push:", "schedule:", "workflow_run",
                 "repository_dispatch", "tags:", "branches:"):
        assert word not in text, word


def test_dry_run_name_carries_version_and_sums_as_the_gate_reads_it():
    lines = [l for l in _dry().split("\n") if l.startswith("run-name:")]
    assert lines == [
        "run-name: release-dry ${{ inputs.version }} sums "
        "${{ inputs.sums_sha256 }}"]
    rp = _load_rel_publish()
    title = lines[0][len("run-name: "):].replace(
        "${{ inputs.version }}", "0.4.2").replace(
        "${{ inputs.sums_sha256 }}", "c" * 64)
    assert rp.dry_title("0.4.2", "c" * 64) == title
    assert rp.DRY_WORKFLOW == DRY.name


def test_dry_permissions_exactly_contents_read():
    text = _dry()
    assert _top_block(text, "permissions") == ["  contents: read"]
    assert len(re.findall(r"(?m)^\s*permissions:", text)) == 1
    for scope in ("write", "id-token", "attestations"):
        assert scope not in text, scope


def test_dry_every_uses_is_pinned_with_the_release_yml_pin():
    uses = USES_RX.findall(_dry())
    assert uses
    for ref, rest in uses:
        assert PINNED_RX.match(ref), ref
        assert COMMENT_RX.match(rest), (ref, rest)
    ours, release = _pins(_dry()), _pins(_text())
    assert set(ours) == {"actions/checkout", "actions/setup-python",
                         "actions/setup-node"}
    for action, sha in ours.items():
        assert release[action] == sha, action


def test_dry_toolchain_is_release_yml_s():
    for key in ("python-version", "node-version", "runs-on"):
        rx = r"(?m)^\s*" + key + r":\s*(.*?)\s*$"
        assert re.findall(rx, _dry()) == re.findall(rx, _text()), key
    assert "python -m pip install --require-hashes -r requirements-dev.txt" \
        in _dry()


def test_dry_steps_in_order_and_no_release_write():
    steps = _steps(_dry())
    markers = [
        ("checkout", lambda s: "actions/checkout@" in s
         and re.search(r"(?m)^\s*fetch-depth:\s*0\s*$", s)
         and re.search(r"(?m)^\s*persist-credentials:\s*false\s*$", s)),
        ("pytest", lambda s: "python -m pytest -q" in s),
        ("node tests", lambda s: "npm test --prefix app" in s),
        ("build", lambda s: 'tools/release.py build --ref "$env:GITHUB_SHA"'
         in s),
        ("sums", lambda s: "'SHA256SUMS.txt'" in s
         and "$got -ne $env:AL_DRY_SUMS" in s and "throw" in s),
        ("sbom", lambda s: 'python tools/sbom.py --commit "$env:GITHUB_SHA"'
         in s),
    ]
    at = []
    for name, hit in markers:
        idx = [i for i, s in enumerate(steps) if hit(s)]
        assert len(idx) == 1, (name, idx)
        at.append(idx[0])
    assert at == sorted(at)
    code = "\n".join(l for l in _dry().split("\n")
                     if not l.lstrip().startswith("#")).lower()
    for bad in ("gh ", "gh_token", "github.token", "attest", "upload",
                "git push", "git commit", "git tag", "merge", "secrets.",
                "web_data", "web-data", "--force", "pull-requests",
                "pathofexile", "poe.ninja", "http://", "https://"):
        assert bad not in code, bad


def test_dry_inputs_reach_scripts_only_through_env():
    # an input is never pasted into a run script (expression injection)
    for step in _steps(_dry()):
        if "run:" in step:
            assert "${{ inputs." not in step, step
    assert "AL_DRY_VERSION: ${{ inputs.version }}" in _dry()
    assert "AL_DRY_SUMS: ${{ inputs.sums_sha256 }}" in _dry()
