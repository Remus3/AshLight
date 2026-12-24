"""STARTER-PLAN (wave 83 ruling 8, decision 0096 amendment 2026-12-24): the
one-click starter plan, through the plug seam (decision 0056).

A player with no pasted build and no plan to switch to gets one button on
the Play build line, "Use a <Class> starter plan". The click (POST
/api/starter-plan, an empty body) makes a Kindler tab for that class, runs
one Generate on it (decision 0081: at most 12 candidates, about 60 s; at
once and not scored while the calc is off) and, when it ends, makes it the
build in use of the character that clicked, also after a relog. Nothing is
made or picked without the click. A build pasted meanwhile wins.

The class is a fact from the log. The button shows only while a template
fits it (buildlive.class_fits), the passive tree export is cached and a
Kindler tab is free. The snapshot gets "starter_plan":

    {"state": "" | "offer" | "working" | "failed" | "tree" | "full",
     "cls": base class or "", "elapsed": s | None, "budget": s,
     "character": str | None}

After a login that may be another character (the snapshot's
character_doubt) the build line hides both the plan and the button until a
level-up, a death or a pin names the character, and a click is refused.
"tree" and "full" say what is missing; "elapsed" moves in 5 s steps and is
None while the calc is off. The words are in server/al/text/buildsource.py.
A refused click is a 400 {"error", "reason"} like POST /api/build-source.
Behind the handler's Host / Origin / token guard, body capped at its
MAX_BODY (4096). Nothing is sent to the game or anywhere else.
"""

import logging
import threading
import time

from ..text import buildsource as words
from ..theorycraft import buildlive, genstore
from . import buildsource as source_plug
from . import genbuilds
from . import kindler as kindler_plug

ORDER = 117  # after plug/buildsource.py (115), before plug/progression.py (120)
STEP_S = 5
INPUTS_EVERY_S = 10.0  # the resolved template table costs a few ms
QUICK_S = 1.0  # a run with the calc off ends within the click

log = logging.getLogger("al.starter")


