"""TC-ROT-MODEL (decision 0100 item 5): the rotation order built from one
rotation read (theorycraft/rotread.py) and the cached gem snapshot tags.

Keep up: setup skills whose with / without TotalDPS clears decision 0024's
1 percent band, "recast every <PoB Duration, else Cooldown> s" shown raw.
Boss: the highest PoB TotalDPS skill under the boss inputs. Packs: skills
with an Area, Chaining or Projectile snapshot tag by PoB packs TotalDPS,
ties by name. No derived number is shown or stored.
"""

import json
from pathlib import Path

from server.al.text import rotation as words
from server.al.theorycraft import delta, rotation, rotread

ROOT = Path(__file__).resolve().parents[1]


def gems_doc():
    return {
        "Metadata/Items/Gems/SkillGemFrostBomb": {
            "display_name": "Frost Bomb", "tags": ["spell", "area", "cold", "duration"]},
        "Metadata/Items/Gems/SkillGemSpark": {
            "base_item": {"display_name": "Spark"}, "tags": ["spell", "projectile"]},
        "Metadata/Items/Gems/SkillGemArc": {
            "display_name": "Arc", "tags": ["spell", "chaining", "lightning"]},
        "Metadata/Items/Gems/SkillGemFlameWall": {
            "display_name": "Flame Wall", "tags": {"spell": 1, "area": 1}},
        "Metadata/Items/Gems/SkillGemLightningBolt": {
            "display_name": "Lightning Bolt", "tags": ["spell", "lightning"]},
        "Metadata/Items/Gems/SkillGemOld": {
            "display_name": "Old Nova", "tags": ["area"],
            "base_item": {"release_state": "unreleased"}},
    }


def skill(group, name, packs, boss=None):
    return {"group": group, "name": name, "packs": packs, "boss": boss}


def read_doc(state="final", boss="Boss", why=""):
    return {
        "state": state, "why": why, "loads": 9, "boss": boss, "exposure": ["Cold"],
        "skills": [
            skill(1, "Spark", {"TotalDPS": 1000.0, "CastRate": 1.4},
                  {"TotalDPS": 800.0}),
            skill(2, "Arc", {"TotalDPS": 1200.0}, {"TotalDPS": 700.0}),
            skill(3, "Frost Bomb", {"TotalDPS": 50.0, "Duration": 4.5, "Cooldown": 6.0},
                  {"TotalDPS": 40.0}),
            skill(4, "Flame Wall", {"TotalDPS": 60.0, "Cooldown": 8.0},
                  {"TotalDPS": 30.0}),
            skill(5, "Lightning Bolt", {"TotalDPS": 3000.0}, {"TotalDPS": 2500.0}),
        ],
        "setup": [
            {"group": 3, "name": "Frost Bomb", "top": 5, "with": 3000.0, "without": 2700.0},
            {"group": 4, "name": "Flame Wall", "top": 5, "with": 3000.0, "without": 2990.0},
        ],
    }


def tags():
    return rotation.pack_names(gems_doc())


# -- the gem snapshot tags ----------------------------------------------------

def test_pack_names_reads_area_chaining_and_projectile_tags_only():
    names = tags()
    assert names == {"frost bomb", "spark", "arc", "flame wall"}


def test_pack_names_of_nothing_is_empty():
    assert rotation.pack_names(None) == set()
    assert rotation.pack_names({"x": "y", "z": {"tags": "area"}}) == set()


def test_pack_names_reads_the_shown_tag_words_too():
    doc = {"a": {"display_name": "Ice Shot", "tags": ["AoE"]},
           "b": {"display_name": "Chain Hook", "tags": ["Chaining"]},
           "c": {"display_name": "Rain", "tags": ["Projectile"]}}
    assert rotation.pack_names(doc) == {"ice shot", "chain hook", "rain"}


def test_pack_index_reads_a_cached_file(tmp_path):
    p = tmp_path / "gems.json"
    p.write_text(json.dumps(gems_doc()), encoding="utf-8")
    assert rotation.pack_index(p) == tags()
    assert rotation.pack_index(tmp_path / "missing.json") is None


# -- the order ------------------------------------------------------------------

def test_keep_up_uses_the_0024_band():
    m = rotation.order(read_doc(), tags())
    # Frost Bomb: 3000 vs 2700 clears the band; Flame Wall 3000 vs 2990 is
    # inside it (0.33 percent) and is left out
    assert [k["name"] for k in m["keep"]] == ["Frost Bomb"]
    assert m["keep"][0]["every_s"] == 4.5
    assert m["keep"][0]["source"] == "Duration"
    assert delta.SIDEGRADE_PCT == 1.0


def test_keep_up_falls_back_to_cooldown():
    doc = read_doc()
    doc["setup"][1]["without"] = 2000.0
    m = rotation.order(doc, tags())
    flame = [k for k in m["keep"] if k["name"] == "Flame Wall"][0]
    assert flame["every_s"] == 8.0 and flame["source"] == "Cooldown"
    # the larger PoB gain first
    assert [k["name"] for k in m["keep"]] == ["Flame Wall", "Frost Bomb"]


