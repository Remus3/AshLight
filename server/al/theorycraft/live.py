"""TC-VIEW / TC-EVAL-UI: the theorycraft bits the live state carries.

- `build_info(build, rev)`: a tiny summary of the loaded build for the state
  snapshot, so the dashboard learns that the build changed (and fetches
  GET /api/build) with no refresh button, and can set the live character's
  level next to the build's.
- `compact(result)`: the last item evaluation, trimmed for the state
  snapshot (pushed to the dashboard and the overlay on every change).
- `LastEval`: runs an evaluation, publishes it, and re-runs the last item
  when the weights or the build change (ZERO-CLICK: deltas recompute on
  change). The item text stays in memory only and comes from the caller
  (the one per-press clipboard read, decision 0003); nothing here reads the
  clipboard or sends anything to the game.
- TC-PRESS-STAGED-LIVE (decision 0024 amendment 2026-11-19): a staged
  LastEval (the core's) publishes the weights card at once, inside the
  press, and the Path of Building stages (DPS / EHP, then the per-mod rows)
  later from one daemon worker, each an update that keeps the card's time.
  A press generation counter keeps one press in flight: a newer press or a
  re-score cancels the pending stages of the older one, and a stale stage
  is never published.
"""

import logging
import threading

from .. import campaign as campaign_mod
from .. import upgrade as upgrade_mod
from . import augment as augment_mod
from . import buildlive
from . import cardparts
from . import delta as delta_mod
from . import evaluate as tc_evaluate
from . import item as item_parser
from . import pobweights
from . import profile
from . import specfollow
from . import value as value_mod
from . import waystone as waystone_mod
from . import weights as weights_mod
from . import worngear

MAX_COMPARISONS = 3
MAX_STATS = 8
MAX_LIST = 12
JOIN_S = 10.0  # LastEval.close(): how long the stage worker is waited for

LOG = logging.getLogger("al.live")


def build_info(build, rev=0, character=None):
    """`character` (BUILD-LIVE): whose build this is (the store's active
    character), so the stale-build check never compares another's.
    "last_stage" is there (True) only for a Kindler plan's last stage."""
    if build is None:
        return {"loaded": False, "rev": rev, "class_name": None, "ascendancy": None,
                "level": None, "character": character}
    info = {"loaded": True, "rev": rev, "class_name": build.class_name,
            "ascendancy": build.ascendancy, "level": build.level,
            "character": character}
    if getattr(build, "last_stage", False):
        info["last_stage"] = True
    return info


def _named(d):
    if not isinstance(d, dict):
        return None
    return {"name": d.get("name"), "base": d.get("base")}


def compact(result):
    """The snapshot form of an evaluate() result: verdict, reason, deltas,
    the top stat rows of each compared slot. Never raises on a partial result."""
    r = result if isinstance(result, dict) else {}
    item = r.get("item") or {}
    comps = []
    for c in (r.get("comparisons") or [])[:MAX_COMPARISONS]:
        stats = [s for s in (c.get("stats") or []) if s.get("delta")]
        extra = {k: c[k] for k in ("dps", "ehp", "weapon_unusable")
                 if isinstance(c.get(k), dict)}
        comps.append({**extra, "slot": c.get("slot"), "empty": bool(c.get("empty")),
                      "equipped": _named(c.get("equipped")),
                      "equipped_score": c.get("equipped_score"),
                      "score_delta": c.get("score_delta"), "verdict": c.get("verdict"),
                      "reason": c.get("reason"), "reason_data": dict(c.get("reason_data") or {}),
                      "source": c.get("source"),
                      "stats": [{"key": s.get("key"), "new": s.get("new"),
                                 "old": s.get("old"), "delta": s.get("delta"),
                                 "score_delta": s.get("score_delta"),
                                 "weighted": bool(s.get("weighted")),
                                 "idle": bool(s.get("idle"))}
                                for s in stats[:MAX_STATS]]})
    flags = item.get("flags") or {}
    calc = r.get("calc") if isinstance(r.get("calc"), dict) else {}
    pot = r.get("potential")
    return {"ok": bool(r.get("ok")), "error": r.get("error"), "verdict": r.get("verdict"),
            "reason": r.get("reason"), "reason_data": dict(r.get("reason_data") or {}),
            "plan_ahead": bool(r.get("plan_ahead")),
            "calc": {"source": calc.get("source", "weights"), "notice": calc.get("notice")},
            "slot": r.get("slot"), "score": r.get("score"),
            "score_delta": r.get("score_delta"),
            "build_loaded": bool(r.get("build_loaded")),
            "item": {"name": item.get("name"), "base": item.get("base"),
                     "item_class": item.get("item_class"), "rarity": item.get("rarity")},
            "unidentified": bool(flags.get("unidentified")),
            "unweighted": list(r.get("unweighted") or [])[:MAX_LIST],
            "comparisons": comps,
            # MATH-POTENTIAL: score now vs at the worst / best rolls (shown
            # by web/tc.js rollsText, MATH-POTENTIAL-UI)
            "potential": ({k: pot.get(k) for k in ("score", "worst", "best", "pct")}
                          if isinstance(pot, dict) else None)}


