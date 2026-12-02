"""TC-SWAP-REQS (research 0071 section 5, gap 2): the item check names an
attribute requirement the swap leaves unmet.

Every number is Path of Building's own: the calc reads PoB's Str / Dex /
Int and ReqStr / ReqDex / ReqInt outputs (the names theorycraft/health.py
reads from the saved PlayerStats; PoB's ReqX already holds the gem
requirements), for the build as it is and with the item swapped in. A
shortfall that the swap makes new or bigger gives one dashboard note on
the card, naming the attribute and the shortfall. No own requirement
table; no extra calc call; no extra key."""

import pytest

from server.al.state import eval_card_text
from server.al.text import swapreqs as words
from server.al.theorycraft import calcwire, cardparts, delta, health, model
from server.al.theorycraft import evaluate as tc_evaluate
from server.al.theorycraft.cardparts import swapreqs as part
from tc_eval_fixtures import EVAL_BUILD_XML, RARE_GLOVES
from tc_fakes import FakeCalc


def _build():
    return model.parse(EVAL_BUILD_XML)


class AttrCalc(FakeCalc):
    """FakeCalc plus PoB's attribute outputs: `base` for the build as it is,
    `swapped` once anything is swapped in."""

    def __init__(self, base, swapped):
        super().__init__()
        self.base, self.swapped = base, swapped

    def __call__(self, build, swaps):
        out = super().__call__(build, swaps)
        attrs = self.swapped if swaps else self.base
        if attrs is not None:
            out["attrs"] = dict(attrs)
        return out


OK = {"Str": 100, "ReqStr": 90, "Dex": 50, "ReqDex": 40, "Int": 30, "ReqInt": 20}


# -- the calc wire reads PoB's own names --------------------------------------

def test_calcwire_reads_pobs_attribute_outputs():
    for _aid, have_k, need_k, _name in health.ATTRS:
        assert have_k in calcwire.OUTPUT_KEYS and need_k in calcwire.OUTPUT_KEYS
    got = calcwire.map_outputs({"FullDPS": 10, "TotalEHP": 900, "Str": 80, "ReqStr": 95.0,
                                "Dex": True, "ReqInt": float("nan")})
    assert got == {"dps": 10, "ehp": 900, "attrs": {"Str": 80, "ReqStr": 95.0}}
    # no attribute output at all: the answer is the two keys, as before
    assert calcwire.map_outputs({"FullDPS": 10, "TotalEHP": 900}) == {"dps": 10, "ehp": 900}


def test_outputs_keeps_only_finite_attribute_numbers():
    b = _build()
    got = delta.outputs(lambda build, swaps: {
        "dps": 1, "ehp": 2, "attrs": {"Str": 5, "ReqStr": "9", "Dex": True, "Int": 1e400,
                                      "Bogus": 3, "ReqInt": 7}}, b)
    assert got == {"dps": 1.0, "ehp": 2.0, "attrs": {"Str": 5.0, "ReqInt": 7.0}}
    assert delta.outputs(lambda build, swaps: {"dps": 1, "ehp": 2, "attrs": [1]}, b) == \
        {"dps": 1.0, "ehp": 2.0}


# -- the delta names a new or bigger shortfall --------------------------------

def test_item_delta_names_a_new_shortfall_from_pob_numbers():
    calc = AttrCalc(OK, dict(OK, Str=80, ReqStr=95, Int=18))
    d = delta.item_delta(calc, _build(), "Gloves", RARE_GLOVES)
    assert d["reqs"] == [{"attr": "str", "name": "Strength", "have": 80, "need": 95},
                         {"attr": "int", "name": "Intelligence", "have": 18, "need": 20}]
    # one swap calc, as before: the attributes ride the same answer
    assert calc.calls == [{}, {"Gloves": RARE_GLOVES}]


def test_item_delta_skips_a_standing_shortfall_it_does_not_worsen():
    before = dict(OK, Str=70, ReqStr=95)
    same = delta.item_delta(AttrCalc(before, before), _build(), "Gloves", RARE_GLOVES)
    assert "reqs" not in same
    better = delta.item_delta(AttrCalc(before, dict(before, Str=90)), _build(), "Gloves",
                              RARE_GLOVES)
    assert "reqs" not in better
    worse = delta.item_delta(AttrCalc(before, dict(before, Str=60)), _build(), "Gloves",
                             RARE_GLOVES)
    assert worse["reqs"] == [{"attr": "str", "name": "Strength", "have": 60, "need": 95}]


