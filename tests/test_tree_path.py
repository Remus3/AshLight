"""TREE-PATH-TO-NODE (decision 0114 part A): a click on a far node fills
the fewest-node route from the planned set (or the class start) by BFS
over the tree export's links, ties by the lowest node id at each step; no
scoring, no PoB call, an unordered set, the count over the point cap
named and never trimmed. server/al/theorycraft/treepath.py is the
reference; web/panels/tree.js route() mirrors it for the page."""
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from server.al.theorycraft import treepath

ROOT = Path(__file__).resolve().parents[1]


def _node(nid, links, cls=False, asc=None, x=0.0, y=0.0):
    return SimpleNamespace(id=nid, links=tuple(links), class_start=cls, asc_start=False,
                           ascendancy=asc, mastery=False, x=x, y=y)


#   1(start) - 10 - 20 - 30 - 40
#              |              |
#              11 - 21 ------ 31          (a second, equal route via 11)
#   2(other start) - 50 - 40               (a shortcut through another start)
#   60 (ascendancy, linked to 30)
def _tree():
    raw = {
        1: [10], 10: [20, 11], 20: [30], 30: [40, 60], 40: [31], 11: [21], 21: [31],
        31: [], 2: [50], 50: [40], 60: [], 99: [],
    }
    nodes = {}
    for nid, links in raw.items():
        nodes[nid] = _node(nid, links, cls=nid in (1, 2), asc="Asc" if nid == 60 else None)
    return SimpleNamespace(nodes=nodes)


def test_graph_is_undirected_and_drops_other_starts_and_ascendancy():
    adj = treepath.graph(_tree(), start=1)
    assert 20 in adj[30] and 30 in adj[20]  # out-only links read both ways
    assert 2 not in adj and 60 not in adj  # another class start, an ascendancy node
    assert adj[50] == (40,)  # its link to the other start is gone
    assert adj[1] == (10,)
    assert all(list(v) == sorted(v) for v in adj.values())


def test_shortest_length_from_the_planned_set():
    adj = treepath.graph(_tree(), start=1)
    got = treepath.route(adj, {1, 10}, 40)
    assert len(got) == 3  # 20, 30, 40 or 11, 21, 31 ... both reach 40 in 3
    assert 40 in got
    # a node next to the plan is just that node
    assert treepath.route(adj, {1, 10}, 20) == frozenset({20})
    # a node already planned adds nothing
    assert treepath.route(adj, {1, 10, 20}, 20) == frozenset()
    # the nearest planned node wins: from 31 the target 40 is one step
    assert treepath.route(adj, {1, 10, 11, 21, 31}, 40) == frozenset({40})


def test_ties_break_by_the_lowest_node_id_at_each_step():
    adj = treepath.graph(_tree(), start=1)
    # 10 -> 40: 20, 30, 40 and 11, 21, 31, 40 differ in length (3 vs 4)
    # so take an equal pair: 10 -> 31 is 11, 21, 31 (3) or 20, 30, 40, 31 (4);
    # build a true tie instead: target 40 from {11, 20}
    got = treepath.route(adj, {11, 20}, 40)
    # 20 - 30 - 40 (adds 30, 40) and 11 - 21 - 31 - 40 (adds 21, 31, 40): shorter wins
    assert got == frozenset({30, 40})
    # a real tie: two predecessors of the target at equal depth
    tie = {1: (3, 4), 3: (1, 9), 4: (1, 8), 8: (4, 7), 9: (3, 7), 7: (8, 9)}
    got = treepath.route(tie, {1}, 7)
    # 1-3-9-7 and 1-4-8-7: from 7 the lower predecessor is 8, then 4
    assert got == frozenset({4, 8, 7})
    # same shape with the ids swapped picks the other side
    tie2 = {1: (3, 4), 3: (1, 8), 4: (1, 9), 8: (3, 7), 9: (4, 7), 7: (8, 9)}
    assert treepath.route(tie2, {1}, 7) == frozenset({3, 8, 7})


def test_class_start_fallback_with_nothing_planned():
    adj = treepath.graph(_tree(), start=1)
    got = treepath.route(adj, set(), 30, start=1)
    assert got == frozenset({10, 20, 30})  # the start itself is no passive
    assert 1 not in got
    # nothing planned and no start: no route
    assert treepath.route(adj, set(), 30) is None


def test_no_route_through_another_class_start_or_to_a_cut_node():
    adj = treepath.graph(_tree(), start=1)
    assert treepath.route(adj, {1}, 50) == frozenset({10, 20, 30, 40, 50})
    assert treepath.route(adj, {1}, 99) is None
    assert treepath.route(adj, {1}, 2) is None


def test_the_route_is_an_unordered_set():
    adj = treepath.graph(_tree(), start=1)
    got = treepath.route(adj, {1}, 40)
    assert isinstance(got, frozenset)
    assert not hasattr(got, "index")  # no order is claimed


def test_over_cap_names_the_count_and_never_trims():
    adj = treepath.graph(_tree(), start=1)
    got = treepath.route(adj, {1}, 50)
    assert len(got) == 5  # drawn whole, nothing trimmed
    assert treepath.over_cap(have=3, added=len(got), cap=6) == 2
    assert treepath.over_cap(have=1, added=2, cap=6) == 0
    assert treepath.over_cap(have=1, added=2, cap=None) == 0


