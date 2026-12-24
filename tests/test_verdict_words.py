"""Item verdict words (wave 83 rulings 7 and 10; design 0001 section 9 rule
13 and its amendment 2026-12-23): one shared list, exact text for every
verdict, error and reason code, a safe fallback for an unknown code, the
cards of today's evaluate() output, and the uncut gem card."""

import re
from pathlib import Path

import pytest

from server.al import playcards as pc
from server.al import playview as pv
from server.al import state
from server.al.text import explain, itemcheck as ic
from server.al.text.buildlive import upgrade_notice_text
from server.al.text.common import CARD_LINE
from server.al.theorycraft import buildlive, cardparts

ROOT = Path(__file__).resolve().parents[1]
NOTE = "note"
STAT = "#% more Spell Damage"


def comp(slot="Ring 1", verdict="unsure", name="Weak Loop", **kw):
    c = {"slot": slot, "verdict": verdict, "score_delta": 3, "empty": False,
         "equipped": {"name": name, "base": "Example Ring"}, "stats": []}
    c.update(kw)
    return c


def card(verdict, reason=None, data=None, slot="Ring 1", comps=None, **kw):
    c = {"ok": True, "error": None, "verdict": verdict, "slot": slot, "score_delta": 3,
         "unidentified": False, "reason": reason, "reason_data": data or {},
         "item": {"name": "Storm Loop", "base": "Example Ring"},
         "comparisons": comps or [comp(slot, verdict, reason=reason,
                                       reason_data=data or {})]}
    c.update(kw)
    return c


def error(code, reason=None, data=None, **kw):
    c = {"ok": False, "error": code, "verdict": None, "reason": reason,
         "reason_data": data or {}, "item": {"name": "Storm Loop", "base": "Example Ring"}}
    c.update(kw)
    return c


def mark(t):
    return t["word"], t["tone"], t["head"], t["line"]


# -- the one list -----------------------------------------------------------------

def test_the_shared_list():
    assert ic.VERDICTS == {
        "upgrade": ("Upgrade", "upgrade"), "sidegrade": ("Sidegrade", "sidegrade"),
        "downgrade": ("Downgrade", "downgrade"), "unsure": ("Can't tell", NOTE),
        "later": ("Not yet", NOTE), "unusable": ("Not for this build", "downgrade")}
    assert ic.LEVEL_STATUS == {
        "keep": ("Keep", "upgrade"), "vendor": ("Vendor", NOTE),
        "cant_tell": ("Can't tell", NOTE), "unique": ("Can't tell", NOTE),
        "unidentified": ("Can't tell", NOTE), "no_level": ("Can't tell", NOTE)}
    assert ic.NUMBERS_WORD == {"better": "Better numbers", "worse": "Worse numbers"}
    assert {ic.WORD_KIT[w] for w in ic.NUMBERS_WORD.values()} == {"pending"}
    used = ([w for w, _t in ic.VERDICTS.values()] + list(ic.NUMBERS_WORD.values()) + [w for w, _t in ic.LEVEL_STATUS.values()]
            + list(ic.ERROR_WORD.values()) + [ic.VERDICT_FALLBACK, "Risky", "No risky mods"])
    assert set(used) == set(ic.MARK_WORDS) and len(set(ic.MARK_WORDS)) == len(ic.MARK_WORDS)
    assert pc.WORD_KIT is ic.WORD_KIT and tuple(ic.WORD_KIT) == ic.MARK_WORDS
    for _w, tone in list(ic.VERDICTS.values()) + list(ic.LEVEL_STATUS.values()):
        assert tone in cardparts.TONES
    assert set(ic.ERROR_WORD) == set(ic.EVAL_ERROR_TEXT) - {"build loaded",
                                                            "share link not loaded"}


def test_checks_row_names_every_settled_word():
    """An unsettled word keeps the row's own "The item card says why."."""
    assert explain.PRESS_VERDICTS == tuple(w for w in ic.MARK_WORDS
                                           if w not in ("Not checked", "Can't tell",
                                                        "Better numbers", "Worse numbers"))


def test_no_other_module_spells_a_new_verdict_word():
    """levelling words stay in cardparts/keep.py until package C."""
    words = re.compile(r"""["'](Can't tell|Not yet|Not for this build)["']""")
    for path in (ROOT / "server" / "al").rglob("*.py"):
        if path.name != "itemcheck.py":
            assert not words.search(path.read_text(encoding="ascii")), path


