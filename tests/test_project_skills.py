"""The project skills (.claude/skills): what they name exists, and their own
scripts do what the text says. The live halves (a browser, PoB) are run by
hand; tests/test_shots.py and the live calc tests cover the tools they call."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".claude" / "skills"
FILES = sorted(SKILLS.glob("*/SKILL.md"))
REPO_PATH = re.compile(r"(?<![\w/.<>-])((?:\.claude|tools|ops|docs|tests|app)/[\w./-]+\.\w+)")


def _load(rel):
    spec = importlib.util.spec_from_file_location("skill_" + Path(rel).stem, SKILLS / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.parent.name)
def test_skill_header_and_named_files(path):
    text = path.read_text(encoding="ascii")
    head = re.match(r"---\nname: ([a-z-]+)\ndescription: (.+)\n---\n", text)
    assert head and head[1] == path.parent.name
    assert len(head[2]) <= 1536  # Claude Code cuts a longer one in its listing
    named = {m.rstrip(".") for m in REPO_PATH.findall(text)}
    assert named
    assert [p for p in sorted(named) if not (ROOT / p).exists()] == []


def test_there_are_at_most_four_skills():
    assert 1 <= len(FILES) <= 4


HOUR = 3600.0
NOW = 1_800_000_000.0


def _hold(root, prefixes, age_h, **more):
    p = root / "ops" / "loop" / "control" / "wave_owned.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    stamp = _load("package/claim.py").iso(NOW - age_h * HOUR)
    p.write_text(json.dumps({"wave": 7, "prefixes": prefixes, "time": stamp, **more}, indent=1),
                 encoding="ascii")
    return p, stamp


def _doc(p):
    return json.loads(p.read_text(encoding="ascii"))


def test_claim_adds_new_paths_and_keeps_the_rest(tmp_path):
    claim = _load("package/claim.py")
    p, _ = _hold(tmp_path, ["web", "a/b.py"], 1, note="kept")
    rows, _ = claim.claim(tmp_path, "one", ["web/app.js", "a/b.py", "a/b.pyx"], NOW)
    assert rows == [("web/app.js", True), ("a/b.py", True), ("a/b.pyx", False)]
    doc = _doc(p)
    assert doc["prefixes"][:2] == ["web", "a/b.py"] and "a/b.pyx" in doc["prefixes"]
    assert (doc["wave"], doc["note"], doc["time"]) == (7, "kept", claim.iso(NOW))
    assert list(p.parent.iterdir()) == [p]


def test_claim_of_held_paths_leaves_the_time_alone(tmp_path):
    claim = _load("package/claim.py")
    p, old = _hold(tmp_path, ["web", "a.py"], 47)
    claim.claim(tmp_path, "one", ["web/app.js", "a.py"], NOW)
    assert _doc(p)["time"] == old


def test_claim_replaces_a_stale_hold_instead_of_reviving_it(tmp_path):
    claim = _load("package/claim.py")
    p, _ = _hold(tmp_path, ["web", "a.py"], 49)
    rows, note = claim.claim(tmp_path, "one", ["a.py"], NOW)
    assert rows == [("a.py", False)] and "49 h old" in note
    assert _doc(p)["prefixes"] == ["a.py"] and _doc(p)["wave"] is None


def test_claim_starts_a_hold_file_and_the_last_release_removes_it(tmp_path):
    claim = _load("package/claim.py")
    claim.claim(tmp_path, "one", ["a.py"], NOW)
    p = tmp_path / claim.HOLD_REL
    assert _doc(p)["prefixes"] == ["a.py"]
    assert claim.release(tmp_path, "one", [], NOW) == (["a.py"], [])
    assert not p.exists()


def test_claim_refuses_an_unreadable_hold_file(tmp_path):
    claim = _load("package/claim.py")
    p, _ = _hold(tmp_path, ["web"], 1)
    p.write_text('{"wave": 7, "pref', encoding="ascii")
    with pytest.raises(ValueError):
        claim.claim(tmp_path, "one", ["a.py"], NOW)
    assert p.read_text(encoding="ascii") == '{"wave": 7, "pref'


def test_an_old_claim_of_one_branch_ends_while_the_file_stays_fresh(tmp_path):
    claim = _load("package/claim.py")
    p, _ = _hold(tmp_path, ["web"], 1)
    claim.claim(tmp_path, "gone", ["a.py"], NOW)
    claim.claim(tmp_path, "one", ["b.py"], NOW + 40 * HOUR)
    claim.claim(tmp_path, "one", ["c.py"], NOW + 49 * HOUR)
    assert _doc(p)["prefixes"] == ["web", "b.py", "c.py"]


def test_release_drops_only_the_callers_own_paths(tmp_path):
    claim = _load("package/claim.py")
    p, old = _hold(tmp_path, ["web", "hand.py"], 1)
    claim.claim(tmp_path, "one", ["a.py", "both.py", "web/x.js"], NOW)
    claim.claim(tmp_path, "two", ["both.py", "b.py"], NOW)
    assert claim.release(tmp_path, "one", [], NOW + 5) == (["a.py", "web/x.js"], ["both.py"])
    assert _doc(p)["prefixes"] == ["web", "hand.py", "both.py", "b.py"]
    assert _doc(p)["time"] == claim.iso(NOW)
    # named paths: an entry no branch recorded goes, another branch's stays
    assert claim.release(tmp_path, "one", ["hand.py", "b.py", "web/y.js"], NOW + 5) == (
        ["hand.py"], ["b.py", "web/y.js"])
    assert claim.release(tmp_path, "two", [], NOW + 5) == (["both.py", "b.py"], [])
    assert _doc(p)["prefixes"] == ["web"]


def test_a_hand_written_entry_outlives_one_branchs_release(tmp_path):
    claim = _load("package/claim.py")
    p, _ = _hold(tmp_path, ["x.py", "solo.py"], 1)
    for branch in ("one", "two"):
        assert claim.claim(tmp_path, branch, ["x.py"], NOW)[0] == [("x.py", True)]
    assert {b for b, held in _doc(p)["claims"].items() if "x.py" in held} == {
        "one", "two", claim.HAND}
    assert claim.release(tmp_path, "one", ["x.py"], NOW) == ([], ["x.py"])
    assert claim.release(tmp_path, "two", [], NOW) == ([], ["x.py"])
    assert "x.py" in _doc(p)["prefixes"]
    # the hand hold has no age of its own: only the file's age or a release ends it
    claim.claim(tmp_path, "one", ["b.py"], NOW + 40 * HOUR)
    claim.claim(tmp_path, "one", ["c.py"], NOW + 60 * HOUR)
    assert "x.py" in _doc(p)["prefixes"]
    assert claim.release(tmp_path, claim.HAND, ["x.py"], NOW) == (["x.py"], [])
    assert _doc(p)["prefixes"] == ["solo.py", "b.py", "c.py"]


def test_renew_moves_only_the_callers_own_claims(tmp_path):
    claim = _load("package/claim.py")
    p, _ = _hold(tmp_path, ["web"], 1)
    claim.claim(tmp_path, "one", ["a.py", "a2.py"], NOW)
    claim.claim(tmp_path, "two", ["b.py"], NOW + 10 * HOUR)
    later = NOW + 40 * HOUR
    assert claim.renew(tmp_path, "one", ["a.py", "b.py"], later) == (["a.py"], ["b.py"])
    doc = _doc(p)
    assert doc["claims"] == {"one": {"a.py": claim.iso(later), "a2.py": claim.iso(NOW)},
                             "two": {"b.py": claim.iso(NOW + 10 * HOUR)}}
    assert doc["time"] == claim.iso(later) and doc["prefixes"] == ["web", "a.py", "a2.py", "b.py"]
    claim.claim(tmp_path, "one", ["c.py"], NOW + 70 * HOUR)
    assert _doc(p)["prefixes"] == ["web", "a.py", "c.py"]


def test_renew_ends_nothing_new_and_revives_no_stale_file(tmp_path):
    claim = _load("package/claim.py")
    p, old = _hold(tmp_path, ["web"], 1)
    assert claim.renew(tmp_path, "one", [], NOW) == ([], [])
    assert _doc(p)["time"] == old
    claim.claim(tmp_path, "one", ["a.py"], NOW)
    claim.claim(tmp_path, "two", ["b.py"], NOW)
    late = NOW + 60 * HOUR
    assert claim.renew(tmp_path, "one", [], late) == (["a.py"], [])
    assert _doc(p)["prefixes"] == ["a.py"] and _doc(p)["wave"] is None


def test_claim_refuses_a_path_outside_the_repo():
    claim = _load("package/claim.py")
    assert claim.clean("server\\al\\core.py") == "server/al/core.py"
    for bad in ("/etc/x", "C" + ":/x", "../x", ""):
        with pytest.raises(ValueError):
            claim.clean(bad)


def test_compare_edits_only_the_active_item_set():
    compare = _load("pob-compare/compare.py")
    xml = ('<PathOfBuilding2><Items activeItemSet="2"><Item id="1">\nold\n</Item>'
           '<ItemSet id="1"><Slot name="Ring 1" itemId="1"/></ItemSet>'
           '<ItemSet id="2"><Slot name="Ring 1" itemId="1"/><Slot name="Belt" itemId="1"/>'
           '</ItemSet></Items></PathOfBuilding2>')
    out = compare.with_items(xml, {"Ring 1": "new & <x>", "Belt": None})
    first, second = re.findall(r"<ItemSet.*?</ItemSet>", out, re.S)
    assert first == '<ItemSet id="1"><Slot name="Ring 1" itemId="1"/></ItemSet>'
    assert second == ('<ItemSet id="2"><Slot name="Ring 1" itemId="9001"/>'
                      '<Slot name="Belt" itemId="0"/></ItemSet>')
    assert '<Item id="9001">\nnew &amp; &lt;x&gt;\n</Item>' in out
    with pytest.raises(ValueError):
        compare.with_items("<PathOfBuilding2/>", {"Belt": None})


def test_quiet_waits_for_the_gate_and_gives_up_at_the_deadline():
    quiet = _load("package/quiet.py")
    now, rows = [0.0], ["suite_run.py", "suite_run.py", None]
    slow = {"clock": lambda: now[0], "sleep": lambda s: now.__setitem__(0, now[0] + s)}
    assert quiet.wait_free(60, probe=lambda: rows.pop(0), **slow)
    assert now[0] == 2 * quiet.POLL_S
    assert not quiet.wait_free(60, probe=lambda: "suite_run.py", **slow)


def test_quiet_starts_nothing_when_the_gate_cannot_be_read(monkeypatch):
    quiet = _load("package/quiet.py")

    def broken(*_):
        raise OSError("gate folder")
    monkeypatch.setattr(quiet.gate, "gate_state", broken)
    assert quiet.main(["--", sys.executable, "-c", "raise SystemExit(9)"]) == 3


def test_quiet_names_a_missing_command(monkeypatch, capsys):
    quiet = _load("package/quiet.py")
    monkeypatch.setattr(quiet, "enter", lambda *_: True)  # never the live gate
    assert quiet.main(["--", "no-such-command"]) == 127
    assert "no-such-command" in capsys.readouterr().err


def test_quiet_takes_a_half_written_slot_for_busy(tmp_path, monkeypatch):
    quiet = _load("package/quiet.py")
    monkeypatch.setattr(quiet.gate, "gate_dir", lambda *_: tmp_path)
    assert quiet.holder() is None
    slot = tmp_path / "slot-0.lock"
    slot.write_text('{"cmd": "x", "tr', encoding="ascii")
    assert quiet.holder()
    waits = []

    def written(s):
        waits.append(s)
        slot.unlink()
    assert quiet.wait_free(60, sleep=written) and len(waits) == 1


def test_quiet_knows_its_tree_by_the_gates_own_name(monkeypatch):
    quiet = _load("package/quiet.py")
    row = {"tree": quiet.gate.tree_name(str(ROOT)), "label": "suite_run.py"}
    state = {"holders": [{"tree": "Another", "label": "x"}]}
    monkeypatch.setattr(quiet.gate, "gate_state", lambda *_: state)
    assert quiet.holder() is None
    state["holders"].append(row)
    assert quiet.holder() == "suite_run.py"


def test_scripts_that_start_a_browser_or_pob_ask_the_gate_first():
    for rel, start in (("demo-ui/look.py", "shots.DemoChild("),
                       ("pob-compare/compare.py", "bridge.Bridge.from_component()")):
        text = (SKILLS / rel).read_text(encoding="ascii")
        assert 0 < text.index("if not quiet.enter():") < text.index(start), rel
