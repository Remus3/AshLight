"""Shared fakes for the build-source tests (decision 0096): fixed Kindler
inputs over the invented fixtures of tests/kindler_fixtures.py, a calc that
counts its calls, and one POST to /api/build-source without a server."""

import kindler_fixtures as fx
from server.al.plug import buildsource as plug
from server.al.theorycraft import archetypes, treedata

PIN = "a" * 40


def kindler_inputs():
    doc = fx.tree_doc()
    table = archetypes.validate(fx.table_doc(fx.template()))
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