# -- reasons, exact ------------------------------------------------------------------

UNSURE = [
    ("unread_new", {"stat": STAT}, "New mod not scored",
     "Can't tell: this item has a mod that is not scored. It could change the answer. "
     "Not scored: N% more Spell Damage."),
    ("unread_old", {"stat": STAT}, "Old mod not scored",
     "Can't tell: your Ring 1 has a mod that is not scored. It could change the answer. "
     "Not scored: N% more Spell Damage."),
    ("unread_both", {}, "Some mods not scored",
     "Can't tell: both items have mods that are not scored. They could change the answer."),
    ("unique", {}, "Unique effect not scored",
     "Can't tell: a unique's effect is not scored, so the numbers can't settle it."),
    ("base_missing", {}, "No base numbers",
     "Can't tell: one of the items shows no base numbers to compare."),
    ("dps_mixed", {"dps_new": 94.0, "dps_old": 42.5}, "DPS 94, yours 42.5",
     "Can't tell: DPS alone does not decide it: 94, yours 42.5."),
    ("dps_mixed", {}, "DPS does not settle it",
     "Can't tell: the printed DPS does not settle it."),
    ("defence_conflict", {"defence": "armour", "def_new": 85, "def_old": 40},
     "Armour 85, yours 40",
     "Can't tell: the mods alone do not decide it. Armour: 85, yours 40."),
    ("defence_conflict", {"defence": "es", "def_new": 40, "def_old": 85}, "ES 40, yours 85",
     "Can't tell: the mods alone do not decide it. Energy shield: 40, yours 85."),
    ("defence_conflict", {"defence": "evasion", "def_new": 123456, "def_old": 123456},
     "Base numbers disagree",
     "Can't tell: the mods alone do not decide it. Evasion: 123456, yours 123456."),
    ("defence_conflict", {}, "Base numbers disagree",
     "Can't tell: the base numbers and the mods point different ways."),
    ("two_handed", {}, "Off-hand counts too",
     "Can't tell: only one of the two weapons needs both hands. The off-hand counts too."),
    ("hands_clash", {}, "Both hands would change",
     "Can't tell: it can't be held with what your other hand holds now."),
    ("skill", {"skill_new": None, "skill_old": "level 5 Example Bolt"},
     "Granted skill differs",
     "Can't tell: it grants no skill, yours level 5 Example Bolt."),
    ("skill", {}, "Granted skill differs",
     "Can't tell: the granted skills differ and are not scored."),
    ("sockets", {"sockets_new": 0, "sockets_old": 2}, "Sockets 0, yours 2",
     "Can't tell: the rune socket count is 0, yours 2. Empty ones are not scored."),
    ("charms", {"charms_new": 1, "charms_old": 2}, "Charm slots 1, yours 2",
     "Can't tell: the charm slot count is 1, yours 2. Charm slots are not scored."),
    ("charms", {}, "Charm slots differ",
     "Can't tell: the charm slots differ and are not scored."),
    ("defence_conflict", {"defence": "block", "def_new": 20, "def_old": 30},
     "Block 20%, yours 30%",
     "Can't tell: the mods alone do not decide it. Block chance: 20%, yours 30%."),
    ("sockets", {}, "Rune sockets differ",
     "Can't tell: the rune sockets differ, and empty ones are not scored."),
    ("from the future", {}, "See the dashboard",
     "Can't tell: AshLight can't compare these two items."),
    (None, None, "See the dashboard", "Can't tell: AshLight can't compare these two items."),
]


@pytest.mark.parametrize("reason,data,line,sentence", UNSURE)
def test_unsure_names_its_reason(reason, data, line, sentence):
    t = ic.eval_card_text(card("unsure", reason, data))
    assert mark(t) == ("Can't tell", NOTE, "Can't tell vs Ring 1", line)
    assert t["sentence"] == sentence + (
        "" if reason == "unread_old" else " Compared with your Ring 1 (Weak Loop).")


def test_unsure_head_keeps_the_word_when_the_slot_is_too_long():
    t = ic.eval_card_text(card("unsure", "unique", slot="Weapon Swap Main Hand"))
    assert t["head"] == "Can't tell"


