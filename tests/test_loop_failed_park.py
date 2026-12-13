"""LOOP-FAILED-PARK (F-024, AUTO-01, OPEN-29, OPEN-36): a failed loop item is
parked visibly (checklist line, parked list, keep ref on its WIP commit); a
failed plan record whose row is no longer open reads superseded; a red gate
naming only tests outside the lane's diff ends the fix rounds at round 0.
Every side effect is injected; git worlds live under tmp_path."""

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import loop_gatefail  # noqa: E402

from al_loopkit import FakeSpawn, deps, git, git_world, isolate_git, make_root, real_git  # noqa: E402

NOW = 1_790_000_000.0
FOREIGN = ("python -m pytest -q rc=1\n"
           "........F..\n"
           "FAILED tests/test_other.py::test_x - AssertionError: boom\n"
           "FAILED tests/test_other.py::test_y[a-b]\n"
           "2 failed, 9 passed in 1.23s\n")


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)


def review_deps(root, sp, **kw):
    return deps(root, spawn=sp, git=real_git,
                lane_state=lambda: [{"index": i, "state": "RUNNING", "lane": n}
                                    for i, n in enumerate(("build", "data", "review"))],
                **kw)


def row(doc, iid):
    return next((r for r in doc["checklist"] if r["id"] == iid), None)


def test_failed_item_prints_a_checklist_line_and_is_parked(tmp_path):
    root = make_root(tmp_path, handoff="")
    al_loop.Items(root).put({"id": "012", "kind": "plan", "state": "failed", "lane": "build",
                             "title": "Grind spot recommender", "label": "l",
                             "finished": al_loop.iso(NOW - 7200)})
    assert "failed" not in al_loop.DONE_STATES and "failed" in al_loop.ATTENTION_STATES
    assert "superseded" in al_loop.DONE_STATES
    d = deps(root)
    doc = al_loop.tick(deps=d, no_push=True)
    r = row(doc, "012")
    assert r is not None and r["state"] == "failed" and r["eta_s"] == 0
    assert "012" not in d.seen["launch"]  # parked, never re-sent
    assert al_loop.Items(root).get("012")["state"] == "failed"
    parked = al_loop.parked_items(root, None, NOW)
    assert parked == [{"id": "012", "why": "failed", "age_h": 2.0}]
    # an order whose lane failed is still answered once (finished, not done)
    src = (ROOT / "tools" / "loop_inbox.py").read_text(encoding="utf-8")
    assert 'DONE_STATES + ("adjudicate", "failed")' in src


@pytest.mark.git
def test_failed_wip_commit_gets_a_keep_ref(tmp_path):
    root, wt = git_world(tmp_path)
    items = al_loop.Items(root)
    rec = items.get("012")
    rec["rounds"] = al_loop.MAX_ROUNDS  # no fix round left: red gates end in failed
    items.put(rec)
    head = git(root, "rev-parse", "main")
    sp = FakeSpawn()
    doc = al_loop.tick(deps=review_deps(root, sp, gates=lambda cwd: (False, "1 failed")),
                       no_push=True)
    rec = al_loop.Items(root).get("012")
    assert sp.calls == [] and rec["state"] == "failed"
    assert rec["keep_ref"] == "refs/al/keep/012"
    assert git(root, "rev-parse", "refs/al/keep/012") == rec["commit"]
    assert git(root, "rev-parse", "main") == head  # unmerged
    assert row(doc, "012")["state"] == "failed"


