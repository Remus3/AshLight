"""TC-SUPPORT-RANK (decision 0103): rank support swaps for the active
build's main skill by Path of Building's own numbers.

One run, on its own daemon worker, loads composed copies of the build's
PoB XML through the calc's quiet load_fit (calcwire: one load answers PoB's
outputs, the main_skill state and support_fit; it never starts, restarts
or holds the calc):

1. base: the build as it is;
2. ablation: each enabled support gem of the main group switched off in
   turn; the weakest is the one whose removal loses least under the
   decision 0024 blend (ties: the first in the group);
3. probes: one copy per candidate with the weakest support's gem replaced
   by the candidate's own gem element. A candidate is a support gem the
   build itself holds (another group of the active skill set, or a gem
   switched off in the main group) that is not already on in the main
   group; it is ranked only when PoB's support_fit marks it as applying to
   the main skill in that copy (KINDLER-SUPPORT-FIT). No multi-swap,
   combination or search (decision 0103 item 4, 0081 clarified).

Scores are the 0024 blended percent change of the probe against the base
build (DPS and EHP percents kept beside it). A nonsense PoB answer
(decision 0032's sanity rule: negative DPS, EHP not above 0, an attack
build at 0 DPS, the main skill gone) fails the whole run, so nothing shows.

Caps (decision 0103 item 2): at most MAX_CALLS loads (delta.MAX_PROBES,
base and ablations included) and TIME_S seconds. A cancel (press, game
idle) or a reaped calc stops the run before its next call. A capped,
cancelled or stopped run is "partial" and never cached; final runs are
cached in memory per (build XML sha256, PoB pin, gems snapshot sha256).

Composition is text work: only one Gem start tag changes, and the copy is
re-parsed and compared with the expected skill groups (the decision 0089
pattern); anything else gives None, never a guess. Nothing is fetched,
written or sent; standard library only.
"""

import hashlib
import threading
import time
from pathlib import Path

from . import calcwire, delta, model, rotxml

MAX_CALLS = delta.MAX_PROBES
TIME_S = 20.0
TOP = 3
CACHE_MAX = 8
NAME_MAX = 80
SUPPORT_PREFIX = "Support"

FINAL, PARTIAL, FAILED, PENDING, OFF = "final", "partial", "failed", "pending", "off"
WHY_CALLS, WHY_TIME, WHY_CANCEL, WHY_DOWN = "calls", "time", "cancelled", "calc down"
WHY_BUILD, WHY_IMPLAUSIBLE, WHY_CALC = "build", "implausible", "calc"
RETRY_WHYS = (WHY_CANCEL, WHY_DOWN)  # a later tick may run these again


def is_support(gem):
    return (gem.skill_id or "").startswith(SUPPORT_PREFIX)


def _name(v):
    return v if isinstance(v, str) and 0 < len(v) <= NAME_MAX else None


def result_key(xml, pin, gems_sha):
    """(build XML sha256, PoB pin, gems snapshot sha256) or None."""
    if not isinstance(xml, str) or not xml.strip():
        return None
    digest = hashlib.sha256(xml.encode("utf-8", "replace")).hexdigest()
    return (digest, pin if isinstance(pin, str) else "",
            gems_sha if isinstance(gems_sha, str) else "")


_sha_lock = threading.Lock()
_sha_seen = {}  # {path: ((size, mtime_ns), sha256)}


def file_sha256(path):
    """sha256 of a file's bytes, re-hashed only when its size or mtime
    moved; "" when it is missing or unreadable."""
    if path is None:
        return ""
    p = Path(path)
    try:
        st = p.stat()
        stamp = (st.st_size, st.st_mtime_ns)
        with _sha_lock:
            hit = _sha_seen.get(p)
        if hit is not None and hit[0] == stamp:
            return hit[1]
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
    except OSError:
        return ""
    with _sha_lock:
        if len(_sha_seen) >= 4:
            _sha_seen.pop(next(iter(_sha_seen)))
        _sha_seen[p] = (stamp, digest)
    return digest


