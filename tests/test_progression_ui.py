"""PROGRESSION-VIEW (decision 0092): web/panels/tree.js and
web/panels/progression.js under node, plus their static rules.

The renderer draws every node of a state into one path (decision 0002
element budget), frames the Play mini-tree on the due nodes, maps the
export box into the measured pixel area and finds the node under the
pointer; region I swaps between the item card and the progression with
no click (decide()). The static rules: text through textContent only, no
timer, no storage, no motion, no GGG image, colours only from the tokens.
Skips the node part without node.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import progression_fixtures as pf  # noqa: E402
from server.al.theorycraft import progression  # noqa: E402

TREE = ROOT / "web" / "panels" / "tree.js"
VIEW = ROOT / "web" / "panels" / "progression.js"
CSS = ROOT / "web" / "panels" / "progression.css"


def _node():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    return node


def run(script, data):
    r = subprocess.run([_node(), "-e", script], input=json.dumps(data), capture_output=True,
                       text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


@pytest.fixture(scope="module")
def model():
    t = pf.tree()
    return progression.build_model(tree=t, level=29, area_id="G1_4", zone="Demo Woods",
                                   guide=pf.GUIDE, kindler={"plan": pf.plan(t), "stage": 2,
                                                            "label": "Demo"})


TREE_JS = r"""
const T = require("./web/panels/tree.js");
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const m = JSON.parse(data);
  const v = m.tree;
  const full = T.frame(v, "full"), mini = T.frame(v, "mini");
  const p = T.paths(v, full, 500, 400, m["new"]);
  const count = (d) => (d.match(/M/g) || []).length;
  const byState = {};
  // an Attribute node ("t") is two subpaths, the dot and its hole, while
  // the hole stays open at its drawn size (T.holed)
  const k0 = T.mapper(full, 500, 400).k;
  v.n.forEach((r) => {
    const two = T.holed(r[3], r[4], T.radius(r[3], k0));
    byState[r[4]] = (byState[r[4]] || 0) + (two ? 2 : 1);
  });
  const map = T.mapper(full, 500, 400);
  const due = v.n.findIndex((r) => r[4] === "d");
  const at = map(v.n[due][1], v.n[due][2]);
  process.stdout.write(JSON.stringify({
    full: full, mini: mini, box: v.box,
    nodes: { o: count(p.nodes.o), l: count(p.nodes.l), h: count(p.nodes.h), d: count(p.nodes.d) },
    byState: byState, fresh: count(p.fresh), rings: count(p.rings),
    edges: Object.keys(p.edges).reduce((a, k) => a + count(p.edges[k]), 0),
    arcs: Object.keys(p.edges).reduce((a, k) => a + (p.edges[k].match(/A/g) || []).length, 0),
    context: count(p.context), miniContext: T.paths(v, mini, 500, 400, [], true).context,
    hit: T.hit(v, full, 500, 400, at[0] + 1, at[1]), due: due,
    miss: T.hit(v, full, 500, 400, -50, -50),
    label: T.label(v, due), empty: T.paths(null, null, 1, 1).nodes.h,
    small: T.radius("s", 0.001), big: T.radius("k", 10), miniSmall: T.radius("s", 0.05, true),
    through: T.crosses([-50, 10], [600, 20], 500, 400, 8)
  }));
});
"""


def test_the_renderer_draws_each_state_in_one_path(model):
    out = run(TREE_JS, model)
    assert out["full"] == model["tree"]["box"]
    # every sent node is drawn once, in the path of its state
    assert out["nodes"] == {k: out["byState"].get(k, 0) for k in "olhd"}
    assert out["fresh"] == len(model["new"])
    assert out["rings"] == sum(1 for r in model["tree"]["n"] if r[3] in "ca")
    assert out["edges"] == len(model["tree"]["e"])
    # TREE-INGAME-LOOK: every edge row with an arc centre is an arc; the
    # hub circle is context in the full view only
    assert out["arcs"] == sum(1 for e in model["tree"]["e"] if len(e) == 5) > 0
    assert out["context"] == 1 and out["miniContext"] == ""
    # the mini frame sits on the due nodes: a smaller box than the whole
    assert out["mini"][2] * out["mini"][3] < out["full"][2] * out["full"][3]
    assert out["hit"] == out["due"] and out["miss"] == -1
    assert "(take next)" in out["label"]
    assert out["empty"] == ""
    assert out["small"] == 2 and out["big"] == 12 and out["miniSmall"] == 4
    assert out["through"] is True


LOOK_JS = r"""
const T = require("./web/panels/tree.js");
const svgs = [];
function fakeDoc() {
  return { createElementNS: (ns, name) => {
    const n = { name: name, attrs: {}, kids: [],
                setAttribute(k, v) { this.attrs[k] = String(v); },
                getAttribute(k) { return this.attrs[k] === undefined ? null : this.attrs[k]; },
                appendChild(c) { this.kids.push(c); return c; } };
    return n;
  } };
}
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const m = JSON.parse(data);
  const doc = fakeDoc();
  const svg = doc.createElementNS(T.NS, "svg");
  T.render(doc, svg, m.tree, { width: 600, height: 400, fresh: m["new"] });
  const asvg = doc.createElementNS(T.NS, "svg");
  T.render(doc, asvg, m.asc, { width: 200, height: 200 });
  const dim = svg.kids.find((k) => k.attrs["class"] === "tv-edge tv-edge-o");
  // a quarter arc of radius 100 around (0, 0), both ways round
  const cw = T.link([100, 0], [0, 100], [0, 0]);
  const ccw = T.link([0, 100], [100, 0], [0, 0]);
  const off = T.link([100, 0], [0, 100], [0, 40]);
  const hole = T.paths({ box: [0, 0, 100, 100], n: [[1, 50, 50, "t", "h"]], e: [] },
                       [0, 0, 100, 100], 100, 100, [1]);
  process.stdout.write(JSON.stringify({
    kids: svg.kids.length, akids: asvg.kids.length,
    dimArcs: (dim.attrs.d.match(/a/g) || []).length,
    ascDim: asvg.kids.find((k) => k.attrs["class"] === "tv-edge tv-edge-o").attrs.d,
    cw: cw.d, cwMid: cw.mid, ccw: ccw.d, off: off.d,
    hole: hole.nodes.h, holeFresh: hole.fresh,
    word: T.label({ n: [[1, 0, 0, "t", "o"]] }, 0),
    holes: ["o", "l", "h", "d"].map((st) => [T.holed("t", st, 2.5), T.holed("t", st, 6),
                                             T.holed("t", st, 4.5, true), T.holed("s", st, 6)]),
    badCtx: T.context([1, 2], T.mapper([0, 0, 10, 10], 10, 10), 10, 10) +
      T.context([1, 2, -5], T.mapper([0, 0, 10, 10], 10, 10), 10, 10)
  }));
});
"""


def test_the_in_game_look_stays_within_ten_paths(model):
    """TREE-INGAME-LOOK (decision 0092 amendment 2026-11-29): links along
    the export's orbit arcs, Attribute nodes with a hole (shape, not
    colour: design 0001 C4), the class hub and the ascendancy frame drawn
    in the dim link path, and still 10 paths a tree (decision 0002)."""
    out = run(LOOK_JS, model)
    assert out["kids"] == 10 and out["akids"] == 10
    # the hub circle (two half arcs) rides in the dim link path
    assert out["dimArcs"] >= 2
    assert out["ascDim"].count("a") >= 2  # the ascendancy's round frame
    # the shorter arc, bending the way round the centre says
    assert out["cw"] == "M100 0A100 100 0 0 1 0 100"
    assert out["ccw"] == "M0 100A100 100 0 0 0 100 0"
    assert abs(out["cwMid"][0] - 70.7) < 0.1 and abs(out["cwMid"][1] - 70.7) < 0.1
    # ends not on one circle around the centre: a straight line
    assert out["off"] == "M100 0L0 100"
    # the hole is a second circle in the same subpath set; the new ring is one
    assert out["hole"].count("M") == 2 and out["holeFresh"].count("M") == 1
    assert out["word"] == "Attribute (not in the plan)"
    # design review TV1: the hole is drawn only while it stays open inside
    # the state's stroke (full floor 2.5 px: only the strokeless dim dot;
    # full cap 6 px and mini floor 4.5 px: every state, the 3 px mini due
    # ring just at the 0.75 px open floor; never on a small passive)
    assert out["holes"] == [[True, True, True, False], [False, True, True, False],
                            [False, True, True, False], [False, True, True, False]]
    assert out["badCtx"] == ""
    css = CSS.read_text(encoding="ascii")
    assert re.search(r"\.tv-node \{[^}]*fill-rule: evenodd", css)


DECIDE_JS = r"""
const P = require("./web/panels/progression.js");
const doc = { getElementById: () => null };
const sum = (level, line) => ({ key: "k" + level, level: level, source_line: line || "a",
                                tree: true, next: [] });
