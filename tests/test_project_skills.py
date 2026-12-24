"""The project skills (.claude/skills): what they name exists, and their own
scripts do what the text says. The live halves (a browser, PoB) are run by
hand; tests/test_shots.py and the live calc tests cover the tools they call."""

import importlib.util
import json
import re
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


def test_claim_keeps_the_hold_file_and_adds_only_new_paths(tmp_path):
    claim = _load("package/claim.py")
    hold = tmp_path / "wave_owned.json"
    hold.write_text('{\n "wave": 7,\n "prefixes": [\n  "web",\n  "a/b.py"\n ],\n "time": "old"\n}',
                    encoding="ascii")
    rows = claim.claim(hold, ["web/app.js", "a/b.py", "a/b.pyx"], "now")
    assert rows == [("web/app.js", True), ("a/b.py", True), ("a/b.pyx", False)]
    assert json.loads(hold.read_text("ascii")) == {
        "wave": 7, "prefixes": ["web", "a/b.py", "a/b.pyx"], "time": "now"}
    assert list(tmp_path.iterdir()) == [hold]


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
    monkeypatch.setattr(quiet, "GATE", ROOT / "no_such_gate.py")
    assert quiet.main(["--", "no-such-command"]) == 3


def test_scripts_that_start_a_browser_or_pob_ask_the_gate_first():
    for rel, start in (("demo-ui/look.py", "shots.DemoChild("),
                       ("pob-compare/compare.py", "bridge.Bridge.from_component()")):
        text = (SKILLS / rel).read_text(encoding="ascii")
        assert 0 < text.index("if not quiet.enter():") < text.index(start), rel