@pytest.mark.git
def test_failed_record_of_a_done_row_becomes_superseded(tmp_path):
    root = make_root(tmp_path, handoff="")
    items = al_loop.Items(root)
    base = {"state": "failed", "lane": "build", "label": "l",
            "finished": al_loop.iso(NOW - 3600)}
    items.put(dict(base, id="001", kind="plan", title="Skeleton"))  # row [x]
    items.put(dict(base, id="GONE-ROW", kind="resolve", base_kind="plan",
                   title="Gone", keep_ref="refs/al/keep/GONE-ROW", commit="abc"))  # no row
    items.put(dict(base, id="012", kind="plan", title="Grind spot recommender"))  # open
    items.put(dict(base, id="N0000001", kind="order", title="An order"))  # no ROADMAP row
    doc = al_loop.tick(deps=deps(root), no_push=True)
    recs = al_loop.Items(root).all()
    assert recs["001"]["state"] == "superseded"
    assert recs["GONE-ROW"]["state"] == "superseded"
    assert recs["GONE-ROW"]["keep_ref"] == "refs/al/keep/GONE-ROW"  # WIP never dropped
    assert recs["012"]["state"] == "failed" and recs["N0000001"]["state"] == "failed"
    assert any("001: failed record superseded" in s for s in doc["log"])
    assert row(doc, "001") is None and row(doc, "GONE-ROW") is None
    assert row(doc, "012")["state"] == "failed"
    assert {p["id"] for p in al_loop.parked_items(root, None, NOW)} == {"012", "N0000001"}
    # an unreadable ROADMAP (no rows) supersedes nothing
    step = importlib.import_module("loop_steps.failed_supersede")
    items.put(dict(base, id="013", kind="plan", title="Season pass tracker"))

    class T:
        pass

    t = T()
    t.items = items
    assert step.post_work(t, [], [], []) is None
    assert items.get("013")["state"] == "failed"


@pytest.mark.git
def test_gate_log_naming_only_foreign_tests_ends_at_round_0(tmp_path):
    root, wt = git_world(tmp_path)
    items = al_loop.Items(root)
    items.put(dict(items.get("012"), finished=al_loop.iso(NOW - 3600)))
    head = git(root, "rev-parse", "main")
    sp = FakeSpawn()
    asked = []
    doc = al_loop.tick(deps=review_deps(root, sp, gates=lambda cwd: (False, FOREIGN),
                                        main_reds=lambda ids: asked.append(ids) or set(ids)),
                       no_push=True)
    rec = al_loop.Items(root).get("012")
    # LOOP-PARK-FOREIGN-CAUSE: both ids were checked on main and are red there
    assert asked == [["tests/test_other.py::test_x", "tests/test_other.py::test_y[a-b]"]]
    assert sp.calls == []  # no fix spawn, no verifier
    assert rec["state"] == "adjudicate" and rec["rounds"] == 0
    assert rec["error"] == ("gate failure outside the lane diff: "
                            "tests/test_other.py::test_x, tests/test_other.py::test_y[a-b]")
    assert rec["keep_ref"] == "refs/al/keep/012"
    assert git(root, "rev-parse", "refs/al/keep/012") == rec["commit"]
    assert git(root, "rev-parse", "main") == head
    # AL-W49-2: the WIP subject names the first failing test, the body every one
    subject = git(root, "log", "-1", "--format=%s", rec["commit"])
    assert "WIP (gate-fail test_other.py::test_x +1, adjudicate)" in subject
    body = git(root, "log", "-1", "--format=%B", rec["commit"])
    assert "gate-fail: tests/test_other.py::test_x\n" in body
    assert "gate-fail: tests/test_other.py::test_y[a-b]\n" in body
    assert rec["park_test"] == "tests/test_other.py::test_x"
    park_causes = importlib.import_module("park_causes")
    assert park_causes.count(park_causes.read_messages(root)) == {
        "tests/test_other.py::test_x": 1, "tests/test_other.py::test_y[a-b]": 1}
    assert row(doc, "012")["state"] == "adjudicate"
    assert [p["id"] for p in al_loop.parked_items(root, None, NOW)] == ["012"]
    # the parser: doubt means "not foreign" (the fix rounds run)
    changed = {"feature.txt"}
    assert loop_gatefail.foreign_only(FOREIGN, changed) == [
        "tests/test_other.py::test_x", "tests/test_other.py::test_y[a-b]"]
    assert loop_gatefail.foreign_only(FOREIGN, {"tests\\test_other.py"}) == []
    cut = FOREIGN.replace("FAILED tests/test_other.py::test_x - AssertionError: boom\n", "")
    assert loop_gatefail.foreign_only(cut, changed) == []  # tail cut a FAILED line
    assert loop_gatefail.foreign_only(FOREIGN.replace("2 failed, 9 passed in 1.23s\n", ""),
                                      changed) == []  # no counts line
    assert loop_gatefail.foreign_only("1 failed", changed) == []
    assert loop_gatefail.foreign_only("npm test --prefix app rc=1\nnot ok 1", changed) == []
    err = ("ERROR tests/test_feature.py - ImportError\n"
           "FAILED tests/test_other.py::test_x\n"
           "== 1 failed, 1 error in 0.50s ==\n")
    assert loop_gatefail.foreign_only(err, {"tests/test_feature.py"}) == []
    assert loop_gatefail.foreign_only(err, changed) == [
        "tests/test_feature.py", "tests/test_other.py::test_x"]


