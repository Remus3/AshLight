"""FV-OVERLAY (decision 0102, operator order 2026-11-29): feature verify of
the overlay and desktop client on the demo instance (decision 0049).

One real `python -m server.al --demo tests/fixtures/demo --port 0` core for
the module, under a tmp sidecar (never the live core, config/local.json or
the live Client.txt). The core is proven with the hello handshake before
any token is sent. Each test is one feature row of
docs/ops/feature-verify/FV-OVERLAY.md: the overlay's own feed
(/events?view=overlay) carries the HUD fields and one card, the card slot
holders in their order (hint, sample, press) with their card times, the
hotkey view with its fallback, and the overlay layout the page reads. The
Electron side (window flags, tray, companion, toggle and restart, shell
guards, egress lock) is proven by the named node and pytest files the
record lists. The tests run in file order: the key hint retires for good
on the first press, so the hint test comes before the sample and press.
"""

import json
import secrets
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ci_timing import ci_scale  # noqa: E402
from tc_eval_fixtures import RARE_GLOVES  # noqa: E402
from demo_kit import Demo  # noqa: E402

from server.al import hello, hotkeys, ports  # noqa: E402
from server.al.overlayview import HINT_TEXT, OVERLAY_FIELDS, SAMPLE_HEAD, SAMPLE_S  # noqa: E402

pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_overlay")]

EVAL_KEY = hotkeys.FALLBACKS["eval"][0]
FALLBACK_KEY = hotkeys.FALLBACKS["toggle"][1]
CARD_S = 60  # a non-default card time (decision 0014)
# the press card's kinds (text/overlaycard.py overlay_card): eval, price, or
# both from one press merged (the demo's weights card plus its price line)
PRESS_KINDS = ("eval", "price", "merged")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    d = Demo(tmp_path_factory.mktemp("fv_overlay") / "sidecar")
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        tailing = d.wait_for(lambda: d.call("GET", "/api/health")[1].get("tailing"), 60)
        assert tailing, "the demo core never tailed: " + " | ".join(d.seen[-20:])
        yield d
    finally:
        d.stop()


def state(demo):
    return demo.call("GET", "/api/state")[1]


def ok(demo, method, path, body=None):
    status, doc, _ = demo.call(method, path, body)
    assert status == 200, f"{method} {path} -> {status}: {str(doc)[:300]}"
    return doc


def overlay_frame(demo, want=None, timeout=20):
    """The newest frame of the overlay's own feed for which want(frame) holds
    (or the first frame with no want); None when none did in time."""
    req = urllib.request.Request(
        f"http://{ports.LOOPBACK}:{demo.port}/events?view=overlay",
        headers={"X-AL-Token": demo.token, "Accept": "text/event-stream"})
    deadline = time.monotonic() + ci_scale(timeout)
    buf = ""
    with hello.NO_PROXY_OPENER.open(req, timeout=ci_scale(timeout)) as resp:
        assert resp.status == 200
        assert "text/event-stream" in resp.headers.get("Content-Type", "")
        while time.monotonic() < deadline:
            chunk = resp.read1(65536).decode("utf-8", "replace")
            if not chunk:
                break
            buf += chunk.replace("\r\n", "\n")
            while "\n\n" in buf:
                block, buf = buf.split("\n\n", 1)
                data = "\n".join(ln[5:].lstrip() for ln in block.split("\n")
                                 if ln.startswith("data:"))
                if not data or "event: alive" in block:
                    continue
                try:
                    frame = json.loads(data)
                except ValueError:
                    continue
                if want is None or want(frame):
                    return frame
    return None


def card_kind(kind):
    return lambda f: isinstance(f.get("card"), dict) and f["card"].get("kind") == kind


# ------------------------------------------------------------ core proof


def test_core_proven_by_hello(demo):
    """Decision 0054: the demo core answers the HMAC proof for its token and
    refuses a wrong one, before any client sends the token."""
    assert hello.verify(demo.port, demo.token, opener=hello.NO_PROXY_OPENER, timeout=10)
    hello.forget(demo.port)
    assert not hello.verify(demo.port, secrets.token_hex(16),
                            opener=hello.NO_PROXY_OPENER, timeout=10)
    hello.forget(demo.port)


# ------------------------------------------------------------ overlay feed


def test_overlay_feed_holds_only_hud_fields(demo):
    """OVL-OVERLAY-FEED: the overlay's frame holds only OVERLAY_FIELDS plus
    its stamp, never a dashboard field."""
    frame = overlay_frame(demo, lambda f: f.get("level"))
    assert frame, "no overlay frame with a level"
    allowed = {f.partition(".")[0] for f in OVERLAY_FIELDS} | {"version"}
    assert set(frame) <= allowed, sorted(set(frame) - allowed)
    for dash in ("characters", "acts", "play", "death_recap", "build"):
        assert dash not in frame


def test_overlay_feed_hud_lines(demo):
    """The 2 HUD lines' inputs from the demo log: zone, level 6, 2 deaths,
    the tailer state and the overlay guide block."""
    frame = overlay_frame(demo, lambda f: f.get("level") == 6)
    assert frame, "the overlay frame never read level 6"
    assert frame["zone"] == "Clearfell" and frame["deaths"] == 2
    assert isinstance(frame.get("tailer"), dict) and frame["tailer"].get("consented")
    assert isinstance(frame.get("overlay"), dict) and "guide_short" in frame["overlay"]


