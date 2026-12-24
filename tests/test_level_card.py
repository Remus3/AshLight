"""LEVELUP-OVERLAY-LINE (decision 0014 amendment 2026-12-24): one overlay card
per level-up, in the gem holder's place.

- both parts (the plan's passive for this point, the plan gems the level
  opens), each part alone, or no card with neither;
- the passive part only for a Kindler plan in use by this character, at this
  level; never for a pasted build; no card while character_doubt is set;
- every line is at most 26 characters, with real names;
- the "Keep a card for" time runs from the level-up line: a part that comes
  late fills the same card, a newer level-up replaces it;
- a press card drops it for good, a zone card and an open trade only cover
  it, a new game run or parts.moment off means no card.

The log lines, plans and snapshots are invented fixtures; no game file is
read and nothing is sent.
"""

import json
from pathlib import Path

import pytest

from server.al import layout, parser, zoneguide
from server.al.overlayview import CARD_HOLDERS, MOMENT_CARD_S
from server.al.state import SessionState
from server.al.text import levelcard as words
from server.al.text.common import CARD_LINE
from server.al.theorycraft import gemadvice

ROOT = Path(__file__).resolve().parents[1]
T0 = 60000.0
CARD_S = layout.CARD_S[0]
WHO = "Emberwright"
OTHER = "Frostwright"
RELOG = {"type": "char_select"}
OPEN = "2026/11/16 20:00:00 ***** LOG FILE OPENING *****"
TRADE = ("2026/11/16 20:00:02 1000 1a2b3c4d [INFO Client 4242] @From Tradewind: Hi, I "
         "would like to buy your Grim Bane Ruby Ring listed for 5 exalted in Standard "
         "(stash tab \"Sale\"; position: left 3, top 7)")
ACCEPTED = "2026/11/16 20:00:03 1100 1a2b3c4d [INFO Client 4242] : Trade accepted."
DEATH = f"2026/11/16 20:00:01 950 1a2b3c4d [INFO Client 4242] : {WHO} has been slain."
GEN = ("2026/11/16 20:00:04 1200 2b3c4d5e [DEBUG Client 4242] Generating level "
       "1 area \"G1_1\" with seed 1234567")
SCENE = "2026/11/16 20:00:05 1300 2b3c4d5e [INFO Client 4242] [SCENE] Set Source [The Riverbank]"

GEMS = ("Frost Bomb", "Flame Wall", "Ice Nova")
INDEX = gemadvice.with_levels(gemadvice.table({
    f"Metadata/Items/Gems/SkillGem{i}": {
        "base_item": {"display_name": n, "release_state": "released"},
        "crafting_level": 5, "crafting_types": ["Elemental"], "gem_type": "active",
        "tags": ["spell"]} for i, n in enumerate(GEMS)}), {5: 21})


def _level(level, who=WHO):
    return (f"2026/11/16 20:00:01 900 1a2b3c4d [INFO Client 4242] : "
            f"{who} (Witch) is now level {level}")


class Clock:
    def __init__(self, t=T0):
        self.t = t

    def __call__(self):
        return self.t


def _state(gems=(), owner=WHO, level=20):
    """A state at `level` whose plan of `owner` holds `gems`."""
    st = SessionState(clock=Clock())
    st.set_gem_unlock(gems=list(gems), index=INDEX, owner=owner)
    _feed(st, _level(level), at=T0 - 500)
    return st


def _feed(st, *lines, at):
    st._clock.t = at
    for line in lines:
        ev = dict(line) if isinstance(line, dict) else parser.parse_line(line)
        assert ev is not None, line
        ev["recv_ts"] = at
        st.apply(ev)


def _plan(st, level=21, name="Attribute", toward="Heavy Blows", doubtful=False, **over):
    """Publish the Progression summary as the core tick does."""
    view = {"key": "k%s" % level, "source": "kindler", "in_use": True, "level": level,
            "character": WHO, "next": [],
            "take": {"name": name, "toward": toward, "doubtful": doubtful}}
    view.update(over)
    st.publish("progression", view)


def _card(st, at):
    st._clock.t = at
    card = st.snapshot()["card"]
    return card if card is None or card["kind"] != "hint" else None


def _lines(card):
    return (card["head"], card["line2"], card["line3"])


# -- the words ---------------------------------------------------------------