LATER = [
    ("need_level", {"need": 22, "level": 21, "would": "upgrade"},
     "Not yet - needs level 22", "You are level 21",
     "Not yet: needs level 22, you are level 21. At level 22 it would be an upgrade."),
    ("need_level", {"need": 22, "level": 21, "would": "downgrade"},
     "Not yet - needs level 22", "You are level 21",
     "Not yet: needs level 22, you are level 21."),
    ("need_level", {}, "Not yet - level too low", "It needs a higher level",
     "Not yet: it needs a higher level."),
    ("need_str", {"attrs": ["str"]}, "Not yet - needs more Str", "Strength too low",
     "Not yet: the item says your Strength is too low."),
    ("need_dex", {"attrs": ["dex", "int"]}, "Not yet - needs more Dex", "Dexterity too low",
     "Not yet: the item says your Dexterity and Intelligence are too low."),
    ("need_int", {"would": "upgrade"}, "Not yet - needs more Int", "Intelligence too low",
     "Not yet: the item says your Intelligence is too low."),
    ("cannot_use", {}, "Not yet - can't use it", "The game says so",
     "Not yet: the item text says you can't use it."),
    ("from the future", {}, "Not yet", "You can't use it yet",
     "Not yet: you can't use this item yet."),
]


def skill(new=None, old=None, numbers="better", **more):
    """The reason_data evaluate sends for (name, level) pairs."""
    data = {"skill_new": None, "skill_old": None, "numbers": numbers, "uses": []}
    for side, pair in (("new", new), ("old", old)):
        if pair:
            name, level = pair
            data["name_" + side], data["level_" + side] = pair
            data["skill_" + side] = name if level is None else "level %d %s" % (level, name)
    return dict(data, **more)


# the longest granted skill names of the released wands, staves and sceptres
LONG, LONG2 = "Cast on Elemental Ailment", "Skeletal Warrior Minion"
SKILLS = [
    # source, data, overlay line, the words after "Better numbers: "
    ("worn", skill(None, ("Bolt", 5)), "You lose Bolt", "you lose Bolt."),
    ("worn", skill(("Bolt", 5)), "Adds Bolt", "you get Bolt."),
    ("worn", skill((LONG2, 5), (LONG, 5)), "You lose its granted skill",
     "you lose %s and get %s." % (LONG, LONG2)),
    ("worn", skill((LONG, 5)), "Adds a granted skill", "you get %s." % LONG),
    ("worn", skill(("Bolt", 4), ("Bolt", 5)), "Bolt level drops",
     "it grants level 4 Bolt, yours level 5."),
    ("worn", skill((LONG, 6), (LONG, 5)), "Skill level rises",
     "it grants level 6 %s, yours level 5." % LONG),
    ("worn", skill(("Bolt", None), ("Bolt", 5)), "Granted skill differs",
     "Bolt: one level was not read."),
    ("plan", skill(("Hex", 5), ("Bolt", 5)), "Plan's skill: Bolt",
     "it grants Hex, the planned one grants Bolt."),
    ("plan", skill(None, (LONG, 5)), "Plan grants another skill",
     "the planned one grants %s." % LONG),
    ("plan", skill(("Bolt", 4), ("Bolt", 15)), "Plan's skill level is 15",
     "it grants level 4 Bolt, the plan has level 15."),
]


@pytest.mark.parametrize("source,data,line,words", SKILLS)
def test_a_skill_that_alone_blocks(source, data, line, words):
    for numbers, word in ic.NUMBERS_WORD.items():
        c = card("unsure", "skill", dict(data, numbers=numbers))
        c["source"] = c["comparisons"][0]["source"] = source
        t = ic.eval_card_text(c)
        assert mark(t) == (word, NOTE, word + " vs Ring 1", line) and len(line) <= CARD_LINE
        assert t["sentence"].startswith("%s: %s Skills are not scored. Compared with"
                                        % (word, words))
        view = pc.item_view({"eval": dict(c, at=1.0, text=t)})
        assert not view["sentence"][-1].endswith("..."), view
    assert ic.eval_card_text(card("unsure", "skill", data, slot="Weapon 2 Swap"))["head"] == (
        "Better numbers")


