"""Build toolchain publish gate (REL-BUILD-TOOLCHAIN-GATE, research 0066 G2,
decision 0064 amendment 2026-11-29): tools/rel_publish.py gate "toolchain",
tools/rel_stage.py build_zlib and tracked config/release_toolchain.json.

The publish runs reuse the injected fakes of tests/test_release_gates.py
(FakeGit, FakeGh, FakePush, Setup), so no test touches a real remote, tag or
the operator's sidecar; every refusal is checked for publish and for
--rehearse and must leave nothing changed.
"""
import importlib.util
import json
import re
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rg = _load("publish_test_gates", ROOT / "tests" / "test_release_gates.py")
rp = rg.rp
rs = _load("publish_test_rel_stage", ROOT / "tools" / "rel_stage.py")

PIN = json.loads((ROOT / "config" / "release_toolchain.json")
                 .read_text(encoding="ascii"))


# --- the pin file ----------------------------------------------------------

def test_toolchain_pin_equals_release_yml_python_version():
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8")
    found = re.findall(r'(?m)^\s*python-version:\s*"(\d+\.\d+\.\d+)"\s*$',
                       text)
    assert found == [PIN["python"]]
    assert sorted(PIN) == ["python", "zlib_runtime"]
    assert rp.load_toolchain() == PIN


def test_toolchain_pin_zlib_is_the_pinned_pythons_own():
    """On a host with the pinned CPython (`py -X.Y`), its zlib runtime is
    the pinned value; elsewhere this check has nothing to read."""
    exe = rs.rb.find_python(PIN["python"])
    if exe is None:
        pytest.skip("no local CPython %s" % PIN["python"])
    assert rs.probe_zlib(exe) == PIN["zlib_runtime"]


@pytest.mark.parametrize("doc,text", [
    (None, "no readable"),
    ({"zlib_runtime": "1.3.1"}, "python must be"),
    ({"python": "3.11", "zlib_runtime": "1.3.1"}, "python must be"),
    ({"python": "3.11.9"}, "zlib_runtime must be"),
    ({"python": "3.11.9", "zlib_runtime": "1.3 1"}, "zlib_runtime must be"),
])
def test_a_missing_or_bad_pin_file_is_refused(tmp_path, doc, text):
    if doc is not None:
        (tmp_path / "config").mkdir()
        (tmp_path / "config" / "release_toolchain.json").write_text(
            json.dumps(doc), encoding="ascii")
    with pytest.raises(rp.Refuse) as exc:
        rp.load_toolchain(tmp_path)
    assert text in str(exc.value)


# --- the publish gate ------------------------------------------------------

def test_matching_toolchain_passes_and_is_a_named_gate(tmp_path):
    s = rg.Setup(tmp_path)
    res = s.run(rehearse=True)
    assert res["refusals"] == []
    rows = {n: (st, d) for n, st, d in res["rows"]}
    assert rows["toolchain"] == ("pass", "Python %s, zlib %s"
                                 % (PIN["python"], PIN["zlib_runtime"]))
    names = [n for n, _f in rp.GATES]
    assert names.index("toolchain") == names.index("stage") + 1


MISMATCH = [
    (dict(stage={"build_python": "3.14.4"}), "ran on Python 3.14.4"),
    (dict(stage={"build_python": None}), "ran on Python None"),
    (dict(stage={"build_zlib": "1.3.1.zlib-ng"}), "ran on zlib 1.3.1.zlib-ng"),
    (dict(stage={"build_zlib": None}), "ran on zlib None"),
    (dict(stage=False), "no stage report"),
]


@pytest.mark.parametrize("rehearse", [False, True])
@pytest.mark.parametrize("kw,text", MISMATCH,
                         ids=["mismatch-%d" % i for i in range(len(MISMATCH))])
def test_a_toolchain_mismatch_is_refused_and_changes_nothing(tmp_path, kw,
                                                             text, rehearse):
    s = rg.Setup(tmp_path, **kw)
    res = s.run(rehearse=rehearse)
    refused = s.refused()
    assert "toolchain" in refused, refused
    assert text in refused["toolchain"]
    if "stage" in kw and kw["stage"] is not False:
        # the stage gate itself passes: the one refusal is the toolchain's
        assert set(refused) == {"toolchain"}, refused
    assert res["tagged"] is False and res["pushed"] is False
    s.assert_nothing_changed()


@pytest.mark.parametrize("rehearse", [False, True])
def test_a_pin_file_off_release_yml_is_refused(tmp_path, rehearse):
    s = rg.Setup(tmp_path)
    s.ctx["toolchain"] = {"python": "3.12.0", "zlib_runtime": "1.3.1"}
    s.run(rehearse=rehearse)
    refused = s.refused()
    assert "release.yml's python-version is %s" % PIN["python"] \
        in refused["toolchain"]
    s.assert_nothing_changed()


@pytest.mark.parametrize("rehearse", [False, True])
def test_an_injected_pin_the_stage_does_not_meet_is_refused(tmp_path,
                                                            rehearse):
    s = rg.Setup(tmp_path)
    s.ctx["toolchain"] = {"python": PIN["python"], "zlib_runtime": "9.9.9"}
    s.run(rehearse=rehearse)
    assert "pins 9.9.9" in s.refused()["toolchain"]
    s.assert_nothing_changed()