@pytest.mark.parametrize("kwargs, lines", [
    ({"passive": "Attribute", "toward": "Heavy Blows", "gems": ["Frost Bomb"]},
     ("Level 21", "Passive: Attribute", "Gem: Frost Bomb")),
    ({"passive": "Attribute", "gems": ["Frost Bomb", "Flame Wall", "Ice Nova"]},
     ("Level 21", "Passive: Attribute", "Opens 3 plan gems")),
    ({"passive": "Attribute", "gems": ["Frost Bomb", {"name": "Bone Archer", "inferred": True}]},
     ("Level 21", "Passive: Attribute", "Check: 2 plan gems")),
    ({"passive": "Attribute", "toward": "Heavy Blows"},
     ("Level 21", "Passive: Attribute", "toward Heavy Blows")),
    ({"passive": "Heavy Blows"}, ("Level 21", "Passive: Heavy Blows", "")),
    ({"gems": ["Frost Bomb"]}, ("Plan gem at level 21", "Frost Bomb", "")),
    ({"gems": ["Frost Bomb", "Flame Wall"]},
     ("2 plan gems at level 21", "Frost Bomb", "Flame Wall")),
    ({"gems": ["Frost Bomb", "Flame Wall", "Ice Nova"]},
     ("3 plan gems at level 21", "Frost Bomb", "and 2 more")),
    ({}, None),
    # a gem whose cut AshLight only infers keeps its hedge (decision 0094)
    ({"passive": "Attribute", "gems": [{"name": "Bone Archer", "inferred": True}]},
     ("Level 21", "Passive: Attribute", "Check: Bone Archer")),
])
def test_the_lines_are_pinned(kwargs, lines):
    assert words.card_lines(21, **kwargs) == lines


@pytest.mark.parametrize("name, line2", [
    ("Dread Engineer", "Passive: Dread Engineer"),
    ("Projectile Damage", "Passive: Projectile Damage"),        # 26 with the prefix
    ("Accuracy and Attack Damage", "Accuracy and Attack Damage"),  # 26 without it
    ("Fr\u00f6st Peak", "Passive: Frst Peak"),
])
def test_a_name_that_fits_one_line_keeps_the_third(name, line2):
    assert words.card_lines(100, passive=name, toward="Peak") == ("Level 100", line2,
                                                                  "toward Peak")
    assert words.card_lines(100, passive=name, gems=["Spark"]) == ("Level 100", line2,
                                                                   "Gem: Spark")


@pytest.mark.parametrize("name, two", [
    ("Energy Shield and Mana Regeneration", ("Energy Shield and Mana", "Regeneration")),
    ("Channelling Damage and Defences", ("Channelling Damage and", "Defences")),
    ("Stun and Ailment Threshold from Energy Shield",
     ("Stun and Ailment Threshold", "from Energy Shield")),
    # longer than two lines: the second is cut at a word
    ("Gain Maximum Endurance Charges on Gaining Endurance Charge",
     ("Gain Maximum Endurance", "Charges on Gaining...")),
])
@pytest.mark.parametrize("doubtful", [False, True])
def test_alone_a_long_name_wraps_and_the_aim_goes(name, two, doubtful):
    """Nothing is cut that one more line can hold, so a name that would be
    doubtful in one line is said whole."""
    assert words.card_lines(21, passive=name, toward="Heavy Blows",
                            doubtful=doubtful) == ("Level 21",) + two


@pytest.mark.parametrize("kwargs, third", [
    ({"toward": "Captivating Companionship"}, "toward Captivating..."),
    ({"toward": "Long Distance Relationship"}, "toward Long Distance..."),
    ({"toward": "K" * 40}, "toward " + "K" * 16 + "..."),
    ({"gems": ["Cast on Elemental Ailment"]}, "Gem: Cast on Elemental..."),
    ({"gems": ["Ancestral Warrior Totem"]}, "Gem: Ancestral Warrior..."),
    ({"gems": [{"name": "Siege Cascade Barrage", "inferred": True}]}, "Check: Siege Cascade..."),
])
def test_line_3_always_says_what_it_names(kwargs, third):
    """A bare notable read as a second passive to take, a bare gem as neither."""
    assert words.card_lines(21, passive="Attribute", **kwargs) == (
        "Level 21", "Passive: Attribute", third)