# --- composition ---------------------------------------------------------------------

def _gem_spans(xml, group):
    """[gem start tag spans] of the 1-based group of the active skill set,
    or None when the layout is not one this module knows (a Gem with
    children, a group count that differs from the parse)."""
    holder = rotxml._skill_holder(xml)
    if holder is None:
        return None
    groups = rotxml._spans(xml, "Skill", holder[0], holder[1])
    if not groups or group < 1 or group > len(groups):
        return None
    g = groups[group - 1]
    if g.inner is None:
        return []
    gems = rotxml._spans(xml, "Gem", g.inner[0], g.inner[1])
    if gems is None or any(s.inner is not None for s in gems):
        return None
    return gems


def _all_gem_tags(xml, count):
    """{(group, index): start tag text} of every gem of the active set."""
    out = {}
    for gi in range(1, count + 1):
        spans = _gem_spans(xml, gi)
        if spans is None:
            return None
        for ii, s in enumerate(spans):
            out[(gi, ii)] = s.m.group(0)
    return out


def _expect(build, group, index, gem):
    groups = list(build.skills)
    g = groups[group - 1]
    gems = list(g.gems)
    gems[index] = gem
    groups[group - 1] = model.SkillGroup(gems=tuple(gems), enabled=g.enabled,
                                         slot=g.slot, label=g.label)
    return tuple(groups)


def _replace(xml, build, group, index, tag, want):
    """`xml` with gem `index` (0-based) of `group` replaced by start tag
    `tag`, re-parsed and checked against `want` gems; None otherwise."""
    try:
        spans = _gem_spans(xml, group)
        if spans is None or len(spans) != len(build.skills[group - 1].gems) \
                or index >= len(spans):
            return None
        m = spans[index].m
        out = xml[:m.start()] + tag + xml[m.end():]
        got = model.parse(out)
    except (model.BuildError, model.ET.ParseError, IndexError, AttributeError, ValueError):
        return None
    expected = _expect(build, group, index, want)
    if got.skills != expected or got.main_skill_index != build.main_skill_index:
        return None
    return out


def disable(xml, build, group, index):
    """A copy with one gem switched off (enabled="false"), or None."""
    try:
        spans = _gem_spans(xml, group)
        tag = spans[index].m.group(0) if spans else None
    except (IndexError, AttributeError):
        return None
    if tag is None:
        return None
    new = rotxml._set_attr(tag, "enabled", "false")
    if new is None:
        return None
    old = build.skills[group - 1].gems[index]
    want = model.Gem(name=old.name, skill_id=old.skill_id, level=old.level,
                     quality=old.quality, enabled=False, gem_id=old.gem_id)
    return _replace(xml, build, group, index, new, want)


def swap(xml, build, group, index, donor_tag, donor):
    """A copy with one gem replaced by the donor gem's own start tag
    (switched on), or None."""
    new = rotxml._set_attr(donor_tag, "enabled", "true")
    if new is None:
        return None
    want = model.Gem(name=donor.name, skill_id=donor.skill_id, level=donor.level,
                     quality=donor.quality, enabled=True, gem_id=donor.gem_id)
    return _replace(xml, build, group, index, new, want)


# --- the plan of one run -------------------------------------------------------------

def plan(xml):
    """(build, main group, [(index, gem)] supports on, [(tag, gem)]
    candidates) or None when the build has no usable main group."""
    try:
        build = model.parse(xml)
    except model.BuildError:
        return None
    main = build.main_skill_index
    if not isinstance(main, int) or main < 1 or main > len(build.skills):
        return None
    group = build.skills[main - 1]
    if not group.enabled or not any(g.enabled and not is_support(g) for g in group.gems):
        return None
    tags = _all_gem_tags(xml, len(build.skills))
    if tags is None:
        return None
    on = [(i, g) for i, g in enumerate(group.gems) if g.enabled and is_support(g)]
    have = {g.name for _i, g in on}
    seen, cands = set(), []
    order = [(main, i) for i in range(len(group.gems))]
    order += [(gi, i) for gi in range(1, len(build.skills) + 1) if gi != main
              for i in range(len(build.skills[gi - 1].gems))]
    for gi, i in order:
        gem = build.skills[gi - 1].gems[i]
        if not is_support(gem) or _name(gem.name) is None:
            continue
        if gem.name in have or gem.name in seen:
            continue
        if gi == main and gem.enabled:
            continue
        seen.add(gem.name)
        cands.append((tags[(gi, i)], gem))
    return build, main, on, cands