def test_check_toolchain_names_both_values():
    rep = {"build_python": PIN["python"], "build_zlib": "1.3.1.zlib-ng"}
    with pytest.raises(rp.Refuse) as exc:
        rp.check_toolchain(rep, PIN, PIN["python"])
    assert "1.3.1.zlib-ng" in str(exc.value)
    assert PIN["zlib_runtime"] in str(exc.value)
    ok = dict(rep, build_zlib=PIN["zlib_runtime"])
    assert rp.check_toolchain(ok, PIN, PIN["python"]).startswith("Python ")


# --- the stage record ------------------------------------------------------

def test_build_zlib_of_each_builder():
    assert rs.build_zlib(rs.rb.build) == zlib.ZLIB_RUNTIME_VERSION
    child = rs.child_build(sys.executable)
    assert rs.build_zlib(child) == zlib.ZLIB_RUNTIME_VERSION
    assert rs.build_zlib(lambda **_kw: None) is None


def test_probe_zlib_of_a_missing_interpreter_is_none(tmp_path):
    assert rs.probe_zlib(str(tmp_path / "no-python.exe")) is None

    class Proc:
        returncode = 1
        stdout = "1.3.1\n"
    assert rs.probe_zlib("x", run=lambda *_a, **_k: Proc()) is None


def test_stage_records_build_zlib_from_the_pinned_builder(tmp_path,
                                                         monkeypatch):
    def fake_build(**_kw):
        raise AssertionError("no step runs a build here")
    fake_build.zlib_runtime = lambda: "1.2.3-test"
    monkeypatch.setattr(rs, "pinned_build", lambda: (fake_build, "3.11.9"))
    rep = rs.stage("0.4.2", root=tmp_path, out=tmp_path / "out", steps=[],
                   now=lambda: 0, owner="sess.agent")
    doc = json.loads((tmp_path / "out" / "stage.json").read_bytes())
    assert rep["verdict"] == "PASS"
    assert doc["build_python"] == "3.11.9"
    assert doc["build_zlib"] == "1.2.3-test"


def test_an_injected_builder_records_no_zlib(tmp_path):
    rs.stage("0.4.2", root=tmp_path, out=tmp_path / "out", steps=[],
             now=lambda: 0, owner="sess.agent", build=lambda **_kw: None)
    doc = json.loads((tmp_path / "out" / "stage.json").read_bytes())
    assert doc["build_python"] is None and doc["build_zlib"] is None


# --- the CI dry run gate (REL-CI-DRY-GATE, research 0066 G6, decision 0099) --

def _dispatches(gh):
    return [c for c in gh.calls if c[:2] == ["workflow", "run"]]


def _lists(gh):
    return [c for c in gh.calls if c[:2] == ["run", "list"]]


def test_ci_dry_is_a_named_gate_after_stage_and_origin():
    names = [n for n, _f in rp.GATES]
    assert names.index("ci_dry") > names.index("stage")
    assert names.index("ci_dry") > names.index("origin")


@pytest.mark.parametrize("rehearse", [False, True])
def test_a_green_dry_run_on_the_stage_commit_passes(tmp_path, rehearse):
    s = rg.Setup(tmp_path)
    res = s.run(rehearse=rehearse)
    assert res["refusals"] == []
    rows = {n: (st, d) for n, st, d in res["rows"]}
    assert rows["ci_dry"][0] == "pass"
    assert "run 7" in rows["ci_dry"][1]
    lists = _lists(s.gh)
    assert len(lists) == 1
    call = lists[0]
    assert call[call.index("--workflow") + 1] == "release-dry.yml"
    assert call[call.index("--commit") + 1] == rg.HEAD
    assert call[call.index("--repo") + 1] == rg.REPO
    assert _dispatches(s.gh) == []


RED = [
    (dict(conclusion="failure"), "concluded failure"),
    (dict(conclusion="cancelled"), "concluded cancelled"),
    (dict(status="in_progress", conclusion=""), "is in_progress"),
    (dict(status="queued", conclusion=""), "is queued"),
]


@pytest.mark.parametrize("rehearse", [False, True])
@pytest.mark.parametrize("over,text", RED, ids=[r[1] for r in RED])
def test_a_red_or_running_dry_run_refuses_without_a_new_one(tmp_path, over,
                                                            text, rehearse):
    s = rg.Setup(tmp_path, gh=rg.FakeGh(runs=[rg.dry_run(**over)]))
    s.run(rehearse=rehearse)
    refused = s.refused()
    assert set(refused) == {"ci_dry"}, refused
    assert text in refused["ci_dry"] and "run 7" in refused["ci_dry"]
    assert _dispatches(s.gh) == []
    s.assert_nothing_changed()


def test_the_newest_matching_run_decides(tmp_path):
    runs = [rg.dry_run(conclusion="failure", run_id=9), rg.dry_run(run_id=7)]
    s = rg.Setup(tmp_path, gh=rg.FakeGh(runs=runs))
    s.run(rehearse=True)
    assert "run 9 concluded failure" in s.refused()["ci_dry"]