@pytest.mark.git
def test_gate_failure_in_the_lane_diff_still_gets_fix_rounds(tmp_path):
    root, wt = git_world(tmp_path)
    (wt / "tests").mkdir()
    (wt / "tests" / "test_feature.py").write_text("def test_a():\n    pass\n", newline="\n")
    red = ("python -m pytest -q rc=1\n"
           "FAILED tests/test_feature.py::test_a - assert 0\n"
           "FAILED tests/test_other.py::test_x\n"
           "2 failed, 3 passed in 0.40s\n")

    def fix(kw):  # a real fix changes the tree (the gate cache keys on it)
        (Path(kw["cwd"]) / "fixed.txt").write_text("fix\n", newline="\n")
        return {"rc": 0}

    sp = FakeSpawn([fix, {"rc": 0, "error": None, "result": "fine\nVERDICT: PASS"}])
    calls = {"n": 0}

    def gates(cwd):
        calls["n"] += 1
        return (False, red) if calls["n"] == 1 else (True, "green")

    al_loop.tick(deps=review_deps(root, sp, gates=gates), no_push=True)
    rec = al_loop.Items(root).get("012")
    assert sp.calls[0]["writes_code"] is True  # a fix round ran
    assert rec["rounds"] == 1 and "gate_foreign" not in rec
    assert rec["state"] == "merged" and rec["verdict"] == "PASS"


# ------------------------------------------- LOOP-PARK-FOREIGN-CAUSE: the main check

def _own_red_round(tmp_path, main_reds):
    """A red outside the diff, then (after one fix round) green; returns the
    record, the spawn calls and the ids the main check was asked about."""
    root, wt = git_world(tmp_path)
    items = al_loop.Items(root)
    items.put(dict(items.get("012"), finished=al_loop.iso(NOW - 3600)))

    def fix(kw):
        (Path(kw["cwd"]) / "fixed.txt").write_text("fix\n", newline="\n")
        return {"rc": 0}

    sp = FakeSpawn([fix, {"rc": 0, "error": None, "result": "fine\nVERDICT: PASS"}])
    calls, asked = {"n": 0}, []

    def gates(cwd):
        calls["n"] += 1
        return (False, FOREIGN) if calls["n"] == 1 else (True, "green")

    def reds(ids):
        asked.append(list(ids))
        return main_reds(ids)

    al_loop.tick(deps=review_deps(root, sp, gates=gates, main_reds=reds), no_push=True)
    return al_loop.Items(root).get("012"), sp.calls, asked


@pytest.mark.git
def test_red_outside_the_diff_that_passes_on_main_is_not_parked(tmp_path):
    # session 74: a web/ change turned a test outside the diff red; on main it
    # passes, so the break is the lane's own and the fix rounds go on
    rec, calls, asked = _own_red_round(tmp_path, lambda ids: set())
    assert asked == [["tests/test_other.py::test_x", "tests/test_other.py::test_y[a-b]"]]
    assert calls[0]["writes_code"] is True  # a fix round ran
    assert "pass on main" in calls[0]["prompt"]
    assert "tests/test_other.py::test_x" in calls[0]["prompt"]
    assert rec["rounds"] == 1 and "gate_foreign" not in rec and "park_test" not in rec
    assert rec["state"] == "merged" and rec["verdict"] == "PASS"