const out = [];
function push(s, ev, now) {
  P.step(doc, { progression: s, eval: ev ? { id: ev } : null, now: now });
  const st = P.state();
  out.push(st.mode + (st.pending ? "*" : ""));
}
push(sum(10), "", 0);          // first paint: the item card (PG-12)
push(sum(11), "", 10);         // a level-up: progress by itself
push(sum(11), "7", 100);       // a new item check: item
push(sum(12), "7", 105);       // a level-up 5 s after the check: held (PG-1)
push(sum(12), "7", 115);       // still under 20 s: held
push(sum(12), "7", 121);       // the first push after the hold: progress
push(sum(12), "8", 130);       // another check: item
P.state().resync = true;       // the page was hidden meanwhile
push(sum(13), "8", 200);       // what moved while hidden is no news
push(sum(null), "8", 210);     // a core restart: level unknown
push(sum(13), "8", 230);       // null to a level: no move
push(sum(14), "8", 240);       // a real level-up: progress
push(sum(14, "b"), "8", 250);  // stays
push(null, "8", 260);          // nothing to show: item
process.stdout.write(JSON.stringify({ out: out }));
"""


def test_region_i_swaps_by_itself():
    got = run(DECIDE_JS, {})
    assert got["out"] == ["item", "progress", "item", "item*", "item*", "progress", "item",
                          "item", "item", "item", "progress", "progress", "item"]


FAILS_JS = r"""
const P = require("./web/panels/progression.js");
let calls = 0;
const doc = { hidden: false, getElementById: () => null };
const ctx = { api: () => { calls += 1; return Promise.reject(new Error("x")); },
              getSnap: () => null };
P.reset(); P.wire({ getElementById: () => null }, ctx);
const s1 = { progression: { key: "a", level: 1, tree: true, next: [] } };
const tick = (s) => new Promise((r) => { P.paint(doc, Object.assign({}, s)); setImmediate(r); });
(async () => {
  for (let i = 0; i < 5; i++) { await tick(s1); }
  const first = calls;
  await tick({ progression: { key: "b", level: 2, tree: true, next: [] } });
  process.stdout.write(JSON.stringify({ first: first, after: calls }));
})();
"""


def test_a_failing_read_stops_after_two_tries_per_key():
    got = run(FAILS_JS, {})
    assert got == {"first": 2, "after": 3}

def test_the_view_files_keep_the_page_rules():
    for path in (TREE, VIEW):
        src = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="ascii"), flags=re.S)
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "setInterval", "setTimeout",
                    "localStorage", "sessionStorage", "clipboard", "requestAnimationFrame",
                    ".png", ".jpg", "style.", "aria-live", "fetch("):
            assert bad not in src, (path.name, bad)
    css = CSS.read_text(encoding="ascii")
    for bad in ("animation", "transition", "@keyframes", "url("):
        assert bad not in css, bad
    # colours only from the tokens (design 0001 C3)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", css)
    # the page reads the model only through the token-gated route
    assert '"/api/progression"' in VIEW.read_text(encoding="ascii")


OFFER_JS = r"""
const P = require("./web/panels/progression.js");
// a small fake document: elements by id, attributes, children, clicks
function mk(tag) {
  const n = { tagName: tag, id: "", hidden: false, children: [], attrs: {}, on: {},
    textContent: "", className: "", parentNode: null,
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") { this.id = v; } },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
    appendChild(c) { c.parentNode = this; this.children.push(c); return c; },
    removeChild(c) { this.children.splice(this.children.indexOf(c), 1); return c; },
    insertBefore(c, ref) { c.parentNode = this; const i = ref ? this.children.indexOf(ref) : -1;
      if (i < 0) { this.children.push(c); } else { this.children.splice(i, 0, c); } return c; },
    get firstChild() { return this.children[0] || null; },
    get lastChild() { return this.children[this.children.length - 1]; },
    addEventListener(t, f) { this.on[t] = f; },
    focus() { doc.activeElement = this; },
    getBoundingClientRect() { return { width: 0, height: 0 }; } };
  return n;
}
function find(n, id) {
  if (n.id === id) { return n; }
  for (const c of n.children) { const f = find(c, id); if (f) { return f; } }
  return null;
}
const body = mk("body");
const region = body.appendChild(mk("section")); region.id = "play-i";
const head = body.appendChild(mk("h2")); head.id = "play-i-h";
const doc = { hidden: false, activeElement: null,
  createElement: mk, createElementNS: (ns, t) => mk(t),
  getElementById: (id) => find(body, id) };