FOREIGN = [
    ("missing", [], None),
    ("wrong-sha", [rg.dry_run(sha=rg.OTHER)], "another commit"),
    ("wrong-sums", [rg.dry_run(sums="d" * 64)], "another version or sums"),
    ("wrong-version", [rg.dry_run(version="0.4.1")],
     "another version or sums"),
]


@pytest.mark.parametrize("name,runs,text", FOREIGN, ids=[f[0] for f in FOREIGN])
def test_no_matching_run_starts_one_and_refuses(tmp_path, name, runs, text):
    s = rg.Setup(tmp_path, gh=rg.FakeGh(runs=runs))
    s.run()
    refused = s.refused()
    assert set(refused) == {"ci_dry"}, refused
    assert "dry run started; publish again when it is green" \
        in refused["ci_dry"]
    if text:
        assert text in refused["ci_dry"]
    sent = _dispatches(s.gh)
    assert len(sent) == 1
    call = sent[0]
    assert call[:3] == ["workflow", "run", "release-dry.yml"]
    assert call[call.index("--ref") + 1] == "main"
    assert call[call.index("--repo") + 1] == rg.REPO
    fields = [call[i + 1] for i, a in enumerate(call) if a == "-f"]
    assert fields == ["version=%s" % rg.VERSION, "sums_sha256=%s" % rg.SUMS]
    s.assert_nothing_changed()


@pytest.mark.parametrize("name,runs,text", FOREIGN, ids=[f[0] for f in FOREIGN])
def test_a_rehearsal_never_starts_a_run(tmp_path, name, runs, text):
    s = rg.Setup(tmp_path, gh=rg.FakeGh(runs=runs))
    s.run(rehearse=True)
    refused = s.refused()
    assert set(refused) == {"ci_dry"}, refused
    assert "publish starts one" in refused["ci_dry"]
    assert _dispatches(s.gh) == []
    s.assert_nothing_changed()


def test_a_failed_dispatch_is_named(tmp_path):
    s = rg.Setup(tmp_path, gh=rg.FakeGh(runs=[], dispatch_rc=1))
    s.run()
    assert "could not start the dry run" in s.refused()["ci_dry"]
    s.assert_nothing_changed()


def test_no_dispatch_while_origin_main_is_not_the_stage_commit(tmp_path):
    git = rg.FakeGit(remote={"refs/heads/main": rg.OTHER})
    s = rg.Setup(tmp_path, git=git, gh=rg.FakeGh(runs=[]))
    s.run()
    refused = s.refused()
    assert "origin" in refused
    assert "origin/main is not the stage commit" in refused["ci_dry"]
    assert _dispatches(s.gh) == []
    s.assert_nothing_changed()


@pytest.mark.parametrize("rehearse", [False, True])
def test_an_unreadable_run_list_refuses(tmp_path, rehearse):
    s = rg.Setup(tmp_path, gh=rg.FakeGh(list_rc=1))
    s.run(rehearse=rehearse)
    assert "gh run list failed" in s.refused()["ci_dry"]
    assert _dispatches(s.gh) == []
    s.assert_nothing_changed()


def test_a_garbled_run_list_refuses(tmp_path):
    gh = rg.FakeGh()
    gh.runs = {"not": "a list"}
    s = rg.Setup(tmp_path, gh=gh)
    s.run()
    assert "unreadable" in s.refused()["ci_dry"]
    assert _dispatches(s.gh) == []


def test_no_stage_report_reads_no_run(tmp_path):
    s = rg.Setup(tmp_path, stage=False)
    s.run()
    assert "no stage report" in s.refused()["ci_dry"]
    assert _lists(s.gh) == [] and _dispatches(s.gh) == []


# --- publish --auto (REL-AUTO-PUBLISH, decision 0102 items 1-4) -------------

DAY = 24 * 3600


class AutoGit(rg.FakeGit):
    """FakeGit plus the release tag list the cadence gate reads."""

    def __init__(self, tags=(("v0.4.1", rg.NOW - 3 * DAY),), **over):
        super().__init__(**over)
        self.tags = list(tags)

    def __call__(self, *args):
        if list(args[:1]) == ["for-each-ref"]:
            self.calls.append(list(args))
            return 0, "".join("%s\t%d\n" % (n, int(t))
                              for n, t in self.tags), ""
        return super().__call__(*args)


def release_run(status="completed", conclusion="success", run_id=11):
    return {"databaseId": run_id, "status": status,
            "conclusion": conclusion, "headBranch": "v0.4.1"}


class AutoGh(rg.FakeGh):
    """FakeGh plus the release.yml run list of the last tag."""

    def __init__(self, release_runs=None, release_rc=0, **kw):
        super().__init__(**kw)
        self.release_runs = [release_run()] if release_runs is None \
            else release_runs
        self.release_rc = release_rc

    def __call__(self, *args):
        a = list(args)
        if a[:2] == ["run", "list"] and "release.yml" in a:
            self.calls.append(a)
            if self.release_rc:
                return self.release_rc, "", "gh: not logged in"
            return 0, json.dumps(self.release_runs), ""
        return super().__call__(*args)


def _release_lists(gh):
    return [c for c in gh.calls if "release.yml" in c]