class LastEval:
    """The last evaluated item, kept so a weights or build change re-scores
    it at once. One per core."""

    def __init__(self, builds, weights, state, league=None, calc=None, rates=None,
                 trade_ids=None, staged=False, worn=None):
        self.builds = builds
        # TC-WORN-BASELINE (decision 0052): the worn-gear store (a
        # worngear.WornGear, injected; None: no worn baseline). The item
        # check compares against the worn item first, the PoB plan second
        self.worn = worn
        # TC-WORN-WIRE: a callable read at use time (the core's worn_gear
        # switch); False: no item is filed and no worn item is compared
        # against (the stored set stays as it is). None: always on.
        self.worn_on = None
        self.weights = weights
        self.state = state
        # TC-UPGRADE: a callable read at run time (the configured league or
        # None -> Standard); nothing is fetched
        self.league = league
        # TC-DELTA (decision 0024): a provider read at run time, returning
        # the PoB calc callable (theorycraft.delta) or None while the
        # optional component is off; TC-BRIDGE supplies it
        self.calc = calc
        # TC-UPGRADE-STATS (decision 0037): a callable returning the trade
        # stat id index from the cached snapshot ({} while web data is off)
        self.trade_ids = trade_ids
        # MATH-VALUE: a callable returning the cached poe.ninja rates
        # snapshot (never fetches; empty while web data is off)
        self.rates = rates
        # MATH-WEIGHTS: PoB-measured stat weights per build / slot, so a
        # re-check probes only new stats and a calc outage still scores
        # with this build's PoB weights
        self.pob_weights = pobweights.PobWeightCache()
        self._input = None
        self._lock = threading.Lock()
        # BUILD-LIVE (decision 0045): the items checked per character, in
        # memory only, re-scored when the build or the weights change
        self.candidates = buildlive.Candidates()
        # TC-CARD-PARTS: what the core adds to every part's ctx ("config":
        # the local config callable; "area_id": a callable read per press)
        self.ctx_extra = {}
        # TC-PRESS-STAGED-LIVE: staged True (the core) publishes the weights
        # card inside the press and the PoB stages from one daemon worker;
        # False runs every stage inline and publishes the last one only.
        # `_gen` is the press generation: a stage is published only while
        # its press is still the newest (checked under `_publish`).
        self.staged = bool(staged)
        self._gen = 0
        self._unshown = None  # (press time,) of a press with no card yet
        self._publish = threading.Lock()
        self._cond = threading.Condition()
        self._job = None
        self._worker = None
        self._closed = False
        self._busy = False
        # the result of the last published stage (wait() then read it)
        self.last_result = None
        # TC-AUGMENT-WHATIF (decision 0093): a callable returning the
        # pobtext.load_augments map (the core reads it only while the calc
        # component is on), or None: no augment stage
        self.augments = None
        # RUN-UNKNOWN-ITEM-TEXT (F-185): a callable taking each fresh
        # press's "unweighted" mod lines (plug/unknownitems.py sets it;
        # None: not kept). Memory only, decision 0045.
        self.unknown_sink = None
        # wave 83 ruling 5: a callable returning the gems snapshot path the
        # weight profile reads (plug/evallevel.py sets it; None: no profile)
        self.gems_file = None
        # the (character, level) of the last re-score (level_changed)
        self._seen = None
        self.scored_build = None  # the build last_result was scored with
        self._told_for = None  # the item whose card says older_worn's "tell"

    def _who(self):
        """(character, level) from the state: the player's own log facts."""
        return (getattr(self.state, "character", None),
                getattr(self.state, "level", None))

    def _weights(self, build):
        """(weights document, its basis): the player's weights with the
        default rows fitted to the build's main skill (profile.choose). A
        minion skill has no fitted rows, so its damage lines are unscored."""
        doc = self.weights.get() or weights_mod.defaults()
        if not callable(self.gems_file):
            return doc, None
        try:
            choice = profile.choose(build, profile.index(self.gems_file()))
            if choice["basis"] is None and "minion" in choice["tags"]:
                return tc_evaluate.without_offence(doc), choice
            return profile.apply(doc, choice), choice
        except Exception as exc:  # noqa: BLE001 - the plain weights still score
            LOG.warning("weight profile not used (%s)", type(exc).__name__)
            return doc, None

    def level_changed(self):
        """A level-up changes what the character can use and which plan
        gear counts: re-score the checked items, and the card too when its
        answer hung on the level. Another character has another list, its
        level known or not. Called each core tick; True when it
        re-scored."""
        who = self._who()
        seen = self._seen or (None, None)
        if who == seen or (who[1] is None and who[0] == seen[0]):
            return False
        with self._publish:
            r = self.last_result if isinstance(self.last_result, dict) else {}
        if r.get("reason") == "need_level" or (
                r.get("plan_ahead") and not tc_evaluate.plan_ahead(self.builds.build, who[1])) or (
                r.get("calc_waits") and not tc_evaluate.too_high(self.builds.build, who[1])):
            self.rerun()
        else:
            self.rescore(card_stands=True)
        return True

    def _store(self):
        """TC-WORN-WIRE: the worn-gear store while the switch is on, else
        None (a failing switch reads as on: the default)."""
        if self.worn is None or not callable(self.worn_on):
            return self.worn
        try:
            on = self.worn_on()
        except Exception:  # noqa: BLE001 - the default is on
            on = True
        return self.worn if on is not False else None

    def baseline(self, build=None):
        """TC-WORN-BASELINE: the worngear.Baseline of the current character
        and `build` (default the loaded one), or None without a worn
        store (or with the worn_gear switch off)."""
        store = self._store()
        if store is None:
            return None
        build = self.builds.build if build is None else build
        return worngear.Baseline(store, self._who()[0], build)

    def older_worn(self, text, result, as_filed=()):
        """What the card of `text` says about a worn item that was filed
        before the store kept all of it (worngear.RECORDED), or None.
        "tell": True on the first such card ever (the worn store remembers):
        check the worn gear again. "as_filed": both items were compared at
        the quality they print."""
        store, slot = self._store(), result.get("slot")
        if store is None or not result.get("ok") or slot is None \
                or store.entry(self._who()[0], slot) is None \
                or self.baseline().complete(slot):
            return None
        if self._told_for != text and store.tell_older():
            self._told_for = text
        return {"tell": self._told_for == text, "as_filed": slot in as_filed}

    def wear_last(self, slot=None, text=None):
        """TC-WORN-BASELINE: file the last checked item (or `text`) as the
        current character's worn item of its slot (`slot`: an explicit
        slot, else the store's choice). Returns the slot, or None (no worn
        store, nothing checked yet, or not gear). The checked items are
        re-scored against the new baseline."""
        store = self._store()
        if store is None:
            return None
        if text is None:
            with self._lock:
                last = self._input
            text = last[0] if last is not None else None
        if not isinstance(text, str):
            return None
        filed = store.wear(self._who()[0], text, slot=slot, build=self.builds.build)
        if filed is not None:
            self.rescore()
        return filed

    def run(self, text, slot=None, keep_time=False, at=None, after=None):
        """`at`: the press time (PRICE-1-WIRE shares it with the price
        check of the same press); None stamps now. The card gains
        `upgrade`: the offline upgrade-search link doc, or None (TC-UPGRADE).

        TC-PRESS-STAGED-LIVE: staged, it returns the first stage's result
        (the weights card; no calc call) and the worker publishes the later
        stages as updates that keep this card's time. Not staged, it
        returns the last stage (evaluate()'s result), as before.

        `after`: a press generation; None is returned and nothing runs when
        it is no longer the newest one (rerun())."""
        calc = self.calc() if callable(self.calc) else None
        keeps = keep_time
        with self._publish, self._lock:
            if after is not None and after != self._gen:
                return None
            self._gen += 1
            gen = self._gen
            self._input = (text, slot)
            if not keep_time:
                self._unshown = (at,)
            elif self._unshown is not None:
                # it takes over a press that has no card yet: this card is
                # the press's first one, with the press's time
                keeps, at = False, self._unshown[0]
        build = self.builds.build
        baseline = self.baseline(build)
        as_filed = set()
        calc = self._while_wanted(calc, text, slot, build, baseline, as_filed)
        # TC-AUGMENT-WHATIF: the augment stage stops between two calc calls
        # once this press is no longer the newest
        weights, basis = self._weights(build)
        stages = tc_evaluate.stages(text, build, weights, slot=slot,
                                    calc=calc, cache=self.pob_weights,
                                    baseline=baseline, level=self._who()[1],
                                    augments=self.augments if calc is not None else None,
                                    cancelled=lambda: not self.current(gen))
        press = _Press(self, text, slot, gen, basis, build, as_filed)
        pending = False
        if not self.staged:
            result = None
            for _name, result in stages:
                pass
            press.publish(tc_evaluate.STAGE_MODS, result, False, keeps, at, force=True)
        else:
            name, result = next(stages)
            # more stages follow only with the calc on, a build and a
            # compared item (a worn item alone, or beside a plan too far
            # ahead, is scored by the weights)
            pending = (calc is not None and build is not None and bool(result.get("ok"))
                       and not result.get("calc_waits"))
            press.publish(name, result, pending, keeps, at)
            if pending:
                self._queue(press, stages, name)
            else:
                stages.close()
        if not keep_time:
            self._note_unknown(result)
        if not keep_time and result.get("ok") and press.waystone is None:
            # BUILD-LIVE: a press adds the item to this character's list
            with self._lock:
                self.candidates.add(self._who()[0], text, slot, result.get("verdict"),
                                    at if at is not None else _now(self.state))
            store = self._store()
            if store is not None:
                # TC-WORN-BASELINE: wear_last() files it in the slot it was
                # compared against (memory only)
                store.note_compared(self._who()[0], result.get("slot"), text)
            if not pending:  # else after the last stage, with its answer
                self.rescore(fresh=False)
        return result

    def _while_wanted(self, calc, text, slot, build, baseline, as_filed):
        """`calc` for one press: it refuses its next call once another item,
        no item or another build is asked for, so a new press never waits
        for the old item's probes. The same item pressed or re-scored again
        lets them finish: it reuses them (pobweights).

        A slot whose worn item was filed before its state was recorded is
        compared at the quality both items print (worngear.Baseline.compared)
        and added to `as_filed`."""
        if calc is None:
            return None

        def swapped(s, item_text):
            """What a swap of `item_text` into `s` really puts in, as_is."""
            return (item_text, False) if baseline is None \
                else baseline.compared(s, item_text, text)

        def call(b, swaps):
            with self._lock:
                wanted = self._input == (text, slot)
            if self._closed or not wanted or not specfollow.same_build(self.builds.build, build):
                raise delta_mod.CalcError("a newer press took over")
            fn = calc
            if swaps:
                swaps = dict(swaps)
                for s in swaps:
                    swaps[s], as_is = swapped(s, swaps[s])
                    if as_is:
                        as_filed.add(s)
                        fn = getattr(calc, "as_is", None) or calc
            return fn(b, swaps)

        call.swapped = swapped  # pobweights: what a weight was measured on
        return call

    def _outdated(self, press):
        """True when a later stage of `press` has nothing true to show: the
        build or its tree changed, or the player turned the calc off."""
        return (not specfollow.same_build(self.builds.build, press.build)
                or not callable(self.calc) or self.calc() is None)

    def _note_unknown(self, result):
        """RUN-UNKNOWN-ITEM-TEXT: hand the press's unweighted mod lines (the
        same list compact() trims for the card) to unknown_sink; a failing
        sink never fails the press."""
        sink = self.unknown_sink
        lines = result.get("unweighted") if isinstance(result, dict) else None
        if not callable(sink) or not lines:
            return
        try:
            sink(list(lines))
        except Exception as exc:  # noqa: BLE001 - the card matters more
            LOG.warning("not counted lines not kept (%s)", type(exc).__name__)

    def clear(self, card=None, result=None, at=None):
        """TC-EVAL-CLEAR-API: start a new press that has no item (the blank
        clipboard press of OVL-COPY-FIRST). The press generation moves on
        under the publish lock, so no stage of an older press is published
        after this; a queued stage job is dropped (its generator closed: no
        calc call); rerun() then has no item to re-score. `card`: published
        with set_eval(card, at=at) under the same lock, and `result` kept as
        last_result. Returns the new press generation."""
        with self._publish:
            with self._lock:
                self._input = None
            self._gen += 1
            gen = self._gen
            self._unshown = None
            if card is not None:
                self.state.set_eval(card, at=at)
                self.last_result = result
        with self._cond:
            old, self._job = self._job, None
            self._cond.notify_all()
        if old is not None:
            old[1].close()
        return gen

    # -- TC-PRESS-STAGED-LIVE: the stage worker ------------------------------

    def current(self, gen):
        """True while press generation `gen` is the newest one."""
        return gen == self._gen and not self._closed

    def _queue(self, press, stages, last):
        """Hand a press's remaining stages to the worker; the pending job of
        an older press is dropped (its generator closed: no calc call)."""
        with self._cond:
            if press.gen != self._gen:  # overtaken: the newer press's job stays
                stages.close()
                return
            old, self._job = self._job, None
            closed = self._closed
            if not closed:
                self._job = (press, stages, last)
                if self._worker is None:
                    self._worker = threading.Thread(target=self._work,
                                                    name="al-eval-stages", daemon=True)
                    self._worker.start()
                self._cond.notify_all()
        if old is not None:
            old[1].close()
        if closed:
            stages.close()

    def _work(self):
        while True:
            with self._cond:
                while self._job is None and not self._closed:
                    self._cond.wait()
                if self._job is None:
                    return
                job, self._job = self._job, None
                self._busy = True
            try:
                self._drain(*job)
            finally:
                with self._cond:
                    self._busy = False
                    self._cond.notify_all()

    def _drain(self, press, stages, last):
        """Run a press's later stages; stop at the first stage boundary
        after a newer press (or close()) and publish nothing stale."""
        try:
            for name, result in stages:
                if not self.current(press.gen):
                    return
                if self._outdated(press):
                    # never a failure on the card: the item is checked again
                    # as things are now
                    self.rerun(press.gen)
                    return
                # "pob" has the probes still to come, and a "mods" stage
                # marked augment pending the augment stage (TC-AUGMENT-WHATIF);
                # a "weights" stage after the first is a calc error's
                # fallback, the last one
                pending = tc_evaluate.pending_after(name, result)
                if not press.publish(name, result, pending, True, None):
                    return
                if not pending:
                    self.rescore(fresh=False)
                    return
                last = name
        except Exception as exc:  # noqa: BLE001 - the card must not stay pending
            LOG.warning("item check stage failed (%s)", type(exc).__name__)
            result = dict(press.result or {})
            if last == tc_evaluate.STAGE_WEIGHTS:
                result["calc"] = dict(result.get("calc") or {},
                                      notice=delta_mod.NOTICE_FAILED)
            aug = result.get("augment")
            if isinstance(aug, dict) and aug.get("state") == augment_mod.STATE_PENDING:
                result["augment"] = {"state": augment_mod.STATE_FAILED,
                                     "slot": result.get("slot")}
            if press.publish(last, result, False, True, None):
                self.rescore(fresh=False)
        finally:
            stages.close()

    def wait(self, timeout=None):
        """True once no stage is queued or running (tests and the live e2e
        check wait for the last stage); False on timeout."""
        with self._cond:
            return self._cond.wait_for(lambda: self._job is None and not self._busy,
                                       timeout)

    def close(self, timeout=JOIN_S):
        """Stop the stage worker: pending stages are dropped and none is
        published after this; waits up to `timeout` s for a stage that is
        mid calc call (0: do not wait). Returns True when the worker is
        gone. Idempotent."""
        with self._publish:
            self._closed = True
            self._gen += 1
        with self._cond:
            old, self._job = self._job, None
            worker = self._worker
            self._cond.notify_all()
        if old is not None:
            old[1].close()
        if worker is None:
            return True
        if timeout and worker is not threading.current_thread():
            worker.join(timeout)
        return not worker.is_alive()

    def rescore(self, fresh=True, card_stands=False):
        """BUILD-LIVE: re-score the current character's checked items with
        the loaded build and weights, and publish the ones that are
        upgrades now (`new`: not an upgrade before this re-score). Uses the
        stat weights, or the weights Path of Building measured for this
        build earlier (MATH-WEIGHTS cache); no new calc run, so a build swap
        stays quick. `fresh` False (a press) keeps every verdict as it was,
        and the item on the card keeps the card's Path of Building answer.
        `card_stands`: it keeps that answer in a fresh re-score too (a
        level-up that left the card as it is)."""
        character, level = self._seen = self._who()
        build = self.builds.build
        weights, _basis = self._weights(build)
        baseline = self.baseline(build)
        with self._publish:
            card = self.last_result if isinstance(self.last_result, dict) else {}
            same = specfollow.same_build(self.scored_build, build)
        if (fresh and not card_stands) or not same or (
                card.get("calc") or {}).get("source") != delta_mod.SOURCE_POB:
            card = None  # never the numbers of another build
        with self._lock:
            rows = self.candidates.rows(character)
            shown = self._input
        items = []
        for entry in rows:
            try:
                res = card if card and shown == (entry["text"], entry["slot"]) else tc_evaluate.evaluate(entry["text"], build, weights, slot=entry["slot"],
                                           calc=None, cache=self.pob_weights,
                                           baseline=baseline, level=level)
            except Exception:  # noqa: BLE001 - one bad row never stops the list
                continue
            with self._lock:
                if fresh:
                    entry["was"] = entry.get("verdict")
                entry["verdict"] = res.get("verdict") if res.get("ok") else None
            n = buildlive.notice(res, entry, build)
            if n is not None:
                items.append(n)
        items.sort(key=lambda n: (not n["new"], -(n.get("at") or 0)))
        view = {"character": character, "checked": len(rows),
                "build_loaded": build is not None, "items": items[:buildlive.MAX_ITEMS]}
        setter = getattr(self.state, "set_upgrades", None)
        if callable(setter):
            setter(view)
        return view

    def _part_ctx(self, text, parsed, result, stage=None, older=None):
        """TC-CARD-PARTS: the ctx every card part's compute() gets: text,
        parsed, result, build, character, level, area_id and config (a
        callable), plus any other key the core put in ctx_extra.
        TC-PRESS-STAGED-LIVE: `stage` {"name", "pending"}: the evaluate
        stage this card shows and whether later stages are still coming.
        `older`: older_worn() of this press."""
        extra = self.ctx_extra if isinstance(self.ctx_extra, dict) else {}
        ctx = dict(extra)
        area = extra.get("area_id")
        try:
            ctx["area_id"] = area() if callable(area) else area
        except Exception:  # noqa: BLE001 - a part then sees no area
            ctx["area_id"] = None
        config = extra.get("config")
        ctx["config"] = config if callable(config) else dict
        character, level = self._who()
        ctx.update(text=text, parsed=parsed, result=result, build=self.builds.build,
                   character=character, level=level, older_worn=older,
                   stage=dict(stage) if isinstance(stage, dict) else None)
        return ctx

    def _value(self, parsed, result):
        """MATH-VALUE: the item's own Note price in the primary currency and
        score per primary unit, from cached rates; None without a note
        price. A failing rates source gives a value doc with no rate.
        `parsed`: the press's item_parser.parse() result (None: no text)."""
        note = parsed.note if parsed is not None else None
        if value_mod.parse_note_price(note) is None:
            return None
        snap = None
        if callable(self.rates):
            try:
                snap = self.rates()
            except Exception:  # noqa: BLE001 - the item check must still publish
                snap = None
        if not tc_evaluate.by_points(result):
            delta = None  # not a trusted comparison, or not one of points
        else:
            delta = result.get("score_delta") if result.get("ok") else result.get("score")
        return value_mod.value_of(note, delta, snap)

    def rerun(self, gen=None):
        """Re-score the last item (weights or build changed). The card keeps
        its time, so the overlay does not show it again. Staged, it is a new
        press generation: the older press's pending stages are cancelled.
        A press made meanwhile stands: it already sees what changed, and the
        item before it is not run again. `gen`: the press to start again
        (default the newest one)."""
        with self._publish, self._lock:
            last = self._input
            gen = self._gen if gen is None else gen
        self.rescore()  # BUILD-LIVE: the checked items too
        if last is None:
            return None
        return self.run(last[0], last[1], keep_time=True, after=gen)


