"""TC-CONFIG-HONEST (decision 0105): the Build card's DPS with no PoB
conditions, through the plug seam (decision 0056).

attach(core) makes one Holder (core.config_honest) with one
confighonest.Reader on the core's calc, adds the "config_honest" tick and
hooks the item-check press (core.press_hooks).

Zero-click: the tick asks the Reader whenever the active build's XML
changes (a paste, a build swap, a Kindler plan in use, or a level-up that
moves the followed tree spec, decision 0089), and polls it while a read
runs; never within PRESS_HOLD_S of a press, which cancels a read in flight,
so a press never waits behind these loads. A read a press cancelled is
asked again after the hold. While game_idle is true (decision 0029) a read
in flight is cancelled and none starts (TC-CALC-IDLE: the reaped calc is
not cold-started); it is asked again by itself once the game wakes. An off calc is re-asked at most every
RETRY_EVERY_S. The rows (text/confighonest.rows) are published as the
snapshot's small "config_honest" view {"key", "state", "rows"}; no route.
The item check is unchanged. Nothing is fetched or sent anywhere; no input
to the game.
"""

import threading
import time

from ..text import confighonest as words
from ..theorycraft import confighonest, kindler

ORDER = 126  # after plug/rotation.py (125); needs only core.builds
TICK = "config_honest"
PRESS_HOLD_S = 30.0     # no new read this soon after a press (TC-CALC-IDLE hold)
RETRY_EVERY_S = 2.0     # re-ask an off calc at most this often


class Holder:
    def __init__(self, core, reader=None, clock=time.monotonic, idle=None):
        self.core = core
        self.clock = clock
        self._idle = idle
        self.reader = reader if reader is not None else confighonest.Reader(
            calc=self._calc, pin=kindler.pob_pin)
        self._lock = threading.Lock()
        self._xml = None
        self._answer = None
        self._press_at = None
        self._next_retry = 0.0
        self._published = False
        self.view = None

    def _calc(self):
        core = self.core
        own = getattr(core, "tc_calc", None)
        if own is not None:
            return own
        provider = getattr(core, "tc_provider", None)
        return provider() if callable(provider) else None

    def game_idle(self):
        fn = self._idle if self._idle is not None else getattr(self.core, "game_idle", None)
        try:
            return bool(fn()) if callable(fn) else False
        except Exception:  # noqa: BLE001 - unknown reads as not idle
            return False

    def on_press(self, text, at):
        """One item-check press: cancel a read in flight."""
        self._press_at = self.clock()
        try:
            self.reader.cancel()
        except Exception:  # noqa: BLE001
            pass

    def tick(self):
        builds = getattr(self.core, "builds", None)
        build = getattr(builds, "build", None) if builds is not None else None
        xml = getattr(build, "raw_xml", None) if build is not None else None
        if not isinstance(xml, str) or not xml.strip():
            xml = None
        now = self.clock()
        answer = None
        if xml is not None:
            answer = self._ask(xml, self._answer if xml == self._xml else None, now)
        self._xml = xml
        self._answer = answer
        return self._publish(answer)

    def _ask(self, xml, prev, now):
        if self.game_idle():
            # TC-CALC-IDLE: an idle game cancels a read in flight and starts
            # none, so the reaped calc is not cold-started again; the
            # cancelled read is asked again once the game wakes.
            try:
                self.reader.cancel()
            except Exception:  # noqa: BLE001
                pass
            return prev if prev is not None else {"state": confighonest.PENDING,
                                                  "key": None, "result": None}
        state = prev["state"] if prev is not None else None
        stale = False
        if prev is not None and prev["key"] is not None and state == confighonest.PENDING:
            prev = self.reader.result(prev["key"])
            state = prev["state"]
            stale = state == confighonest.PENDING and self.reader.running() is None
        why = (prev.get("result") or {}).get("why") if prev is not None else None
        need = (prev is None or stale
                or (state == confighonest.PENDING and prev["key"] is None)
                or (state == confighonest.OFF and now >= self._next_retry)
                or (state == confighonest.PARTIAL and why == confighonest.WHY_CANCEL))
        if not need:
            return prev
        if self._press_at is not None and now - self._press_at < PRESS_HOLD_S:
            return prev if prev is not None else {"state": confighonest.PENDING,
                                                  "key": None, "result": None}
        self._next_retry = now + RETRY_EVERY_S
        try:
            return self.reader.want(xml)
        except Exception:  # noqa: BLE001 - a broken read is a failed read
            return {"state": confighonest.FAILED, "key": None, "result": None}

    def _publish(self, answer):
        view = None
        if answer is not None:
            doc = answer.get("result")
            rows = words.rows(answer["state"], doc, confighonest.top(doc))
            if rows:
                key = answer["key"][0][:12] if answer.get("key") else ""
                view = {"key": "%s|%s" % (key, answer["state"]),
                        "state": answer["state"], "rows": rows}
        with self._lock:
            changed = view != self.view
            self.view = view
        st = getattr(self.core, "state", None)
        if hasattr(st, "publish") and (view is not None or self._published):
            st.publish("config_honest", view)
            self._published = True
        return changed

    def get(self):
        with self._lock:
            return self.view


def attach(core):
    holder = Holder(core)
    core.config_honest = holder
    hooks = getattr(core, "press_hooks", None)
    if isinstance(hooks, list):
        hooks.append(holder.on_press)
    core.add_tick(TICK, holder.tick)