def test_block_chance_reads_as_a_percentage():
    data = {"defence": "block", "def_new": 30, "def_old": 20}
    c = card("unsure", "defence_conflict", data)
    c["source"] = c["comparisons"][0]["source"] = "plan"
    assert ic.eval_card_text(c)["line"] == "Block 30%, plan 20%"
    t = ic.eval_card_text(card("upgrade", None, data))
    assert t["line"] == "Block 30%, yours 20%"
    assert t["sentence"].startswith("Upgrade: printed Block 30%, yours 20%. Its other mods")
    note = upgrade_notice_text(dict(data, name="Storm Wall", slot="Weapon 2",
                                    replaces="Weak Wall", against="worn"))
    assert note["line"] == "Replaces Weak Wall, Block 30%, yours 20%."
    assert pc._gain(data) == "Block 30% vs 20%"
    assert pc._gain(dict(data, defence="armour")) == "Armour 30 vs 20"


def test_granted_skills_read_well_from_both_sides():
    def says(data, source="worn"):
        c = card("unsure", "skill", data)
        c["source"] = c["comparisons"][0]["source"] = source
        return ic.eval_card_text(c)["sentence"]
    assert says({"skill_new": "level 5 X", "skill_old": None}).startswith(
        "Can't tell: it grants level 5 X, yours none.")
    assert says({"skill_new": None, "skill_old": "level 5 X"}, "plan").startswith(
        "Can't tell: it grants no skill, the planned one grants level 5 X.")


@pytest.mark.parametrize("reason,data,head,line,sentence", LATER)
def test_later_with_and_without_a_comparator(reason, data, head, line, sentence):
    for c in (card("later", reason, data), error("not yet", reason, data)):
        t = ic.eval_card_text(c)
        assert mark(t) == ("Not yet", NOTE, head, line)
        assert t["sentence"] == sentence


ERRORS = [
    ("unidentified", None, {}, "Can't tell", "Can't tell - identify it",
     "Mods hidden: identify it",
     "Can't tell: its mods are hidden. Identify the item, then check it again."),
    ("no build loaded", None, {}, "Can't tell", "Can't tell - no build",
     "No build to compare", ic.EVAL_ERROR_TEXT["no build loaded"][2]),
    ("plan ahead", None, {"plan_level": 92, "level": 21}, "Can't tell",
     "Can't tell - plan ahead", "Plan is level 92, not used",
     "Can't tell: your plan is level 92 and you are level 21. Its gear is not compared."),
    ("plan ahead", None, {"plan_level": 100, "level": 21}, "Can't tell",
     "Can't tell - plan ahead", "Plan too high, not used",
     "Can't tell: your plan is level 100 and you are level 21. Its gear is not compared."),
    ("plan ahead", None, {}, "Can't tell", "Can't tell - plan ahead",
     "Plan too high, not used",
     "Can't tell: your plan is far above your level. Its gear is not compared."),
    ("slot unknown", None, {}, "Can't tell", "Can't tell - no item",
     "Nothing to compare with",
     "Can't tell: AshLight does not know what you wear there."),
    ("not judged", "jewel", {}, "Not checked", "Not checked - jewel",
     "Jewels are not judged", "AshLight does not judge jewels."),
    ("not judged", "charm", {}, "Not checked", "Not checked - charm",
     "Charms are not judged", "AshLight does not judge charms."),
    ("not judged", "flask", {}, "Not checked", "Not checked - flask",
     "Flasks are not judged", "AshLight does not judge flasks."),
    ("not judged", "flask", {"recovers_new": 50, "recovers_old": 840}, "Not checked",
     "Not checked - flask", "Recovers 50, yours 840",
     "AshLight does not judge flasks. This one recovers 50, yours 840."),
    ("not judged", "from the future", {}, "Not checked", "Not checked",
     "This kind is not judged", "AshLight does not judge this kind of item."),
    ("from the future", None, {}, "Not checked", "Can't check this item",
     "See the dashboard", "AshLight could not check this item."),
]


@pytest.mark.parametrize("code,reason,data,word,head,line,sentence", ERRORS)
def test_errors_exact(code, reason, data, word, head, line, sentence):
    t = ic.eval_card_text(error(code, reason, data))
    assert mark(t) == (word, NOTE, head, line)
    assert t["sentence"] == sentence and t["comparisons"] == []