class _Press:
    """TC-PRESS-STAGED-LIVE: one press (or re-score) of a LastEval: the
    per-press inputs every stage's card reuses, and the publish guard."""

    def __init__(self, last, text, slot, gen, basis=None, build=None, as_filed=()):
        self.last = last
        self.text = text
        self.slot = slot
        self.gen = gen
        # what the weights were fitted to, for the card's words
        self.basis = ({"basis": basis["basis"], "skill": basis["skill"]}
                      if basis and basis["basis"] else None)
        self.build = build
        self.as_filed = as_filed  # slots compared with no quality raised
        self.parsed = item_parser.parse(text) if isinstance(text, str) else None
        self.league = last.league() if callable(last.league) else last.league
        self.ids = last.trade_ids() if callable(last.trade_ids) else None
        # UTIL-WAYSTONE (decision 0030): the same press on a waystone flags
        # its mods risky for the loaded build; None for any other item
        self.waystone = waystone_mod.check(text, last.builds.build)
        self.result = None

    def card(self, name, result, pending):
        last = self.last
        card = dict(compact(result), upgrade=upgrade_mod.link(result, self.league, self.ids),
                    value=last._value(self.parsed, result))
        card["waystone"] = self.waystone
        card["weighted_for"] = self.basis
        # whether "I wear this" can file the item (the worn_gear switch)
        card["can_file"] = last._store() is not None
        # TC-CARD-PARTS: every card part computes its value on this press,
        # on each later stage and on every re-score; the words come later
        # (state.eval_card_text)
        card["parts"] = cardparts.compute(last._part_ctx(
            self.text, self.parsed, result, {"name": name, "pending": bool(pending)},
            last.older_worn(self.text, result, self.as_filed)))
        return card

    def publish(self, name, result, pending, keep_time, at, force=False):
        """Publish one stage's card while this press is the newest (force,
        the inline path: also after close()). Returns False for a stale
        press."""
        last = self.last
        card = self.card(name, result, pending)
        with last._publish:
            if self.gen != last._gen if force else not last.current(self.gen):
                return False
            last._unshown = None
            last.state.set_eval(card, keep_time=keep_time, at=at)
            self.result = result
            last.last_result = result
            last.scored_build = self.build
        return True


