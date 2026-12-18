"""TEST-GAP-STRUCTURE-ONLY: error and edge paths of the trade cards in
server/al/state_trades.py, driven through SessionState with a fake clock."""

import pytest

from server.al.state import SessionState
from server.al.state_trades import TRADE_EXPIRE_S, TRADE_REQUESTS


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def _whisper(sender, item="Ring", **trade):
    return {"type": "whisper_in", "from": sender, "text": "Hi",
            "trade": {"kind": "item", "item": item, **trade}}


def _state(*senders):
    clock = Clock()
    st = SessionState(clock=clock)
    for s in senders:
        st.apply(_whisper(s))
    return st, clock


def _cards(st):
    return st.snapshot()["trade_requests"]


def test_card_expires_exactly_at_the_limit():
    st, clock = _state("A")
    st.expire_trades(clock.t + TRADE_EXPIRE_S - 0.001)
    assert len(st.trade_requests) == 1
    version = st.version
    st.expire_trades(clock.t + TRADE_EXPIRE_S)
    assert list(st.trade_requests) == []
    assert st.version == version + 1


def test_expiry_with_nothing_due_does_not_publish():
    st, _ = _state("A")
    version = st.version
    st.expire_trades()
    assert st.version == version


def test_one_card_past_the_cap_drops_the_oldest():
    senders = [f"P{i}" for i in range(TRADE_REQUESTS + 1)]
    st, _ = _state(*senders)
    assert [r["from"] for r in _cards(st)] == senders[1:]


def test_dismiss_unknown_id_changes_nothing():
    st, _ = _state("A", "B")
    version = st.version
    for bad in (999, -1, "1"):
        assert st.dismiss_trade(bad) == 0
    assert len(st.trade_requests) == 2
    assert st.version == version


def test_dismiss_one_then_all_returns_the_counts():
    st, _ = _state("A", "B", "C")
    second = _cards(st)[1]["id"]
    assert st.dismiss_trade(second) == 1
    assert [r["from"] for r in _cards(st)] == ["A", "C"]
    assert st.dismiss_trade() == 2
    assert st.dismiss_trade() == 0


def test_refresh_replaces_the_offer_and_drops_missing_fields():
    st, clock = _state()
    st.apply(_whisper("A", price_amount=5, price_currency="exalted"))
    first = _cards(st)[0]
    clock.t += 30
    st.apply(_whisper("A"))
    (card,) = _cards(st)
    assert (card["id"], card["at"]) == (first["id"], clock.t)
    assert "price_amount" not in card and "price_currency" not in card


@pytest.mark.parametrize("sender, item", [
    (None, "Ring"), ("", "Ring"), (7, "Ring"), ("A", None),
], ids=["no-sender", "empty-sender", "non-text-sender", "no-item"])
def test_whisper_without_a_sender_or_item_never_merges(sender, item):
    st, _ = _state()
    for _n in range(2):
        st.apply(_whisper(sender, item=item))
    cards = _cards(st)
    assert len(cards) == 2
    assert len({r["id"] for r in cards}) == 2
