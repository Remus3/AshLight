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