def _now(state):
    clock = getattr(state, "now", None)
    return clock() if callable(clock) else None


def _campaign_facts(state, build):
    """UTIL-CAMPAIGN-CHECKS: the loaded build's gear / resist facts."""
    setter = getattr(state, "set_campaign", None)
    if callable(setter):
        setter(facts=campaign_mod.build_facts(build))


def attach(builds, weights, state, league=None, calc=None, rates=None, trade_ids=None,
           staged=False, worn=None):
    """Wire the live views into a core: build summary now and on every load,
    and a LastEval that re-runs on a build change. Returns the LastEval.
    `staged` (TC-PRESS-STAGED-LIVE): publish the item check in stages.
    `worn` (TC-WORN-BASELINE): the worn-gear store, or None."""
    last = LastEval(builds, weights, state, league=league, calc=calc, rates=rates,
                    trade_ids=trade_ids, staged=staged, worn=worn)
    rev = [0]

    def on_build(build):
        rev[0] += 1
        state.set_build_info(build_info(build, rev[0], getattr(builds, "character", None)))
        _campaign_facts(state, build)
        last.rerun()

    builds.add_listener(on_build)
    state.set_build_info(build_info(builds.build, 0, getattr(builds, "character", None)))
    _campaign_facts(state, builds.build)
    return last