let snap = null;
P.reset(); P.wire(doc, { api: () => new Promise(() => {}), getSnap: () => snap });
const out = {};
const push = (s) => { snap = s; P.paint(doc, s); };
// no progression: no offer
push({ now: 1 });
out.none = doc.getElementById("pg-offer") ? !doc.getElementById("pg-offer").hidden : false;
// a progression with a tree, nothing checked, no level-up yet: the item card
// shows and the offer is there
push({ now: 2, progression: { key: "a", level: 5, tree: true, next: [] } });
const offer = doc.getElementById("pg-offer");
out.mode1 = region.getAttribute("data-pg");
out.offer1 = !!offer && !offer.hidden;
out.flag1 = region.getAttribute("data-pg-offer");
out.first1 = region.children[0] === offer;
out.name1 = offer.getAttribute("aria-label");
// one click opens the view at once, with its way back, focus on it
offer.on.click();
out.mode2 = region.getAttribute("data-pg");
out.head2 = head.textContent;
out.offer2 = !offer.hidden;
out.back2 = !doc.getElementById("pg-mini-item").hidden;
out.focus2 = doc.activeElement && doc.activeElement.id;
// it stays on the next push of the same state
push({ now: 3, progression: { key: "a", level: 5, tree: true, next: [] } });
out.mode3 = region.getAttribute("data-pg");
// Item check gives the card back and the offer returns, focused
doc.getElementById("pg-mini-item").on.click();
out.mode4 = region.getAttribute("data-pg");
out.offer4 = !offer.hidden;
out.focus4 = doc.activeElement && doc.activeElement.id;
// a progression with nothing to draw offers nothing
push({ now: 4, progression: { key: "b", level: 5, tree: false, next: [] } });
out.offer5 = !offer.hidden;
process.stdout.write(JSON.stringify(out));
"""


def test_region_i_offers_the_view_before_any_level_up():
    """PROGRESSION-OFFER: the item card carries a 'Next up' button while the
    progression has something to draw, so Play shows the view exists without
    waiting for a level-up (operator report 2026-11-28)."""
    got = run(OFFER_JS, {})
    assert got == {"none": False, "mode1": "off", "offer1": True, "flag1": "on",
                   "first1": True, "name1": "Next up and passive tree",
                   "mode2": "on", "head2": "Next up", "offer2": False, "back2": True,
                   "focus2": "pg-mini-item", "mode3": "on", "mode4": "off", "offer4": True,
                   "focus4": "pg-offer", "offer5": False}


LEVELUP_JS = OFFER_JS.split("let snap = null;")[0].replace(
    "focus() {", "replaceChildren() { this.children = []; }, focus() {", 1) + r"""
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const cases = JSON.parse(data), out = [];
  const panel = body.appendChild(mk("section")); panel.id = "panel-build";
  cases.forEach(([prev, m]) => {
    let snap = null;
    P.reset(); P.wire(doc, { api: () => new Promise(() => {}), getSnap: () => snap });
    const push = (s) => { snap = s; P.paint(doc, s); };
    push({ now: 1, progression: prev });
    push({ now: 2, progression: m });      // the level-up
    P.setOpen(doc, true, false);
    const t = (id) => { const n = doc.getElementById(id); return n && !n.hidden ? n.textContent : ""; };
    out.push({ mode: region.getAttribute("data-pg"),
      steps: doc.getElementById("pg-mini-next").children.map((c) => c.textContent),
      cut: doc.getElementById("pg-mini-next").children.some((c) => /one-line/.test(c.className)),
      about: t("pg-mini-about"), label: t("pg-mini-label"), legend: t("pg-mini-legend"),
      cardAbout: t("pg-notables"), cardLabel: t("pg-tree-label"), cardLegend: t("pg-legend") });
  });
  process.stdout.write(JSON.stringify(out));
});
"""


def _one_tree_model(t, level):
    b = pf.model.parse(pf.build_xml(t, pf.path_from_start(t, 30)))
    return progression.build_model(build=b, tree=t, level=level)


def test_a_level_up_shows_what_the_point_is_for():
    """LEVELUP-POINT (decisions 0092, 0097 amended): on a level-up Play
    names the plan's passive, wrapped and never cut; a one-tree build shows
    its notables apart from the steps, with a legend that names no dashed
    or thin node; the picture has a label in both."""
    t = pf.tree()

    def kin(level):
        return progression.build_model(tree=t, level=level, kindler={
            "plan": pf.plan(t), "stage": 1, "label": "Demo"})
    cases = [[progression.summary(f(lv)) for lv in (20, 21)]
             for f in (kin, lambda lv: _one_tree_model(t, lv))]
    plan, one = run(LEVELUP_JS, cases)
    assert plan["mode"] == one["mode"] == "on" and not plan["cut"] and not one["cut"]
    assert plan["steps"][0].startswith("Take next: ") and plan["steps"][0].endswith(".")
    assert plan["about"] == plan["cardAbout"] == ""
    assert plan["label"] == plan["cardLabel"] == "Passive tree: 20 of 60 planned by level 21."
    assert plan["legend"] == "Filled: planned. Dashed: next. Thin: later."
    assert one["steps"] == ["Your build has one tree, with no order by level."]
    assert one["about"].startswith("Your build's notables, in no order: ")
    assert one["cardAbout"] == one["about"]
    assert one["label"] == one["cardLabel"] == (
        "Passive tree: 30 planned. Points by level 21: 20, plus books.")
    assert one["legend"] == "Filled: planned."
    assert one["cardLegend"] == "Filled: planned. Dot: not in the plan. Grey lines: context."


OWNER_JS = LEVELUP_JS.split("let data =")[0] + r"""
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const sums = JSON.parse(data), panel = body.appendChild(mk("section")); panel.id = "panel-build";
  let snap = null;
  P.reset(); P.wire(doc, { api: () => new Promise(() => {}), getSnap: () => snap });
  const t = (id) => { const n = doc.getElementById(id); return n && !n.hidden ? n.textContent : ""; };
  const at = (who, sum) => {
    snap = { now: 1, character: who, progression: sum };
    P.paint(doc, snap);
    const mini = doc.getElementById("pg-mini"), offer = doc.getElementById("pg-offer");
    return { mode: region.getAttribute("data-pg"), mini: !!(mini && !mini.hidden),
             offer: !!(offer && !offer.hidden) };
  };
  const out = {};
  at("A", sums.a20); out.mine = at("A", sums.a21);
  out.relog = at("B", sums.a21);          // the view still names A
  P.reset(); P.wire(doc, { api: () => new Promise(() => {}), getSnap: () => snap });
  at("A", sums.a20); at("A", sums.a21);
  P.paint(doc, snap = { now: 2, character: "A", character_doubt: true, progression: sums.a21 });
  const dm = doc.getElementById("pg-mini"), df = doc.getElementById("pg-offer");
  out.doubt = [region.getAttribute("data-pg"), !dm.hidden, !!(df && !df.hidden)];
  out.unused = at("B", sums.unused);      // a generated plan B does not use
  P.setOpen(doc, true, false); P.paint(doc, snap = Object.assign({}, snap));
  out.source = t("pg-source");
  out.heads = [t("pg-next-h"), t("pg-skills-h")];
  out.how = doc.getElementById("pg-next").children.map((c) => [c.textContent, /muted/.test(c.className)]);
  const body2 = doc.getElementById("pg-body");
  out.body = [!body2.hidden]; at("C", sums.unused); out.body.push(!body2.hidden);
  at("B", sums.unused); out.body.push(!body2.hidden);
  out.back = at("A", sums.a21);
  process.stdout.write(JSON.stringify(out));
});
"""


def test_play_never_shows_a_plan_of_another_character():
    """A view made for another character, or a generated plan this character
    has not put in use, gives Play no "Next up" and no button to it; the
    Progression page names the plan and says it is not in use."""
    t = pf.tree()

    def kin(level, who, **extra):
        m = progression.build_model(tree=t, level=level, kindler=dict(
            {"plan": pf.plan(t), "stage": 1, "label": "Demo"}, **extra))
        return dict(progression.summary(m), character=who)
    got = run(OWNER_JS, {"a20": kin(20, "A"), "a21": kin(21, "A"),
                         "unused": kin(14, "B", in_use=False)})
    assert got["mine"] == {"mode": "on", "mini": True, "offer": False}
    away = {"mode": "off", "mini": False, "offer": False}
    assert got["relog"] == away and got["unused"] == away
    # after a login that may be another character (state character_doubt)
    assert got["doubt"] == ["off", False, False]
    assert got["source"] == "Kindler tab Demo, not in use for this character"
    assert got["heads"] == ["Not in use", "First stage skills"]
    assert got["how"] == [[progression.words.NOT_IN_USE, False]]
    assert got["body"] == [True, False, True]  # away while it names another character
    assert got["back"]["mini"] or got["back"]["offer"]


def test_the_small_picture_keeps_context_quiet():
    """On Play the unplanned passives are drawn at most half as big as a
    planned one, and the notables line is small text, so a crowded pasted
    tree stays readable (review of 10ee000f)."""
    out = run(r"""
