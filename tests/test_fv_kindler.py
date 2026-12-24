"""FV-KINDLER (decision 0102, operator order 2026-11-29): feature verify of
Kindler end to end on the demo instance (decision 0049).

One real `python -m server.al --demo tests/fixtures/demo --port 0` core for
the module, under a tmp sidecar (never the live core, config/local.json or
the live Client.txt). The core is proven with the hello handshake
(decision 0054) before any token-gated call. Each test is one probe row of
docs/ops/feature-verify/FV-KINDLER.md: the tabs (add, set, rename, move,
close), Generate and its plan (the demo has the calc off, so one unscored
template, decision 0081 point 5) and Use Kindler plan for Play (decision
0096). The unit-level rows (templates, the 12-candidate cap, support fit,
weapon base, gem variants) are proven by the named area test files.
"""

import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ci_timing import ci_scale  # noqa: E402
from demo_kit import Demo  # noqa: E402

from server.al import hello  # noqa: E402

pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_kindler")]


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    d = Demo(tmp_path_factory.mktemp("fv_kindler") / "sidecar")
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        alive = d.wait_for(lambda: d.call("GET", "/api/health")[0] == 200, 60)
        assert alive, "the demo core never answered: " + " | ".join(d.seen[-20:])
        yield d
    finally:
        d.stop()


def ok(demo, method, path, body=None):
    status, doc, _ = demo.call(method, path, body)
    assert status == 200, (method, path, status, str(doc)[:300])
    return doc


def new_tab(demo, **fields):
    tabs = ok(demo, "POST", "/api/gen-builds", dict({"op": "add"}, **fields))["tabs"]
    return tabs[-1]["id"]


def generated(demo, tid):
    ans = ok(demo, "POST", "/api/kindler-generate", {"id": tid, "op": "generate"})
    assert ans["state"] in ("started", "done", "running"), ans
    deadline = time.monotonic() + ci_scale(60)
    while time.monotonic() < deadline:
        ans = ok(demo, "POST", "/api/kindler-generate", {"id": tid, "op": "read"})
        if ans["state"] == "done" and ans["result"] is not None:
            return ans["result"]
        if ans["state"] == "none":  # another tab's run held the engine
            ok(demo, "POST", "/api/kindler-generate", {"id": tid, "op": "generate"})
        time.sleep(0.2)
    pytest.fail("Generate never finished: " + str(ans)[:300])


def test_hello_proves_the_demo_core(demo):
    hello.forget(demo.port)
    assert hello.verify(demo.port, demo.token)
    assert not hello.verify(demo.port, demo.token + "x")


def test_tabs_add_set_rename_move_close(demo):
    a = new_tab(demo)
    b = new_tab(demo)
    doc = ok(demo, "POST", "/api/gen-builds",
             {"op": "set", "id": a, "toggles": {"melee": "yes"}, "follow": False})
    tab = next(t for t in doc["tabs"] if t["id"] == a)
    assert tab["toggles"]["melee"] == "yes" and tab["follow"] is False
    doc = ok(demo, "POST", "/api/gen-builds", {"op": "rename", "id": a, "label": "X" * 32})
    assert next(t for t in doc["tabs"] if t["id"] == a)["label"] == "X" * 32
    doc = ok(demo, "POST", "/api/gen-builds", {"op": "rename", "id": a, "label": "Y" * 40})
    assert next(t for t in doc["tabs"] if t["id"] == a)["label"] == "Y" * 32  # cut at 32
    ids = [t["id"] for t in ok(demo, "POST", "/api/gen-builds",
                               {"op": "move", "id": b, "dir": "left"})["tabs"]]
    assert ids.index(b) < ids.index(a)
    ids = [t["id"] for t in ok(demo, "POST", "/api/gen-builds",
                               {"op": "close", "id": b})["tabs"]]
    assert b not in ids and a in ids
    ok(demo, "POST", "/api/gen-builds", {"op": "close", "id": a})