def test_beside_a_gem_a_long_name_is_cut_at_a_word_or_not_said():
    name = "Energy Shield and Mana Regeneration"
    assert words.card_lines(21, passive=name, gems=["Spark"]) == (
        "Level 21", "Energy Shield and Mana...", "Gem: Spark")
    assert words.card_lines(21, passive=name, gems=["Spark"], doubtful=True) == (
        "Level 21", "Passive: see Next up", "Gem: Spark")
    # a name that fits is never doubtful
    assert words.card_lines(21, passive="Attribute", gems=["Spark"], doubtful=True)[1] == (
        "Passive: Attribute")


def test_a_cut_is_doubtful_when_another_passive_reads_the_same():
    names = ["Channelling Damage and Speed", "Channelling Damage and Defences",
             "Energy Shield and Mana Regeneration", "Attribute", "Attribute"]
    assert words.doubtful(names[0], names) is True
    assert words.doubtful(names[2], names + [names[2]]) is False    # the same name twice
    assert words.doubtful("Attribute", names) is False


def test_a_cut_is_doubtful_when_it_is_another_passives_whole_name():
    long, short = "Armour and Evasion while Surrounded", "Armour and Evasion"
    assert words.clip_words(long) == short + "..."
    assert words.doubtful(long, [long, short]) is True
    assert words.doubtful(long, [long, "Armour", "Armour and Evasion Rating"]) is False
    assert words.doubtful(short, [long, short]) is False           # said whole
    assert words.card_lines(21, passive=long, gems=["Spark"], doubtful=True) == (
        "Level 21", "Passive: see Next up", "Gem: Spark")
    assert words.card_lines(21, passive=long, toward="Heavy Blows", doubtful=True) == (
        "Level 21", "Armour and Evasion while", "Surrounded")


def test_the_longest_real_names_fit_every_line():
    names = ["Gain Maximum Endurance Charges on Gaining Endurance Charge",
             "Energy Shield and Armour applies to Elemental Resistance",
             "Dread Engineer's Concoction", "Captivating Companionship",
             "Long Distance Relationship", "Conduit of the Stormy Seas",
             "Avowed Inexorable Critical", "Heavy Blows"]
    for a in names:
        for b in names:
            for card in (words.card_lines(100, passive=a, toward=b),
                         words.card_lines(100, passive=a, gems=[b]),
                         words.card_lines(100, passive=a, gems=[{"name": b, "inferred": True}]),
                         words.card_lines(100, passive=a, gems=[b] * 64)):
                assert all(line.isascii() and len(line) <= CARD_LINE for line in card), card
    # an inferred gem never loses its hedge
    long = words.card_lines(100, passive="A", gems=[{"name": "B" * 40, "inferred": True}])
    assert long[2].startswith("Check: ")


def test_the_copy_sheet_lists_every_template():
    sheet = " ".join((ROOT / "docs/design/copy/levelcard.md").read_text(encoding="utf-8").split())
    for t in (words.HEAD, words.PASSIVE, words.TOWARD, words.GEM, words.GEMS,
              words.GEMS_CHECK, words.SEE):
        assert f"`{t}`" in sheet, t


# -- which parts show --------------------------------------------------------

def test_both_parts_make_one_card():
    st = _state(gems=["Frost Bomb"])
    _feed(st, _level(21), at=T0)
    _plan(st)
    card = _card(st, T0 + 1)
    assert _lines(card) == ("Level 21", "Passive: Attribute", "Gem: Frost Bomb")
    assert (card["kind"], card["verdict"], card["expires_at"]) == ("gem", "", T0 + CARD_S)


def test_each_part_alone_and_neither():
    st = _state()
    _feed(st, _level(21), at=T0)
    assert _card(st, T0) is None                       # neither
    _plan(st)
    assert _lines(_card(st, T0 + 1)) == ("Level 21", "Passive: Attribute", "toward Heavy Blows")
    _plan(st, toward=None)
    assert _lines(_card(st, T0 + 2)) == ("Level 21", "Passive: Attribute", "")
    _plan(st, take=None)                               # a finished order
    assert _card(st, T0 + 3) is None
    st = _state(gems=["Frost Bomb"])
    _feed(st, _level(21), at=T0)
    assert _lines(_card(st, T0)) == ("Plan gem at level 21", "Frost Bomb", "")