def _applies(fit, skill, name):
    sups = fit.get(skill) if isinstance(fit, dict) else None
    if not isinstance(sups, dict):
        return False
    if sups.get(name) is True:
        return True
    low = name.casefold()
    return any(k.casefold() == low and v is True for k, v in sups.items())


class _Stop(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


class _Nonsense(Exception):
    pass


def _numbers(out):
    try:
        got = calcwire.map_outputs(out)
    except calcwire.OutputError:
        raise _Nonsense()
    if got["dps"] < 0 or got["ehp"] <= 0:
        raise _Nonsense()
    return got


def _score(base, got):
    pcts = {k: delta.pct(base[k], got[k]) for k in delta.OUTPUTS}
    return round(delta.combined(pcts), 4), pcts


def rank(load_fit, xml, cancelled=None, clock=time.monotonic):
    """One ranking run. `load_fit(xml, keys)` loads a copy and answers
    (outputs, main_skill state, support_fit). Returns {"state", "why",
    "calls", "skill", "weakest", "candidates", "tried", "rows"}; "rows"
    (best first, at most TOP) carry name, score, dps and ehp percents.
    Never raises."""
    doc = {"state": FAILED, "why": WHY_BUILD, "calls": 0, "skill": None,
           "weakest": None, "candidates": 0, "tried": 0, "rows": []}
    planned = plan(xml) if isinstance(xml, str) else None
    if planned is None:
        return doc
    build, main, on, cands = planned
    doc["candidates"] = len(cands)
    if not on or not cands:
        doc["state"], doc["why"] = FINAL, ""
        return doc
    t0 = clock()
    keys = list(calcwire.OUTPUT_KEYS)

    def one(copy):
        if cancelled is not None and cancelled():
            raise _Stop(WHY_CANCEL)
        if doc["calls"] >= MAX_CALLS:
            raise _Stop(WHY_CALLS)
        if clock() - t0 >= TIME_S:
            raise _Stop(WHY_TIME)
        doc["calls"] += 1
        out, state, fit = load_fit(copy, keys)
        state = state if isinstance(state, dict) else {}
        if not state.get("found", True) or state.get("disabled"):
            raise _Nonsense()
        return _numbers(out), _name(state.get("name")), fit

    rows = []
    try:
        base, skill, _fit = one(xml)
        doc["skill"] = skill
        weakest = None
        for i, gem in on:
            copy = disable(xml, build, main, i)
            if copy is None:
                continue
            got, _s, _f = one(copy)
            if base["dps"] > 0 and got["dps"] == 0:
                raise _Nonsense()
            score, _p = _score(base, got)
            if weakest is None or score > weakest[0]:
                weakest = (score, i, gem)
        if weakest is None:
            doc["state"], doc["why"] = FAILED, WHY_BUILD
            return doc
        doc["weakest"] = weakest[2].name
        for tag, cand in cands:
            copy = swap(xml, build, main, weakest[1], tag, cand)
            if copy is None:
                continue
            got, s_name, fit = one(copy)
            doc["tried"] += 1
            if base["dps"] > 0 and got["dps"] == 0:
                raise _Nonsense()
            if skill is None or s_name != skill or not _applies(fit, skill, cand.name):
                continue
            score, pcts = _score(base, got)
            rows.append({"name": cand.name, "score": score,
                         "dps": pcts["dps"], "ehp": pcts["ehp"]})
    except _Stop as stop:
        doc["state"], doc["why"] = PARTIAL, stop.why
    except calcwire.CalcDown:
        doc["state"], doc["why"] = PARTIAL, WHY_DOWN
    except _Nonsense:
        doc["state"], doc["why"], doc["rows"] = FAILED, WHY_IMPLAUSIBLE, []
        return doc
    except Exception:  # noqa: BLE001 - any calc failure: a failed run, never cached
        doc["state"], doc["why"], doc["rows"] = FAILED, WHY_CALC, []
        return doc
    else:
        doc["state"], doc["why"] = FINAL, ""
    rows.sort(key=lambda r: (-r["score"], r["name"]))
    doc["rows"] = rows[:TOP] if doc["weakest"] is not None else []
    return doc


class Ranker:
    """One ranking run at a time on its own daemon worker.

    `pin()` and `gems_sha()` give the PoB pin and the gems snapshot sha256
    for the key. want(xml, load_fit) starts a run for a key that is neither
    cached, running nor already ended for good; cancel(why) stops the run
    in flight before its next call."""

    def __init__(self, pin=None, gems_sha=None, clock=time.monotonic):
        self._pin = pin or (lambda: "")
        self._gems_sha = gems_sha or (lambda: "")
        self._clock = clock
        self._lock = threading.Lock()
        self._cache = {}
        self._last = None      # the newest non-final run: (key, doc)
        self._running = None
        self._stop = None
        self._thread = None

    def _safe(self, fn):
        try:
            return fn()
        except Exception:  # noqa: BLE001 - an unreadable input reads as ""
            return ""

    def key_for(self, xml):
        return result_key(xml, self._safe(self._pin), self._safe(self._gems_sha))

    def join(self, timeout=None):
        t = self._thread
        if t is not None:
            t.join(timeout)

    def running(self):
        with self._lock:
            return self._running

    def cancel(self):
        """A press or an idle game: the run in flight stops before its next
        call. True when one was running."""
        with self._lock:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def result(self, key):
        """{"state", "key", "result"}: the cached final run, else the
        newest non-final run of that key, else pending."""
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return {"state": FINAL, "key": key, "result": hit}
            if self._running == key:
                return {"state": PENDING, "key": key, "result": None}
            if self._last is not None and self._last[0] == key:
                doc = self._last[1]
                return {"state": doc["state"], "key": key, "result": doc}
        return {"state": PENDING, "key": key, "result": None}

    def peek(self, xml):
        """result() for the build without starting anything."""
        key = self.key_for(xml)
        if key is None:
            return {"state": FAILED, "key": None, "result": None}
        return self.result(key)

    def want(self, xml, load_fit, wait=False):
        """{"state", "key", "result"}; starts the run when the key needs
        one and `load_fit` is given (the calc is up). `wait` runs it here."""
        key = self.key_for(xml)
        if key is None:
            return {"state": FAILED, "key": None, "result": None}
        start = None
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return {"state": FINAL, "key": key, "result": hit}
            last = self._last
            if (last is not None and last[0] == key and self._running is None
                    and last[1]["why"] not in RETRY_WHYS):
                return {"state": last[1]["state"], "key": key, "result": last[1]}
            if self._running is not None and self._running != key:
                self._stop.set()
            if self._running is None and callable(load_fit):
                self._running, self._stop = key, threading.Event()
                start = self._stop
        if start is not None:
            args = (load_fit, key, start, xml)
            if wait:
                self._run(*args)
            else:
                self._thread = threading.Thread(target=self._run, args=args,
                                                name="al-support-rank", daemon=True)
                self._thread.start()
        return self.result(key)

    def _run(self, load_fit, key, stop, xml):
        doc = None
        try:
            doc = rank(load_fit, xml, cancelled=stop.is_set, clock=self._clock)
        finally:
            with self._lock:
                if doc is not None and doc["state"] == FINAL:
                    self._cache[key] = doc
                    while len(self._cache) > CACHE_MAX:
                        self._cache.pop(next(iter(self._cache)))
                    if self._last is not None and self._last[0] == key:
                        self._last = None
                elif doc is not None:
                    self._last = (key, doc)
                if self._running == key:
                    self._running, self._stop = None, None
