"""UX-SETUP-STEP-PLACES (docs/reviews/ux/2026-11-28.md P1-3): each step row
of the setup card names its place, within CAP_ROW 52, composed by
server/al/playcards.py from the published hotkeys view and the copy kind
(an installed copy shows the "install" Checks row). The rows stay
control-free (one button rule) and hold 17 words together, so state a keeps
its 110-word Play total (design 0001 G5). Every string is pinned word for
word against the copy sheet docs/design/copy/setup.md.
"""

import re
from pathlib import Path

from server.al import playcards as pc

ROOT = Path(__file__).resolve().parents[1]


def _check(cid, status):
    return {"id": cid, "label": cid, "status": status, "detail": "", "fix": None}


def _snap(key=None, installed=False, checks=(), **extra):
    snap = {"tailer": {"consented": False, "path": None}}
    if key is not None:
        snap["hotkeys"] = {"eval": {"key": key}}
    rows = [_check(c, s) for c, s in checks]
    if installed:
        rows.append(_check("install", "pass"))
    snap["diag"] = {"checks": rows}
    snap.update(extra)
    return snap


def _steps(snap):
    return [(r["glyph"], r["text"]) for r in pc.setup_block(snap)["rows"][3:]]


def _words(text):
    # the page's own count (app/test/cdp/play_fit.mjs words())
    return len([w for w in text.split() if re.search(r"[A-Za-z0-9]", w)])


def test_checkout_rows_with_the_default_key():
    assert _steps(_snap(key="Alt+Shift+E")) == [
        ("[ ]", "Build: copy a PoB code, press Alt+Shift+E"),
        ("[ ]", "Prices: Settings > Use web data"),
        ("[ ]", "Overlay: tray > Show in-game overlay"),
    ]


def test_a_short_key():
    assert _steps(_snap(key="F9"))[0] == ("[ ]", "Build: copy a PoB code, press F9")


def test_no_key_or_a_key_the_row_cannot_hold_names_the_paste_place():
    paste = ("[ ]", "Build: paste in Build and items")
    assert _steps(_snap())[0] == paste
    assert _steps(_snap(key="Ctrl+Alt+Shift+PageDown"))[0] == paste
    assert _steps(_snap(key=""))[0] == paste
    assert _steps(_snap(key=7))[0] == paste
    assert _steps(_snap(key="Alt+" + chr(233)))[0] == paste


def test_installed_copy_prices_row():
    rows = _steps(_snap(key="Alt+Shift+E", installed=True))
    assert rows[1] == ("[-]", "Prices: not in this version")
    on = _steps(_snap(installed=True, checks=[("web_data", "pass")]))
    assert on[1] == ("[-]", "Prices: not in this version")


def test_no_prices_row_when_links_are_off_and_no_price_can_come():
    rows = _steps(_snap(key="Alt+Shift+E", installed=True, prices_off=True))
    assert rows == [("[ ]", "Build: copy a PoB code, press Alt+Shift+E"),
                    ("[ ]", "Overlay: tray > Show in-game overlay")]


def test_done_rows_and_overlay_off():
    done = _steps(_snap(key="Alt+Shift+E", build={"loaded": True},
                        checks=[("web_data", "pass"), ("overlay", "pass")]))
    assert done == [("[+]", "Build: loaded"), ("[+]", "Prices: on"),
                    ("[+]", "Overlay: on")]
    off = _steps(_snap(checks=[("overlay", "off")]))
    assert off[2] == ("[ ]", "Overlay: tray > Show in-game overlay")


def test_every_row_fits_and_has_no_control():
    for snap in (_snap(), _snap(key="Alt+Shift+E"), _snap(key="F9"),
                 _snap(installed=True), _snap(key="Ctrl+Shift+F9", installed=True)):
        for r in pc.setup_block(snap)["rows"][3:]:
            assert len(r["text"]) <= pc.CAP_ROW
            assert r["kind"] == "step" and "action" not in r


def test_the_three_rows_keep_the_state_a_word_budget():
    # G5: state a measured 104 words with 22 step words (attempt 11c9877b,
    # 114); 17 keeps the Play total at 109, under the 110 cap
    for snap in (_snap(), _snap(key="Alt+Shift+E"), _snap(installed=True),
                 _snap(key="Alt+Shift+E", installed=True)):
        assert sum(_words(t) for _, t in _steps(snap)) <= 17


def test_installed_copy_notice_leaves_prices_out():
    from server.al import playview as pv
    checks = {"web_data": _check("web_data", "off"), "install": _check("install", "pass")}
    assert pv._setup_left({}, checks) == ["build"]
    del checks["install"]
    assert pv._setup_left({}, checks) == ["build", "prices"]


def test_copy_sheet_holds_every_string():
    sheet = " ".join((ROOT / "docs" / "design" / "copy" / "setup.md")
                     .read_text(encoding="ascii").split())
    for s in (pc.SETUP_BUILD_KEY, pc.SETUP_BUILD_PASTE, pc.SETUP_PRICES_PLACE,
              pc.SETUP_PRICES_INSTALLED, pc.SETUP_OVERLAY_PLACE):
        assert s in sheet, s
    for _, label, yes in pc.SETUP_STEPS:
        assert f"{label}: {yes}" in sheet