def test_tabs_cap_at_six(demo):
    view = ok(demo, "GET", "/api/gen-builds")
    made = []
    while len(view["tabs"]) < 6:
        made.append(new_tab(demo))
        view = ok(demo, "GET", "/api/gen-builds")
    status, doc, _ = demo.call("POST", "/api/gen-builds", {"op": "add"})
    assert status == 400, doc
    for tid in made:
        ok(demo, "POST", "/api/gen-builds", {"op": "close", "id": tid})


def test_generate_calc_off_gives_one_unscored_template(demo):
    tid = new_tab(demo)
    try:
        doc = generated(demo, tid)
        assert doc["scored"] is False and doc["partial"] is False
        assert len(doc["candidates"]) == 1, doc
        best = doc["best"]
        assert best["template"] and best["stage"]
        assert "dps" not in best and "ehp" not in best
        again = generated(demo, tid)
        assert again["best"] == best  # the same answer twice
    finally:
        ok(demo, "POST", "/api/gen-builds", {"op": "close", "id": tid})


def test_plan_after_generate_has_stages_and_pages(demo):
    tid = new_tab(demo)
    try:
        assert ok(demo, "POST", "/api/kindler-generate",
                  {"id": tid, "op": "plan"})["state"] == "none"
        generated(demo, tid)
        ans = ok(demo, "POST", "/api/kindler-generate", {"id": tid, "op": "plan"})
        assert ans["state"] == "done", str(ans)[:300]
        plan = ans["plan"]
        assert plan["stages"], str(plan)[:300]
        assert ans["focus"] == "calc_off"
        stage = plan["stages"][0]
        assert stage.get("skills"), str(stage)[:300]
        for link in (s for sk in stage["skills"] for s in sk.get("supports") or []):
            assert link.get("applies") is None  # calc off: PoB never asked
    finally:
        ok(demo, "POST", "/api/gen-builds", {"op": "close", "id": tid})


def test_generate_refuses_a_bad_request(demo):
    assert demo.call("POST", "/api/kindler-generate", {"id": "nope", "op": "generate"})[0] == 400
    assert demo.call("POST", "/api/kindler-generate", {"id": "x", "op": "boom"})[0] == 400
    assert demo.call("POST", "/api/kindler-generate", {"id": "x"}, token=False)[0] in (401, 403)


def _chosen_tabs(src):
    """The Kindler tabs some character has in use, from source.json."""
    chars = json.loads(src.read_text(encoding="utf-8"))["chars"]
    return {c["tab"] for c in chars.values()}


def test_use_kindler_plan_choice_is_kept_and_undone(demo):
    tid = new_tab(demo)
    try:
        refused = demo.call("POST", "/api/build-source", {"use": "kindler", "id": tid})
        assert refused[0] == 400 and refused[1].get("reason") == "no_result", refused[1]
        generated(demo, tid)
        view = ok(demo, "POST", "/api/build-source", {"use": "kindler", "id": tid})
        assert view.get("saved") is True, view
        src = demo.scratch / "runtime" / "build" / "source.json"
        assert tid in _chosen_tabs(src)
        view = ok(demo, "POST", "/api/build-source", {"use": "pasted"})
        assert view.get("use") == "pasted" and view.get("saved") is True, view
        # the choice is gone; "made" (decision 0096) still names the plan's character
        assert tid not in _chosen_tabs(src)
    finally:
        ok(demo, "POST", "/api/gen-builds", {"op": "close", "id": tid})


def test_use_kindler_plan_for_play_takes_effect_or_says_why(demo):
    tid = new_tab(demo)
    try:
        generated(demo, tid)
        view = ok(demo, "POST", "/api/build-source", {"use": "kindler", "id": tid})
        assert view.get("use") == "kindler" or view.get("waiting"), view
    finally:
        ok(demo, "POST", "/api/build-source", {"use": "pasted"})
        ok(demo, "POST", "/api/gen-builds", {"op": "close", "id": tid})