const T = require("./web/panels/tree.js");
const v = { box: [0, 0, 1000, 1000], e: [],
  n: [[1, 200, 200, "s", "h"], [2, 400, 200, "s", "o"], [3, 600, 200, "n", "h"], [4, 800, 200, "n", "o"]] };
const width = (d) => Number(/a([0-9.]+) /.exec(d)[1]);
const one = (st, i, mini) => width(T.paths(Object.assign({}, v, { n: [v.n[i]] }), v.box, 100, 100, [], mini).nodes[st]);
process.stdout.write(JSON.stringify({ s: [one("h", 0, true), one("o", 1, true)],
  n: [one("h", 2, true), one("o", 3, true)], full: [one("h", 0, false), one("o", 1, false)] }));
""", {})
    for planned, context in (out["s"], out["n"]):
        assert context <= planned / 2
    assert out["full"][0] == out["full"][1]  # the card's picture is unchanged
    # far out (a whole pasted tree): the card's smaller marks, and of the
    # unplanned passives only notables and the like, no plain dots
    far = run(r"""
const T = require("./web/panels/tree.js");
const v = { box: [0, 0, 10000, 5000], e: [],
  n: [[1, 200, 200, "s", "h"], [2, 4000, 200, "s", "o"], [3, 6000, 200, "t", "o"], [4, 8000, 200, "n", "o"]] };
const p = T.paths(v, v.box, 382, 114, [], true), n = (d) => (d.match(/M/g) || []).length;
process.stdout.write(JSON.stringify([n(p.nodes.o), n(p.nodes.h),
  p.nodes.h === T.paths(v, v.box, 382, 114, [], false).nodes.h]));