def test_no_attribute_numbers_means_no_line():
    # a calc that gives no attributes (or only half of a pair) adds nothing
    for base, swapped in ((None, None), (OK, None), (None, {"Str": 1}),
                          (OK, {"Str": 1, "Dex": 0})):
        d = delta.item_delta(AttrCalc(base, swapped), _build(), "Gloves", RARE_GLOVES)
        assert "reqs" not in d


def test_evaluate_carries_the_shortfall_on_the_comparison():
    calc = AttrCalc(OK, dict(OK, Dex=31))
    stages = dict(tc_evaluate.stages(RARE_GLOVES, _build(), calc=calc))
    for name in ("pob", "mods"):
        best = next(c for c in stages[name]["comparisons"]
                    if c["slot"] == stages[name]["slot"])
        assert best["reqs"] == [{"attr": "dex", "name": "Dexterity", "have": 31, "need": 40}]
    plain = tc_evaluate.evaluate(RARE_GLOVES, _build(), calc=FakeCalc())
    assert all("reqs" not in c for c in plain["comparisons"])
    off = tc_evaluate.evaluate(RARE_GLOVES, _build())
    assert all("reqs" not in c for c in off["comparisons"])


# -- the card part and its words ----------------------------------------------

def _result(reqs, slot="Gloves", ok=True):
    comp = {"slot": slot, "verdict": "upgrade", "score_delta": 2}
    if reqs is not None:
        comp["reqs"] = reqs
    return {"ok": ok, "slot": slot, "comparisons": [{"slot": "Ring 1"}, comp]}


STR = {"attr": "str", "name": "Strength", "have": 80, "need": 95}
DEX = {"attr": "dex", "name": "Dexterity", "have": 31.5, "need": 40}
INT = {"attr": "int", "name": "Intelligence", "have": 18, "need": 20}


def test_part_is_discovered_and_reads_the_headline_slot():
    assert part in cardparts.discover()
    assert part.compute({"result": _result([STR])}) == {
        "slot": "Gloves", "short": [{"name": "Strength", "short": 15}]}
    assert part.compute({"result": _result([DEX])})["short"] == \
        [{"name": "Dexterity", "short": 8.5}]
    for bad in (_result(None), _result([]), _result([STR], ok=False), {"ok": True},
                _result([{"name": "Luck", "have": 1, "need": 2}]),
                _result([dict(STR, need="95")]), _result([dict(STR, need=80)]), None):
        assert part.compute({"result": bad}) is None


@pytest.mark.parametrize("short, text", [
    ([STR], "Path of Building says this item in Gloves leaves you 15 Strength short."),
    ([STR, DEX], "Path of Building says this item in Gloves leaves you 15 Strength and "
                 "8.5 Dexterity short."),
    ([STR, DEX, INT], "Path of Building says this item in Gloves leaves you 15 Strength, "
                      "8.5 Dexterity and 2 Intelligence short."),
])
def test_note_words(short, text):
    value = part.compute({"result": _result(short)})
    assert words.note(value) == text
    assert len(text.split()) <= 20 and text.isascii() and "!" not in text


def test_note_keeps_20_words_with_the_longest_slot_name():
    # design 0001 section 8 rule 1: the longest PoB slot name, three attributes
    value = part.compute({"result": _result([STR, DEX, INT], slot="Weapon 2 Swap")})
    assert len(words.note(value).split()) <= 20


def test_note_rides_the_item_card_on_the_dashboard_only():
    value = part.compute({"result": _result([STR])})
    card = {"ok": True, "verdict": "upgrade", "slot": "Gloves", "score_delta": 2,
            "item": {"name": "Grip"}, "comparisons": [{"slot": "Gloves",
                                                       "verdict": "upgrade",
                                                       "score_delta": 2}],
            "parts": {part.NAME: value}}
    t = eval_card_text(card)
    assert t["notes"] == [words.note(value)]
    assert t["head"] == "Upgrade +2 vs Gloves" and t["word"] == "Upgrade"
    assert words.note(None) is None and words.note({"slot": "Gloves", "short": []}) is None