def test_levelling_words_for_package_c():
    assert ic.LEVEL_NOTES == {
        "cant_tell": "None of its mods counts toward the levelling rule for this item.",
        "vendor": "Judged on mods only; base defence is not checked.",
        "unique": "Unique: its effect is not judged.",
        "unidentified": "Keep or vendor needs the item identified first.",
        "no_level": "Keep or vendor needs your character level from Client.txt."}
    from server.al.theorycraft.cardparts import keep
    assert ic.LEVEL_NOTES["unidentified"] == keep.UNIDENTIFIED_NOTE
    assert ic.LEVEL_NOTES["no_level"] == keep.NO_LEVEL_NOTE


# -- every card ------------------------------------------------------------------------

JUNK = [{"need": "x", "level": None, "attrs": "str", "stat": 7, "dps_new": float("nan"),
         "dps_old": 10 ** 400, "defence": [], "def_new": {}, "plan_level": True,
         "recovers_new": "", "recovers_old": -1}, [], "x", None]


def every_card():
    for reason, data, *_ in UNSURE:
        yield card("unsure", reason, data)
    for reason, data, *_ in LATER:
        yield card("later", reason, data)
        yield error("not yet", reason, data)
    for code, reason, data, *_ in ERRORS:
        yield error(code, reason, data)
    for code in ic.EVAL_ERROR_TEXT:
        yield error(code)
    for code in list(ic.VERDICTS) + ["from the future", None, 7, []]:
        yield card(code)
        yield card(code, slot="Weapon Swap Main Hand Slot Number Two")
    reasons = {r for r, *_ in UNSURE + LATER} | {"jewel", "flask", "charm", 7}
    for junk in JUNK:
        for reason in reasons:
            yield card("unsure", reason, junk)
            yield card("later", reason, junk)
            yield error("not judged", reason, junk)
            yield error("not yet", reason, junk)
        yield error("plan ahead", None, junk)


def test_every_card_fits_reads_and_has_a_listed_word():
    for c in every_card():
        t = ic.eval_card_text(c)
        assert len(t["head"]) <= CARD_LINE and len(t["line"]) <= CARD_LINE, t
        assert t["word"] in ic.MARK_WORDS and t["tone"] in cardparts.TONES, t
        assert t["head"] and t["sentence"], t
        for bad in ("None", "nan", "inf", "undefined", "True", "{", "!"):
            assert bad not in t["head"] + t["line"] + t["sentence"], t
        assert (t["head"] + t["line"] + t["sentence"]).isascii()


def test_play_says_the_reason_whole():
    """The big word is the mark word; the reason fits the 2 rows uncut."""
    for c in every_card():
        if c.get("slot") and len(c["slot"]) > 12 or c["reason_data"] in JUNK[:1]:
            continue
        item = pc.item_view({"eval": dict(c, at=1.0, text=ic.eval_card_text(c))})
        if c["error"] in ("empty clipboard", "not an item", "share link not loaded"):
            continue
        assert not item["sentence"][-1].endswith("..."), item
        assert not item["sentence"][0].startswith(("Can't tell:", "Not yet:")), item
    item = pc.item_view({"eval": dict(error("no build loaded"), at=1.0,
                                      text=ic.eval_card_text(error("no build loaded")))})
    assert (item["word"], item["glyph"]) == ("Can't tell", "[ ]")
    assert item["sentence"] == ["No build loaded yet. Paste a PoB", "code under Build and items."]
    c = error("not yet", "need_level", {"need": 72, "level": 21, "would": "upgrade"})
    item = pc.item_view({"eval": dict(c, at=1.0, text=ic.eval_card_text(c))})
    assert (item["word"], item["glyph"]) == ("Not yet", "[ ]")
    assert item["sentence"] == ["Needs level 72, you are level 21. At", "level 72 it would be an upgrade."]


def test_an_unknown_verdict_claims_no_comparison():
    t = ic.eval_card_text(card("from the future"))
    assert mark(t) == ("Not checked", NOTE, "Not checked vs Ring 1", "See the dashboard")
    assert t["sentence"] == "Not checked: AshLight has no verdict for this item."
    assert t["comparisons"] == []
    c = card("from the future")
    item = pc.item_view({"eval": dict(c, at=1.0, text=t)})
    assert item["compare"]["label"] == "" and not any(
        r["text"] for r in item["compare"]["rows"])