""", {})
    assert far == [1, 1, True]
    js = VIEW.read_text(encoding="ascii")
    assert 'el(doc, "p", "row-meta pg-wrap pg-mini-about")' in js


OPEN_JS = LEVELUP_JS.split("let data =")[0] + r"""
const panel = body.appendChild(mk("section")); panel.id = "panel-build";
const pasted = body.appendChild(mk("button")); pasted.id = "kindler-pasted";
let clicks = 0;
pasted.click = () => { clicks += 1; panel.removeAttribute("data-sub"); };
P.reset(); P.wire(doc, { api: () => new Promise(() => {}), getSnap: () => null });
P.setOpen(doc, true, false);
const first = clicks;                     // Pasted build is picked: no click
P.setOpen(doc, false, false);
panel.setAttribute("data-sub", "kindler");
P.setOpen(doc, true, false);
const m = (rows, c) => ({ n: rows, counts: c });
process.stdout.write(JSON.stringify({ first: first, clicks: clicks,
  sub: panel.getAttribute("data-sub"), view: panel.getAttribute("data-view"),
  flat: [P.flat(m([], { due: 0, later: 0, asc_due: 0 })), P.flat(m([], { due: 0, later: 0, asc_due: 2 })),
         P.flat(m([], { due: 1, later: 0 })), P.flat(null)],
  tight: P.tight({ n: [[1, 0, 0, "s", "h"], [2, 1000, 400, "s", "h"], [3, 9000, 0, "s", "o"]] }),
  none: P.tight({ n: [] }) === undefined,
  steps: [P.playSteps({ next: [{ text: "a".repeat(100) }, { text: "b".repeat(52) }] }).length,
          P.playSteps({ next: [{ text: "a".repeat(45) }, { text: "b".repeat(45) }, { text: "c" }] }).length,
          P.playSteps({ notables: "n".repeat(130), next: [{ text: "a".repeat(52) }] }).length] }));
"""


def test_progression_opens_over_a_picked_kindler_tab():
    """The card is hidden while a Kindler tab is picked, so its button
    steps back to Pasted build first; a plan with only an ascendancy due
    still gets the full legend; Play frames an undated plan on itself."""
    got = run(OPEN_JS, {})
    assert got["first"] == 0 and got["clicks"] == 1
    assert got["sub"] is None and got["view"] == "progress"
    assert got["flat"] == [True, False, False, False]
    assert got["tight"] == [-250, -250, 1500, 900] and got["none"] is True
    assert got["steps"] == [1, 3, 1]


def test_the_overlay_page_words_no_passive_and_no_one_tree_list():
    """LEVELUP-OVERLAY-LINE: the core words the level-up card
    (server/al/text/levelcard.py), the overlay page shows it as it is, and a
    one-tree build's notables never reach the overlay."""
    for p in [*(ROOT / "app" / "overlay").rglob("*.js"), ROOT / "server/al/overlayview.py",
              ROOT / "server/al/text/overlaycard.py"]:
        src = p.read_text(encoding="utf-8")
        assert "notables" not in src and "Passive:" not in src, p.name


GEM_LEVEL_JS = r"""
const P = require("./web/panels/progression.js");
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const rows = JSON.parse(data);
  process.stdout.write(JSON.stringify(rows.map((r) => {
    const v = P.gemLevel(r);
    return v === undefined ? "none" : v;
  })));
});
"""


def test_gem_buttons_carry_the_socket_level_only():
    """GEM-LEVEL-WIRE: a pasted PoB build's skill row sends its socket gem
    level to the item popover; a Kindler plan's row (whose levels are
    character levels) sends none, so the popover shows level 1."""
    t = pf.tree()
    b = pf.build(t, skills=[[("Spark", "SparkPlayer", 3), ("Demo Support", "SupportDemo", 1)]])
    pob = progression.build_model(build=b, tree=t, level=30)
    assert pob["source"] == "pob"
    spark = [r for r in pob["skills"] if r["name"] == "Spark"]
    assert spark and spark[0]["level"] == 3
    kin = progression.build_model(tree=t, level=29, kindler={"plan": pf.plan(t), "stage": 2,
                                                             "label": "Demo"})
    assert kin["source"] == "kindler" and kin["skills"]
    assert all(r["level"] is None for r in kin["skills"])
    got = run(GEM_LEVEL_JS, [spark[0], kin["skills"][0], {"level": 0}, {"level": "3"}, {}])
    assert got == [3, "none", "none", "none", "none"]
    src = VIEW.read_text(encoding="utf-8")
    assert "info.button(doc, r.name, gemLevel(r))" in src
    # KINDLER-GEM-LEVELS: a plan gem with an authored gem level sends it
    plan = pf.plan(t)
    plan["stages"][2]["skills"][0]["gem_level"] = 7
    plan["stages"][2]["skills"][0]["supports"][0]["gem_level"] = 1
    kin = progression.build_model(tree=t, level=29, kindler={"plan": plan, "stage": 2,
                                                             "label": "Demo"})
    row = kin["skills"][0]
    assert row["level"] == 7 and row["supports"][0]["level"] == 1
    assert row["supports"][1]["level"] is None and kin["skills"][1]["level"] is None
    assert run(GEM_LEVEL_JS, [row]) == [7]


def test_kindler_gem_buttons_send_the_authored_gem_level():
    """KINDLER-GEM-LEVELS (decision 0083 amendment 2026-12-12, reversing
    GEM-LEVEL-WIRE's Kindler half): the plan card's gem buttons send the
    template's authored gem level when there is one, else the name only;
    never the character level."""
    src = (ROOT / "web" / "kindler.js").read_text(encoding="utf-8")
    calls = re.findall(r"info\.button\(([^)]*)\)", src)
    assert calls == ["s.doc, name, level", "s.doc, name"]
    assert "gemLevel: gl !== null && gl >= 1 ? gl : null" in src


