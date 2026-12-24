/* AshLight dashboard: the passive tree renderer (PROGRESSION-VIEW,
   decision 0092; design docs/design/tree-view.md).

   Draws one tree view of the core's Progression model (GET
   /api/progression: {box, n: [[id, x, y, kind, state]], e: [[i, j,
   state]], names}) as an own SVG from the GGG export's own positions.
   Every node is an AshLight-drawn shape, never a GGG image: small and
   jewel nodes are small dots and diamonds, notables larger dots,
   keystones large diamonds, a class or ascendancy start a ring, an
   Attribute node a dot with a hole. Lines are the export's links: an edge
   row with an arc centre ([i, j, state, x, y]) is drawn along that orbit
   arc as the game draws it, any other link straight (TREE-INGAME-LOOK,
   decision 0092 amendment 2026-11-29, research 0069). The full view also
   draws the class hub circle ("hub") and an ascendancy's round frame
   ("frame") as context lines, inside the dim link path, so the element
   count does not move.

   Cheap by design (decision 0002 dashboard budget, tests/test_dash_perf.py
   1,500 elements): a whole tree is at most 10 elements, one <path> per
   state for the links, one per state for the nodes and one for the
   "newly due" edge; each path holds every node of its state as
   subpaths. States: h planned by this level (filled), d due next (a
   dashed ring), l planned later (a thin ring), o not in the plan (a dim
   dot). The shape and the line style say the state, the colour (design
   tokens only, in web/panels/progression.css) only reinforces it
   (design 0001 C4). A node due since the last change carries a steady
   outer ring; nothing moves (design 0001 principle 3: no motion, so no
   animation and no transition, even for the fit to bounds).

   frame(view, mode) picks the export-unit box to show: the model's own
   box ("full"), or for "mini" the due nodes and their planned
   neighbours (at least MINI_SPAN wide), so the Play mini-tree reads at a
   glance. The SVG viewBox is in screen pixels (the size measured at
   paint), so radii and strokes keep their pixel size at every zoom.

   UMD like web/fmt.js: CommonJS for node --test and pytest, window.ALTree
   in the page. No timer, no request, no storage, no clipboard; nodes get
   no text (names are read by hit() for the one hover line). */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALTree = api;
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var STATES = ["o", "l", "h", "d"]; // paint order: dim first, due last
  // node radius in export units (small, notable, keystone, jewel, class
  // start, ascendancy start), held between a smallest and a largest screen
  // px size so a far-out frame stays readable and a close one stays neat
  var RADIUS = { s: 40, n: 62, k: 90, j: 50, c: 75, a: 75, t: 40 };
  var MIN_PX = { s: 2, n: 3.5, k: 5, j: 3, c: 4.5, a: 4.5, t: 2.5 };
  var MAX_PX = { s: 6, n: 9, k: 12, j: 7, c: 10, a: 10, t: 6 };
  // the Play mini-tree is read at a glance: larger floors (design review PG-7)
  var MIN_PX_MINI = { s: 4, n: 6, k: 8, j: 5, c: 6, a: 6, t: 4.5 };
  var MAX_PX_MINI = { s: 7, n: 10, k: 13, j: 8, c: 11, a: 11, t: 7 };
  // ... and its unplanned nodes stay behind the plan: this share of a
  // planned node's radius (review of 10ee000f: a pasted tree read crowded)
  var MINI_CONTEXT = 0.45;
  // below this scale (px per unit) the Play picture holds a whole pasted
  // tree: it takes the card's smaller floors and leaves out plain
  // unplanned passives, or the planned ones run together
  var MINI_FAR = 0.04;
  var DIAMOND = { k: true, j: true };
  var RING = { c: true, a: true };
  var HOLED = { t: true };  // a second, inner circle: a hole (fill-rule evenodd)
  var HOLE = 0.5;           // the hole's share of the radius
  // node stroke widths of web/panels/progression.css (.tv-node-*, the
  // mini-tree's due ring 3): a hole is drawn only while it stays at least
  // HOLE_MIN_PX open inside the stroke, else the plain dot (design review
  // TV1: a closed hole would read as another shape)
  var STROKE = { o: 0, l: 1.5, h: 1.5, d: 2.5 };
  var STROKE_MINI_D = 3;
  var HOLE_MIN_PX = 0.75;
  var ARC_SLACK = 0.05;     // both ends of an arc within this share of its radius
  var MINI_SPAN = 1800; // export units: the Play mini-tree's smallest box
  var MINI_NEAR = 500;  // a due node's nearest planned node this close joins the frame
  var PAD = 300;
  var HIT_PX = 10;

  function num(v) { return typeof v === "number" && isFinite(v); }

  function goodView(view) {
    return !!(view && Array.isArray(view.n) && Array.isArray(view.box) && view.box.length === 4 &&
              view.box[2] > 0 && view.box[3] > 0);
  }

  function bounds(rows) {
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    rows.forEach(function (r) {
      x0 = Math.min(x0, r[1]); x1 = Math.max(x1, r[1]);
      y0 = Math.min(y0, r[2]); y1 = Math.max(y1, r[2]);
    });
    return [x0, y0, x1, y1];
  }

  function padBox(b, pad, span) {
    var x0 = b[0] - pad, y0 = b[1] - pad, x1 = b[2] + pad, y1 = b[3] + pad, c;
    if (x1 - x0 < span) { c = (x0 + x1) / 2; x0 = c - span / 2; x1 = c + span / 2; }
    if (y1 - y0 < span) { c = (y0 + y1) / 2; y0 = c - span / 2; y1 = c + span / 2; }
    return [x0, y0, x1 - x0, y1 - y0];
  }

  /* The export-unit box to show. "mini": the due nodes plus, for each, its
     nearest planned node when that is within MINI_NEAR; with nothing due,
     the model's box. */
  function frame(view, mode) {
    if (!goodView(view)) { return null; }
    if (mode !== "mini") { return view.box.slice(); }
    var due = view.n.filter(function (r) { return r[4] === "d"; });
    if (!due.length) { return view.box.slice(); }
    var planned = view.n.filter(function (r) { return r[4] === "h"; });
    var near = [];
    due.forEach(function (d) {
      var best = null, bestD = MINI_NEAR * MINI_NEAR;
      planned.forEach(function (r) {
        var dx = d[1] - r[1], dy = d[2] - r[2], dd = dx * dx + dy * dy;
        if (dd <= bestD) { bestD = dd; best = r; }
      });
      if (best) { near.push(best); }
    });
    return padBox(bounds(due.concat(near)), PAD, MINI_SPAN);
  }

  /* Export units to screen px: the box fits the w x h area, centred.
     The returned function carries the scale as .k (px per unit). */
  function mapper(box, w, h) {
    var k = Math.min(w / box[2], h / box[3]);
    var ox = (w - box[2] * k) / 2, oy = (h - box[3] * k) / 2;
    var f = function (x, y) { return [ox + (x - box[0]) * k, oy + (y - box[1]) * k]; };
    f.k = k;
    return f;
  }

  function radius(kind, k, mini) {
    var key = RADIUS[kind] ? kind : "s";
    mini = mini && k >= MINI_FAR;
    var lo = mini ? MIN_PX_MINI : MIN_PX, hi = mini ? MAX_PX_MINI : MAX_PX;
    return Math.max(lo[key], Math.min(hi[key], RADIUS[key] * k));
  }

  /* Whether the segment a-b can cross the w x h area (its bounding box
     overlaps the area grown by m px), so a link that runs through the
     frame with both ends outside is kept (design review PG-14). */
  function crosses(a, b, w, h, m) {
    return Math.max(a[0], b[0]) >= -m && Math.min(a[0], b[0]) <= w + m &&
      Math.max(a[1], b[1]) >= -m && Math.min(a[1], b[1]) <= h + m;
  }

  function r1(v) { return Math.round(v * 10) / 10; }

  /* Whether a node of this kind and state at radius r (px) shows its hole. */
  function holed(kind, st, r, mini) {
    if (!HOLED[kind]) { return false; }
    var sw = mini && st === "d" ? STROKE_MINI_D : (STROKE[st] !== undefined ? STROKE[st] : 0);
    return r * HOLE - sw / 2 >= HOLE_MIN_PX;
  }

  function circle(x, y, r) {
    return "M" + r1(x - r) + " " + r1(y) + "a" + r1(r) + " " + r1(r) + " 0 1 0 " + r1(2 * r) +
      " 0a" + r1(r) + " " + r1(r) + " 0 1 0 " + r1(-2 * r) + " 0Z";
  }

  function shape(x, y, kind, r) {
    if (DIAMOND[kind]) {
      return "M" + r1(x) + " " + r1(y - r) + "L" + r1(x + r) + " " + r1(y) + "L" + r1(x) + " " +
        r1(y + r) + "L" + r1(x - r) + " " + r1(y) + "Z";
    }
    if (HOLED[kind]) { return circle(x, y, r) + circle(x, y, r * HOLE); }
    return circle(x, y, r);
  }

  /* One link from a to b (screen px). With c (the arc centre, screen px)
     and both ends on one circle around it, the shorter arc of that circle,
     bending the way the game draws it; else a straight line. Returns
     {d, mid}: the path data and the arc's middle point (for the frame
     test), or the line's. */
  function link(a, b, c) {
    var mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    if (c) {
      var ra = Math.hypot(a[0] - c[0], a[1] - c[1]), rb = Math.hypot(b[0] - c[0], b[1] - c[1]);
      var r = (ra + rb) / 2;
      if (r >= 1 && Math.abs(ra - rb) <= ARC_SLACK * r) {
        var cross = (a[0] - c[0]) * (b[1] - c[1]) - (a[1] - c[1]) * (b[0] - c[0]);
        var mx = mid[0] - c[0], my = mid[1] - c[1], ml = Math.hypot(mx, my);
        var arcMid = ml > 1e-6 ? [c[0] + mx / ml * r, c[1] + my / ml * r] : mid;
        return {
          d: "M" + r1(a[0]) + " " + r1(a[1]) + "A" + r1(r) + " " + r1(r) + " 0 0 " +
            (cross > 0 ? 1 : 0) + " " + r1(b[0]) + " " + r1(b[1]),
          mid: arcMid
        };
      }
    }
    return { d: "M" + r1(a[0]) + " " + r1(a[1]) + "L" + r1(b[0]) + " " + r1(b[1]), mid: mid };
  }

  /* A context circle [x, y, r] in export units (the class hub, an
     ascendancy frame) as path data, or "" when it is malformed or cannot
     cross the w x h area. */
  function context(c, map, w, h) {
    if (!Array.isArray(c) || c.length !== 3 || !num(c[0]) || !num(c[1]) || !num(c[2]) ||
        !(c[2] > 0)) { return ""; }
    var p = map(c[0], c[1]), r = c[2] * map.k;
    if (r < 2) { return ""; }
    if (!crosses([p[0] - r, p[1] - r], [p[0] + r, p[1] + r], w, h, 8)) { return ""; }
    return circle(p[0], p[1], r);
  }

  /* -- TREE-INTERACTIVE (decision 0114 part B) ----------------------
     The full Progression card draws the whole main tree (GET
     /api/progression?view=tree) and the player moves it by direct pointer
     only: a drag pans, the wheel or a pinch zooms at the pointer, keys
     step the same way. Every call returns the final export-unit box at
     once: no easing, no inertia, no animated transition (design 0001
     principle 3; decision 0114 point 7). paths() culls to the viewport
     (nodes outside it, links that cannot cross it), so a frame costs the
     visible part and the element count never moves (10 paths). */
  var MIN_VIEW_SPAN = 1200;  // export units: the closest zoom's shorter side
  var MAX_VIEW_SCALE = 1.5;  // the farthest zoom: the whole tree's box times this

  /* The box grown on one axis to the w x h aspect, about its centre, so
     the mapper's scale is the same on both axes with no offset. */
  function fit(box, w, h) {
    var bw = box[2], bh = box[3], cx = box[0] + bw / 2, cy = box[1] + bh / 2;
    if (bw / bh < w / h) { bw = bh * w / h; } else { bh = bw * h / w; }
    return [cx - bw / 2, cy - bh / 2, bw, bh];
  }

  /* The box moved by (dx, dy) screen px: the picture follows the pointer. */
  function pan(box, w, h, dx, dy) {
    var b = fit(box, w, h), k = w / b[2];
    return [b[0] - dx / k, b[1] - dy / k, b[2], b[3]];
  }

  /* The box zoomed by f (above 1: closer) about the screen point (px, py),
     which keeps its export point. The closest zoom keeps MIN_VIEW_SPAN on
     the shorter side; with `whole` (the full tree's box) the farthest
     shows MAX_VIEW_SCALE times its longer side. */
  function zoom(box, w, h, px, py, f, whole) {
    var b = fit(box, w, h);
    if (!(f > 0) || !num(f)) { return b; }
    var lo = Math.min(b[2], b[3]) / MIN_VIEW_SPAN;
    if (f > lo) { f = Math.max(1, lo); }
    if (whole && whole[2] > 0 && whole[3] > 0) {
      var hi = Math.max(b[2], b[3]) / (MAX_VIEW_SCALE * Math.max(whole[2], whole[3]));
      if (f < hi) { f = Math.min(1, hi); }
    }
    var ex = b[0] + px / w * b[2], ey = b[1] + py / h * b[3];
    var nw = b[2] / f, nh = b[3] / f;
    return [ex - px / w * nw, ey - py / h * nh, nw, nh];
  }

  /* The plan copy: {node id: state} over the model's states, made by the
     player's clicks in the page only (never in game, never saved; decision
     0114 point 10). */
  function stateOf(view, over, i) {
    var r = view && view.n && view.n[i];
    if (!r) { return "o"; }
    var o = over && Object.prototype.hasOwnProperty.call(over, r[0]) ? over[r[0]] : null;
    return o || r[4];
  }

  /* TREE-PATH-TO-NODE (decision 0114 part A): the fewest-node route that
     joins node i to the plan, as an array of node indices sorted by id (a
     set, no order: decision 0097), [] when i is planned, null with no
     route. Breadth first over the view's links ("e" plus the hidden links
     "x"), from every node in the plan (state not "o"), else from the
     class start "start"; equal routes keep, from i back, the lowest node
     id at each step. Other starts are never crossed. No scoring, no Path
     of Building call. The reference is server/al/theorycraft/treepath.py
     (tests/test_tree_path.py holds the two together). */
  function route(view, over, i) {
    var n = view && view.n, r = n && n[i];
    if (!r) { return null; }
    var startId = num(view.start) ? view.start : null;
    var ok = function (k) { return !RING[n[k][3]] || n[k][0] === startId; };
    if (!ok(i) || n[i][0] === startId) { return null; }
    var adj = n.map(function () { return []; });
    [view.e || [], view.x || []].forEach(function (list) {
      list.forEach(function (e) {
        var a = e[0], b = e[1];
        if (n[a] && n[b] && a !== b && ok(a) && ok(b)) { adj[a].push(b); adj[b].push(a); }
      });
    });
    var src = [], startAt = -1;
    n.forEach(function (row, k) {
      if (row[0] === startId) { startAt = k; }
      if (!RING[row[3]] && stateOf(view, over, k) !== "o") { src.push(k); }
    });
    if (!src.length) {
      if (startAt < 0) { return null; }
      src = [startAt];
    }
    if (src.indexOf(i) >= 0) { return []; }
    var byId = function (a, b) { return n[a][0] - n[b][0]; };
    src.sort(byId);
    var dist = {}, queue = src.slice(), head = 0;
    src.forEach(function (k) { dist[k] = 0; });
    while (head < queue.length && dist[i] === undefined) {
      var cur = queue[head++];
      adj[cur].slice().sort(byId).forEach(function (o) {
        if (dist[o] === undefined) { dist[o] = dist[cur] + 1; queue.push(o); }
      });
    }
    if (dist[i] === undefined) { return null; }
    var out = [i], at = i;
    while (dist[at] > 1) {
      var best = -1;
      adj[at].forEach(function (o) {
        if (dist[o] === dist[at] - 1 && (best < 0 || n[o][0] < n[best][0])) { best = o; }
      });
      at = best;
      out.push(at);
    }
    return out.sort(byId);
  }

  /* A click on node i: a node not in the plan is planned together with
     the fewest-node route that joins it to the plan (route(); just the
     node when none is known), a planned one is taken out alone; a second
     click undoes the node itself. A class or ascendancy start is no
     passive: the same `over` comes back. Returns a new map on a change. */
  function toggle(view, over, i) {
    var r = view && view.n && view.n[i];
    if (!r || RING[r[3]]) { return over; }
    var next = {};
    Object.keys(over || {}).forEach(function (k) { next[k] = over[k]; });
    var want = stateOf(view, over, i) === "o" ? "h" : "o";
    var all = want === "h" ? (route(view, over, i) || [i]) : [i];
    all.forEach(function (k) {
      var row = view.n[k];
      if (want === row[4]) { delete next[row[0]]; } else { next[row[0]] = want; }
    });
    return next;
  }

  /* {added, removed, over}: the plan copy's changes against the model,
     and how many passives planned by this level sit past the view's point
     cap "cap" (0 with no cap). Shown, never trimmed (decision 0114 point
     4). */
  function planCounts(view, over) {
    var c = { added: 0, removed: 0, over: 0 };
    Object.keys(over || {}).forEach(function (k) {
      if (over[k] === "h") { c.added += 1; } else { c.removed += 1; }
    });
    if (view && num(view.cap) && Array.isArray(view.n)) {
      var have = 0;
      view.n.forEach(function (r, k) {
        if (!RING[r[3]] && stateOf(view, over, k) === "h") { have += 1; }
      });
      c.over = Math.max(0, have - view.cap);
    }
    return c;
  }

  function edgeState(a, b) {
    if (a === "h" && b === "h") { return "h"; }
    if (a === "o" || b === "o") { return "o"; }
    if (a === "d" || b === "d") { return "d"; }
    return "l";
  }

  /* {edges: {state: d}, nodes: {state: d}, fresh: d, rings: d, context: d}
     for a view shown in a w x h px area; nodes outside the area are left
     out, and links that cannot cross it. `mini` uses the Play size floors
     and draws no context circle (the hub and frame read as noise in the
     small framed view). `over` is the plan copy (TREE-INTERACTIVE): a node
     in it takes its state, and its links follow. render() paints
     `context` in the dim link path. */
  function paths(view, box, w, h, fresh, mini, over) {
    var out = { edges: { o: "", l: "", h: "", d: "" }, nodes: { o: "", l: "", h: "", d: "" },
                fresh: "", rings: "", context: "" };
    if (!goodView(view) || !box || !(w > 0) || !(h > 0)) { return out; }
    var map = mapper(box, w, h);
    var isNew = {};
    (fresh || []).forEach(function (id) { isNew[id] = true; });
    var mixed = !!(over && Object.keys(over).length);
    var sts = view.n.map(function (r, i) { return mixed ? stateOf(view, over, i) : r[4]; });
    var pos = view.n.map(function (r) { return map(r[1], r[2]); });
    var shown = function (p) { return p[0] >= -8 && p[1] >= -8 && p[0] <= w + 8 && p[1] <= h + 8; };
    (view.e || []).forEach(function (e) {
      var a = pos[e[0]], b = pos[e[1]];
      if (!a || !b) { return; }
      /* a link whose chord box, grown by half the chord (the most a short
         arc bulges), misses the area is culled before any arc maths */
      var half = (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1])) / 2;
      if (!crosses(a, b, w, h, 8 + half)) { return; }
      var c = e.length >= 5 && num(e[3]) && num(e[4]) ? map(e[3], e[4]) : null;
      var ln = link(a, b, c);
      if (!crosses(a, ln.mid, w, h, 8) && !crosses(ln.mid, b, w, h, 8)) { return; }
      var st = mixed ? edgeState(sts[e[0]], sts[e[1]]) : e[2];
      if (out.edges[st] === undefined) { st = "o"; }
      out.edges[st] += ln.d;
    });
    if (!mini) { out.context = context(view.hub, map, w, h) + context(view.frame, map, w, h); }
    view.n.forEach(function (r, i) {
      var p = pos[i];
      if (!shown(p)) { return; }
      if (mini && map.k < MINI_FAR && sts[i] === "o" && (r[3] === "s" || r[3] === "t")) { return; }
      var st = out.nodes[sts[i]] !== undefined ? sts[i] : "o";
      var rad = radius(r[3], map.k, mini) * (mini && st === "o" && !RING[r[3]] ? MINI_CONTEXT : 1);
      if (RING[r[3]]) { out.rings += shape(p[0], p[1], r[3], rad); }
      var kind = RING[r[3]] || (HOLED[r[3]] && !holed(r[3], st, rad, mini)) ? "s" : r[3];
      out.nodes[st] += shape(p[0], p[1], kind, RING[r[3]] ? rad * 0.55 : rad);
      if (isNew[r[0]]) { out.fresh += shape(p[0], p[1], HOLED[r[3]] ? "s" : r[3], rad + 3.5); }
    });
    return out;
  }

  function el(doc, name, cls) {
    var n = doc.createElementNS(NS, name);
    if (cls) { n.setAttribute("class", cls); }
    return n;
  }

  /* The fixed child list of one tree <svg>: made once, then only the d
     attributes change (no node is added or removed on a repaint). */
  function ensure(doc, svg) {
    if (svg.__alTree) { return svg.__alTree; }
    var parts = { edges: {}, nodes: {} };
    STATES.forEach(function (st) {
      parts.edges[st] = el(doc, "path", "tv-edge tv-edge-" + st);
      svg.appendChild(parts.edges[st]);
    });
    parts.rings = el(doc, "path", "tv-ring");
    svg.appendChild(parts.rings);
    STATES.forEach(function (st) {
      parts.nodes[st] = el(doc, "path", "tv-node tv-node-" + st);
      svg.appendChild(parts.nodes[st]);
    });
    parts.fresh = el(doc, "path", "tv-fresh");
    svg.appendChild(parts.fresh);
    svg.__alTree = parts;
    return parts;
  }

  function setD(node, d) {
    var v = d || "M0 0";
    if (node.getAttribute("d") !== v) { node.setAttribute("d", v); }
  }

  /* Paint `view` into `svg` (w x h px, the caller's measure). Returns the
     box used, for hit(). */
  function render(doc, svg, view, opts) {
    var o = opts || {};
    var w = Math.max(1, Math.round(o.width || 0)), h = Math.max(1, Math.round(o.height || 0));
    var box = o.box && o.box.length === 4 && o.box[2] > 0 && o.box[3] > 0 ? o.box
      : frame(view, o.mode);
    var parts = ensure(doc, svg);
    var vb = "0 0 " + w + " " + h;
    if (svg.getAttribute("viewBox") !== vb) { svg.setAttribute("viewBox", vb); }
    var p = paths(view, box, w, h, o.fresh, o.mode === "mini", o.over);
    STATES.forEach(function (st) {
      setD(parts.edges[st], st === "o" ? p.context + p.edges.o : p.edges[st]);
      setD(parts.nodes[st], p.nodes[st]);
    });
    setD(parts.rings, p.rings);
    setD(parts.fresh, p.fresh);
    return box;
  }

  /* The index of the node nearest to (px, py) within HIT_PX, or -1. */
  function hit(view, box, w, h, px, py) {
    if (!goodView(view) || !box) { return -1; }
    var map = mapper(box, w, h), best = -1, bestD = HIT_PX * HIT_PX;
    view.n.forEach(function (r, i) {
      var p = map(r[1], r[2]);
      var dx = p[0] - px, dy = p[1] - py, d = dx * dx + dy * dy;
      if (d <= bestD) { bestD = d; best = i; }
    });
    return best;
  }

  /* The index of the node nearest to (px, py) with no distance limit, or
     -1 (the keyboard's target: the node nearest the view centre). */
  function nearest(view, box, w, h, px, py) {
    if (!goodView(view) || !box) { return -1; }
    var map = mapper(box, w, h), best = -1, bestD = Infinity;
    view.n.forEach(function (r, i) {
      if (RING[r[3]]) { return; }
      var p = map(r[1], r[2]);
      var dx = p[0] - px, dy = p[1] - py, d = dx * dx + dy * dy;
      if (d < bestD) { bestD = d; best = i; }
    });
    return best;
  }

  /* The hover line of one node: "Name: first stat" (names of the model),
     else the kind word. */
  var KIND_WORDS = { s: "Passive", n: "Notable passive", k: "Keystone", j: "Jewel socket",
                     c: "Class start", a: "Ascendancy start", t: "Attribute" };
  var STATE_WORDS = { h: "planned by this level", d: "take next", l: "planned later",
                      o: "not in the plan" };
  /* a node the player changed in the plan copy says so (TREE-INTERACTIVE) */
  var PLAN_WORDS = { h: "planned here", o: "taken out here" };
  function label(view, i, over) {
    var r = view && view.n && view.n[i];
    if (!r) { return ""; }
    var named = view.names && view.names[String(r[0])];
    var head = named && named[0] ? named[0] : (KIND_WORDS[r[3]] || KIND_WORDS.s);
    var stat = named && named[1] ? ": " + named[1] : "";
    var st = stateOf(view, over, i);
    var word = st !== r[4] ? PLAN_WORDS[st] : STATE_WORDS[st];
    return head + " (" + (word || STATE_WORDS.o) + ")" + stat;
  }

  function counts(view) {
    var c = { h: 0, d: 0, l: 0, o: 0 };
    ((view && view.n) || []).forEach(function (r) { if (c[r[4]] !== undefined) { c[r[4]] += 1; } });
    return c;
  }

  return {
    NS: NS, STATES: STATES, RADIUS: RADIUS, MIN_PX: MIN_PX, MAX_PX: MAX_PX, radius: radius,
    MIN_PX_MINI: MIN_PX_MINI, MINI_NEAR: MINI_NEAR, crosses: crosses,
    MINI_SPAN: MINI_SPAN, KIND_WORDS: KIND_WORDS, link: link, context: context, holed: holed,
    STATE_WORDS: STATE_WORDS, frame: frame, mapper: mapper, paths: paths, render: render,
    hit: hit, label: label, counts: counts,
    MIN_VIEW_SPAN: MIN_VIEW_SPAN, MAX_VIEW_SCALE: MAX_VIEW_SCALE, PLAN_WORDS: PLAN_WORDS,
    fit: fit, pan: pan, zoom: zoom, stateOf: stateOf, nearest: nearest, toggle: toggle, planCounts: planCounts,
    route: route
  };
}));