def test_overlay_feed_game_idle_hides(demo):
    """Decision 0029: the stale fixture log turns game_idle on in the
    overlay's own frame (the page hides on it)."""
    assert overlay_frame(demo, lambda f: f.get("game_idle") is True, 40), \
        "game_idle never reached the overlay frame"


def test_overlay_layout_in_frame(demo):
    """The overlay page reads its layout (card time, parts) from its feed: a
    card time of 60 s (decision 0014: 20 / 60 / 200, absent = 20) saved in
    Settings reaches the overlay frame."""
    lay = ok(demo, "GET", "/api/overlay-layout")["layout"]
    assert "card_s" not in lay  # the default 20 is never stored
    back = ok(demo, "POST", "/api/overlay-layout", dict(lay, card_s=CARD_S))
    assert back["layout"]["card_s"] == CARD_S
    frame = overlay_frame(demo, lambda f: (f.get("overlay_layout") or {}).get("card_s")
                          == CARD_S)
    assert frame, "the 60 s card time never reached the overlay frame"


# ------------------------------------------------------------ hotkeys and key hint


def _write_client_hotkeys(demo, toggle_fallback):
    doc = {"keys": {"eval": {"bound": EVAL_KEY, "want": EVAL_KEY, "registered": True,
                             "fallback": False},
                    "toggle": {"bound": FALLBACK_KEY if toggle_fallback
                               else hotkeys.FALLBACKS["toggle"][0],
                               "want": hotkeys.FALLBACKS["toggle"][0],
                               "registered": True, "fallback": toggle_fallback}},
           "overlay": {"user_on": True}}
    (demo.scratch / "runtime" / hotkeys.FILE_NAME).write_text(json.dumps(doc), encoding="ascii")


@pytest.mark.slow  # waits for the core's stat poll of the client hotkeys file
def test_hotkey_registration_and_fallback_published(demo):
    """HOTKEYS-LIVE / OVL-KEYS-CORE: the client's runtime hotkeys file (a
    taken toggle key fell back) reaches the snapshot's hotkeys view."""
    _write_client_hotkeys(demo, toggle_fallback=True)
    hk = demo.wait_for(lambda: (lambda h: h if (h or {}).get("eval", {}).get("key")
                                else None)(state(demo).get("hotkeys")))
    assert hk, "the hotkeys view never read the client file"
    assert hk["eval"]["key"] == EVAL_KEY and hk["eval"]["registered"] is True
    assert hk["toggle"]["key"] == FALLBACK_KEY and hk["toggle"]["fallback"] is True
    assert hk["overlay_on"] is True


def test_hotkey_rebind_refuses_game_key(demo):
    """POST /api/hotkeys refuses a bare game key and the other chord's key."""
    assert demo.call("POST", "/api/hotkeys", {"name": "eval", "key": "Q"})[0] == 400
    assert demo.call("POST", "/api/hotkeys",
                     {"name": "eval", "key": hotkeys.FALLBACKS["toggle"][0]})[0] == 400


def test_key_hint_in_empty_slot(demo):
    """OVL-KEY-HINT: with a known item-check key and no press yet, the empty
    card slot holds the one-line hint naming that key, with no expiry."""
    frame = overlay_frame(demo, card_kind("hint"), 30)
    assert frame, "the key hint never filled the empty slot"
    card = frame["card"]
    assert card["head"] == HINT_TEXT.format(key=EVAL_KEY)
    assert card.get("expires_at") is None


# ------------------------------------------------------------ card slot holders


def test_sample_card_holds_the_slot_for_its_time(demo):
    """The Settings sample card takes the slot over the hint and leaves by
    itself SAMPLE_S after the click."""
    ok(demo, "POST", "/api/overlay-sample", {})
    frame = overlay_frame(demo, card_kind("sample"))
    assert frame, "the sample card never reached the overlay frame"
    card = frame["card"]
    assert card["head"] == SAMPLE_HEAD
    assert 0 < card["expires_at"] - frame["now"] <= SAMPLE_S + 1


@pytest.mark.slow  # waits out the 10 s sample card time
def test_sample_card_leaves_by_itself(demo):
    """SAMPLE_S after the click the sample card leaves and the slot falls
    back to the next holder (the key hint)."""
    back = demo.wait_for(lambda: (state(demo).get("card") or {}).get("kind") == "hint",
                         SAMPLE_S + 4)
    assert back, "the sample card did not leave by itself (the hint never came back)"


def test_press_card_after_demo_item_post(demo):
    """The demo item post gives exactly one card in the overlay frame, the
    press card (it outranks the sample), with the layout's card time."""
    card_s = ok(demo, "GET", "/api/overlay-layout")["layout"].get("card_s", 20)
    assert card_s == CARD_S
    before = time.time()
    ok(demo, "POST", "/api/eval", {"item": RARE_GLOVES})
    frame = overlay_frame(demo, lambda f: isinstance(f.get("card"), dict)
                          and f["card"].get("kind") in PRESS_KINDS, 30)
    assert frame, "no press card in the overlay frame after the item post"
    card = frame["card"]
    assert card["head"] and isinstance(card.get("line2"), str)
    assert before - 2 <= card["expires_at"] - card_s <= time.time() + 2
    assert frame.get("eval", {}).get("text")


def test_key_hint_retired_after_press(demo):
    """Once a press was recorded the hint never returns (the marker is kept
    in the overlay view store)."""
    st = demo.wait_for(lambda: (lambda s: s if (s.get("card") or {}).get("kind") != "hint"
                                else None)(state(demo)))
    assert st, "the hint came back after a press"
    assert (st.get("card") or {}).get("kind") != "hint"