class Starter:
    def __init__(self, core, clock=time.monotonic):
        self.core = core
        self.clock = clock
        self._lock = threading.RLock()
        self._run = None      # {"name", "tab", "at", "calc", "choice"} of the click in flight
        self._failed = None   # the character whose last click made no plan
        self._inputs = None   # (templates, has a tree)
        self._inputs_at = None
        self._last = None

    # -- inputs
    @property
    def picker(self):
        return self.core.build_source

    def _sources(self):
        now = time.monotonic()
        if self._inputs_at is None or now - self._inputs_at >= INPUTS_EVERY_S:
            got = self.picker._inputs()
            self._inputs = None if got is None else (
                got["view"]["templates"], got.get("tree") is not None)
            self._inputs_at = now
        return self._inputs or ((), False)

    def _own_tab(self, name, cls, tabs):
        """An empty tab of this class an earlier click made for this
        character, or None."""
        return next((t["id"] for t in tabs if not t.get("result")
                     and t.get("class") == cls and self.picker.store.maker(t["id"]) == name), None)

    # -- the view
    def view(self):
        name = self.picker.character()
        log_class = getattr(getattr(self.core, "state", None), "char_class", None)
        cls = buildlive._base_class(log_class) or ""
        out = {"state": "", "cls": cls, "elapsed": None,
               "budget": int(self.core.kindler.budget_s), "character": name}
        if name is None or not cls:
            return out
        if self._run is not None and self._run["name"] == name:
            out["state"] = "working"
            if self._run["calc"]:
                gone = max(0, int(self.clock() - self._run["at"]))
                out["elapsed"] = gone // STEP_S * STEP_S
            return out
        src = self.picker.view()
        if (self.core.builds.build is not None or src["pasted"] or src["offer"]
                or src["waiting"]):
            # a choice that gives no build (its tab closed or replaced) is
            # no plan in use: the button stays
            return out
        templates, tree = self._sources()
        if not any(buildlive.class_fits(log_class, t["class"], t.get("ascendancy"))
                   for t in templates):
            return out
        tabs = self.core.gen_builds.view()
        if not tree:
            out["state"] = "tree"
        elif tabs["full"] and self._own_tab(name, cls, tabs["tabs"]) is None:
            out["state"] = "full"
        else:
            out["state"] = "failed" if self._failed == name else "offer"
        return out

    def _publish(self):
        view = self.view()
        if view != self._last:
            self._last = view
            self.core.state.publish("starter_plan", view)
        return view

    # -- the tick
    def tick(self):
        with self._lock:
            if self._run is not None and self.core.kindler.running() != self._run["tab"]:
                self._finish()
            return self._publish()

    def _finish(self):
        """The run ended: put its plan in use for the character that
        clicked, unless that character has a build by now."""
        run, self._run = self._run, None
        name = run["name"]
        if run.get("cancelled"):
            return
        tab = next((t for t in self.core.gen_builds.view()["tabs"]
                    if t["id"] == run["tab"]), None)
        if tab is None:
            return  # the player closed the tab
        if not tab.get("result"):
            self._failed = name
            return
        self._failed = None
        choice = self.picker.store.get(name)
        if (choice is not None and choice != run["choice"]) or (  # picked meanwhile
                name == self.picker.character() and self.picker.view()["pasted"]):
            return
        try:
            self.picker.choose("kindler", run["tab"], name=name)
        except source_plug.Refused:
            self._failed = name

    def cancel(self, name):
        """A build pasted for `name` wins over the plan being made (the run
        ends by itself; its tab stays on Build). No lock: the build store may
        hold its own one here, and the click takes them the other way."""
        run = self._run
        if run is not None and run["name"] == name:
            run["cancelled"] = True

    # -- the click
    def start(self):
        """One click. Raises buildsource.Refused when nothing was started."""
        with self._lock:
            if self.picker.doubt():
                raise source_plug.Refused("doubt")
            name = self.picker.character()
            if name is None:
                raise source_plug.Refused("no_character")
            if self.core.kindler.running() is not None or self._run is not None:
                raise source_plug.Refused("busy")
            self.picker.tick(force=True)
            view = self.view()
            if view["state"] not in ("offer", "failed"):
                raise source_plug.Refused("not_offered")
            tab = self._own_tab(name, view["cls"], self.core.gen_builds.view()["tabs"])
            if tab is None:
                tab = self._new_tab(view["cls"])
            self.picker.note_made(tab, name)
            choice = self.picker.store.get(name)
            calc = self._calc_on()
            state, _doc = self.core.kindler.generate(tab)
            if state == "running":
                raise source_plug.Refused("busy")
            self._run = {"name": name, "tab": tab, "at": self.clock(), "calc": calc,
                         "choice": choice}
            if state == "started" and not calc:
                self.core.kindler.join(QUICK_S)
            if state == "done" or not calc:
                self.tick()
            return self._publish()

    def _calc_on(self):
        try:
            return kindler_plug._calc(self.core) is not None
        except Exception:  # noqa: BLE001 - a broken provider reads as off
            return False

    def _new_tab(self, cls):
        store = self.core.gen_builds
        tab, saved = genbuilds._op(self.core, lambda: store.add(
            words.STARTER_LABEL.format(cls=cls), cls))
        return tab if saved else store.view()["shown"]  # kept in memory, retried


def attach(core):
    """One starter per core (the build source plug is made here when it
    did not run first)."""
    if getattr(core, "build_source", None) is None:
        source_plug.attach(core)
    core.starter = Starter(core)
    core.add_tick("tick_starter_plan", core.starter.tick)


def post_starter(req, query, extra):
    body = req._read_json()
    if body is None:
        return None
    if body:
        return req._json(400, source_plug.refusal("bad"), extra)
    core = req.server.core
    if getattr(core, "starter", None) is None:  # attach did not run
        attach(core)
    try:
        view = core.starter.start()
    except source_plug.Refused as exc:
        return req._json(400, source_plug.refusal(exc.reason), extra)
    except (genstore.GenError, ValueError):  # never the store's own text
        return req._json(400, source_plug.refusal("bad"), extra)
    return req._json(200, view, extra)


ROUTES = {
    ("POST", "/api/starter-plan"): post_starter,
}
