"""PROGRESSION-VIEW (decision 0092): the Progression view through the plug
seam (decision 0056).

attach(core) makes one Holder per core (core.progression) and adds the
"progression" tick. Each core loop pass the tick compares a few cheap
values (the loaded build object, the published level, area id and zone);
at most every FULL_EVERY_S it also looks at the cached tree export, the
Kindler tabs, the gems snapshot and the guide. Only when one of them
changed is the model rebuilt (theorycraft.progression.build_model) and
its small summary published as the snapshot's "progression" view
(state.publish bumps the version only on a change). So a level-up, a
zone change, a new build, a hot-reloaded build file or a new Kindler
result moves the view on by itself, with no click and no timer on the
page (the page re-reads the whole model only when the published key
changes).

GET /api/progression answers the whole model ({"key": null} before the
first one): token-gated like every plug route, behind the handler's Host
/ Origin / Sec-Fetch-Site guard. It reads nothing and starts nothing:
the model is the one the tick last built. TREE-INTERACTIVE (decision
0114 part B): GET /api/progression?view=tree answers the whole main tree
for that model (progression.full_view), built on the first such request
and kept until the next model; the page asks for it only while the
Progression card is open.

TC-SPEC-FOLLOW integration point: spec_picker(core) below is the one
place that hands progression.pick_specs its `picker(build, level) -> spec
index or None`: specfollow.pick() over the build's specs with PoB's own
active spec as the fallback (decision 0089), so the shown spec is the one
the level follows and the next band's spec's new nodes are due. Without
theorycraft/specfollow.py it answers None (the active spec, nothing due).

ACTIVE-BUILD-PICK (decision 0096): while the player has put a Kindler
plan in use (plug/buildsource.py), that tab is the source even with a
pasted build loaded (the build store then holds the plan's composed
stage, which is not drawn as a pasted build).

A generated plan the character has not put in use is shown on the
Progression page only, marked as such, with no level and no steps
(LEVELUP-POINT, decision 0092 amendment 2026-12-24).

The Kindler source reads the planner with busy=True, so a read never
starts a PoB focus run (decision 0081 point 4: nothing regenerates by
itself). Nothing is sent to the game or anywhere else.
"""

import threading
import time

from ..gemunlock import ANY
from ..text.gemunlock import LEVELS_FROM, NEED_CALC
from ..theorycraft import kindlerplan, progression

ORDER = 120  # after plug/kindler.py (ORDER 110) made core.kindler
FULL_EVERY_S = 2.0
PLACED_BY = (kindlerplan.BY_ZONE, kindlerplan.BY_ACT, kindlerplan.BY_AREA_LEVEL)


def _specfollow():
    """theorycraft.specfollow (TC-SPEC-FOLLOW, decision 0089), or None while
    the tree holds no such module."""
    try:
        from ..theorycraft import specfollow
    except ImportError:
        return None
    return specfollow if callable(getattr(specfollow, "pick", None)) else None


def spec_picker(core):
    """The TC-SPEC-FOLLOW chooser: a callable(build, level) -> spec index.

    The loaded build already follows the level (specfollow.follow sets its
    active spec, the build view's spec_follow.index), so the chooser asks
    specfollow.pick() with PoB's own active spec (Build.pob_spec_index) as
    the fallback: at the current level it answers the followed spec, and
    pick_specs() asks it for the levels above to find the next band's spec,
    whose new nodes read as due. None (the active spec, nothing due) while
    the module is not there."""
    sf = _specfollow()
    if sf is None:
        return None

    def pick(build, level):
        pob = getattr(build, "pob_spec_index", build.active_spec_index)
        idx, _by_level = sf.pick(build.specs, pob, level)
        return idx
    return pick


