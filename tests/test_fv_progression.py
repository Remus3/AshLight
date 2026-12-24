"""FV-PROGRESSION (decision 0102, operator order 2026-11-29): feature verify of
Progression and the build view end to end on the demo instance (decision
0049).

One real `python -m server.al --demo <copy> --port 0` core for the module,
under a tmp sidecar. The fixture folder is copied to tmp_path first so a
level-up line can be appended without touching the tracked fixture. The
demo has web data off, so the synthetic tree export
(tests/progression_fixtures.py) and a synthetic repoe-fork shaped gems
snapshot are written into the demo's own scratch runtime cache, the same
place a real core's snapshot tool fills. Each test is one feature row of
docs/ops/feature-verify/FV-PROGRESSION.md.
"""

import json
import shutil
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import progression_fixtures as pf  # noqa: E402
from capture_util import FIXTURE  # noqa: E402
from demo_kit import Demo  # noqa: E402

from server.al.theorycraft import codec  # noqa: E402

pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_progression")]

FIX = ROOT / "tests" / "fixtures" / "uncut_gems"
UNCUT_SKILL_10 = (FIX / "uncut_skill_10.txt").read_text(encoding="ascii")
CHAR = "Demowisp"


def _gem(name, tier=None, need=None, support=False):
    doc = {"base_item": {"display_name": name, "release_state": "released",
                         "id": "Metadata/Items/Gems/" + name.replace(" ", "")},
           "is_support": support, "tags": ["support"] if support else ["spell"],
           "per_level": {str(i): {"requirements": {"level": i * 3}} for i in range(1, 21)}}
    if tier is not None:
        doc["crafting_level"] = tier
    if need is not None:
        doc["requirements"] = {"level": need}
    return doc


# synthetic, names invented (decision 0094 / 0095 fixture rule)
GEMS_DOC = {
    "Metadata/Items/Gems/SkillGemEmberBolt": _gem("Ember Bolt", tier=1, need=1),
    "Metadata/Items/Gems/SkillGemFrostLance": _gem("Frost Lance", tier=5, need=7),
    "Metadata/Items/Gems/SupportGemSharpEdge": _gem("Sharp Edge", tier=2, need=1,
                                                    support=True),
}

TREE = pf.tree()
NODES = pf.path_from_start(TREE, 30)
SPECS = [("Level 1-6", NODES[:5]), ("Level 7-20", NODES[:15]), ("Level 21-40", NODES)]
SKILLS = [[("Ember Bolt", "EmberBoltPlayer", 3), ("Sharp Edge", "SupportSharpEdgePlayer", 1)],
          [("Frost Lance", "FrostLancePlayer", 1)]]
BUILD_XML = pf.build_xml(TREE, NODES, specs=SPECS, skills=SKILLS)


class Probe(Demo):
    def ok(self, method, path, body=None):
        status, doc, _ = self.call(method, path, body)
        assert status == 200, f"{method} {path} -> {status}: {str(doc)[:300]}"
        return doc

    def state(self):
        return self.call("GET", "/api/state")[1]

    def prog(self):
        return self.ok("GET", "/api/progression")

    def append(self, line):
        with open(self.log, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(line + "\n")


def _stamp():
    return time.strftime("%Y/%m/%d %H:%M:%S")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    base = tmp_path_factory.mktemp("fv_progression")
    fixture = base / "demo"
    shutil.copytree(FIXTURE, fixture)
    d = Probe(base / "sidecar", fixture)
    d.log = fixture / "Client.txt"
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        assert d.wait_for(lambda: d.call("GET", "/api/health")[1].get("tailing"), 60), \
            "the demo core never tailed: " + " | ".join(d.seen[-20:])
        assert d.wait_for(lambda: d.state().get("level") == 6), "demo level is not 6"
        cache = d.scratch / "runtime" / "gamedata"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "skilltree.json").write_text(json.dumps(pf.tree_doc()), encoding="utf-8")
        (cache / "gems.json").write_text(json.dumps(GEMS_DOC), encoding="utf-8")
        yield d
    finally:
        d.stop()


def test_hello_proves_the_demo_core(demo):
    """Step 2: the core is proved by the hello handshake before anything
    else is sent (decision 0054)."""
    from server.al import hello
    hello.forget()
    assert hello.verify(demo.port, demo.token, opener=hello.NO_PROXY_OPENER) is True
    assert hello.verify(demo.port, "0" * 32, opener=hello.NO_PROXY_OPENER) is not True


def test_f1_pob_code_paste_and_decode(demo):
    code = codec.encode(BUILD_XML)
    assert codec.decode(code) == BUILD_XML
    demo.ok("POST", "/api/build-code", {"code": code})
    assert demo.wait_for(lambda: demo.state()["build"].get("loaded")), "build never loaded"
    doc = demo.ok("GET", "/api/build")
    assert "Ember Bolt" in json.dumps(doc), str(doc)[:400]


def test_f2_progression_tree_and_next_up(demo):
    m = demo.wait_for(lambda: (lambda p: p if (p.get("counts") or {}).get("have") else None)(
        demo.prog()), 30)
    assert m, "no Progression model with tree nodes: " + str(demo.prog())[:400]
    assert m["source"] == "pob"
    assert m["counts"]["have"] == 5, m["counts"]
    assert m["next"], "empty Next up strip"
    assert m["next"][0] == {"kind": "passive", "text": "Next tree: 10 more passives"}
    tview = m["tree"]
    assert tview["n"] and tview["e"], "the tree view carries no nodes or links"
    have = [r for r in tview["n"] if r[4] != "o"]
    assert len(have) >= 5, tview["n"][:10]