def test_the_reason_is_never_replaced_by_the_build_caveat():
    alert = {"kind": "level", "character": "Sable", "build_level": 62, "level": 70}
    for c in (card("unsure", "unique"), card("later", "need_level", {"need": 9, "level": 8})):
        t = ic.eval_card_text(c, alert)
        assert t["line"] == ic.eval_card_text(c)["line"]
        assert "62" in t["notes"][0]
    assert ic.eval_card_text(card("upgrade"), alert)["line"] == "Build is from level 62"


def test_pob_numbers_never_replace_the_reason():
    calc = {"source": "pob", "notice": None}
    pob = {"dps": {"old": 1, "new": 2, "pct": 50}, "ehp": {"old": 1, "new": 1, "pct": 0}}
    c = card("later", "need_level", {"need": 22, "level": 21}, calc=calc)
    c["comparisons"][0].update(pob)
    t = ic.eval_card_text(c)
    assert t["line"] == "You are level 21" and "DPS +50%" in t["calc"]


def test_other_slots_say_their_own_verdict():
    comps = [comp("Ring 1", "unsure", reason="unique"),
             comp("Ring 2", "later", name="Strong Loop", reason="need_level",
                  reason_data={"need": 22, "level": 21}),
             comp("Ring 3", "from the future"),
             comp("Ring 4", "unsure", reason="unique", source="plan")]
    t = ic.eval_card_text(card("unsure", "unique", comps=comps))
    assert [c["sentence"] for c in t["comparisons"][1:]] == [
        "Not yet: needs level 22, you are level 21.",
        "Not checked: AshLight has no verdict for this item.",
        "Can't tell: a unique's effect is not scored, so the numbers can't settle it. "
        "Compared with your build's Ring 4 (Weak Loop)."]


def test_a_worn_comparator_is_named_as_worn():
    comps = [comp("Ring 1", "upgrade", source="worn")]
    t = ic.eval_card_text(card("upgrade", comps=comps))
    assert t["sentence"] == "Upgrade: 3 points more than your worn Ring 1 (Weak Loop)."
    t = ic.eval_card_text(card("unsure", "unread_old", comps=[
        comp("Ring 1", "unsure", source="worn", reason="unread_old")]))
    assert t["sentence"].startswith("Can't tell: your worn Ring 1 has a mod")


# -- today's evaluate() output, before package B -----------------------------------------

def test_an_unidentified_item_gets_no_comparison_today():
    old = card("downgrade", unidentified=True, comps=[comp("Ring 1", "downgrade")])
    for c in (old, error("no build loaded", unidentified=True)):
        t = ic.eval_card_text(c)
        assert mark(t) == ("Can't tell", NOTE, "Can't tell - identify it",
                           "Mods hidden: identify it")
        assert t["comparisons"] == [] and t["item"] == "Storm Loop (unidentified)"
    item = pc.item_view({"eval": dict(old, at=1.0, text=ic.eval_card_text(old))})
    assert (item["word"], item["kind"]) == ("Can't tell", "error")
    assert item["sentence"] == ["Its mods are hidden. Identify the", "item, then check it again."]
    assert not any(r["text"] for r in item["compare"]["rows"])


def test_todays_unusable_weapon_is_not_for_this_build():
    comps = [comp("Weapon 1", "downgrade", weapon_unusable={"skill": "Ice Shot"})]
    calc = {"source": "pob", "notice": "weapon_type"}
    for v, r in (("downgrade", None), ("unusable", "weapon_type")):
        t = ic.eval_card_text(card(v, r, slot="Weapon 1", comps=comps, calc=calc))
        assert mark(t) == ("Not for this build", "downgrade", "Not for this build",
                           "Main skill can't use it")
        assert t["sentence"] == ("Not for this build: your main skill can't use this weapon "
                                 "type in Weapon 1 (Weak Loop).")


@pytest.mark.parametrize("code", ["unsure", "later", "unusable", "sidegrade", "downgrade",
                                  "from the future", None])
def test_only_upgrade_makes_an_upgrade_notice(code):
    result = card(code, "unique", {"would": "upgrade"})
    assert buildlive.notice(result, {"text": "", "was": None, "at": 1}, None) is None
    assert buildlive.notice(card("upgrade"), {"text": "", "was": None, "at": 1}, None)