def auto_setup(tmp_path, git=None, gh=None, due=(rg.VERSION, "v0.4.1"),
               version=rg.VERSION, **kw):
    s = rg.Setup(tmp_path, git=git or AutoGit(), gh=gh or AutoGh(),
                 version=version, go="", **kw)
    s.ctx["go"] = None
    s.ctx["auto"] = True
    s.ctx["next_version"] = lambda ctx: due
    return s


def test_auto_passes_every_gate_with_no_phrase_and_tags(tmp_path):
    s = auto_setup(tmp_path)
    res = s.run()
    assert res["refusals"] == []
    names = [r[0] for r in res["rows"]]
    assert names == [n for n, _f in rp.GATES] + [n for n, _f in
                                                  rp.AUTO_GATES]
    assert [n for n, _f in rp.AUTO_GATES] == ["kill", "cadence", "due",
                                              "major"]
    rows = {n: d for n, _st, d in res["rows"]}
    assert rows["phrase"].startswith("auto")
    assert res["tagged"] and res["pushed"]
    lists = _release_lists(s.gh)
    assert lists[0][lists[0].index("--branch") + 1] == "v0.4.1"


def test_the_auto_gates_are_not_run_with_the_phrase(tmp_path):
    s = rg.Setup(tmp_path)
    res = s.run(rehearse=True)
    assert [r[0] for r in res["rows"]] == [n for n, _f in rp.GATES]


def test_auto_with_a_phrase_is_refused(tmp_path):
    s = auto_setup(tmp_path)
    s.ctx["go"] = "release " + rg.VERSION
    s.run()
    assert "takes no --go" in s.refused()["phrase"]
    s.assert_nothing_changed()


@pytest.mark.parametrize("rehearse", [False, True])
def test_auto_headless_is_refused(tmp_path, rehearse):
    s = auto_setup(tmp_path, env={"FLEET_PROGRESS_OWNER": "4242"})
    s.run(rehearse=rehearse)
    assert "headless marker" in s.refused()["headless"]
    s.assert_nothing_changed()


def test_auto_headless_lane_lock_is_refused(tmp_path):
    root = tmp_path / "repo"
    s = auto_setup(tmp_path, locks=[{"lane": "build",
                                     "worktree": str(root)}])
    s.run()
    assert "headless marker" in s.refused()["headless"]
    s.assert_nothing_changed()


@pytest.mark.parametrize("name", ["NO_AUTO_RELEASE", "HALT"])
def test_kill_gate_refuses_on_a_control_file(tmp_path, name):
    s = auto_setup(tmp_path)
    folder = s.root / "ops" / "loop" / "control"
    folder.mkdir(parents=True)
    (folder / name).write_text("", encoding="ascii")
    s.run()
    assert name in s.refused()["kill"]
    s.assert_nothing_changed()


def test_kill_gate_refuses_on_local_auto_release_false(tmp_path):
    s = auto_setup(tmp_path)
    (s.root / "config" / "local.json").write_text(
        json.dumps({"auto_release": False}), encoding="ascii")
    s.run()
    assert '"auto_release": false' in s.refused()["kill"]
    s.assert_nothing_changed()


def test_kill_gate_passes_on_local_auto_release_true(tmp_path):
    s = auto_setup(tmp_path)
    (s.root / "config" / "local.json").write_text(
        json.dumps({"auto_release": True}), encoding="ascii")
    s.run(rehearse=True)
    assert "kill" not in s.refused()


def test_cadence_gate_refuses_a_tag_made_this_local_day(tmp_path):
    s = auto_setup(tmp_path, git=AutoGit(tags=[("v0.4.1", rg.NOW)]))
    s.run()
    assert "created today" in s.refused()["cadence"]
    s.assert_nothing_changed()


@pytest.mark.parametrize("run,text", [
    (release_run(conclusion="failure"), "is red (failure)"),
    (release_run(conclusion="cancelled"), "is red (cancelled)"),
    (release_run(status="in_progress", conclusion=None), "is in_progress"),
    (release_run(status="queued", conclusion=None), "is queued"),
])
def test_cadence_gate_refuses_a_red_or_running_release_run(tmp_path, run,
                                                           text):
    s = auto_setup(tmp_path, gh=AutoGh(release_runs=[run]))
    s.run()
    assert text in s.refused()["cadence"]
    s.assert_nothing_changed()


def test_cadence_gate_refuses_when_gh_cannot_list(tmp_path):
    s = auto_setup(tmp_path, gh=AutoGh(release_rc=4))
    s.run()
    assert "gh run list failed" in s.refused()["cadence"]
    s.assert_nothing_changed()


def test_cadence_reads_the_newest_release_tag(tmp_path):
    git = AutoGit(tags=[("v0.4.1", rg.NOW - 3 * DAY),
                        ("v0.3.9", rg.NOW - 9 * DAY),
                        ("vnot", rg.NOW)])
    s = auto_setup(tmp_path, git=git)
    s.run(rehearse=True)
    assert "cadence" not in s.refused()
    lists = _release_lists(s.gh)
    assert lists[0][lists[0].index("--branch") + 1] == "v0.4.1"