@pytest.mark.parametrize("over", [
    {"source": "pob"},                  # a pasted build has no order (decision 0097)
    {"in_use": False},                  # a plan only offered for viewing
    {"character": "Frostwright"},       # another character's plan
    {"character": None},                # nobody's: never guessed
    {"level": 20},                      # the model of the level before
    {"take": {"name": "", "toward": None}}, {"take": "Attribute"}, {"take": {}},
])
def test_no_passive_part_without_this_characters_plan_at_this_level(over):
    st = _state(gems=["Frost Bomb"])
    _feed(st, _level(21), at=T0)
    _plan(st, **over)
    assert _lines(_card(st, T0 + 1)) == ("Plan gem at level 21", "Frost Bomb", "")
    st = _state()
    _feed(st, _level(21), at=T0)
    _plan(st, **over)
    assert _card(st, T0 + 1) is None


def test_a_doubtful_name_is_not_said_beside_a_gem():
    long = "Channelling Damage and Defences"
    for flag, line2 in ((True, "Passive: see Next up"), (False, "Channelling Damage and..."),
                        (None, "Passive: see Next up")):       # not known: not claimed
        st = _state(gems=["Frost Bomb"])
        _feed(st, _level(21), at=T0)
        _plan(st, name=long, doubtful=flag)
        assert _lines(_card(st, T0 + 1)) == ("Level 21", line2, "Gem: Frost Bomb")
    st = _state()
    _feed(st, _level(21), at=T0)
    _plan(st, name=long, doubtful=True)
    assert _lines(_card(st, T0 + 1)) == ("Level 21", "Channelling Damage and", "Defences")


def test_no_gem_part_without_level_data():
    st = _state(gems=["Frost Bomb"])
    st.set_gem_unlock(index=None)
    _feed(st, _level(21), at=T0)
    _plan(st)
    assert _lines(_card(st, T0))[1:] == ("Passive: Attribute", "toward Heavy Blows")


def test_only_the_players_own_new_level_makes_a_card():
    st = _state()
    _plan(st, level=20)
    assert _card(st, T0) is None                       # no level-up in the card time
    _feed(st, _level(20, who="Partyfriend"), at=T0)
    assert _card(st, T0) is None
    _feed(st, _level(20), at=T0)                       # a repeated line
    assert _card(st, T0) is None


def test_a_party_members_level_up_after_a_resume_makes_no_card():
    """Resume restores the counters, so they cannot say whose line it was."""
    st = SessionState(clock=Clock())
    st.restore({"character": WHO, "level": 21, "level_ups": 5})
    _plan(st)
    _feed(st, _level(21, who="Partyfriend"), at=T0)
    assert st.character == WHO and _card(st, T0) is None


# -- time and order ----------------------------------------------------------

@pytest.mark.parametrize("card_s", layout.CARD_S)
def test_the_card_time_runs_from_the_level_up_line(card_s):
    st = _state()
    st.set_overlay_layout(layout.normalize({"card_s": card_s}))
    _feed(st, _level(21), at=T0)
    _plan(st)
    assert _card(st, T0 + 5)["expires_at"] == T0 + card_s
    assert _card(st, T0 + card_s - 0.1) is not None
    assert _card(st, T0 + card_s) is None


def test_a_late_gem_part_fills_the_card_and_keeps_its_time():
    st = _state(gems=["Flame Wall"], owner=OTHER)      # the plan is not swapped yet
    _feed(st, _level(21), at=T0)
    _plan(st)
    before = _card(st, T0 + 2)
    assert _lines(before)[2] == "toward Heavy Blows"
    st._clock.t = T0 + 4
    st.set_gem_unlock(gems=["Frost Bomb"], owner=WHO)
    after = _card(st, T0 + 4)
    assert _lines(after) == ("Level 21", "Passive: Attribute", "Gem: Frost Bomb")
    assert after["expires_at"] == before["expires_at"] == T0 + CARD_S


def test_a_part_later_than_the_card_time_shows_nothing():
    st = _state(gems=["Flame Wall"], owner=OTHER)
    _feed(st, _level(21), at=T0)
    st._clock.t = T0 + CARD_S + 1
    _plan(st)
    st.set_gem_unlock(gems=["Frost Bomb"], owner=WHO)
    assert _card(st, T0 + CARD_S + 1) is None


def test_a_second_level_up_replaces_the_card():
    st = _state(gems=["Frost Bomb"])
    _feed(st, _level(21), at=T0)
    _plan(st)
    _feed(st, _level(22), at=T0 + 6)
    assert _card(st, T0 + 6) is None                   # 21's parts are not 22's
    _plan(st, level=22, name="Heavy Blows", toward=None)
    card = _card(st, T0 + 7)
    assert _lines(card) == ("Level 22", "Passive: Heavy Blows", "")
    assert card["expires_at"] == T0 + 6 + CARD_S