def test_play_gives_the_levelling_reason():
    keep = {"status": "keep", "level": 24, "need": 2, "of": 5, "count": 2, "missed": [],
            "met": [{"label": "life", "min": 25, "have": 31}]}
    for value, word, sentence in (
            (keep, "Keep", ["Worth keeping: it meets 2 of 5", "levelling thresholds for level 24."]),
            (dict(keep, status="vendor", count=0, met=[]), "Vendor",
             ["It meets 0 of 5 levelling thresholds", "for level 24, and 2 are needed."])):
        c = error("no build loaded", parts={"keep": value})
        item = pc.item_view({"eval": dict(c, at=1.0, text=ic.eval_card_text(c))})
        assert (item["word"], item["sentence"]) == (word, sentence)


# -- the uncut gem card -----------------------------------------------------------------

def gem(gems=(), unchecked=(), more=0, unchecked_more=0, kind="skill", level=5, **new):
    value = {"kind": kind, "level": level,
             "gems": [{"name": n, "level": level, "have": 0} for n in gems],
             "unchecked": list(unchecked), "more": more, "unchecked_more": unchecked_more, **new}
    return error("no gear slot for this item class", parts={"uncut": value},
                 build_loaded=True, item={"name": "Uncut Skill Gem (Level 5)",
                                          "item_class": "Uncut Skill Gems"})


GEMS = [
    (gem(["Arc"]), "Can make: Arc", "Your build plans a gem this can make."),
    (gem(["Arc", "Spark"]), "Can make: Arc, Spark", "Your build plans 2 gems this can make."),
    (gem(["Arc", "Frost Bomb", "Spark"]), "Can make: Arc +2",
     "Your build plans 3 gems this can make."),
    (gem(["Arc"], more=2), "Can make: Arc +2", "Your build plans 3 gems this can make."),
    (gem(["Arc"], ["Spark"]), "Can make: Arc", "Your build plans a gem this can make."),
    (gem([], ["Arc", "Frost Bomb"]), "Check: Arc, Frost Bomb",
     "Your build plans 2 gems this might make. Check the cut in game."),
    (gem([], ["Arc"]), "Check: Arc",
     "Your build plans a gem this might make. Check the cut in game."),
    (gem(none="none"), "No plan gem at this level",
     "The gem list finds no skill gem of your build that needs this cut."),
    (gem(none="shown"), "Build already lists it",
     "Your build already lists its skill gems at this level."),
    (gem(none="unsure"), "Check the cut in game",
     "AshLight can't tell if your build needs this cut. Check it in game."),
    # the older value names no reason, and a newer word is unknown: no firm no
    (gem(), "Check the cut in game",
     "AshLight can't tell if your build needs this cut. Check it in game."),
    (gem(none="from the future"), "Check the cut in game",
     "AshLight can't tell if your build needs this cut. Check it in game."),
    # an inferred cut type is an unchecked name, never "Can make"
    (gem([], ["Tame Beast"], inferred=["Tame Beast"], none=None), "Check: Tame Beast",
     "Your build plans a gem this might make. Check the cut in game."),
]


@pytest.mark.parametrize("c,line,sentence", GEMS)
def test_uncut_gem_card(c, line, sentence):
    t = ic.eval_card_text(c)
    assert (t["word"], t["tone"], t["head"], t["line"]) == (
        "Not checked", NOTE, "Level 5 skill gem", line)
    assert t["sentence"] == sentence
    assert "compare" not in t["head"] + t["line"] + t["sentence"]


def test_uncut_gem_without_an_answer():
    base = gem()
    del base["parts"]
    t = ic.eval_card_text(dict(base, build_loaded=False))
    assert (t["head"], t["line"]) == ("Level 5 skill gem", "No build to match it")
    assert t["sentence"] == "Load a build to see which of its gems this can make."
    t = ic.eval_card_text(base)
    assert (t["head"], t["line"]) == ("Level 5 skill gem", "Not matched to your build")
    assert t["sentence"] == "AshLight has no gem list yet, or your build names no gems."
    # the level can sit on its own line, which the trimmed card does not keep
    t = ic.eval_card_text(dict(base, item={"name": "Uncut Support Gem"}))
    assert t["head"] == "Uncut support gem"
    # a gem that is not uncut keeps today's card
    t = ic.eval_card_text(dict(base, item={"name": "Arc", "item_class": "Skill Gems"}))
    assert t["head"] == "Can't compare this"