def test_cadence_gate_passes_with_no_earlier_release(tmp_path):
    s = auto_setup(tmp_path, git=AutoGit(tags=[]))
    res = s.run(rehearse=True)
    rows = {n: (st, d) for n, st, d in res["rows"]}
    assert rows["cadence"] == ("pass", "no earlier release")
    assert _release_lists(s.gh) == []


def test_due_gate_refuses_when_nothing_is_due(tmp_path):
    s = auto_setup(tmp_path, due=(None, "v0.4.1"))
    s.run()
    assert "nothing due" in s.refused()["due"]
    s.assert_nothing_changed()


def test_due_gate_refuses_a_version_the_commits_do_not_make(tmp_path):
    s = auto_setup(tmp_path, due=("0.5.0", "v0.4.1"))
    s.run()
    assert "make 0.5.0, not %s" % rg.VERSION in s.refused()["due"]
    s.assert_nothing_changed()


def test_due_gate_refuses_an_unreadable_history(tmp_path):
    s = auto_setup(tmp_path)

    def broken(ctx):
        raise RuntimeError("git log failed")
    s.ctx["next_version"] = broken
    s.run()
    assert "could not be read (git log failed)" in s.refused()["due"]
    s.assert_nothing_changed()


@pytest.mark.parametrize("version", ["1.0.0", "2.3.4"])
def test_major_gate_refuses_one_point_oh_and_up(tmp_path, version):
    s = auto_setup(tmp_path, version=version, due=(version, "v0.4.1"),
                   stage={"version": version})
    s.run()
    assert "keep the typed phrase" in s.refused()["major"]
    s.assert_nothing_changed()


def test_the_phrase_still_runs_no_major_gate(tmp_path):
    s = rg.Setup(tmp_path, version="1.0.0", go="release 1.0.0",
                 stage={"version": "1.0.0"})
    s.run(rehearse=True)
    assert "major" not in s.refused()
    assert "phrase" not in s.refused()


def test_cli_auto_with_nothing_due_changes_nothing(tmp_path, monkeypatch,
                                                   capsys):
    monkeypatch.setattr(rp, "default_next_version",
                        lambda ctx: (None, "v0.4.1"))
    rc = rp.main("publish", ["--auto", "--root", str(tmp_path),
                             "--out", str(tmp_path / "out")])
    out = capsys.readouterr().out
    assert rc == 1
    assert "nothing due since v0.4.1" in out
    assert "0 tags, 0 pushes" in out
    assert not (tmp_path / "out").exists()


def test_cli_needs_go_or_auto_and_not_both():
    assert rp.main("publish", ["--version", "0.4.2"]) == 2
    assert rp.main("publish", ["--version", "0.4.2", "--auto",
                               "--go", "release 0.4.2"]) == 2
    assert rp.main("publish", ["--go", "release 0.4.2"]) == 2


# --- release.py auto (REL-AUTO-RUN, decision 0102) --------------------------

ra = _load("publish_test_rel_auto", ROOT / "tools" / "rel_auto.py")
CHAIN = ["next-version", "source-commits", "gates", "bump", "notes", "changelog", "commit",
         "stage", "push", "ci_dry", "publish"]


class ChainGit(AutoGit):
    """AutoGit plus the add and diff reads of the commit step."""

    def __call__(self, *args):
        a = list(args)
        if a[:1] == ["add"]:
            self.calls.append(a)
            return 0, "", ""
        if a[:2] == ["diff", "--cached"]:
            self.calls.append(a)
            n = len(self.state["dirty"])
            return 0, " %d files changed, 9 insertions(+)\n" % n, ""
        return super().__call__(*args)


class ChainGh(AutoGh):
    """No dry run listed until one is started; then a green one."""

    def __init__(self, after=None, **kw):
        kw.setdefault("runs", [])
        super().__init__(**kw)
        self.after = [rg.dry_run()] if after is None else after

    def __call__(self, *args):
        if list(args[:2]) == ["workflow", "run"]:
            self.calls.append(list(args))
            self.runs = list(self.after)
            return 0, "", ""
        return super().__call__(*args)


class ChainRun:
    """The git-lock runner: a commit cleans the tree, a push of main moves
    origin/main to HEAD, a tag push is only recorded."""

    def __init__(self, git, rc=None):
        self.git = git
        self.rc = rc or {}
        self.calls = []

    def kind(self, argv):
        tail = argv[argv.index("--") + 1:]
        if tail[:2] == ["git", "commit"]:
            return "commit"
        if tail[:4] == ["git", "push", "origin", "main"]:
            return "push-main"
        if tail[:3] == ["git", "push", "origin"]:
            return "push-tag"
        raise AssertionError("unexpected git-lock call %r" % (argv,))

    def __call__(self, argv):
        kind = self.kind(list(argv))
        self.calls.append(kind)
        code = self.rc.get(kind, 0)
        if code == 0 and kind == "commit":
            self.git.state["dirty"] = []
        if code == 0 and kind == "push-main":
            self.git.state["remote"]["refs/heads/main"] = \
                self.git.state["head"]
        return code