ASC_NONE_JS = r"""
const P = require("./web/panels/progression.js");
function mk(tag, ns) {
  const n = { tagName: tag, namespaceURI: ns || "http://www.w3.org/1999/xhtml", id: "",
    hidden: false, children: [], attrs: {}, on: {}, textContent: "", className: "",
    scrollHeight: 0, clientHeight: 0,
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") { this.id = v; } },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
    hasAttribute(k) { return k in this.attrs; },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { this.children.splice(this.children.indexOf(c), 1); return c; },
    replaceChildren() { this.children = []; },
    get lastChild() { return this.children[this.children.length - 1]; },
    addEventListener(t, f) { this.on[t] = f; },
    focus() {},
    getBoundingClientRect() { return { width: 0, height: 0 }; } };
  return n;
}
function find(n, id) {
  if (n.id === id) { return n; }
  for (const c of n.children) { const f = find(c, id); if (f) { return f; } }
  return null;
}
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const models = JSON.parse(data);
  const body = mk("body");
  const panel = body.appendChild(mk("section")); panel.id = "panel-build";
  const doc = { hidden: false, createElement: (t) => mk(t), createElementNS: (ns, t) => mk(t, ns),
    getElementById: (id) => find(body, id) };
  P.reset();
  P.wire(doc, { api: () => new Promise(() => {}), getSnap: () => null });
  const out = [];
  models.forEach((m) => {
    P.state().model = m; P.state().key = m.key; P.state().filled = null;
    P.setOpen(doc, true, false);
    const asc = doc.getElementById("pg-asc"), none = doc.getElementById("pg-asc-none");
    out.push({ svgHidden: asc.hasAttribute("hidden"), line: none.textContent,
               lineShown: !none.hidden, muted: none.className.indexOf("muted") >= 0 });
  });
  process.stdout.write(JSON.stringify(out));
});
"""


def test_an_empty_ascendancy_box_shows_one_line():
    """PROGRESSION-ASC-EMPTY: with no ascendancy to draw the svg frame is
    hidden (an svg has no hidden property, so the attribute) and the
    server's one muted line shows instead; a drawn ascendancy hides it."""
    import dataclasses
    t = pf.tree()
    b = pf.build(t)
    drawn = progression.build_model(build=b, tree=t, level=30)
    none = progression.build_model(build=dataclasses.replace(b, ascendancy=None), tree=t,
                                   level=30)
    got = run(ASC_NONE_JS, [none, drawn, none])
    line = "No ascendancy in this build yet."
    assert got[0] == {"svgHidden": True, "line": line, "lineShown": True, "muted": True}
    assert got[1]["svgHidden"] is False and got[1]["lineShown"] is False
    assert got[1]["line"] == ""
    assert got[2] == got[0]


# --- TREE-INTERACTIVE (decision 0114 part B) --------------------------------------

def _main_nodes(t):
    return [n for n in t.nodes.values()
            if n.x is not None and n.y is not None and not n.mastery and not n.ascendancy]


def test_the_full_view_is_the_whole_main_tree_with_the_plan_states():
    """The interactive tree draws the whole main tree (decision 0114 point
    6 lifts the 700-node cap for this view) from the export positions,
    with the model's own plan states."""
    t = pf.tree(rings=12)
    m = progression.build_model(build=pf.build(t, 30), tree=t, level=30)
    main = _main_nodes(t)
    assert len(main) > progression.MAX_NODES
    full = progression.full_view(t, m)
    assert full["key"] == m["key"]
    ids = [r[0] for r in full["n"]]
    assert ids == sorted(n.id for n in main)
    planned = {r[0]: r[4] for r in m["tree"]["n"] if r[4] != "o"}
    got = {r[0]: r[4] for r in full["n"] if r[4] != "o"}
    assert got == planned and planned
    pairs = set()
    for n in main:
        for o in n.links:
            if o in {x.id for x in main} and not (n.hide_links or t.nodes[o].hide_links):
                pairs.add((min(n.id, o), max(n.id, o)))
    assert len(full["e"]) == len(pairs)
    assert any(len(e) == 5 for e in full["e"])  # the export's arcs stay arcs
    assert full["hub"] and full["box"][2] > 0 and full["box"][3] > 0
    # the hover names: every named node, one stat line at most
    assert all(1 <= len(v) <= 2 for v in full["names"].values())
    assert len(json.dumps(full, separators=(",", ":"))) <= progression.FULL_MAX_BYTES
    assert progression.full_view(None, m) is None
    assert progression.full_view(t, {"key": "x", "tree": None}) is None


def test_the_route_answers_the_full_tree_on_request():
    """GET /api/progression?view=tree: the same token-gated route, built on
    the request (never by the tick) and kept for the model's key."""
    from server.al import state as state_mod
    from server.al.plug import progression as plug
    t = pf.tree(rings=10)

    class Cache:
        def best_for(self, ids):
            return t

    class Builds:
        build = pf.build(t, 20)
        tree = Cache()

    class Core:
        def __init__(self):
            self.state = state_mod.SessionState()
            self.builds = Builds()

        def add_tick(self, name, fn=None):
            self.tick = fn

    class Req:
        class server:
            pass

        def _json(self, code, body, extra):
            return code, body

    core = Core()
    plug.attach(core)
    req = Req()
    req.server.core = core
    assert plug.get_progression(req, {"view": ["tree"]}, {}) == (200, {"key": None})
    core.tick()
    code, body = plug.get_progression(req, {"view": ["tree"]}, {})
    assert code == 200 and body["key"] == core.progression.get()["key"]
    assert len(body["n"]) == len(_main_nodes(t))
    assert plug.get_progression(req, {"view": ["tree"]}, {})[1] is body  # kept per key
    code, plain = plug.get_progression(req, {}, {})
    assert plain is core.progression.get() and "names" not in plain