def test_f6_active_build_pick_pasted(demo):
    view = demo.ok("GET", "/api/build-source")
    assert view["use"] == "pasted"
    demo.ok("POST", "/api/build-source", {"use": "pasted"})
    status, doc, _ = demo.call("POST", "/api/build-source", {"use": "kindler", "id": "nope"})
    assert status != 200 or not doc.get("saved"), str(doc)[:300]
    assert demo.ok("GET", "/api/build-source")["use"] == "pasted"


def _where(doc, needle, path=""):
    """the snapshot key paths whose value text holds needle"""
    if isinstance(doc, dict):
        return [p for k, v in doc.items() for p in _where(v, needle, f"{path}/{k}")]
    if isinstance(doc, list):
        return [p for i, v in enumerate(doc) for p in _where(v, needle, f"{path}[{i}]")]
    return [path] if isinstance(doc, str) and needle in doc else []


@pytest.fixture(scope="module")
def leveled_up(demo):
    """one level-up line 6 -> 7 appended to the demo's copied log"""
    demo.append(f"{_stamp()} 99001 1a2b3c4d [INFO Client 5150] : "
                f"{CHAR} (Sorceress) is now level 7")
    assert demo.wait_for(lambda: demo.state().get("level") == 7, 30), "level-up not read"
    return demo


def test_f3_tree_spec_follows_the_level_up(leveled_up):
    demo = leveled_up
    m = demo.wait_for(lambda: (lambda p: p if p["counts"].get("have") == 15 else None)(
        demo.prog()), 10)
    assert m, "spec did not follow the level: " + str(demo.prog().get("counts"))
    assert "Level 7-20" in (m.get("source_line") or "")
    assert m["next"][0] == {"kind": "passive", "text": "Next tree: 15 more passives"}


def test_f4_gem_unlock_card_row_and_step(leveled_up):
    demo = leveled_up
    st = demo.wait_for(lambda: (lambda s: s if _where(s.get("card"), "Frost Lance")
                                else None)(demo.state()), 10)
    assert st, "no gem unlock card in the card slot: " + str(
        _where(demo.state(), "Frost Lance"))
    assert _where(st.get("recent_events"), "Frost Lance"), "no Recent row"
    m = demo.prog()
    assert any(s["kind"] == "gem-unlock" and "Frost Lance" in s["text"] for s in m["next"]), \
        m["next"]


def test_f5_uncut_gem_advice(leveled_up):
    demo = leveled_up
    demo.ok("POST", "/api/eval", {"item": UNCUT_SKILL_10})
    st = demo.wait_for(lambda: (lambda s: s if _where(s.get("eval"), "Ember Bolt")
                                else None)(demo.state()), 10)
    assert st, "no uncut gem advice naming Ember Bolt: " + json.dumps(
        demo.state().get("eval"))[:600]


def test_f7_rotation_holder_in_region_i(demo):
    """Calc off in the demo: the Rotation holder publishes and shows its
    one calc-off sentence (decision 0100); the region I swap itself is
    test_play_rotation.py."""
    doc = demo.ok("GET", "/api/rotation")
    assert doc.get("state") == "off", str(doc)[:300]
    snap = demo.state().get("rotation") or {}
    assert snap.get("show") is True and snap.get("state") == "off", snap
    assert snap.get("rows") == ["Rotation needs the calc component: Settings, Checks."], snap


def test_every_filed_fix_row_lints_clean():
    """Each FIX-FV-PROGRESSION-<n> id the feature verify record names is a
    row of ROADMAP.md or docs/roadmap/new|archive, and a row file still in
    new/ lints clean."""
    import re
    sys.path.insert(0, str(ROOT / "tools"))
    import roadmap
    rec = (ROOT / "docs" / "ops" / "feature-verify" / "FV-PROGRESSION.md").read_text(
        encoding="ascii")
    ids = set(re.findall(r"FIX-FV-PROGRESSION-\d+", rec))
    rows = {r["id"] for r in roadmap.load_rows(ROOT)} | roadmap.used_ids(ROOT)
    assert ids <= rows, sorted(ids - rows)
    for iid in ids:
        f = ROOT / "docs" / "roadmap" / "new" / f"{iid}.md"
        if f.is_file():
            rel = f"docs/roadmap/new/{iid}.md"
            assert roadmap.new_file_problems(rel, f.read_text(encoding="ascii")) == []


def test_f6_kindler_choice_without_tree_ids_keeps_the_pasted_build(demo):
    """A calc-off Generate gives one unscored template; choosing it is
    saved, but the demo has no real GGG tree export (web data off, decision
    0009), so the stage cannot be composed and the pasted build stays in
    use, truthfully reported as waiting on the tree (decision 0096,
    FIX-FV-KINDLER-1; the composed override is test_build_source.py)."""
    doc = demo.ok("POST", "/api/gen-builds", {"op": "add"})
    tid = doc["tabs"][-1]["id"]
    demo.ok("POST", "/api/kindler-generate", {"id": tid, "op": "generate"})
    r = demo.wait_for(lambda: (lambda d: d if d["state"] == "done" else None)(
        demo.ok("POST", "/api/kindler-generate", {"id": tid, "op": "read"})), 60)
    assert r and r["result"]["scored"] is False and r["result"]["best"], str(r)[:300]
    status, c, _ = demo.call("POST", "/api/build-source", {"use": "kindler", "id": tid})
    assert status == 200 and c.get("saved") is True, str(c)[:300]
    view = demo.ok("GET", "/api/build-source")
    # FIX-FV-KINDLER-1: the kept choice now says it waits on the tree export
    assert view["use"] == "pasted" and view["waiting"] == "tree", view
    assert view["tab"] == tid and view["offer"] is None, view
    assert demo.prog()["source"] == "pob"
    demo.ok("POST", "/api/build-source", {"use": "pasted"})