def test_uncut_lines_fit_and_never_claim_ownership():
    long = "Skeletal Frost Mage Of The Long Name"
    cards = [c for c, *_ in GEMS] + [gem([long], more=12), gem([], [long, long]),
                                     gem(["Lightning Warp"], more=2),
                                     gem(kind="support", level=20)]
    for c in cards:
        t = ic.eval_card_text(c)
        assert len(t["head"]) <= CARD_LINE and len(t["line"]) <= CARD_LINE, t
        item = pc.item_view({"eval": dict(c, at=1.0, text=t)})
        said = " ".join([t["head"], t["line"], t["sentence"], item["compare"]["label"]]
                        + [r["text"] + " " + r["value"] for r in item["compare"]["rows"]])
        assert not item["sentence"][-1].endswith("..."), item
        assert not re.search(r"\b(own|owned|have|has|socketed|your gem)\b", said), said
    assert ic.eval_card_text(gem(["Lightning Warp"], more=2))["line"] == \
        "Can make: Lightning Warp"


def test_uncut_gem_on_play_names_each_gem():
    c = gem(["Arc", "Spark"], ["Frost Bomb"])
    item = pc.item_view({"eval": dict(c, at=1.0, text=ic.eval_card_text(c))})
    assert (item["word"], item["glyph"], item["kind"]) == ("Level 5 skill gem", "[-]", "error")
    assert item["compare"]["label"] == "Gems your build plans"
    assert item["compare"]["rows"][:4] == [
        {"text": "Arc", "value": "can make"}, {"text": "Spark", "value": "can make"},
        {"text": "Frost Bomb", "value": "check in game"}, {"text": "", "value": ""}]
    assert item["name"] == ""  # the big word names the gem
    c = gem(list("ABCD"), ["E"], more=3)
    rows = pc.item_view({"eval": dict(c, at=1.0, text=ic.eval_card_text(c))})["compare"]["rows"]
    assert rows[3:] == [{"text": "D", "value": "can make"}, {"text": "+4 more", "value": ""}]
    assert ic.GEM_ROWS == pc.COMPARE_ROWS


@pytest.mark.parametrize("loaded", [True, False])
def test_the_dashboard_names_the_uncut_gem_the_overlay_and_play_do_not(loaded):
    c = dict(gem(["Arc"]), build_loaded=loaded)
    if not loaded:
        c.update(error="no build loaded", parts={})
    st = state.SessionState()
    st.set_eval(c)
    snap = st.snapshot()
    assert snap["eval"]["text"]["item"] == "Uncut Skill Gem (Level 5)"
    assert (snap["card"]["head"], snap["card"]["line2"]) == ("Level 5 skill gem", "")
    assert snap["play"]["item"]["name"] == ""


def test_a_malformed_uncut_value_reads_as_no_answer():
    for value in ({}, [], {"kind": "x", "level": 5}, {"kind": "skill", "level": True},
                  {"kind": "skill", "level": 5, "gems": [7, {"name": None}], "more": "x"}):
        t = ic.eval_card_text(dict(gem(), parts={"uncut": value}))
        assert t["head"] == "Level 5 skill gem" and "None" not in str(t["line"])


# -- the copy sheet --------------------------------------------------------------------

def test_the_copy_sheet_lists_every_word_head_and_line():
    sheet = " ".join((ROOT / "docs/design/copy/itemcheck.md").read_text("ascii").split())
    for word in ic.MARK_WORDS:
        assert f"`{word}`" in sheet, word
    for reason, data, line, _s in UNSURE:
        if not data or line == ic.REASON_LINE.get(reason):
            assert f"`{line}`" in sheet, line
    for _c, _r, _d, _w, head, line, _s in ERRORS:
        if not re.search(r"\d", line):
            assert f"`{head}`" in sheet and f"`{line}`" in sheet, (head, line)
    for note in ic.LEVEL_NOTES.values():
        assert f"`{note}`" in sheet, note
    for line in ("You lose its granted skill", "Adds a granted skill", "Skill level drops",
                 "Skill level rises", "Plan grants another skill"):
        assert f"`{line}`" in sheet, line
    assert pv.CAP_NOTICE_ROW  # the sheet's Play rows are playview's