class Chain:
    """One tmp repo plus every injected effect of release.py auto."""

    def __init__(self, tmp_path, have="0.4.1", notes=None, stage=None,
                 remote_main=rg.OTHER, gh=None, due=(rg.VERSION, "v0.4.1"),
                 env=None, dirty=(), run_rc=None, stage_verdict="PASS",
                 sources=3):
        self.root = rg._tree(tmp_path, notes=notes)
        self.out = tmp_path / "out"
        if stage:
            rg._stage_report(self.out)
        self.git = ChainGit(dirty=list(dirty),
                            remote={"refs/heads/main": remote_main})
        self.gh = gh or ChainGh()
        self.run_fx = ChainRun(self.git, run_rc)
        self.have = [have]
        self.log = []
        self.sleeps = []
        self.clock = [rg.NOW]
        self.changelog_ok = [notes is not None]
        self.stage_verdict = stage_verdict
        self.msg_dir = tmp_path / "tmp"
        self.fx = ra.make_fx(
            self.root, git=self.git, gh=self.gh, run=self.run_fx,
            now=lambda: self.clock[0], sleep=self.sleep,
            env={} if env is None else env, lane_locks=lambda ctx: [],
            next_version=lambda root: due, bump=self.bump,
            source_commits=lambda root, tag: sources,
            source_version=lambda root: self.have[0], notes=self.notes,
            changelog=self.changelog, stage=self.stage,
            msg_dir=lambda: self.msg_dir,
            read_back=lambda version, **kw: {"verdict": "PASS",
                                             "hand_off": "read back PASS"},
            changelog_current=lambda root: True, out=self.out,
            owner="sess.agent")

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.clock[0] += seconds

    def bump(self, root, version):
        self.log.append("bump")
        self.have[0] = version
        self.git.state["dirty"] += [" M server/al/__init__.py",
                                    "?? docs/releases/%s.md" % version]
        (Path(root) / "docs" / "releases" / ("%s.md" % version)).write_text(
            ra.rv.notes_stub(version),
            encoding="ascii")
        return ["server/al/__init__.py", "docs/releases/%s.md" % version]

    def notes(self, root, version):
        self.log.append("notes")
        (Path(root) / "docs" / "releases" / ("%s.md" % version)).write_text(
            "## [%s] - 2026-11-29\n\nAdded a thing.\n" % version,
            encoding="ascii")

    def changelog(self, root, check=False):
        if check:
            return self.changelog_ok[0]
        self.log.append("changelog")
        self.changelog_ok[0] = True
        self.git.state["dirty"].append(" M CHANGELOG.md")
        return True

    def stage(self, version, root, out, owner):
        self.log.append("stage")
        if self.stage_verdict != "PASS":
            return {"verdict": "FAIL", "steps": [
                {"name": "suite", "status": "fail", "detail": "2 failed"}]}
        rep = rg._stage_report(out, version=version,
                               commit=self.git.state["head"])
        return dict(rep)

    def go(self, rehearse=False):
        self.result = ra.run(self.root, rehearse=rehearse, fx=self.fx)
        return self.result

    def rows(self):
        return {n: (st, d) for n, st, d in self.result["rows"]}

    def assert_no_tag(self):
        assert self.git.writes() == []
        assert "push-tag" not in self.run_fx.calls
        assert not (self.out / "publish.json").exists()
        assert getattr(self, "result", {}).get("tagged", False) is False


def _gh_dispatches(gh):
    return [c for c in gh.calls if c[:2] == ["workflow", "run"]]


def test_auto_run_chains_every_step_and_makes_the_tag(tmp_path):
    c = Chain(tmp_path)
    res = c.go()
    assert res["stopped"] is None, res["rows"]
    assert [r[0] for r in res["rows"]] == CHAIN
    assert all(st == "pass" for _n, st, _d in res["rows"])
    assert c.log == ["bump", "notes", "changelog", "stage"]
    assert c.run_fx.calls == ["commit", "push-main", "push-tag"]
    assert rg.TAG in c.git.state["local_tags"]
    assert res["tagged"] is True
    assert len(_gh_dispatches(c.gh)) == 1
    assert c.sleeps == [ra.POLL_S]
    msg = c.msg_dir / "commitmsg-sess.agent-rel-auto.txt"
    assert msg.read_text(encoding="ascii") == \
        "release: prepare %s: bump and notes\n" % rg.VERSION
    adds = [x for x in c.git.calls if x[:1] == ["add"]]
    assert adds == [["add", "--", "server/al/__init__.py",
                     "docs/releases/%s.md" % rg.VERSION, "CHANGELOG.md"]]
    assert (c.out / "publish.json").is_file()
    assert "tagged and pushed %s" % rg.TAG in c.rows()["publish"][1]


def test_a_re_run_resumes_and_skips_the_done_steps(tmp_path):
    c = Chain(tmp_path, have=rg.VERSION, notes="## [0.4.2]\n\nDone.\n",
              stage=True, remote_main=rg.HEAD,
              gh=ChainGh(runs=[rg.dry_run()]))
    res = c.go()
    assert res["stopped"] is None, res["rows"]
    rows = c.rows()
    for name in ("bump", "notes", "changelog", "commit", "stage", "push"):
        assert rows[name][1].startswith("skip:"), (name, rows[name])
    assert c.log == []
    assert c.run_fx.calls == ["push-tag"]
    assert _gh_dispatches(c.gh) == []
    assert rg.TAG in c.git.state["local_tags"]


