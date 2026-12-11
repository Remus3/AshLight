"""TEST-RESOLVE-PROMPT: the merge-conflict resolve lane's prompt text.

tools/loop_prompts.py resolve_prompt is what tools/loop_roadmap.py hands a
resolve lane; these tests read its text so a dropped clause fails.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import loop_prompts  # noqa: E402

ITEM = {"id": "ROW-XYZ-7", "label": "ROW-XYZ-7 (build)",
        "keep_ref": "refs/al/keep/lane-ROW-XYZ-7-abc123"}


def _prompt():
    return loop_prompts.resolve_prompt(dict(ITEM))


def test_names_label_and_keep_ref():
    text = _prompt()
    assert ITEM["label"] in text
    assert ITEM["keep_ref"] in text
    assert "git merge --no-ff --no-commit " + ITEM["keep_ref"] in text


def test_says_leave_merge_uncommitted():
    text = _prompt()
    assert "Leave the merge uncommitted" in text
    assert "no conflict marker" in text


def test_includes_no_roadmap_clause():
    assert loop_prompts.NO_ROADMAP.strip()
    assert loop_prompts.NO_ROADMAP in _prompt()


def test_includes_gates_with_resolve_task():
    text = _prompt()
    gates = loop_prompts.GATES.format(task="pROW-XYZ-7-resolve")
    assert gates in text
    assert "ops/loop/control/progress/pROW-XYZ-7-resolve.json" in text
    assert text.endswith(gates)


def test_prompt_is_ascii():
    text = _prompt()
    assert text.isascii()
    assert "\r" not in text


def test_other_ids_change_the_text():
    other = dict(ITEM, id="ROW-OTHER-2", label="ROW-OTHER-2 (data)",
                 keep_ref="refs/al/keep/other")
    text = loop_prompts.resolve_prompt(other)
    assert "pROW-OTHER-2-resolve" in text
    assert "ROW-XYZ-7" not in text
