"""TC-CALC-WHY (decision 0104): Path of Building's own breakdown of the
build's DPS or EHP, through the plug seam (decision 0056).

GET /api/calcwhy?stat=dps|ehp answers the popover body the Build card's
DPS or EHP figure opens (web/iteminfo.js, the one shared popover of
decision 0082): {"stat", "state", "title", "groups", "note", "partial",
"credit"}, every word from server/al/text/calcwhy.py. States:

- "ready": PoB's lines in the base / increased / more groups (calcwire
  why_reply; PoB's own words and numbers, never recomputed);
- "none": PoB gave no line with one of those labels for the figure;
- "off": the optional calc is off or not installed (said in the popover);
- "no_build": no build is loaded;
- "pending": the read is still running after WAIT_S (one more click shows
  it);
- "failed": the bridge failed, or Path of Building refuses the build (the
  note then says so: server/al/text/refused.py).

The read runs only on the click, on this plug's own daemon worker, one at a
time, as one calc_why bridge call (plus PoB's build load when another build
is loaded) through the core's calc, so TC-CALC-IDLE's hold rules apply
(calcwire.Provider stamps the call). Answers are cached in memory per build
hash and stat (CACHE_KEYS); a build change drops the cache; a partial or
failed answer is shown once and never cached. The route runs behind the
handler's Host / Origin / token guard (every plug route is under /api/),
reads no body and makes no request. Nothing touches the game.
"""

import hashlib
import threading
from collections import OrderedDict

from ..text import calcwhy as words
from ..text import refused as refused_words
from ..theorycraft import calcwire, refused

ORDER = 130
PATH = "/api/calcwhy"
CACHE_KEYS = 16
WAIT_S = 10.0  # the route waits this long for a running read

READY, NONE, OFF, NO_BUILD, PENDING, FAILED = (
    "ready", "none", "off", "no_build", "pending", "failed")


def build_hash(xml):
    return hashlib.sha256(xml.encode("utf-8")).hexdigest()


def body(stat, state, reply=None, why=None):
    """The route's answer for one stat and state (reply: why_reply; why:
    refused.why of the build a failed read was for)."""
    groups = words.groups(reply) if state == READY and reply is not None else []
    partial = bool(reply and reply.get("partial")) and bool(groups)
    if state == READY and not groups:
        state = NONE
    note = {NONE: words.NONE, OFF: words.OFF, NO_BUILD: words.NO_BUILD,
            PENDING: words.PENDING,
            FAILED: refused_words.WHY.get(why, words.FAILED)}.get(state)
    if partial:
        note = words.PARTIAL
    return {"stat": stat, "state": state, "title": words.TITLES[stat], "groups": groups,
            "note": note, "partial": partial,
            "credit": words.CREDIT if groups else None}


class Holder:
    """One read at a time on a daemon thread; the cache per build hash."""

    def __init__(self, core, wait_s=WAIT_S, start=None):
        self.core = core
        self.wait_s = wait_s
        self._start = start or self._thread  # tests: run the job inline
        self._lock = threading.Lock()
        self._cache = OrderedDict()   # (build hash, stat) -> why_reply
        self._hash = None
        self._job = None              # {"key", "done", "reply", "error", "build"}

    # -- seams
    def _calc(self):
        own = getattr(self.core, "tc_calc", None)
        if own is not None:
            return own
        provider = getattr(self.core, "tc_provider", None)
        return provider() if callable(provider) else None

    def _build(self):
        builds = getattr(self.core, "builds", None)
        return getattr(builds, "build", None) if builds is not None else None

    @staticmethod
    def _thread(fn):
        threading.Thread(target=fn, name="al-calcwhy", daemon=True).start()

    # -- the read
    def _run(self, job, calc, build, stat):
        try:
            job["reply"] = calc.why(build, stat)
        except Exception:  # noqa: BLE001 - any bridge failure is a failed read
            job["error"] = True
        finally:
            job["done"].set()

    def _finish(self, job):
        """The answer of an ended job; a whole answer joins the cache while
        its build is still the loaded one. Caller holds the lock."""
        if self._job is job:
            self._job = None
        stat = job["key"][1]
        if job.get("error") or not isinstance(job.get("reply"), dict):
            return body(stat, FAILED, why=refused.why(job["build"]))
        reply = job["reply"]
        if not reply.get("partial") and job["key"][0] == self._hash:
            self._cache[job["key"]] = reply
            while len(self._cache) > CACHE_KEYS:
                self._cache.popitem(last=False)
        return body(stat, READY, reply)

    def ask(self, stat):
        """The answer for one click (stat in calcwire.WHY_STATS)."""
        build = self._build()
        xml = getattr(build, "raw_xml", None) if build is not None else None
        if not isinstance(xml, str) or not xml.strip():
            return body(stat, NO_BUILD)
        calc = self._calc()
        if calc is None or not callable(getattr(calc, "why", None)):
            return body(stat, OFF)
        key = (build_hash(xml), stat)
        with self._lock:
            if key[0] != self._hash:  # a build change drops the cache
                self._cache.clear()
                self._hash = key[0]
            if key in self._cache:
                self._cache.move_to_end(key)
                return body(stat, READY, self._cache[key])
            job = self._job
            if job is not None and job["key"] != key:
                if not job["done"].is_set():
                    return body(stat, PENDING)  # one read at a time
                self._job = job = None  # an unclaimed answer for another key
            if job is None:
                job = {"key": key, "done": threading.Event(), "reply": None, "error": False,
                       "build": build}
                self._job = job
                start = True
            else:
                start = False
        if start:
            self._start(lambda: self._run(job, calc, build, stat))
        if not job["done"].wait(self.wait_s):
            return body(stat, PENDING)
        with self._lock:
            return self._finish(job)


def attach(core):
    core.calc_why = Holder(core)


def get_calcwhy(req, query, extra):
    stats = (query or {}).get("stat") or []
    if len(stats) != 1 or stats[0] not in calcwire.WHY_STATS:
        return req._json(400, {"error": words.BAD_STAT}, extra)
    holder = getattr(req.server.core, "calc_why", None)
    if holder is None:
        holder = Holder(req.server.core)
        req.server.core.calc_why = holder
    return req._json(200, holder.ask(stats[0]), extra)


ROUTES = {
    ("GET", PATH): get_calcwhy,
}