def _assert_untouched(c):
    assert c.log == []
    assert c.run_fx.calls == []
    assert _gh_dispatches(c.gh) == []
    assert not c.out.exists()
    assert not c.msg_dir.exists()
    assert not (c.root / "docs" / "releases" / ("%s.md" % rg.VERSION)) \
        .exists()
    c.assert_no_tag()


@pytest.mark.parametrize("name", ["NO_AUTO_RELEASE", "HALT"])
def test_a_refusal_run_makes_nothing(tmp_path, name):
    c = Chain(tmp_path)
    folder = c.root / "ops" / "loop" / "control"
    folder.mkdir(parents=True)
    (folder / name).write_text("", encoding="ascii")
    res = c.go()
    assert res["stopped"] == "gates"
    assert "kill:" in c.rows()["gates"][1] and name in c.rows()["gates"][1]
    assert [r[0] for r in res["rows"]] == ["next-version", "source-commits",
                                           "gates"]
    _assert_untouched(c)


def test_a_headless_auto_run_is_refused_before_any_change(tmp_path):
    c = Chain(tmp_path, env={"FLEET_PROGRESS_OWNER": "4242"})
    c.go()
    assert c.result["stopped"] == "gates"
    assert "headless" in c.rows()["gates"][1]
    _assert_untouched(c)


def test_a_dirty_tree_is_refused_before_any_change(tmp_path):
    c = Chain(tmp_path, dirty=[" M tools/x.py"])
    c.go()
    assert c.result["stopped"] == "gates"
    assert "not clean" in c.rows()["gates"][1]
    _assert_untouched(c)


def test_a_tag_made_today_is_refused_before_any_change(tmp_path):
    c = Chain(tmp_path)
    c.git.tags = [("v0.4.1", rg.NOW)]
    c.go()
    assert "cadence:" in c.rows()["gates"][1]
    _assert_untouched(c)


def test_nothing_due_stops_first_with_exit_three(tmp_path, capsys):
    c = Chain(tmp_path, due=(None, "v0.4.1"))
    rc = ra.main("auto", ["--root", str(c.root)], fx=c.fx)
    out = capsys.readouterr().out
    assert rc == ra.NOTHING_DUE
    assert "nothing due since v0.4.1" in out
    assert "stopped at next-version" in out
    _assert_untouched(c)


def test_two_source_commits_skip_the_release_three_make_it(tmp_path, capsys):
    # W50-AL-1: fewer than 3 source commits since the tag is no release
    c = Chain(tmp_path, sources=2)
    rc = ra.main("auto", ["--root", str(c.root)], fx=c.fx)
    out = capsys.readouterr().out
    assert rc == ra.NOTHING_DUE
    assert "2 source commit(s) since v0.4.1" in out
    assert "stopped at source-commits" in out
    _assert_untouched(c)
    (tmp_path / "three").mkdir()
    c3 = Chain(tmp_path / "three", sources=3)
    res = c3.go()
    assert res["stopped"] is None, res["rows"]
    assert c3.rows()["source-commits"] == ("pass", "3 since v0.4.1")
    assert res["tagged"] is True


def _git_in(root, *args):
    import subprocess
    subprocess.run(["git", "-C", str(root), *args], check=True,
                   capture_output=True)


def _commit(root, rel, msg):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(msg + "\n", encoding="ascii")
    _git_in(root, "add", "--", rel)
    _git_in(root, "-c", "user.name=t", "-c", "user.email=t@example.com",
            "-c", "commit.gpgsign=false", "commit", "-q", "-m", msg)