VIEWPORT_JS = r"""
const T = require("./web/panels/tree.js");
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const v = JSON.parse(data);
  const W = 600, H = 400;
  const box = v.box.slice();
  const out = {};
  // zoom keeps the export point under the pointer where it was
  const m0 = T.mapper(box, W, H);
  const inv = (b, px, py) => { const m = T.mapper(b, W, H);
    const o = m(b[0], b[1]); return [b[0] + (px - o[0]) / m.k, b[1] + (py - o[1]) / m.k]; };
  const pt = inv(box, 420, 130);
  const z = T.zoom(box, W, H, 420, 130, 2);
  const at = T.mapper(z, W, H)(pt[0], pt[1]);
  out.zoomFixed = [Math.round(at[0]), Math.round(at[1])];
  out.zoomScale = T.mapper(z, W, H).k / m0.k;
  // pan moves the picture by the pointer's own px
  const p = T.pan(z, W, H, 30, -20);
  const a1 = T.mapper(z, W, H)(pt[0], pt[1]), a2 = T.mapper(p, W, H)(pt[0], pt[1]);
  out.panBy = [Math.round(a2[0] - a1[0]), Math.round(a2[1] - a1[1])];
  // zoom has floors both ways
  let zz = box;
  for (let i = 0; i < 40; i++) { zz = T.zoom(zz, W, H, 300, 200, 2); }
  out.minSpan = Math.round(Math.min(zz[2], zz[3]));
  let zo = box;
  for (let i = 0; i < 40; i++) { zo = T.zoom(zo, W, H, 300, 200, 0.5, box); }
  out.maxOk = Math.max(zo[2], zo[3]) <= T.MAX_VIEW_SCALE * Math.max(box[2], box[3]) + 1;
  // culling: a zoomed box draws fewer shapes than the whole
  const count = (d) => (d.match(/M/g) || []).length;
  const all = T.paths(v, box, W, H), near = T.paths(v, T.zoom(box, W, H, 300, 200, 6), W, H);
  const sum = (p) => Object.keys(p.nodes).reduce((s, k) => s + count(p.nodes[k]), 0);
  const esum = (p) => Object.keys(p.edges).reduce((s, k) => s + count(p.edges[k]), 0);
  out.cull = [sum(near) < sum(all), esum(near) < esum(all)];
  // the plan copy: a dim node allocates, a planned one deallocates, a
  // second click undoes; a class start is not a passive
  // (a dim node next to the plan: a far one fills its route, TREE-PATH-TO-NODE)
  const nextTo = (k) => v.e.concat(v.x || []).some((x) => (x[0] === k && v.n[x[1]][4] !== "o")
    || (x[1] === k && v.n[x[0]][4] !== "o"));
  const dim = v.n.findIndex((r, k) => r[4] === "o" && r[3] === "s" && nextTo(k));
  const have = v.n.findIndex((r) => r[4] === "h" && r[3] === "s");
  const start = v.n.findIndex((r) => r[3] === "c");
  let over = {};
  over = T.toggle(v, over, dim);
  out.add = T.stateOf(v, over, dim);
  over = T.toggle(v, over, have);
  out.drop = T.stateOf(v, over, have);
  out.counts = T.planCounts(v, over);
  out.startSame = T.toggle(v, over, start) === over;
  const p2 = T.paths(v, box, W, H, [], false, over);
  out.moved = count(p2.nodes.h) - count(all.nodes.h);
  out.label = T.label(v, dim, over);
  out.bad = Object.keys(T.toggle(v, {}, -1)).length;
  let back = T.toggle(v, T.toggle(v, {}, dim), dim);
  out.undo = Object.keys(back).length;
  // an edge between two allocated nodes is a planned edge
  const e = v.e.find((x) => v.n[x[0]][4] === "o" && v.n[x[1]][4] === "o");
  let o2 = T.toggle(v, T.toggle(v, {}, e[0]), e[1]);
  const before = count(T.paths(v, box, W, H).edges.h);
  out.edgeH = count(T.paths(v, box, W, H, [], false, o2).edges.h) - before;
  out.box = T.render({ createElementNS: (ns, n) => ({ attrs: {}, kids: [],
    setAttribute(k, x) { this.attrs[k] = x; }, getAttribute(k) { return this.attrs[k] || null; },
    appendChild(c) { this.kids.push(c); return c; } }) },
    { attrs: {}, kids: [], setAttribute(k, x) { this.attrs[k] = x; },
      getAttribute(k) { return this.attrs[k] || null; }, appendChild(c) { this.kids.push(c); return c; } },
    v, { width: W, height: H, box: z, over: over }) === z;
  process.stdout.write(JSON.stringify(out));
});
"""


def test_the_viewport_pans_zooms_culls_and_plans_instantly():
    """Decision 0114 points 6 and 7: direct pan and zoom on export-unit
    boxes (the pointer's point stays put, no easing: a call returns the
    final box), viewport culling, and a click that allocates or
    deallocates in the page's plan copy at once."""
    t = pf.tree(rings=12)
    m = progression.build_model(build=pf.build(t, 30), tree=t, level=30)
    out = run(VIEWPORT_JS, progression.full_view(t, m))
    assert out["zoomFixed"] == [420, 130]
    assert abs(out["zoomScale"] - 2) < 1e-6
    assert out["panBy"] == [30, -20]
    assert out["minSpan"] >= 1200 - 1
    assert out["maxOk"] is True
    assert out["cull"] == [True, True]
    assert out["add"] == "h" and out["drop"] == "o"
    assert out["counts"]["added"] == 1 and out["counts"]["removed"] == 1
    assert out["startSame"] is True
    assert out["moved"] == 0  # one in, one out of the planned path
    assert "(planned here)" in out["label"]
    assert out["bad"] == 0 and out["undo"] == 0
    assert out["edgeH"] >= 1
    assert out["box"] is True


