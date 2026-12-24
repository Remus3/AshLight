"""Build alert and upgrade notice text (BUILD-LIVE, decision 0045).

Moved byte for byte out of server/al/state.py (TEST-STATE-TEXT-4): the
stale-build alert words and the upgrade notices for items checked earlier.
state.py re-exports every name, so state.<name> is the same object. Pure
functions and constants; stdlib only.
"""

from .common import CARD_LINE, _dict, _dicts, _num_text, _signed, _signed_points, _text


# BUILD-LIVE (decision 0045): the stale-build alert and the upgrade
# notices for items checked earlier. Exact-output tests in
# tests/test_build_live.py.
# TC-VERDICT-CAVEAT (F-042, F-043): every alert sentence names both routes
# (the Build tab paste and the item-key build load), and `short` is the
# overlay card's third line while the alert lasts (LINE_FIT at most; it is
# common.CARD_LINE, 26 since CARD-LINE-LIMIT-FLIP).
LINE_FIT = CARD_LINE
ALERT_ROUTES = ("on the Build tab, or copy the code in Path of Building and press "
                "the item key.")


def _a_class(value):
    """A class name with its article (a Ranger, an Invoker); a missing one
    reads "another class"."""
    word = _text(value, "")
    if not word:
        return "another class"
    return ("an " if word[:1].lower() in "aeiou" else "a ") + word


def _fit(text, fallback):
    return text if len(text) <= LINE_FIT else fallback


def build_alert_text(alert):
    """The words of a buildlive.alert() finding, or None: `head` (the alert
    heading), `short` (the overlay card's line 3, at most LINE_FIT) and
    `text` (the sentence, printed in the Your build card and as an item
    check note)."""
    a = _dict(alert)
    kind = a.get("kind")
    who = _text(a.get("character"), "this character")
    if kind == "missing":
        return {"kind": kind, "head": f"No build saved for {who} yet",
                "short": _fit(f"No build for {who}", "No build saved"),
                "text": f"No build saved for {who} yet. Paste a PoB code " + ALERT_ROUTES}
    if kind == "class":
        build_class = _a_class(a.get("build_class"))
        log_class = _a_class(a.get("log_class"))
        return {"kind": kind, "head": f"Build is for {build_class}",
                "short": _fit(f"Build is for {build_class}", "Build is for another class"),
                "text": (f"Build is for {build_class}, but {who} is {log_class}. "
                         f"Paste {who}'s own PoB code " + ALERT_ROUTES)}
    if kind == "level":
        built = _num_text(a.get("build_level"))
        return {"kind": kind, "head": f"Build is from level {built}",
                "short": _fit(f"Build is from level {built}", "Build is for a lower level"),
                "text": (f"Build is from level {built}; you are level "
                         f"{_num_text(a.get('level'))}. Paste a fresh PoB code "
                         + ALERT_ROUTES)}
    return None


def other_word(source):
    """The other item of a compare in one word: a planned one is not
    "yours"."""
    return "plan" if source == "plan" else "yours"


# a defence code: (short word, name)
DEFENCES = {"armour": ("Armour", "Armour"), "evasion": ("Evasion", "Evasion"),
            "es": ("ES", "Energy shield"), "spirit": ("Spirit", "Spirit"),
            "block": ("Block", "Block chance")}
PERCENT = DEFENCES["block"]  # the words whose number is a percentage


def printed_unit(word):
    """"%" after the number of a percentage, "" for the others."""
    return "%" if word in PERCENT else ""


ROLLS = {"better": "Nothing on it is worse", "worse": "Nothing on it is better"}


def printed_pair(data):
    """(short word, new, old) of the printed number that settled a verdict,
    or None when none did."""
    data = _dict(data)
    known = DEFENCES.get(data.get("defence")) if isinstance(data.get("defence"), str) else None
    for word, a, b in (("DPS", "dps_new", "dps_old"),
                       (known and known[0], "def_new", "def_old")):
        pair = data.get(a), data.get(b)
        if word and not any(isinstance(v, bool) or not isinstance(v, (int, float))
                            for v in pair):
            return (word,) + pair
    return None


def rolls_line(data):
    """The line of a verdict where one item is better in everything, or None."""
    every = _dict(data).get("every")
    return ROLLS.get(every) if isinstance(every, str) else None


def printed_line(data, source=None):
    """"DPS 94, yours 42" of the printed number that settled a card or
    notice, or None when none did."""
    pair = printed_pair(data)
    if pair is None:
        return None
    word, new, old = pair
    unit = printed_unit(word)
    return f"{word} {_num_text(new)}{unit}, {other_word(source)} {_num_text(old)}{unit}"


def _upgrade_delta(n):
    fact = printed_line(n, n.get("against"))
    rolls = rolls_line(n)
    if fact or rolls:
        return fact or "with nothing worse"  # only an upgrade is in the list
    d = n.get("score_delta") or 0
    if n.get("source") in ("pob", "pob_cached"):
        return _signed(d) + "%"
    return _signed_points(d)


def upgrade_notice_text(n):
    """One upgrade notice: `head` (new or not, slot, item), `line` (what it
    replaces, or which planned item it beats, and by how much) and `fit`
    (what it was judged against)."""
    n = _dict(n)
    name = _text(n.get("name") or n.get("base"), "Unnamed item")
    slot = _text(n.get("slot"), "its slot")
    head = ("New upgrade" if n.get("new") else "Upgrade") + f" for {slot}: {name}"
    delta = _upgrade_delta(n)
    if n.get("against") == "plan":
        line = f"Beats your build's {_text(n.get('replaces'), 'item')}, {delta}."
    else:
        line = f"Replaces {_text(n.get('replaces'), 'your item')}, {delta}."
    if n.get("build_class"):
        fit_text = f"Judged for your {_text(n.get('build_class'), 'current')} build."
    elif n.get("against") == "plan":
        fit_text = "Judged for your build."
    else:
        fit_text = "Judged against the item you wear."
    return {"head": head, "line": line, "fit": fit_text}


def upgrades_text(view):
    """The heading line of the upgrade list ("" with none: the dashboard
    then hides the list)."""
    count = len(_dicts(_dict(view).get("items")))
    if count == 0:
        return ""
    if count == 1:
        return "1 item you checked is an upgrade now."
    return f"{count} items you checked are upgrades now."