@pytest.mark.git
def test_one_own_red_among_main_reds_is_not_parked(tmp_path):
    rec, calls, _ = _own_red_round(tmp_path, lambda ids: {"tests/test_other.py::test_x"})
    assert calls[0]["writes_code"] is True
    assert "tests/test_other.py::test_y[a-b]" in calls[0]["prompt"]
    assert rec["rounds"] == 1 and "gate_foreign" not in rec


@pytest.mark.git
def test_red_outside_the_diff_with_no_main_answer_is_not_parked(tmp_path):
    # doubt means "not foreign": a main check that cannot tell runs the fix rounds
    rec, calls, _ = _own_red_round(tmp_path, lambda ids: None)
    assert calls[0]["writes_code"] is True
    assert rec["rounds"] == 1 and "gate_foreign" not in rec


@pytest.mark.slow
def test_main_reds_runs_the_ids_on_the_main_tree(tmp_path):
    main = tmp_path / "main"
    (main / "tests").mkdir(parents=True)
    (main / "tests" / "test_other.py").write_text(
        "import pytest\n\n\ndef test_x():\n    pass\n\n\n"
        "@pytest.mark.parametrize('v', ['a-b'])\ndef test_y(v):\n    assert 0\n",
        newline="\n")
    (main / "tests" / "test_broken.py").write_text("import no_such_module_al\n",
                                                   newline="\n")
    ids = ["tests/test_other.py::test_x", "tests/test_other.py::test_y[a-b]"]
    assert al_loop.main_reds(main, ids) == {"tests/test_other.py::test_y[a-b]"}
    assert al_loop.main_reds(main, ids[:1]) == set()
    assert al_loop.main_reds(main, ["tests/test_broken.py"]) == {"tests/test_broken.py"}
    # no answer: the file is gone on main, no id, or the run cannot start
    assert al_loop.main_reds(main, ["tests/test_gone.py::t"]) is None
    assert al_loop.main_reds(main, []) is None
    assert al_loop.main_reds(tmp_path / "nowhere", ids) is None


# ---------------------------------------------------------------- LOOP-TRUNC: long reds

SLOW = ("Failed: slow-test budget: the test took 1.79 s, over the 1.50 s ceiling "
        "for an unmarked test under parallel load; mark it slow or make it faster "
        "(tests/slow_budget.py, research 0049)")
TRUNC_IDS = [f"tests/test_price_{i:02d}.py::test_budget_case_number_{i}" for i in range(12)]


def _suite_output(ids=TRUNC_IDS, timing_lines=40):
    """What tools/suite_run.py prints for a red phase 1 and a green timing
    phase: the 12 FAILED lines sit far from the end of the output."""
    lines = ["suite_run: phase parallel: -m pytest -q -m not timing -n 8 --dist loadgroup",
             "bringing up nodes...", "..F...F..." * 30,
             "=" * 20 + " FAILURES " + "=" * 20]
    lines += [f"E   {SLOW}" for _ in range(20)]
    lines += ["=" * 28 + " short test summary info " + "=" * 28]
    lines += [f"FAILED {t} - {SLOW}" for t in ids]
    lines += [f"{len(ids)} failed, 1900 passed, 12 skipped in 80.12s (0:01:20)",
              "suite_run: phase parallel exit 1",
              "suite_run: phase timing: -m pytest -q -m timing"]
    lines += ["." * 70 for _ in range(timing_lines)]
    lines += ["41 passed, 1912 deselected in 30.05s", "suite_run: phase timing exit 0"]
    return "\n".join(lines) + "\n"


def _suite_detail(stdout):
    return "python tools/suite_run.py rc=1\n" + al_loop.gate_tail(stdout, "", pytest=True)


