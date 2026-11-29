"""TC-ROT-GATES (decision 0100 item 4): the enemy exposure options that
Path of Building PoE2 itself flag-gates, read as TEXT from the pinned
checkout's src/Modules/ConfigOptions.lua.

A rotation copy of the build (decision 0100 item 1) may tick only the
exposure options PoB gates on the build's own skills: a top-level option
line of the shape

    \\t{ var = "conditionEnemy<Element>Exposure", type = "check", ...,
        ifFlag = "Condition:CanApply<Element>Exposure", ... }

PoB shows such an option only while a skill in the active skill list sets
that flag, so ticking it never grants an exposure the build cannot apply.
Shock, chill and every other condition, an exposure option with no flag,
a flag naming another element, a table-form flag or a var given twice are
left out: nothing is guessed.

Conditions (the decision 0083 point 3 route of pobtext.py): the file is
read only when config/tc_pins.json has its "pob2_files" entry, the
checkout marker names the pinned archive sha256 and the file (at most
MAX_BYTES) matches its sha256. Nothing is ever run as Lua: this is a line
scanner. The parse is done once per pin and kept in memory
(ExposureGates). Standard library only; no network code.
"""

import re

from . import pobtext

REL = "src/Modules/ConfigOptions.lua"
MAX_BYTES = 512 * 1024
_OPTION = re.compile(r'^\t\{ var = "([A-Za-z0-9_]{1,80})", type = "([a-z]{1,20})",(.*)$')
_IF_FLAG = re.compile(r'\bifFlag\s*=\s*"([A-Za-z0-9_:]{1,80})"')
_EXPOSURE_VAR = re.compile(r"^conditionEnemy([A-Z][a-z]{1,20})Exposure$")


def parse_exposure_gates(text):
    """{var: {"element", "flag"}} in file order from the text of PoB's
    ConfigOptions.lua: every top-level check option conditionEnemy<E>Exposure
    whose plain-string ifFlag is exactly Condition:CanApply<E>Exposure. A var
    on two option lines is dropped. Over pobtext.MAX_LINES lines, or not a
    string, gives {}."""
    if not isinstance(text, str):
        return {}
    lines = text.replace("\r\n", "\n").split("\n")
    if len(lines) > pobtext.MAX_LINES:
        return {}
    out, seen, twice = {}, set(), set()
    for line in lines:
        m = _OPTION.match(line)
        if not m:
            continue
        var, kind, rest = m.groups()
        if var in seen:
            twice.add(var)
            continue
        seen.add(var)
        em = _EXPOSURE_VAR.match(var)
        fm = _IF_FLAG.search(rest)
        if kind != "check" or not em or not fm:
            continue
        element = em.group(1)
        if fm.group(1) != f"Condition:CanApply{element}Exposure":
            continue
        out[var] = {"element": element, "flag": fm.group(1)}
    for var in twice:
        out.pop(var, None)
    return out


def load_exposure_gates(root, pins):
    """parse_exposure_gates of the pinned checkout's ConfigOptions.lua; {}
    unless the marker names the pinned archive and the file, at most
    MAX_BYTES, matches its pob2_files sha256. Never raises."""
    try:
        want = pins["pob2_files"][REL]["sha256"]
    except (KeyError, TypeError):
        return {}
    if not (isinstance(want, str) and pobtext._HEX64.match(want)):
        return {}
    if not pobtext._marker_ok(root, pins):
        return {}
    text = pobtext._read_pinned(root, REL, want, MAX_BYTES)
    return parse_exposure_gates(text) if text is not None else {}


class ExposureGates(pobtext.GemVariants):
    """load_exposure_gates of the pinned checkout, read once per pin (the
    pins file re-read only when its mtime changes), {} while it cannot be
    read. Same arguments as pobtext.WhereFound."""

    REL = REL
    LOAD = staticmethod(load_exposure_gates)

    def elements(self):
        """The gated elements in PoB's file order ("Fire", "Cold", ...)."""
        return [row["element"] for row in self.get().values()]
