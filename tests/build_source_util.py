"""Shared fakes for the build-source tests (decision 0096): fixed Kindler
inputs over the invented fixtures of tests/kindler_fixtures.py, a calc that
counts its calls, a small core over real stores, and one POST to /api/build-source without a server."""

import kindler_fixtures as fx
from server.al import state as state_mod
from server.al.plug import buildsource as plug
from server.al.plug import progression as prog_plug
from server.al.theorycraft import archetypes, codec, treedata
from server.al.theorycraft import store as build_store

PIN = "a" * 40
NAME = "Hero"


def kindler_inputs(template=None):
    doc = fx.tree_doc()
    table = archetypes.validate(fx.table_doc(template or fx.template()))
    return {"view": archetypes.resolve(table, tree=archetypes.tree_graph(doc)),
            "table_sha": "t" * 64, "tree": treedata.parse(doc),
            "tree_version": "v" * 64, "pin": PIN}


class FixedSources:
    def __init__(self, inputs):
        self._inputs = inputs

    def inputs(self):
        return self._inputs

    def gems(self):
        return None


class CountCalc:
    def __init__(self):
        self.calls = 0

    def __call__(self, build, swaps):
        self.calls += 1
        return {"dps": 100.0, "ehp": 1000.0}


class FakeReq:
    def __init__(self, core, body):
        self.server = type("S", (), {"core": core})()
        self._body = body
        self.sent = None

    def _read_json(self):
        return self._body

    def _json(self, code, obj, extra=None):
        self.sent = (code, obj)
        return code


def post_source(core, body):
    req = FakeReq(core, body)
    plug.post_build_source(req, {}, None)
    return req.sent


PASTED_XML = ('<PathOfBuilding2><Build level="90" className="Witch" '
              'ascendClassName="Infernalist" mainSocketGroup="1"/>'
              '<Tree activeSpec="1"><Spec title="End" nodes="1,2,3"/></Tree>'
              '<Skills/><Items/></PathOfBuilding2>')


class SourceCore:
    def __init__(self, runtime, calc):
        self.runtime = runtime
        self.state = state_mod.SessionState()
        self.state.character = NAME
        self.state.level = 3
        self.builds = build_store.BuildStore(build_store.default_path(runtime),
                                             per_character=True)
        self.builds.character_of = lambda: self.state.character
        self.tc_calc = calc
        self.ticks = []

    def add_tick(self, name, fn=None):
        self.ticks.append((name, fn))


def source_core(tmp_path, calc=None, generate=True, paste=True):
    """A core with the plugs attached; a pasted build for NAME and one
    generated Kindler tab, unless told otherwise."""
    core = SourceCore(tmp_path, calc or CountCalc())
    plug.attach(core)
    core.kindler.sources = FixedSources(kindler_inputs())
    core.kindler_plan.sources = core.kindler.sources
    prog_plug.attach(core)
    core.builds.sync()
    if paste:
        core.builds.load_code(codec.encode(PASTED_XML))
    tab = core.gen_builds.add(cls="Warrior")
    if generate:
        core.kindler.generate(tab, wait=True)
    return core, tab