def test_keep_up_needs_a_positive_duration_or_cooldown():
    doc = read_doc()
    doc["skills"][2]["packs"] = {"TotalDPS": 50.0, "Duration": 0.0}
    m = rotation.order(doc, tags())
    assert m["keep"] == []


def test_keep_up_band_edge_is_not_cleared():
    doc = read_doc()
    doc["setup"] = [{"group": 3, "name": "Frost Bomb", "top": 5,
                     "with": 101.0, "without": 100.0}]
    assert rotation.order(doc, tags())["keep"] == []
    doc["setup"][0]["with"] = 101.5
    assert [k["name"] for k in rotation.order(doc, tags())["keep"]] == ["Frost Bomb"]


def test_keep_up_with_a_zero_without_is_never_guessed():
    doc = read_doc()
    doc["setup"] = [{"group": 3, "name": "Frost Bomb", "top": 5,
                     "with": 100.0, "without": 0.0}]
    assert rotation.order(doc, tags())["keep"] == []


def test_boss_is_the_highest_boss_totaldps():
    m = rotation.order(read_doc(), tags())
    assert m["boss"] == {"name": "Lightning Bolt", "value": "Boss"}


def test_no_boss_line_without_boss_inputs():
    m = rotation.order(read_doc(boss=None), tags())
    assert m["boss"] is None


def test_boss_ties_by_name():
    doc = read_doc()
    doc["skills"] = [skill(1, "Zap", {"TotalDPS": 1.0}, {"TotalDPS": 9.0}),
                     skill(2, "Arc", {"TotalDPS": 1.0}, {"TotalDPS": 9.0})]
    doc["setup"] = []
    assert rotation.order(doc, tags())["boss"]["name"] == "Arc"


def test_packs_need_a_tag_and_sort_by_totaldps_then_name():
    m = rotation.order(read_doc(), tags())
    # Lightning Bolt has no pack tag; Frost Bomb and Flame Wall are tagged
    assert [p["name"] for p in m["packs"]] == ["Arc", "Spark", "Flame Wall", "Frost Bomb"]
    doc = read_doc()
    doc["skills"][0]["packs"]["TotalDPS"] = 1200.0
    assert [p["name"] for p in rotation.order(doc, tags())["packs"]][:2] == ["Arc", "Spark"]


def test_packs_skip_skills_with_no_damage():
    doc = read_doc()
    doc["skills"][1]["packs"] = {"Duration": 2.0}
    doc["skills"][0]["packs"]["TotalDPS"] = 0.0
    names = [p["name"] for p in rotation.order(doc, tags())["packs"]]
    assert "Arc" not in names and "Spark" not in names


def test_no_tags_means_no_pack_order():
    m = rotation.order(read_doc(), None)
    assert m["packs"] == [] and m["tags"] is False
    assert rotation.order(read_doc(), tags())["tags"] is True


def test_states_pass_through():
    assert rotation.order(None, tags())["state"] == rotation.OFF
    assert rotation.order({"state": "off"}, tags())["state"] == rotation.OFF
    assert rotation.order({"state": "pending"}, tags())["state"] == rotation.PENDING
    failed = rotation.order(read_doc(state="failed", why="calc"), tags())
    assert failed["state"] == rotation.FAILED and failed["keep"] == []
    part = rotation.order(read_doc(state="partial", why="time"), tags())
    assert part["state"] == rotation.PARTIAL and part["packs"]


def test_reader_answer_is_unwrapped():
    answer = {"state": "final", "key": None, "result": read_doc()}
    assert rotation.order(answer, tags()) == rotation.order(read_doc(), tags())
    assert rotation.order({"state": "pending", "key": None, "result": None},
                          tags())["state"] == rotation.PENDING


def test_bad_rows_are_skipped_never_raise():
    doc = read_doc()
    doc["skills"].append("junk")
    doc["skills"].append(skill(9, None, {"TotalDPS": 9e9}, {"TotalDPS": 9e9}))
    doc["skills"].append(skill(10, "Nan", {"TotalDPS": float("nan")}))
    doc["setup"].append({"group": 99, "name": "Ghost", "with": "x", "without": 1})
    m = rotation.order(doc, tags())
    assert m["boss"]["name"] == "Lightning Bolt"
    assert [k["name"] for k in m["keep"]] == ["Frost Bomb"]


def test_no_derived_figure_is_stored():
    m = rotation.order(read_doc(), tags())
    text = json.dumps(m)
    for word in ("pct", "percent", "uptime", "per_s", "gain", "dps"):
        assert word not in text.lower().replace("totaldps", "")
    # every number kept is a raw PoB output from the read
    assert m["keep"][0]["every_s"] in (4.5, 6.0)


def test_order_is_deterministic():
    assert rotation.order(read_doc(), tags()) == rotation.order(read_doc(), tags())


# -- the words ------------------------------------------------------------------

def test_rows_keep_packs_then_boss():
    rows = words.rows(rotation.order(read_doc(), tags()))
    assert rows == ["Keep Frost Bomb up: recast every 4.5 s",
                    "Pack skills: Arc, Spark, Flame Wall, Frost Bomb",
                    "Boss skill: Lightning Bolt"]


