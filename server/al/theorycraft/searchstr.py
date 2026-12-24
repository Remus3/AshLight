"""UTIL-SEARCHSTR: stash / vendor search strings from the loaded build.

Pure functions (decision 0030): the loaded Path of Building build in, a
short list of search strings out. The player copies one with the
dashboard's Copy button (the clipboard write happens only on that click,
decision 0014) and pastes it into the game's search box. AshLight never
types into the game.

Syntax (the in-game stash / vendor search box, research 0025, checked
2026-11-17): the box takes a regular expression; one double-quoted string
keeps spaces inside a term; `|` between terms means OR; a leading `!`
inside the quotes means NOT (the whole OR group); quoted blocks separated
by a space must all match (AND, not used here). Terms are matched as text
on the item, case-insensitive. Terms here are plain lower-case words:
every character the box treats as syntax (quotes, `|`, `!`, regex marks)
is removed, so a term never breaks the string. A string is at most MAX_LEN
characters: 250 since PoE2 0.5.0 ("Increased the maximum character limit
of search textboxes to 250 characters", GGG patch notes); whole terms are
dropped from the end to fit, never cut.
"""

import re

from .. import num
from . import waystone

MAX_LEN = 250
RES_CAP = waystone.RES_CAP
_UNSAFE = re.compile(r"[^a-z0-9 '%-]")


def clean(term):
    """A term with search syntax removed, lower case, single spaces."""
    t = _UNSAFE.sub(" ", str(term or "").lower())
    return " ".join(t.split())


def join(terms, negate=False, cap=MAX_LEN):
    """(string, kept count) for terms OR-ed in one quoted string, at most
    `cap` characters; (None, 0) when no term is left."""
    out = []
    for t in terms:
        c = clean(t)
        if c and c not in out:
            out.append(c)
    while out:
        text = '"' + ("!" if negate else "") + "|".join(out) + '"'
        if len(text) <= cap:
            return text, len(out)
        out.pop()
    return None, 0


def _resist_terms(stats):
    terms = []
    for el in ("fire", "cold", "lightning"):
        v = num.plain(stats.get(waystone.RES_STAT[el]))
        if v is None or v < RES_CAP:
            terms.append(f"{el} res")
    if len(terms) >= 2:
        terms.append("all elemental res")
    chaos = num.plain(stats.get(waystone.RES_STAT["chaos"]))
    if chaos is None or chaos < 0:
        terms.append("chaos res")
    return terms


def _defence_terms(stats):
    life, es = num.plain(stats.get("Life")), num.plain(stats.get("EnergyShield"))
    if life is None and es is None:
        return ["maximum life", "maximum energy shield"]
    life, es = life or 0, es or 0
    if es >= life * 2:
        return ["maximum energy shield"]
    if life >= es * 2:
        return ["maximum life"]
    return ["maximum life", "maximum energy shield"]


def _bases(build):
    out = []
    gear = getattr(build, "gear", None)
    for slot, item in (gear.items() if isinstance(gear, dict) else ()):
        if str(slot).lower().startswith(("flask", "charm")):
            continue
        rarity = (getattr(item, "rarity", None) or "").upper()
        base = getattr(item, "base", None)
        if rarity in ("RARE", "NORMAL", "UNIQUE") and isinstance(base, str) and base.strip():
            out.append(base)
    return out


# id, label (dashboard heading), why (one plain sentence)
SPEC = (
    ("resists", "Resistances you still need",
     "Finds gear with the resistances your build has below the cap."),
    ("defence", "Life or energy shield",
     "Finds gear with the defence your build stacks."),
    ("movement", "Faster boots", "Finds boots with movement speed."),
    ("bases", "Item bases you wear", "Finds the item bases your build wears."),
    ("waystone", "Waystones without risky mods",
     "Finds waystones without the mods that are risky for your build."),
    ("tablet", "Precursor tablets with rewards",
     "Finds precursor tablets with reward mods."),
    ("relic", "Relics for the Trial",
     "Finds relics that help your Honour or Sacred Water."),
)

# UTIL-SEARCHSTR-TABLET: what is worth finding, per pool, in order. A term is
# the words matched in the cached snapshot's own mod line, never a word
# written here: a want no mod carries gives no term (no digits, so a term
# never spans a rolled number).
WANTS = {
    "tablet": (r"rarity of items", r"quantity of items", r"pack size",
               r"rare monsters", r"magic monsters",
               r"(?:quantity|chance) of waystones|waystones found"),
    "relic": (r"maximum honour", r"honour resistance", r"honour restored|restore honour",
              r"sacred water", r"merchant prices"),
}
_WANTS = {pool: tuple(re.compile(w) for w in wants) for pool, wants in WANTS.items()}


def _pool_terms(pools, pool):
    lines = (pools or {}).get(pool) or ()
    low = [str(line).lower() for line in lines]
    out = []
    for rx in _WANTS[pool]:
        out.extend(sorted({m.group(0) for m in map(rx.search, low) if m}))
    return out


def strings(build, pools=None):
    """[{"id", "label", "why", "text", "terms", "dropped"}] for the loaded
    build; [] with no build. A string with no term is left out. pools: the
    tablet and relic mod wording (endgamemods), or None."""
    if build is None:
        return []
    stats = getattr(build, "stats", None)
    stats = stats if isinstance(stats, dict) else {}
    sources = {
        "resists": (_resist_terms(stats), False),
        "defence": (_defence_terms(stats), False),
        "movement": (["movement speed"], False),
        "bases": (_bases(build), False),
        "waystone": (waystone.avoid_terms(build), True),
        "tablet": (_pool_terms(pools, "tablet"), False),
        "relic": (_pool_terms(pools, "relic"), False),
    }
    out = []
    for sid, label, why in SPEC:
        terms, negate = sources[sid]
        wanted = len({clean(t) for t in terms if clean(t)})
        text, kept = join(terms, negate=negate)
        if text is None:
            continue
        out.append({"id": sid, "label": label, "why": why, "text": text,
                    "terms": kept, "dropped": wanted - kept})
    return out