def test_no_scoring_and_no_pob_in_the_module():
    text = (ROOT / "server" / "al" / "theorycraft" / "treepath.py").read_text(encoding="ascii")
    for word in ("bridge", "pob", "weight", "score", "import json"):
        assert word not in text.lower().replace("no pob", "").replace("no scoring", "") \
            .replace("no weights", ""), word


_JS = r"""
const T = require("./web/panels/tree.js");
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const cases = JSON.parse(data), out = [];
  cases.forEach((c) => {
    const r = T.route(c.view, c.over, c.i);
    out.push(r === null ? null : r.map((k) => c.view.n[k][0]).sort((a, b) => a - b));
  });
  process.stdout.write(JSON.stringify(out));
});
"""


def _view(adj, states, start=None, hidden=()):
    ids = sorted(adj)
    index = {n: k for k, n in enumerate(ids)}
    rows = [[n, 0, 0, "c" if n == start else "s", states.get(n, "o")] for n in ids]
    edges, xs, seen = [], [], set()
    for n in ids:
        for o in adj[n]:
            pair = (min(n, o), max(n, o))
            if pair in seen or o not in index:
                continue
            seen.add(pair)
            (xs if pair in hidden else edges).append([index[pair[0]], index[pair[1]]] +
                                                     ([] if pair in hidden else ["o"]))
    view = {"box": [0, 0, 1, 1], "n": rows, "e": edges, "x": xs}
    if start is not None:
        view["start"] = start
    return view, index


def test_the_page_route_matches_the_reference():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    adj = treepath.graph(_tree(), start=1)
    tie = {1: (3, 4), 3: (1, 9), 4: (1, 8), 8: (4, 7), 9: (3, 7), 7: (8, 9)}
    cases, want = [], []
    for graph, have, target, start, hidden in (
            (adj, {1, 10}, 40, 1, ()), (adj, set(), 30, 1, ()), (adj, {1}, 50, 1, ((40, 50),)),
            (adj, {1}, 99, 1, ()), (tie, {1}, 7, 1, ()), (tie, {3, 4}, 7, 1, ())):
        states = {n: "h" for n in have if n != start}
        view, index = _view(graph, states, start, hidden)
        cases.append({"view": view, "over": {}, "i": index[target]})
        ref = treepath.route(graph, have - {start} or set(), target,
                             start=start if not (have - {start}) else None)
        want.append(None if ref is None else sorted(ref))
    proc = subprocess.run([node, "-e", _JS], input=json.dumps(cases), cwd=str(ROOT),
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert json.loads(proc.stdout) == want


def test_the_full_view_carries_the_start_the_cap_and_the_hidden_links():
    from server.al.theorycraft import progression
    from tests import progression_fixtures as pf
    t = pf.tree(rings=12)
    m = progression.build_model(build=pf.build(t, 30), tree=t, level=30)
    v = progression.full_view(t, m)
    assert v["start"] == pf.START_ID and v["n"][[r[0] for r in v["n"]].index(v["start"])][3] == "c"
    assert v["cap"] == 29
    assert isinstance(v["x"], list)
    # with no build there is no start to fall back on in the model
    assert progression.full_view(t, {"tree": None}) is None


def test_the_page_route_over_a_real_full_view_matches_the_reference():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    from server.al.theorycraft import progression
    from tests import progression_fixtures as pf
    t = pf.tree(rings=12)
    m = progression.build_model(build=pf.build(t, 30), tree=t, level=30)
    v = progression.full_view(t, m)
    ids = [r[0] for r in v["n"]]
    have = {r[0] for r in v["n"] if r[4] != "o" and r[3] not in ("c", "a")}
    adj = treepath.graph(t, start=v["start"])
    targets = [ids[k] for k in range(0, len(ids), max(1, len(ids) // 40))
               if v["n"][k][3] not in ("c", "a")]
    cases, want = [], []
    for target in targets:
        cases.append({"view": v, "over": {}, "i": ids.index(target)})
        ref = treepath.route(adj, have, target)
        want.append(None if ref is None else sorted(ref))
    # and the class-start fallback on the same tree with the plan emptied
    empty = dict(v, n=[r[:4] + ["o"] for r in v["n"]])
    for target in targets[:10]:
        cases.append({"view": empty, "over": {}, "i": ids.index(target)})
        ref = treepath.route(adj, set(), target, start=v["start"])
        want.append(None if ref is None else sorted(ref))
    assert any(w and len(w) > 2 for w in want)  # real multi-node routes are checked
    proc = subprocess.run([node, "-e", _JS], input=json.dumps(cases), cwd=str(ROOT),
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert json.loads(proc.stdout) == want


def test_the_page_click_fills_the_route_and_counts_over_the_cap():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    adj = treepath.graph(_tree(), start=1)
    view, index = _view(adj, {10: "h"}, 1)
    view["cap"] = 2
    js = r"""
const T = require("./web/panels/tree.js");
const v = JSON.parse(process.argv[1]), i = Number(process.argv[2]);
const o = T.toggle(v, {}, i), c = T.planCounts(v, o);
const back = T.toggle(v, o, i);
process.stdout.write(JSON.stringify({ over: o, counts: c, back: back }));
"""
    proc = subprocess.run([node, "-e", js, json.dumps(view), str(index[40])], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr[-2000:]
    got = json.loads(proc.stdout)
    assert got["over"] == {"20": "h", "30": "h", "40": "h"}
    assert got["counts"] == {"added": 3, "removed": 0, "over": 2}  # 4 planned, cap 2
    # a second click on the target takes the target out only
    assert got["back"] == {"20": "h", "30": "h"}