def test_rows_are_at_most_three_of_52_characters():
    doc = read_doc()
    for s in doc["setup"]:
        s["without"] = 1.0
    doc["skills"][3]["name"] = "Flame Wall Of The Very Long Name Indeed Yes Truly"
    doc["setup"][1]["name"] = doc["skills"][3]["name"]
    rows = words.rows(rotation.order(doc, tags()))
    assert len(rows) <= words.ROWS_MAX == 3
    assert all(len(r) <= words.ROW_MAX == 52 for r in rows)
    assert all(r.isascii() for r in rows)
    # packs and boss keep their rows; keep-up lines take what is left
    assert rows[-2].startswith("Pack skills: ") and rows[-1].startswith("Boss skill: ")


def test_rows_without_boss_give_room_to_keep_lines():
    doc = read_doc(boss=None)
    doc["setup"][1]["without"] = 2000.0
    rows = words.rows(rotation.order(doc, tags()))
    assert rows == ["Keep Flame Wall up: recast every 8 s",
                    "Keep Frost Bomb up: recast every 4.5 s",
                    "Pack skills: Arc, Spark, Flame Wall, Frost Bomb"]


def test_long_pack_lists_cut_at_names():
    doc = read_doc(boss=None)
    doc["setup"] = []
    for i, r in enumerate(doc["skills"]):
        r["name"] = "Skillname Number %d" % i
    t = {rotation.norm(r["name"]) for r in doc["skills"]}
    rows = words.rows(rotation.order(doc, t))
    assert rows[0].startswith("Pack skills: Skillname Number 4")
    assert len(rows[0]) <= 52 and rows[0].endswith(" more")


def test_numbers_are_shown_raw():
    assert words.seconds(4.5) == "4.5"
    assert words.seconds(6.0) == "6"
    assert words.seconds(0.25) == "0.25"
    assert words.seconds(1.333333) == "1.33"


def test_empty_and_state_rows():
    assert words.rows(rotation.order(None, tags())) == [words.OFF]
    assert words.rows(rotation.order({"state": "pending"}, tags())) == [words.PENDING]
    assert words.rows(rotation.order(read_doc(state="failed"), tags())) == [words.FAILED]
    empty = read_doc()
    empty["skills"], empty["setup"] = [], []
    assert words.rows(rotation.order(empty, tags())) == [words.NO_SKILLS]
    rows = words.rows(rotation.order(read_doc(boss=None), None))
    assert rows[-1] == words.NO_TAGS


def test_partial_is_labelled():
    rows = words.rows(rotation.order(read_doc(state="partial", why="time"), tags()))
    assert rows[0] == words.PARTIAL
    assert len(rows) <= 3


def test_show_boss_off_drops_the_boss_row():
    rows = words.rows(rotation.order(read_doc(), tags()), boss=False)
    assert not any(r.startswith("Boss skill: ") for r in rows)


def test_a_name_with_no_ascii_left_gets_no_row():
    blank = "".join(map(chr, (0x30A2, 0x30FC, 0x30AF)))  # no ASCII left
    assert words.keep_row({"name": blank, "every_s": 4.5}) is None
    assert words.boss_row({"name": blank}) is None
    assert words.packs_row([{"name": blank}]) is None
    assert words.packs_row([{"name": blank}, {"name": "Arc"}]) == "Pack skills: Arc"
    model = {"state": "final", "tags": True, "keep": [{"name": blank, "every_s": 4.5}],
             "packs": [{"name": blank}], "boss": {"name": blank}}
    assert words.rows(model) == [words.NO_SKILLS]
    model["boss"] = {"name": "Lightning Bolt"}
    assert words.rows(model) == ["Boss skill: Lightning Bolt"]
    assert all(r.strip() and not r.endswith(": ") for r in words.rows(model))


def test_word_constants_fit_and_are_ascii():
    for name in dir(words):
        v = getattr(words, name)
        if isinstance(v, str) and name.isupper():
            assert v.isascii() and "!" not in v, name
            if "{" not in v:
                assert len(v) <= words.ROW_MAX, name


def test_the_copy_sheet_lists_every_template():
    sheet = (ROOT / "docs" / "design" / "copy" / "rotation.md").read_text(encoding="ascii")
    for name in dir(words):
        v = getattr(words, name)
        if isinstance(v, str) and name.isupper():
            assert f"`{v}`" in sheet, name


def test_rotread_states_match():
    assert rotation.FINAL == rotread.FINAL and rotation.PARTIAL == rotread.PARTIAL
    assert rotation.FAILED == rotread.FAILED and rotation.PENDING == rotread.PENDING
    assert rotation.OFF == rotread.OFF


def test_module_reads_and_sends_nothing():
    src = (ROOT / "server" / "al" / "theorycraft" / "rotation.py").read_text(encoding="ascii")
    for bad in ("urllib", "socket", "subprocess", "open(", "write_", "clipboard"):
        assert bad not in src, bad