class Holder:
    def __init__(self, core, clock=time.monotonic):
        self.core = core
        self.clock = clock
        self.model = None
        self._owner = None   # the character the model was made for
        self._stage = None   # (plan key, stage index or None) of a Kindler model in use
        self._in_use = False  # that plan is the one this character put in use
        self._quick = None
        self._sig = None
        self._next_full = 0.0
        self._published = False
        self._last_tree = None
        self._full = None
        self._lock = threading.Lock()

    # -- inputs
    def _build(self):
        builds = getattr(self.core, "builds", None)
        return getattr(builds, "build", None) if builds is not None else None

    def _tree(self, build):
        builds = getattr(self.core, "builds", None)
        cache = getattr(builds, "tree", None) if builds is not None else None
        if cache is None:
            return None
        try:
            best_for = getattr(cache, "best_for", None)
            if callable(best_for):
                spec = build.active_spec if build is not None else None
                return best_for(spec.nodes if spec is not None else ())
            return cache.get()
        except Exception:  # noqa: BLE001 - optional data never breaks the view
            return None

    def _gems(self):
        engine = getattr(self.core, "kindler", None)
        sources = getattr(engine, "sources", None)
        fn = getattr(sources, "gems", None)
        try:
            return fn() if callable(fn) else None
        except Exception:  # noqa: BLE001
            return None

    def _kinds(self):
        """name -> gem kind from the cached gem_details, or None (decision
        0116); one small file read a gem, only on a full rebuild."""
        info = getattr(self.core, "item_info", None)
        gems = getattr(info, "gems", None)
        look = getattr(gems, "lookup", None)
        if not callable(look):
            return None

        def kind(name):
            hit = look(name)
            return hit.get("kind") if isinstance(hit, dict) else None
        return kind

    def _kindler_tab(self):
        """(tab id, label, follow, result key) of the first Kindler tab whose
        last result this core holds, or None."""
        store = getattr(self.core, "gen_builds", None)
        engine = getattr(self.core, "kindler", None)
        if store is None or engine is None:
            return None
        try:
            tabs = store.view()["tabs"]
        except Exception:  # noqa: BLE001
            return None
        for t in tabs:
            res = t.get("result") or {}
            if res and engine.last(t["id"]) is not None:
                return (t["id"], t.get("label") or "", bool(t.get("follow", True)),
                        res.get("key"), res.get("at"))
        return None

    def _kindler(self, tab):
        if tab is None:
            return None
        engine = self.core.kindler
        planner = getattr(self.core, "kindler_plan", None)
        doc = engine.last(tab[0])
        if planner is None or doc is None:
            return None
        plan, _focus = planner.plan(doc, busy=True)
        if plan is None:
            return None
        stage, placed = None, False
        if tab[2]:
            here = kindlerplan.here_of(self.core.state)
            cur = kindlerplan.current_stage(plan, here)
            stage = cur["stage"] if cur else None
            # placed by where the player is, not by the character level alone
            # (the login screen) or a hideout's own area level
            # or the zone of before a relog, which may be another character's
            placed = bool(cur and cur["by"] in PLACED_BY and not self._old_zone()
                          and "hideout" not in (here["area_id"] or "").lower())
        return {"plan": plan, "stage": stage, "label": tab[1], "placed": placed}

    def _old_zone(self):
        """True from a login until its first zone line."""
        fn = getattr(getattr(self.core, "state", None), "zone_before_login", None)
        return bool(callable(fn) and fn())

    # -- the tick
    def tick(self):
        st = getattr(self.core, "state", None)
        build = self._build()
        owner = getattr(getattr(self.core, "builds", None), "character", ANY)
        quick = (id(build), getattr(st, "level", None), getattr(st, "area_id", None),
                 getattr(st, "zone", None), owner, self._old_zone())
        now = self.clock()
        if quick == self._quick and now < self._next_full:
            return False
        self._quick = quick
        self._next_full = now + FULL_EVERY_S
        # ACTIVE-BUILD-PICK (decision 0096): a Kindler plan the player put in
        # use is the source, whatever the pasted build. With neither, the
        # first Kindler result is only offered for viewing (in_use False):
        # AshLight cannot tell whose plan it is, so Play never shows it
        picker = getattr(self.core, "build_source", None)
        chosen = picker.kindler_tab() if picker is not None else None
        if chosen is not None:
            build = None
        tree = self._tree(build)
        tab = chosen if chosen is not None else (
            self._kindler_tab() if build is None else None)
        gems = self._gems()
        guide = getattr(st, "zone_guide", None)
        # GEM-LEVEL-POB: gem levels come from the calc component's files
        feeder = getattr(self.core, "gem_unlock", None)
        no_levels = levels = None
        if feeder is not None and (build is not None or tab is not None):
            no_levels, levels = feeder.needs_calc(), feeder.level_index()
        gems = levels or gems
        sig = (quick, id(tree), tab, chosen is not None, id(gems), id(guide), no_levels)
        if sig == self._sig:
            return False
        self._sig = sig
        plan = self._kindler(tab)
        if plan is not None:
            plan["in_use"] = chosen is not None
        # another character's last model says nothing about what is new here
        prev = self.model if owner == self._owner else None
        model = progression.build_model(
            build=build, tree=tree, level=quick[1], area_id=quick[2], zone=quick[3],
            guide=guide, kindler=plan, gems=gems,
            picker=spec_picker(self.core), prev=prev, kinds=self._kinds())
        said = NEED_CALC if no_levels else LEVELS_FROM if levels else None
        if levels and model["source"] == "pob":
            # only the level is known, never the attributes: "from Lv 14", not "ready"
            for row in model["skills"]:
                for g in [row] + row["supports"]:
                    g["ready"] = False
            progression._lines(model["skills"])
        if said and model["skills"] and said not in model["note"]:
            model["note"] = (model["note"] + " " + said).strip()
            model["key"] = progression.digest(model)
        with self._lock:
            self.model = model
            self._owner = owner
            self._in_use = chosen is not None
            self._stage = ((tab[0], tab[3]), plan["stage"] if plan.get("placed") else None) if (
                chosen is not None and plan) else None
            self._last_tree = tree
            self._full = None
        # with nothing to show the snapshot gets no "progression" key at
        # all until a build or plan first appears (then None when it goes)
        view = progression.summary(model) if model["source"] != "none" else None
        if view is not None and isinstance(owner, str):
            # the page hides the view while the snapshot already names
            # another character (a relog, until this tick's next pass)
            view["character"] = owner
        if st is not None and hasattr(st, "publish") and (view is not None or self._published):
            st.publish("progression", view)
            self._published = True
        return True

    def get(self):
        with self._lock:
            return self.model

    def shown(self):
        """(model, the character it was made for, (plan key, stage index, None
        while no zone of this login placed it) or None, True when its Kindler plan is the one that character put in
        use): what plug/gemunlock.py announces from. With no build the view
        shows the first generated plan, whoever made it: never announced."""
        with self._lock:
            return self.model, self._owner, self._stage, self._in_use

    def full(self):
        """TREE-INTERACTIVE: the whole main tree for the last model
        (progression.full_view), built on the first request and kept until
        the next model; None before any tree."""
        with self._lock:
            model, tree, kept = self.model, self._last_tree, self._full
        if model is None or tree is None:
            return None
        if kept is not None and kept.get("key") == model.get("key"):
            return kept
        view = progression.full_view(tree, model)
        with self._lock:
            if self.model is model:
                self._full = view
        return view


def attach(core):
    holder = Holder(core)
    core.progression = holder
    core.add_tick("progression", holder.tick)


def get_progression(req, query, extra):
    holder = getattr(req.server.core, "progression", None)
    if "tree" in ((query or {}).get("view") or []):
        full = holder.full() if holder is not None else None
        return req._json(200, full if full is not None else {"key": None}, extra)
    model = holder.get() if holder is not None else None
    return req._json(200, model if model is not None else {"key": None}, extra)


ROUTES = {
    ("GET", "/api/progression"): get_progression,
}