def test_a_press_is_never_displaced_and_drops_the_card_for_good():
    st = _state()
    _feed(st, _level(21), at=T0)
    _plan(st)
    assert _card(st, T0) is not None
    st._clock.t = T0 + 1
    st.overlay.on_press(T0 + 1)
    assert _card(st, T0 + 1) is None
    _plan(st, name="Heavy Blows")                      # a late part does not revive it
    assert _card(st, T0 + 2) is None
    kinds = [h["kind"] for h in CARD_HOLDERS]
    assert kinds.index("press") < kinds.index("sample") < kinds.index("moment") \
        < kinds.index("gem") < kinds.index("hint")


def test_a_live_press_card_keeps_the_slot_over_a_level_up():
    st = _state()
    ev = {"ok": True, "item": {"name": "Grim Grip", "base": "Ringmail Gauntlets"}}
    st._clock.t = T0
    st.set_eval(ev)
    held = _card(st, T0)
    assert held is not None and held["kind"] not in ("gem", "zone")
    _feed(st, _level(21), at=T0 + 1)
    _plan(st)
    assert _card(st, T0 + 2) == held


def test_a_zone_card_covers_it_and_it_returns_with_its_own_expiry():
    st = _state()
    st.set_zone_guide(guide=zoneguide.load())
    _feed(st, _level(21), at=T0)
    _plan(st)
    _feed(st, GEN, SCENE, at=T0 + 3)
    assert _card(st, T0 + 3)["kind"] == "zone"
    assert _card(st, T0 + 3 + MOMENT_CARD_S - 0.1)["kind"] == "zone"
    back = _card(st, T0 + 3 + MOMENT_CARD_S)
    assert (back["kind"], back["head"], back["expires_at"]) == ("gem", "Level 21", T0 + CARD_S)


def test_an_open_trade_holds_the_slot_while_the_clock_runs():
    st = _state()
    _feed(st, _level(21), at=T0)
    _plan(st)
    _feed(st, TRADE, at=T0 + 1)
    assert _card(st, T0 + 2) is None
    _feed(st, ACCEPTED, at=T0 + 10)
    assert _card(st, T0 + 10)["expires_at"] == T0 + CARD_S


def test_a_new_game_run_or_moment_off_means_no_card():
    st = _state()
    _feed(st, _level(21), at=T0)
    _plan(st)
    st.set_overlay_layout(layout.normalize({"parts": {"moment": False}}))
    assert _card(st, T0 + 1) is None
    st.set_overlay_layout(layout.normalize({}))
    assert _card(st, T0 + 2) is not None
    _feed(st, OPEN, at=T0 + 3)
    assert _card(st, T0 + 3) is None


def test_no_card_while_the_character_is_in_doubt():
    st = SessionState(clock=Clock())
    _feed(st, _level(12, who=OTHER), RELOG, _level(20), at=T0 - 500)
    _feed(st, _level(21), at=T0)
    _plan(st)
    assert _card(st, T0 + 1) is not None
    _feed(st, RELOG, at=T0 + 2)                        # who logs in next is not known
    assert st.snapshot()["character_doubt"] is True
    assert _card(st, T0 + 2) is None
    _feed(st, DEATH, at=T0 + 5)                        # it is the same character
    assert st.snapshot()["character_doubt"] is False
    assert _card(st, T0 + 5)["expires_at"] == T0 + CARD_S


def test_the_card_never_follows_the_player_to_another_character():
    st = SessionState(clock=Clock())
    _feed(st, _level(12, who=OTHER), RELOG, _level(20), at=T0 - 500)
    _feed(st, _level(21), at=T0)
    _plan(st)
    _feed(st, RELOG, DEATH.replace(WHO, OTHER), at=T0 + 3)
    assert st.character == OTHER
    assert _card(st, T0 + 4) is None


# -- the overlay's own feed --------------------------------------------------

def test_the_overlay_feed_carries_the_card_and_no_progression_view():
    from server.al import overlayview
    st = _state()
    _feed(st, _level(21), at=T0)
    _plan(st)
    st._clock.t = T0 + 1
    small = overlayview.small(st.snapshot())
    assert small["card"]["head"] == "Level 21" and "progression" not in small
    json.dumps(small)
