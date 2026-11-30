"""The loot filter grammar subset AshLight writes, shared by the filter
tests (a non-test module: tests/test_test_layout.py rule 2)."""

import re

# The documented grammar subset AshLight writes (pathofexile.com/item-filter/about)
CONDITION = re.compile(r'^(Rarity (Normal|Magic|Rare|Unique)( (Normal|Magic|Rare|Unique))*'
                       r'|BaseType == ("[A-Za-z0-9 \',-]+" ?)+)$')
ACTION = re.compile(r"^(SetFontSize ([1-9]|[1-3]\d|4[0-5])"
                    r"|Set(Border|Text|Background)Color \d{1,3} \d{1,3} \d{1,3}( \d{1,3})?"
                    r"|PlayEffect (Red|Green|Blue|Brown|White|Yellow|Cyan|Grey|Orange|Pink|Purple)"
                    r"|MinimapIcon [0-2] (Red|Green|Blue|Brown|White|Yellow|Cyan|Grey|Orange|Pink"
                    r"|Purple) (Circle|Diamond|Hexagon|Square|Star|Triangle|Cross|Moon|Raindrop"
                    r"|Kite|Pentagon|UpsideDownHouse))$")


def check_grammar(text):
    assert text.isascii() and "\r" not in text and text.endswith("\n")
    in_block = False
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            in_block = in_block and bool(line)
            continue
        if line in ("Show", "Hide", "Minimal"):
            in_block = True
            continue
        assert in_block and line.startswith("    "), line
        body = line.strip()
        assert CONDITION.match(body) or ACTION.match(body), body
        if body.startswith("SetBorderColor"):
            assert all(0 <= int(x) <= 255 for x in body.split()[1:])