def test_truncated_12_failure_red_names_every_id():
    detail = _suite_detail(_suite_output())
    # the plain tail is cut before the FAILED lines: the ids block carries them
    plain = "python tools/suite_run.py rc=1\n" + al_loop.gate_tail(_suite_output(), "")
    assert loop_gatefail.foreign_only(plain, {"web/slots.js"}) == []
    assert loop_gatefail.foreign_only(detail, {"web/slots.js"}) == TRUNC_IDS
    assert loop_gatefail.foreign_only(detail, {"tests/test_price_03.py"}) == []
    assert loop_gatefail.gate_unknown(detail) is False
    # the gate cache keeps the ids too (it stores only a short tail otherwise)
    kept = loop_gatefail.keep_ids(detail, 300)
    assert loop_gatefail.foreign_only(kept, {"web/slots.js"}) == TRUNC_IDS
    assert kept.splitlines()[0] == "python tools/suite_run.py rc=1"


def test_red_with_no_parsable_ids_is_gate_unknown():
    out = "suite_run: phase parallel: x\nworker crashed\nsuite_run: phase parallel exit 3\n"
    detail = _suite_detail(out)
    assert loop_gatefail.foreign_only(detail, set()) == []
    assert loop_gatefail.gate_unknown(detail) is True
    # no ids block at all (npm, leak sweep, an old cached verdict): normal rounds
    assert loop_gatefail.gate_unknown("npm test --prefix app rc=1\nnot ok 1") is False
    assert loop_gatefail.gate_unknown(FOREIGN) is False
    # an infrastructure red is not parked here (the gate cache never keeps it)
    infra = "python tools/suite_run.py rc=3\nSUITE-GATE: no suite slot free\n" + \
        al_loop.gate_tail("", "", pytest=True)
    assert loop_gatefail.gate_unknown(infra) is False


@pytest.mark.git
def test_truncated_12_failure_red_outside_the_diff_parks_at_round_0(tmp_path):
    root, wt = git_world(tmp_path)
    items = al_loop.Items(root)
    items.put(dict(items.get("012"), finished=al_loop.iso(NOW - 3600)))
    detail = _suite_detail(_suite_output())
    sp = FakeSpawn()
    al_loop.tick(deps=review_deps(root, sp, gates=lambda cwd: (False, detail),
                                  main_reds=lambda ids: set(ids)), no_push=True)
    rec = al_loop.Items(root).get("012")
    assert sp.calls == []
    assert rec["state"] == "adjudicate" and rec["rounds"] == 0
    assert rec["gate_foreign"] == TRUNC_IDS


@pytest.mark.git
def test_red_with_no_ids_parks_as_gate_unknown_at_round_0(tmp_path):
    root, wt = git_world(tmp_path)
    items = al_loop.Items(root)
    items.put(dict(items.get("012"), finished=al_loop.iso(NOW - 3600)))
    detail = _suite_detail("suite_run: phase parallel exit 3\n")
    sp = FakeSpawn()
    al_loop.tick(deps=review_deps(root, sp, gates=lambda cwd: (False, detail)), no_push=True)
    rec = al_loop.Items(root).get("012")
    assert sp.calls == []
    assert rec["state"] == "adjudicate" and rec["rounds"] == 0
    assert rec["gate_unknown"] is True and "gate-unknown" in rec["error"]


@pytest.mark.git
def test_no_second_fix_round_on_an_unchanged_tree(tmp_path):
    root, wt = git_world(tmp_path)
    (wt / "tests").mkdir()
    (wt / "tests" / "test_feature.py").write_text("def test_a():\n    pass\n", newline="\n")
    red = ("python -m pytest -q rc=1\n"
           "FAILED tests/test_feature.py::test_a - assert 0\n"
           "1 failed, 3 passed in 0.40s\n")
    sp = FakeSpawn([{"rc": 0}, {"rc": 0}, {"rc": 0}])  # the fix lane changes nothing
    al_loop.tick(deps=review_deps(root, sp, gates=lambda cwd: (False, red)), no_push=True)
    rec = al_loop.Items(root).get("012")
    assert len(sp.calls) == 1 and sp.calls[0]["writes_code"] is True
    assert rec["rounds"] == 1 and rec["state"] == "adjudicate"
    assert rec["gate_unchanged"] is True
