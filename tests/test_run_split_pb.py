"""RUN-SPLIT-PB (research 0071 section 5, gap 4): a closed act split is
compared with the same character's fastest saved run of that act (decision
0036), else with the fastest saved run of it with any character, labelled
as such, on the overlay act card and in the Run tab. Local only."""

import ast
from pathlib import Path

from server.al import runhistory
from server.al.overlayview import _gap_line
from server.al.text import runview
from server.al.text.overlaycard import CARD_LINE

ROOT = Path(__file__).resolve().parents[1]


def _run(name, started, *splits):
    return {"character": name, "class": "Witch", "started_at": started,
            "deaths": {}, "finished": False,
            "splits": [{"key": k, "label": "Act " + k[1:], "time_s": t}
                       for k, t in splits]}


def _history(tmp_path, *runs):
    h = runhistory.RunHistory(tmp_path / runhistory.FILE_NAME)
    for r in runs:
        assert h.record(r)
    return h


def _row(view, key):
    return next(r for r in view["best"] if r["key"] == key)


def test_the_same_characters_best_wins_over_any_other(tmp_path):
    h = _history(tmp_path, _run("Ash", 1000.0, ("G1", 1200.0)),
                 _run("Bea", 9000.0, ("G1", 600.0)))
    v = h.view(_run("Ash", 50000.0, ("G1", 1300.0)))
    row = _row(v, "G1")
    assert row == {"key": "G1", "label": "Act 1", "best_s": 1200.0,
                   "best_text": "20:00", "delta_s": 100.0}


def test_a_first_finish_uses_the_fastest_run_with_any_character(tmp_path):
    h = _history(tmp_path, _run("Bea", 1000.0, ("G1", 900.0), ("G2", 700.0)),
                 _run("Cid", 9000.0, ("G1", 800.0)),
                 _run("", 20000.0, ("G1", 1500.0)))
    v = h.view(_run("Ash", 50000.0, ("G1", 860.0), ("G2", 640.0)))
    g1, g2 = _row(v, "G1"), _row(v, "G2")
    assert g1["this_run"] is True and g1["delta_s"] is None
    assert g1["any_best_s"] == 800.0 and g1["any_best_text"] == "13:20"
    assert g1["any_delta_s"] == 60.0
    assert g1["any_text"] == "1:00 slower than other chars"
    assert g2["any_best_s"] == 700.0 and g2["any_delta_s"] == -60.0
    assert g2["any_text"] == "1:00 faster than other chars"


def test_no_other_character_means_no_any_comparison(tmp_path):
    h = _history(tmp_path, _run("Bea", 1000.0, ("G2", 700.0)))
    v = h.view(_run("Ash", 50000.0, ("G1", 860.0)))
    row = _row(v, "G1")
    assert row["this_run"] is True
    assert not any(k.startswith("any_") for k in row)


def test_the_same_time_reads_the_same():
    assert runview.any_best_text("0:00", 0.4) == "same as other chars' best"
    assert runview.any_best_text("0:00", -0.6) == "same as other chars' best"


def test_by_character_views_compare_with_the_other_characters(tmp_path):
    h = _history(tmp_path, _run("Ash", 1000.0, ("G1", 900.0)))
    v = h.view(_run("Bea", 50000.0, ("G1", 1000.0)), character="Bea")
    assert _row(v, "G1")["any_delta_s"] == 100.0


class _State:
    def __init__(self, view):
        self.run_history = view


def _split(time_s, partial=False):
    return {"key": "G1", "label": "Act 1", "time_s": time_s, "partial": partial}


def test_the_overlay_act_card_labels_the_any_character_gap(tmp_path):
    h = _history(tmp_path, _run("Bea", 1000.0, ("G1", 800.0)))
    for cur_s, line in ((860.0, "1:00 behind any char"),
                        (740.0, "1:00 ahead of any char"),
                        (800.2, "Ties any char's best")):
        v = h.view(_run("Ash", 50000.0, ("G1", cur_s)))
        got = _gap_line(_State(v), _split(cur_s))
        assert got == line and len(got) <= CARD_LINE and got.isascii()
    # hours still fit the card line
    v = h.view(_run("Ash", 50000.0, ("G1", 800.0 + 7200.0)))
    got = _gap_line(_State(v), _split(800.0 + 7200.0))
    assert got == "2:00:00 behind any char" and len(got) <= CARD_LINE


def test_the_any_character_words_live_in_the_text_module_and_fit():
    from server.al import overlayview
    from server.al.text import overlaycard
    for name in ("ACT_ANY_FASTER", "ACT_ANY_SLOWER", "ACT_ANY_SAME"):
        assert getattr(overlayview, name) is getattr(overlaycard, name), name
        text = getattr(overlaycard, name).format(gap="99:59:59")
        assert text.isascii() and len(text) <= CARD_LINE, name


def test_the_overlay_keeps_the_own_best_words_and_skips_partial(tmp_path):
    h = _history(tmp_path, _run("Ash", 1000.0, ("G1", 800.0)),
                 _run("Bea", 2000.0, ("G1", 100.0)))
    v = h.view(_run("Ash", 50000.0, ("G1", 860.0)))
    assert _gap_line(_State(v), _split(860.0)) == "1:00 behind your best"
    assert _gap_line(_State(v), _split(860.0, partial=True)) == ""


def test_no_other_character_leaves_the_card_line_empty(tmp_path):
    h = _history(tmp_path)
    v = h.view(_run("Ash", 50000.0, ("G1", 860.0)))
    assert _gap_line(_State(v), _split(860.0)) == ""


def test_nothing_is_uploaded():
    # local only: the comparison modules import no network module
    net = {"urllib", "http", "socket", "ssl", "webfetch"}
    for rel in ("server/al/runhistory.py", "server/al/text/runview.py"):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.update((node.module or "").split("."))
                names.update(a.name for a in node.names)
        assert not names & net, (rel, names & net)
