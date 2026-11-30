"""Rotation words (TC-ROT-MODEL, decision 0100 items 5, 7 and 9).

The rows of the Rotation holder in Play region I, built from
theorycraft/rotation.order(). Copy sheet: docs/design/copy/rotation.md.
At most ROWS_MAX rows of at most ROW_MAX characters, ASCII, no exclamation
mark; a skill name too long for its row is clipped with "...". Every
number is a raw Path of Building output (decision 0100 item 3); no timer,
no uptime and no cue timed to the player's casts. Pure constants and
functions; stdlib only.
"""

ROWS_MAX = 3
ROW_MAX = 52
CLIP = "..."

# order rows
KEEP = "Keep {skill} up: recast every {n} s"
PACKS = "Pack skills: {names}"
PACKS_MORE = "Pack skills: {names} and {n} more"
BOSS = "Boss skill: {skill}"
PINNACLE = "Pinnacle boss skill: {skill}"

# state rows
OFF = "Rotation needs the calc component: Settings, Checks."
PENDING = "Ordering your skills in Path of Building."
FAILED = "Rotation failed. It reruns on a new build or zone."
PARTIAL = "Partial order: Path of Building stopped early."
NO_SKILLS = "No keep-up or pack skill in this build."
NO_TAGS = "Packs need the skill gem list: Settings, Checks."

# situation note (TC-ROT-SITUATION, decision 0100 item 6): shown beside the
# rows when a map's enemy resistances came from a waystone press
WAYSTONE = "Enemy resistances from your last waystone check."


def _ascii(text):
    return " ".join("".join(c for c in str(text) if 32 <= ord(c) < 127).split())


def seconds(value):
    """A PoB duration as written: up to 2 decimals, no trailing zeros."""
    text = "%.2f" % float(value)
    return text.rstrip("0").rstrip(".") if "." in text else text


def _fill(template, field, name, **kw):
    """template with `name` in `field`, the name clipped with "..." when
    the row would pass ROW_MAX."""
    name = _ascii(name)
    line = template.format(**{field: name}, **kw)
    if len(line) <= ROW_MAX:
        return line
    room = ROW_MAX - (len(line) - len(name)) - len(CLIP)
    return template.format(**{field: name[:max(room, 1)].rstrip() + CLIP}, **kw)


def keep_row(row):
    """The keep-up row, or None for a name with no ASCII left."""
    if not _ascii(row["name"]):
        return None
    return _fill(KEEP, "skill", row["name"], n=seconds(row["every_s"]))


def boss_row(boss):
    """The boss row, or None for a name with no ASCII left."""
    if not _ascii(boss["name"]):
        return None
    return _fill(PINNACLE if boss.get("value") == "Pinnacle" else BOSS, "skill",
                 boss["name"])


def packs_row(packs):
    """The pack row, or None when no name has ASCII left."""
    names = [n for n in (_ascii(p["name"]) for p in packs) if n]
    if not names:
        return None
    for keep in range(len(names), 0, -1):
        rest = len(names) - keep
        shown = ", ".join(names[:keep])
        line = (PACKS_MORE.format(names=shown, n=rest) if rest
                else PACKS.format(names=shown))
        if len(line) <= ROW_MAX:
            return line
    rest = len(names) - 1
    if rest:
        return _fill(PACKS_MORE, "names", names[0], n=rest)
    return _fill(PACKS, "names", names[0])


def rows(model, boss=True):
    """The holder's rows for one order (rotation.order): a state row, or
    keep-up rows, then the pack row, then the boss row (`boss` False drops
    it, for a zone without a guided boss). Packs and boss keep their rows;
    keep-up rows take what is left. A partial order is labelled first."""
    model = model if isinstance(model, dict) else {}
    state = model.get("state")
    if state == "off":
        return [OFF]
    if state == "pending":
        return [PENDING]
    if state not in ("final", "partial"):
        return [FAILED]
    head = [PARTIAL] if state == "partial" else []
    tail = []
    pack = packs_row(model["packs"]) if model.get("packs") else None
    if pack:
        tail.append(pack)
    elif not model.get("packs") and not model.get("tags"):
        tail.append(NO_TAGS)
    top = boss_row(model["boss"]) if boss and model.get("boss") else None
    if top:
        tail.append(top)
    keep = [r for r in (keep_row(k) for k in model.get("keep") or ()) if r]
    if not keep and not pack and not top:
        if model.get("tags") or not tail:
            return (head + [NO_SKILLS])[:ROWS_MAX]
    room = max(ROWS_MAX - len(head) - len(tail), 0)
    return (head + keep[:room] + tail)[:ROWS_MAX]