INTERACT_JS = r"""
const P = require("./web/panels/progression.js");
const T = require("./web/panels/tree.js");
function mk(tag, ns) {
  const n = { tagName: tag, namespaceURI: ns || "http://www.w3.org/1999/xhtml", id: "",
    hidden: false, children: [], attrs: {}, on: {}, textContent: "", className: "",
    scrollHeight: 0, clientHeight: 0, type: "",
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") { this.id = v; } },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
    hasAttribute(k) { return k in this.attrs; },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { this.children.splice(this.children.indexOf(c), 1); return c; },
    replaceChildren() { this.children = []; },
    get lastChild() { return this.children[this.children.length - 1]; },
    addEventListener(t, f) { this.on[t] = f; },
    setPointerCapture() {}, releasePointerCapture() {},
    focus() {},
    getBoundingClientRect() { return { left: 0, top: 0, width: 560, height: 420 }; } };
  return n;
}
function find(n, id) {
  if (n.id === id) { return n; }
  for (const c of n.children) { const f = find(c, id); if (f) { return f; } }
  return null;
}
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", async () => {
  const both = JSON.parse(data);
  const body = mk("body");
  const panel = body.appendChild(mk("section")); panel.id = "panel-build";
  const doc = { hidden: false, createElement: (t) => mk(t), createElementNS: (ns, t) => mk(t, ns),
    getElementById: (id) => find(body, id) };
  const asked = [];
  P.reset();
  P.wire(doc, { api: (m, path) => { asked.push(path);
    return Promise.resolve(path.indexOf("view=tree") >= 0 ? both.full : both.model); },
    getSnap: () => null });
  const S = P.state();
  S.model = both.model; S.key = both.model.key;
  P.setOpen(doc, true, false);
  await new Promise((r) => setImmediate(r));
  const out = { asked: asked.slice() };
  out.full = !!(S.full && S.full.n.length === both.full.n.length);
  const svg = doc.getElementById("pg-tree");
  const kids = svg.children.length;
  const b0 = S.vbox.slice();
  out.startBox = JSON.stringify(b0) === JSON.stringify(both.model.tree.box);
  // a drag pans by the pointer's px at once
  const ev = (x, y, extra) => Object.assign({ clientX: x, clientY: y, pointerId: 1, button: 0,
    preventDefault() {} }, extra || {});
  svg.on.pointerdown(ev(100, 100));
  svg.on.pointermove(ev(140, 90));
  svg.on.pointerup(ev(140, 90));
  const m0 = T.mapper(b0, 560, 420), m1 = T.mapper(S.vbox, 560, 420);
  const a = m0(0, 0), b = m1(0, 0);
  out.drag = [Math.round(b[0] - a[0]), Math.round(b[1] - a[1])];
  out.dragNoPlan = Object.keys(S.over).length;
  // a wheel step zooms at the pointer
  const k0 = T.mapper(S.vbox, 560, 420).k;
  svg.on.wheel(ev(280, 210, { deltaY: -100 }));
  out.zoomIn = T.mapper(S.vbox, 560, 420).k > k0;
  // a click on a node toggles it in the plan copy, instantly
  const i = S.full.n.findIndex((r) => r[4] === "o" && r[3] === "s" &&
    (() => { const p = T.mapper(S.vbox, 560, 420)(r[1], r[2]);
             return p[0] > 20 && p[1] > 20 && p[0] < 540 && p[1] < 400; })());
  const p = T.mapper(S.vbox, 560, 420)(S.full.n[i][1], S.full.n[i][2]);
  svg.on.pointerdown(ev(p[0], p[1]));
  svg.on.pointerup(ev(p[0], p[1]));
  out.planned = T.stateOf(S.full, S.over, i);
  out.line = doc.getElementById("pg-plan").textContent;
  out.resetShown = !doc.getElementById("pg-plan-reset").hidden;
  out.kids = svg.children.length === kids && kids === 10;
  doc.getElementById("pg-plan-reset").on.click();
  out.afterReset = Object.keys(S.over).length;
  out.resetHidden = doc.getElementById("pg-plan-reset").hidden;
  // keys pan and zoom too (a focused tree, no pointer)
  const kb = S.vbox.slice();
  svg.on.keydown({ key: "ArrowRight", preventDefault() {} });
  out.keyPan = S.vbox[0] > kb[0];
  const kz = T.mapper(S.vbox, 560, 420).k;
  svg.on.keydown({ key: "+", preventDefault() {} });
  out.keyZoom = T.mapper(S.vbox, 560, 420).k > kz;
  svg.on.keydown({ key: "0", preventDefault() {} });
  out.keyFit = JSON.stringify(S.vbox) === JSON.stringify(both.model.tree.box);
  out.focusable = svg.getAttribute("tabindex");
  out.role = svg.getAttribute("role");
  // Enter plans the passive nearest the centre (design review D1)
  svg.on.keydown({ key: "Enter", preventDefault() {} });
  out.enterPlans = Object.keys(S.over).length;
  // the browser's own Ctrl keys pass by (D2); an idle wheel scrolls the page (D5)
  const zb = JSON.stringify(S.vbox);
  out.ctrlEaten = false;
  svg.on.keydown({ key: "+", ctrlKey: true, preventDefault() { out.ctrlEaten = true; } });
  out.ctrlPass = JSON.stringify(S.vbox) === zb;
  svg.on.blur();
  let wheelEaten = false;
  svg.on.wheel(ev(280, 210, { deltaY: -100, preventDefault() { wheelEaten = true; } }));
  out.wheelIdle = JSON.stringify(S.vbox) === zb && !wheelEaten;
  process.stdout.write(JSON.stringify(out));
});
"""


def test_the_progression_card_drives_the_full_tree():
    """ZERO-CLICK: opening the existing Progression card reads the full
    tree once (GET /api/progression?view=tree) and starts framed where the
    model framed it; drag pans, the wheel zooms, a click plans a node in
    the page's copy and says so on one line with an undo; the svg keeps
    its 10 paths."""
    t = pf.tree(rings=12)
    m = progression.build_model(build=pf.build(t, 30), tree=t, level=30)
    out = run(INTERACT_JS, {"model": m, "full": progression.full_view(t, m)})
    assert out["asked"] == ["/api/progression?view=tree"]
    assert out["full"] is True and out["startBox"] is True
    assert out["drag"] == [40, -10] and out["dragNoPlan"] == 0
    assert out["zoomIn"] is True
    assert out["planned"] == "h"
    assert "1 added" in out["line"] and "never in game" in out["line"]
    assert out["resetShown"] is True and out["kids"] is True
    assert out["afterReset"] == 0 and out["resetHidden"] is True
    assert out["keyPan"] is True and out["keyZoom"] is True and out["keyFit"] is True
    assert out["focusable"] == "0" and out["role"] == "application"
    assert out["enterPlans"] == 1
    assert out["ctrlPass"] is True and out["ctrlEaten"] is False
    assert out["wheelIdle"] is True


def test_the_full_tree_is_named_briefly_and_plan_changes_use_the_shared_line():
    src = VIEW.read_text(encoding="ascii")
    assert 'node.setAttribute("aria-label", WORDS.treeLabel)' in src
    assert 'node.setAttribute("aria-description", WORDS.treeKeys)' in src
    assert "announce(doc, said" in src and "t.say(doc, text)" in src
    # TREE-PATH-TO-NODE (design review TP-1): a route fill is said too
    assert 'WORDS.planRoute.replace("{k}"' in src and "overWords(view, c)" in src
    assert '[data-text-spacing="user"] .pg-tree { touch-action: pan-y; }' in CSS.read_text(encoding="ascii")
