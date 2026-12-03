"""TC-SUPPORT-RANK (decision 0103): the support ranking through the plug
seam (decision 0056).

attach(core) makes one Holder (core.support_rank) with one
supportrank.Ranker, adds the "support_rank" tick and hooks the item-check
press (core.press_hooks). The tick:

- publishes nothing while the calc opt-in is off (calc off shows nothing);
- cancels a run in flight and starts none while game_idle is true
  (decision 0029), and starts none within PRESS_HOLD_S of a press, which
  cancels a run in flight before its next call;
- starts a run for the loaded build only while the calc is already up:
  the provider's quiet load_fit (calcwire.Provider.quiet), which never
  makes, starts, restarts or holds the calc, and fails at once when
  TC-CALC-IDLE reaped it. A run a press, an idle game or a reap stopped
  is tried again on a later tick; a run that hit a cap is kept;
- publishes the snapshot's small "support_rank" view: {"key", "state",
  "lines", "note"} (text/supportrank.rows and note). The Build card shows
  them; no
  overlay line, no Play region, no hotkey and no route.

Nothing is fetched or sent anywhere; no input to the game.
"""

import threading
import time

from ..text import supportrank as words
from ..theorycraft import gemadvice, kindler, supportrank

ORDER = 130  # after plug/rotation.py (125); needs only core.builds
TICK = "support_rank"
VIEW = "support_rank"
PRESS_HOLD_S = 30.0  # no new run this soon after a press (TC-CALC-IDLE hold)


class Holder:
    def __init__(self, core, ranker=None, quiet=None, enabled=None, idle=None,
                 clock=time.monotonic):
        self.core = core
        self.clock = clock
        self.ranker = ranker if ranker is not None else supportrank.Ranker(
            pin=kindler.pob_pin,
            gems_sha=lambda: supportrank.file_sha256(gemadvice.gems_file(core)))
        self._quiet = quiet
        self._enabled = enabled
        self._idle = idle
        self._lock = threading.Lock()
        self._press_at = None
        self._published = False
        self.view = None

    # -- seams
    def _provider(self):
        return getattr(self.core, "tc_provider", None)

    def calc_on(self):
        if self._enabled is not None:
            return bool(self._enabled())
        p = self._provider()
        fn = getattr(p, "enabled", None)
        try:
            return bool(fn()) if callable(fn) else False
        except Exception:  # noqa: BLE001 - a bad config reads as off
            return False

    def quiet(self):
        if self._quiet is not None:
            return self._quiet()
        p = self._provider()
        fn = getattr(p, "quiet", None)
        return fn() if callable(fn) else None

    def game_idle(self):
        fn = self._idle if self._idle is not None else getattr(self.core, "game_idle", None)
        try:
            return bool(fn()) if callable(fn) else False
        except Exception:  # noqa: BLE001 - unknown reads as not idle
            return False

    # -- the press hook (core.press_hooks)
    def on_press(self, text, at):
        """One item-check press: the run in flight stops before its next
        call (decision 0103 item 1)."""
        self._press_at = self.clock()
        self.ranker.cancel()

    # -- the tick
    def tick(self):
        builds = getattr(self.core, "builds", None)
        build = getattr(builds, "build", None) if builds is not None else None
        xml = getattr(build, "raw_xml", None) if build is not None else None
        if not isinstance(xml, str) or not xml.strip() or not self.calc_on():
            self.ranker.cancel()
            return self._publish(None)
        if self.game_idle():
            self.ranker.cancel()
            return self._publish(self.ranker.peek(xml))
        now = self.clock()
        if self._press_at is not None and now - self._press_at < PRESS_HOLD_S:
            return self._publish(self.ranker.peek(xml))
        try:
            load_fit = self.quiet()
        except Exception:  # noqa: BLE001 - a broken provider reads as down
            load_fit = None
        return self._publish(self.ranker.want(xml, load_fit))

    def _publish(self, answer):
        doc = answer.get("result") if isinstance(answer, dict) else None
        text = words.rows(doc)
        view = None
        if text:
            key = answer.get("key")
            view = {"key": "%s|%s" % (key[0][:12] if key else "", doc.get("state")),
                    "state": doc.get("state"), "lines": text, "note": words.note(doc)}
        with self._lock:
            changed = view != self.view
            self.view = view
        st = getattr(self.core, "state", None)
        if hasattr(st, "publish") and changed and (view is not None or self._published):
            st.publish(VIEW, view)
            self._published = view is not None
        return changed


def attach(core):
    holder = Holder(core)
    core.support_rank = holder
    hooks = getattr(core, "press_hooks", None)
    if isinstance(hooks, list):
        hooks.append(holder.on_press)
    core.add_tick(TICK, holder.tick)
