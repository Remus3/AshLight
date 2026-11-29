"""TC-ROT-LIVE (decision 0100 item 2): one rotation read on the live bridge.

The reference build (sidecar Cache tc_bridge, decision 0027) is read once
by theorycraft/rotread.py through the real calcwire load_read over the
session's warm bridge, under the worst situation a read meets: a boss
(every main group read twice), the situation resists and every exposure
option PoB flag-gates in the pinned ConfigOptions.lua. The read must end
"final" inside the cap (rotread.MAX_LOADS loads, rotread.TIME_S seconds)
and its wall time and load count are printed for the decision 0100
amendment. Opt-in like the R7 live budget shapes: AL_ROT_LIVE=1, plus the
calc component and the reference; skips otherwise.
"""

import os
import time

import pytest

from tc_live_util import CALC_MARKS, LIVE_REF, reference

from server.al.theorycraft import calcwire, pobconfig, rotread

LIVE_ROT = os.environ.get("AL_ROT_LIVE") == "1"

# no timing mark: the file runs only on AL_ROT_LIVE=1, by hand on an idle
# host, never in the gated suite (decision 0100 amendment 2026-11-29)
pytestmark = [pytest.mark.slow, LIVE_REF, *CALC_MARKS,
              pytest.mark.skipif(not LIVE_ROT,
                                 reason="the live rotation read is opt-in (AL_ROT_LIVE=1)")]

SITUATION = {"boss": "Boss", "resists": {"Fire": 30, "Cold": 30, "Lightning": 30}}


def _warm(b, xml):
    """Load the build once so the read pays no first-load cost of its own
    (the core's calc is warm by the time a read starts after a build load)."""
    b.load_build(xml)


def test_rotation_read_inside_cap(warm_bridge):
    _ref, xml = reference()
    _warm(warm_bridge, xml)
    calc = calcwire.make_calc(lambda: warm_bridge)
    gated = tuple(pobconfig.ExposureGates().elements())
    t0 = time.perf_counter()
    doc = rotread.read(calc.load_read, xml, SITUATION, gated=gated)
    wall = time.perf_counter() - t0
    print("\nTC-ROT-LIVE measured:", {
        "wall_s": round(wall, 3), "loads": doc["loads"], "state": doc["state"],
        "why": doc["why"], "skills": len(doc["skills"]), "setup": len(doc["setup"]),
        "exposure": doc["exposure"],
        "per_load_s": round(wall / doc["loads"], 3) if doc["loads"] else None})
    assert doc["state"] == rotread.FINAL, doc
    assert 0 < doc["loads"] <= rotread.MAX_LOADS, doc
    assert wall < rotread.TIME_S, wall
    assert doc["skills"], doc
    assert any("TotalDPS" in r["packs"] for r in doc["skills"]), doc
    for r in doc["skills"]:  # boss loads only for damage groups (amendment 2026-11-29)
        assert (r["boss"] is not None) == (r["packs"].get("TotalDPS", 0) > 0), r


def test_reader_caches_live_final(warm_bridge):
    """The daemon Reader caches the live final read, and a repeat want()
    answers from the cache with no load."""
    _ref, xml = reference()
    calc = calcwire.make_calc(lambda: warm_bridge)
    loads = []
    real = calc.load_read

    def counted(copy, keys):
        loads.append(1)
        return real(copy, keys)

    calc.load_read = counted
    r = rotread.Reader(lambda: calc, gates=lambda: pobconfig.ExposureGates().elements(),
                       pin=lambda: "live")
    got = r.want(xml, SITUATION, wait=True)
    assert got["state"] == rotread.FINAL, got
    first = len(loads)
    assert 0 < first <= rotread.MAX_LOADS
    again = r.want(xml, SITUATION)
    assert again["state"] == rotread.FINAL and len(loads) == first
