"""TREE-PATH-TO-NODE (decision 0114 part A): the fewest-node route to a
node the player clicked.

A fact of the graph, not advice: breadth first over the cached GGG tree
export's links (decision 0034: ids, out / in links, read both ways), from
every node already in the plan at once, or from the class start when
nothing is planned. Among routes of equal length the one kept takes, from
the target back toward the plan, the lowest node id at each step. No
node values, no Path of Building call, no goal picked by AshLight: the player named the
target. The result is a frozenset of the nodes to add (no order,
decision 0097). Ascendancy nodes and the other classes' starts are never
crossed. A route past the point cap is kept whole; over_cap() names the
count past it, nothing is trimmed.

This module is the reference; web/panels/tree.js route() is the page's
copy (the plan copy is page state only, decision 0114 amendment), held to
it by tests/test_tree_path.py.
"""
from collections import deque


def graph(tree, start=None):
    """{node id: sorted tuple of neighbour ids} over the main tree: links
    read both ways; ascendancy and mastery nodes and every class or ascendancy start
    other than `start` left out."""
    nodes = getattr(tree, "nodes", None) or {}

    def ok(nid):
        n = nodes.get(nid)
        if n is None or getattr(n, "ascendancy", None) or getattr(n, "mastery", False):
            return False
        if getattr(n, "class_start", False) or getattr(n, "asc_start", False):
            return nid == start
        return True

    adj = {nid: set() for nid in nodes if ok(nid)}
    for nid in adj:
        for oid in getattr(nodes[nid], "links", ()) or ():
            if oid != nid and oid in adj:
                adj[nid].add(oid)
                adj[oid].add(nid)
    return {nid: tuple(sorted(v)) for nid, v in adj.items()}


def route(adj, have, target, start=None):
    """The nodes to add so `target` joins the plan, as a frozenset:
    empty when it is already planned, None when no route exists. `have`
    is the planned set; with none, the route starts at `start` (which is
    never part of the result)."""
    if target not in adj:
        return None
    sources = sorted(n for n in (have or ()) if n in adj)
    if not sources:
        if start is None or start not in adj:
            return None
        sources = [start]
    if target in sources:
        return frozenset() if target != start else None
    dist = {n: 0 for n in sources}
    queue = deque(sources)
    while queue and target not in dist:
        cur = queue.popleft()
        for oid in adj[cur]:
            if oid not in dist:
                dist[oid] = dist[cur] + 1
                queue.append(oid)
    if target not in dist:
        return None
    out, cur = {target}, target
    while dist[cur] > 1:
        cur = min(o for o in adj[cur] if dist.get(o) == dist[cur] - 1)
        out.add(cur)
    return frozenset(out)


def over_cap(have, added, cap):
    """How many planned passives sit past the point cap (0 within it or
    with no cap known)."""
    if cap is None:
        return 0
    return max(0, have + added - cap)