def test_source_commits_counts_real_history_since_the_tag(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git_in(root, "init", "-q")
    _commit(root, "server/a.py", "feat: base")
    _git_in(root, "-c", "user.name=t", "-c", "user.email=t@example.com",
            "-c", "tag.gpgsign=false", "tag", "-a", "v0.4.1", "-m", "v0.4.1")
    _commit(root, "server/b.py", "feat: one")
    _commit(root, "docs/x.md", "docs: paperwork")
    _commit(root, "tools/c.py", "fix: two")
    assert ra.default_source_commits(root, "v0.4.1") == 2
    _commit(root, "app/d.js", "fix: three")
    assert ra.default_source_commits(root, "v0.4.1") == 3
    assert ra.default_source_commits(root, None) == 4


def test_a_stage_fail_stops_before_the_push_and_the_tag(tmp_path):
    c = Chain(tmp_path, stage_verdict="FAIL")
    res = c.go()
    assert res["stopped"] == "stage"
    assert "suite: 2 failed" in c.rows()["stage"][1]
    assert c.run_fx.calls == ["commit"]
    assert _gh_dispatches(c.gh) == []
    assert "push" not in c.rows()
    c.assert_no_tag()


def test_a_failed_commit_stops_before_the_stage(tmp_path):
    c = Chain(tmp_path, run_rc={"commit": 1})
    res = c.go()
    assert res["stopped"] == "commit"
    assert "stage" not in c.log
    c.assert_no_tag()


def test_a_red_dry_run_stops_before_publish(tmp_path):
    c = Chain(tmp_path, gh=ChainGh(after=[rg.dry_run(conclusion="failure")]))
    res = c.go()
    assert res["stopped"] == "ci_dry"
    assert "concluded failure" in c.rows()["ci_dry"][1]
    assert c.sleeps == [ra.POLL_S]
    assert len(_gh_dispatches(c.gh)) == 1
    assert "publish" not in c.rows()
    c.assert_no_tag()


def test_a_dry_run_never_listed_times_out_with_one_dispatch(tmp_path):
    c = Chain(tmp_path, gh=ChainGh(after=[]))
    res = c.go()
    assert res["stopped"] == "ci_dry"
    assert "not green after %d s" % ra.DRY_WAIT_S in c.rows()["ci_dry"][1]
    assert len(_gh_dispatches(c.gh)) == 1
    assert sum(c.sleeps) >= ra.DRY_WAIT_S
    c.assert_no_tag()


def test_a_publish_refusal_names_the_gate_and_makes_no_tag(tmp_path):
    c = Chain(tmp_path)
    (c.root / "config" / "release.json").write_text(
        json.dumps({"repository": ""}), encoding="ascii")
    res = c.go()
    assert res["stopped"] == "publish"
    assert "immutable" in c.rows()["publish"][1]
    c.assert_no_tag()


def test_rehearse_stops_before_the_tag_with_nothing_sent(tmp_path, capsys):
    c = Chain(tmp_path, remote_main=rg.HEAD, gh=ChainGh(runs=[rg.dry_run()]))
    rc = ra.main("auto", ["--rehearse", "--root", str(c.root)], fx=c.fx)
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "every step passes up to the tag (0 tags)" in out
    assert c.run_fx.calls == ["commit"]
    assert _gh_dispatches(c.gh) == []
    assert rg.TAG not in c.git.state["local_tags"]
    assert not (c.out / "publish.json").exists()


def test_rehearse_names_the_push_and_starts_no_dry_run(tmp_path):
    c = Chain(tmp_path)
    res = c.go(rehearse=True)
    rows = c.rows()
    assert rows["push"] == ("pass", "rehearse: would push main %s"
                            % rg.HEAD[:12])
    assert res["stopped"] == "ci_dry"
    assert "publish starts one" in rows["ci_dry"][1]
    assert c.run_fx.calls == ["commit"]
    assert _gh_dispatches(c.gh) == [] and c.sleeps == []
    c.assert_no_tag()


def test_the_dispatcher_routes_auto():
    rel = _load("publish_test_release", ROOT / "tools" / "release.py")
    assert rel.COMMANDS["auto"] == "auto"
    assert callable(rel.load("auto").run)
    assert ra.main("auto", ["--bogus"]) == 2
    assert ra.main("other", []) == 2


# --- prepush-check tag object (AUDIT-61-PREPUSH-TAG, audit 2026-12-03 P2-5) --

def _tag_line():
    return ["refs/tags/%s %s refs/tags/%s %s" % (rg.TAG, rg.HEAD, rg.TAG,
                                                 rp.ZERO_SHA)]


def _prepush(tmp_path, toolchain=None, **git_kw):
    return rp.prepush_check(_tag_line(), rg._stage_dir(tmp_path),
                            rg._real_git(**git_kw), toolchain=toolchain)


def test_prepush_passes_an_annotated_tag_with_the_stage_sums(tmp_path):
    rg._stage_report(tmp_path / rg.VERSION)
    assert _prepush(tmp_path) == []


def test_publish_tag_message_carries_the_one_sums_line():
    msg = rp.tag_message(rg.VERSION, rg.SUMS)
    assert rp.tag_sums(msg) == rg.SUMS
    assert msg.count("sums-sha256:") == 1


def test_prepush_refuses_a_lightweight_tag(tmp_path):
    rg._stage_report(tmp_path / rg.VERSION)
    found = _prepush(tmp_path, kind="commit")
    assert len(found) == 1 and "lightweight tag" in found[0], found


@pytest.mark.parametrize("message,text", [
    ("AshLight %s\n" % rg.VERSION, "no sums-sha256 line"),
    (rp.tag_message(rg.VERSION, "d" * 64), "stale tag"),
    (rp.tag_message(rg.VERSION, rg.SUMS) + "sums-sha256: %s\n" % rg.SUMS,
     "2 sums-sha256 lines"),
    ("AshLight %s\n\nsums-sha256: %s\n" % (rg.VERSION, "C" * 64),
     "not 64 hex"),
])
def test_prepush_refuses_a_missing_stale_or_duplicate_sums_line(
        tmp_path, message, text):
    rg._stage_report(tmp_path / rg.VERSION)
    found = _prepush(tmp_path, message=message)
    assert len(found) == 1 and text in found[0], found


def test_prepush_runs_the_toolchain_check(tmp_path):
    rg._stage_report(tmp_path / rg.VERSION, build_zlib="1.3.1.zlib-ng")
    found = _prepush(tmp_path)
    assert len(found) == 1 and "ran on zlib 1.3.1.zlib-ng" in found[0], found
    rg._stage_report(tmp_path / rg.VERSION)
    pin = {"python": PIN["python"], "zlib_runtime": "9.9.9"}
    found = _prepush(tmp_path, toolchain=pin)
    assert len(found) == 1 and "pins 9.9.9" in found[0], found
