/* AshLight dashboard: the Progression view (PROGRESSION-VIEW, decision
   0092; design docs/design/tree-view.md, copy sheet
   docs/design/copy/progression.md).

   One view of the character's progression, built from the core's model
   (server/al/theorycraft/progression.py): the passive tree and the
   ascendancy tree (drawn by web/panels/tree.js), the skill gems with
   their supports, the point lines and the next-up strip. It shows in two
   places, with the same parts:

   - Play, region I (the item check region), as a compact "Next up" view:
     the strip (at most 3 steps, as many as fit, wrapped, never cut), a one-tree build's
     notables (named A to Z, not a step), the words that label the picture
     and a mini-tree framed on the nodes due next. The first paint shows the item card (its empty state
     teaches the item key). The region swaps to the progression by itself,
     with no click, when the published progression moves on (a level-up
     between two known levels, or a change of build or tree) and no newer
     item check came in; an item check under HOLD_S old holds the swap
     until the first push after the hold (no timer). A new item check
     gives the region back to the item card (web/itemcard.js keeps painting
     its own slot). While the view shows, one "Item check" button gives
     the card back. While the item card shows and the progression has
     something to draw, one "Next up" button at the region's top right
     opens the view at once (PROGRESSION-OFFER: the view must not wait
     for a level-up to be found). The swap is decided in the
     page's push hook, before the regions paint, so the item card's live
     region is shown again before it changes (decision 0092, design review
     PG-8); region I's heading reads "Next up" or "Item check". The region
     keeps its fixed track (no scroll, nothing grows; design 0001 N7).
   - Build and items, a full Progression card opened from the
     "Progression" button at the end of the Builds row; it spans the card
     grid like the Kindler card (the Pasted build cells are not drawn
     while it shows) and "Back to build" closes it. Two columns: the tree,
     then Next up, Skills and supports, Ascendancy and Points stacked. Gem
     names are the shared item info popover's buttons (web/iteminfo.js), as
     on the Kindler plan card; a tree node is read on the one hover line
     under the tree. The tree is the whole main tree, moved and planned
     by direct pointer (TREE-INTERACTIVE, decision 0114 part B; see
     interact() below). Skill and point rows wrap; when the column would
     overflow, the last rows leave for a "+n more" line (measured, no
     scroll).

   Zero-click: the core publishes the model's small summary in the
   snapshot ("progression": key, next steps, counts) and the page reads
   the whole model (token-gated GET /api/progression) only when that key
   changes, from the state push itself: no timer, no polling; at most 2
   failed reads per key. While a new key loads the last tree stays drawn.
   A hidden page paints nothing (web/app.js render() returns before the
   regions paint); on its return the swap is not counted as a move. Words
   come composed from the core; this file holds only its headings, button
   labels and legend. Text through textContent only; no clipboard, no
   storage, no live region, no motion. Each drawn svg has one
   ResizeObserver, so it is drawn again at its new size after a window or
   layout change (no timer).

   Registers {name: progression, region: i} with web/regions.js. UMD:
   CommonJS for node and pytest, window.ALProgression in the page. */
(function (root, factory) {
  "use strict";
  var api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALProgression = api;
    if (root.ALRegions && typeof root.ALRegions.register === "function") {
      root.ALRegions.register(api.spec);
    }
  }
}(typeof self !== "undefined" ? self : this, function (root) {
  "use strict";

  var NAME = "progression";
  var REGION = "i";
  var PATH = "/api/progression";
  var HOLD_S = 20;      // an item check this fresh holds the level-up swap
  var MAX_FAILS = 2;    // failed model reads per key before it waits for a new key
  var STEPS = 3;
  var TIGHT_PAD = 250;  // export units around a plan framed alone on Play
  var STRIP_CHARS = 140; // Play: steps and notables together, so the tree keeps its room
  var MINI_W = 480, MINI_H = 170, FULL_W = 560, FULL_H = 420, ASC_W = 300, ASC_H = 128;
  var FULL_PATH = PATH + "?view=tree";  // TREE-INTERACTIVE: the whole main tree
  var DRAG_PX = 4;      // a press that moves less is a click
  var WHEEL = 1.25;     // one wheel step's zoom factor
  var KEY_PX = 60;      // one arrow key's pan, in px

  var WORDS = {
    miniHead: "Next up",
    regionItem: "Item check",
    level: "Level ",
    levelUnknown: "Level unknown",
    legend: "Filled: planned. Dashed: next. Thin: later.",
    legendAll: "Filled: planned.",
    itemCheck: "Item check",
    offer: "Next up",
    offerLabel: "Next up and passive tree",
    open: "Progression",
    title: "Progression",
    back: "Back to build",
    next: "Next up",
    skills: "Skills and supports",
    notInUse: "Not in use",
    firstSkills: "First stage skills",
    asc: "Ascendancy",
    points: "Points",
    tip: "Click a passive to plan it. Drag to move. Click, then scroll to zoom.",
    treeKeys: "Arrow keys move it. Plus and minus zoom. 0 or Home resets " +
      "the view. Enter plans the passive nearest the centre.",
    plan: "Planned here: {a} added, {r} taken out. Only on this page, never in game.",
    planOver: " {n} past the {cap} points you have at this level.",
    planRoute: "Also planned {k} on the way.",
    planReset: "Undo my changes",
    fullLegend: "Filled: planned by this level. Dashed ring: take next. Thin ring: later. " +
      "Dot: not in the plan. Grey lines: context. Outer ring: new since the last change.",
    fullLegendAll: "Filled: planned. Dot: not in the plan. Grey lines: context.",
    planned: "planned",
    treeLabel: "Passive tree",
    ascLabel: "Ascendancy tree",
    noTree: "No tree to draw yet.",
    more: "+{n} more"
  };

  /* A plan change is said once on the page's one shared polite line
     (ALTabs.say); this panel makes no live region of its own. */
  function announce(doc, text) {
    var t = root && root.ALTabs;
    if (!t && typeof module === "object" && module.exports && typeof require === "function") {
      try { t = require("../tabs.js"); } catch (e) { t = null; }
    }
    if (t && typeof t.say === "function") { try { t.say(doc, text); } catch (e) { /* no line */ } }
  }

  function tree() {
    if (root && root.ALTree) { return root.ALTree; }
    if (typeof module === "object" && module.exports && typeof require === "function") {
      try { return require("./tree.js"); } catch (e) { return null; }
    }
    return null;
  }

  function itemInfo() {
    if (root && root.ALItemInfo) { return root.ALItemInfo; }
    return null;
  }

  function fresh() {
    return { doc: null, ctx: null, key: null, model: null, loading: null, fails: {},
             mode: null, lastEval: null, evalAt: null, lastLevel: null, lastLine: null,
             pending: false, resync: false, stepped: null, open: false,
             drawn: {}, boxes: {}, args: {}, filled: null, steps: STEPS,
             full: null, fullLoading: null, fullFails: {}, vbox: null, over: {}, overN: 0,
             ptrs: {}, drag: null, engaged: false };
  }
  var S = fresh();

  function el(doc, tag, cls, text) {
    var n = doc.createElement(tag);
    if (cls) { n.className = cls; }
    if (text !== undefined && text !== null) { n.textContent = text; }
    return n;
  }
  function svg(doc, id, cls, label) {
    var T = tree();
    var n = doc.createElementNS(T ? T.NS : "http://www.w3.org/2000/svg", "svg");
    if (id) { n.setAttribute("id", id); }
    n.setAttribute("class", cls);
    n.setAttribute("role", "img");
    n.setAttribute("aria-label", label);
    n.setAttribute("focusable", "false");
    n.setAttribute("preserveAspectRatio", "xMidYMid meet");
    return n;
  }
  function setText(n, text) { if (n && n.textContent !== text) { n.textContent = text; } }
  /* An svg element has no hidden property (HTMLElement only), so it gets
     the attribute, which the page's [hidden] rule hides. */
  function show(n, on) {
    if (!n) { return; }
    if (n.namespaceURI === "http://www.w3.org/2000/svg") {
      if (on) { n.removeAttribute("hidden"); } else { n.setAttribute("hidden", ""); }
      return;
    }
    if (n.hidden === !!on) { n.hidden = !on; }
  }

  function summaryOf(snap) {
    var p = snap && snap.progression;
    if (!p || typeof p !== "object" || typeof p.key !== "string") { return null; }
    /* a relog names the new character before its own view is made */
    if (typeof p.character === "string" && typeof snap.character === "string" &&
        p.character !== snap.character) { return null; }
    return p;
  }
  /* what Play may show: never a plan this character has not put in use,
     and nothing after a login that may be another character (the state's
     character_doubt) until a level-up or death names it */
  function playOf(snap) {
    if (snap && snap.character_doubt === true) { return null; }
    var sum = summaryOf(snap);
    return sum && sum.in_use !== false ? sum : null;
  }
  function evalOf(snap) {
    var ev = snap && snap.eval;
    var id = ev && typeof ev === "object" ? ev.id : null;
    return typeof id === "string" || typeof id === "number" ? String(id) : "";
  }
  function nowOf(snap) {
    return snap && typeof snap.now === "number" ? snap.now : Date.now() / 1000;
  }
  function hasContent(sum) {
    return !!(sum && (sum.tree || (Array.isArray(sum.next) && sum.next.length)));
  }
  /* a plan with nothing due or later (a one-tree build) draws no dashed or
     thin node, and its passives are not "by this level" */
  function flat(sum) {
    var c = sum && sum.counts;
    return !!(c && !c.due && !c.later && !c.asc_due);
  }
  function nodeLabel(T, view, i, over) {
    var text = T.label(view, i, over), m = S.model;
    return flat(m) ? text.replace("(" + T.STATE_WORDS.h + ")", "(" + WORDS.planned + ")") : text;
  }
  /* Play frames a plan with nothing due on the planned passives alone, so
     the small picture spends its room on them; undefined with none */
  function tight(view) {
    var rows = ((view && view.n) || []).filter(function (r) { return r[4] === "h"; });
    if (!rows.length) { return undefined; }
    var xs = rows.map(function (r) { return r[1]; }), ys = rows.map(function (r) { return r[2]; });
    var x = Math.min.apply(null, xs) - TIGHT_PAD, y = Math.min.apply(null, ys) - TIGHT_PAD;
    return [x, y, Math.max.apply(null, xs) + TIGHT_PAD - x, Math.max.apply(null, ys) + TIGHT_PAD - y];
  }
  function known(v) { return v !== null && v !== undefined; }

  /* Region I's view for this push (pure, for tests): {mode, pending}.
     The first paint shows the item card (design review PG-12). A new item
     check shows the card. A move (a level-up between two known levels, a
     change between two known source lines, or a move held before) shows
     the progression, unless an item check under HOLD_S old holds it: then
     the mode stays and the move is pending until a later push. */
  function decide(st, sum, evalId, now) {
    if (!hasContent(sum) || st.mode === null) { return { mode: "item", pending: false }; }
    if (evalId && evalId !== st.lastEval) { return { mode: "item", pending: false }; }
    var moved = st.pending ||
      (known(st.lastLevel) && known(sum.level) && sum.level !== st.lastLevel) ||
      (known(st.lastLine) && known(sum.source_line) && sum.source_line !== st.lastLine);
    if (!moved || st.mode === "progress") { return { mode: st.mode, pending: false }; }
    if (evalId && known(st.evalAt) && now - st.evalAt < HOLD_S) {
      return { mode: st.mode, pending: true };
    }
    return { mode: "progress", pending: false };
  }

  function levelWord(level) {
    return typeof level === "number" ? WORDS.level + level : WORDS.levelUnknown;
  }

  /* One push: decide region I's view and flip its marks before the
     regions paint. Idempotent for the same snapshot. */
  function step(doc, snap) {
    if (!snap || S.stepped === snap) { return; }
    S.stepped = snap;
    var sum = playOf(snap), evalId = evalOf(snap), now = nowOf(snap);
    if (S.resync) {
      /* back from a hidden page: what moved meanwhile is not news */
      S.resync = false;
      if (sum) { S.lastLevel = sum.level; S.lastLine = sum.source_line; }
    }
    var d = decide(S, sum, evalId, now);
    if (evalId && evalId !== S.lastEval) { S.evalAt = now; }
    S.mode = d.mode;
    S.pending = d.pending;
    S.lastEval = evalId;
    if (sum) {
      if (known(sum.level)) { S.lastLevel = sum.level; }
      if (known(sum.source_line)) { S.lastLine = sum.source_line; }
    }
    flip(doc || S.doc);
  }

  function flip(doc) {
    var region = doc && doc.getElementById ? doc.getElementById("play-i") : null;
    if (!region) { return; }
    var on = S.mode === "progress";
    if (region.getAttribute("data-pg") !== (on ? "on" : "off")) {
      region.setAttribute("data-pg", on ? "on" : "off");
    }
    setText(doc.getElementById("play-i-h"), on ? WORDS.miniHead : WORDS.regionItem);
  }

  /* -- data --------------------------------------------------------- */

  function load(sum) {
    if (!S.ctx || typeof S.ctx.api !== "function" || S.loading === sum.key) { return; }
    if ((S.fails[sum.key] || 0) >= MAX_FAILS) { return; }
    S.loading = sum.key;
    S.ctx.api("GET", PATH).then(function (m) {
      S.loading = null;
      if (!m || typeof m.key !== "string") { S.fails[sum.key] = (S.fails[sum.key] || 0) + 1; return; }
      S.model = m;
      S.key = m.key;
      var d = S.doc;
      if (d && !d.hidden && S.ctx.getSnap) { paint(d, S.ctx.getSnap()); }
    }, function () {
      S.loading = null;
      S.fails[sum.key] = (S.fails[sum.key] || 0) + 1;
    });
  }

  /* -- region I ------------------------------------------------------ */

  function buildMini(doc) {
    var region = doc.getElementById("play-i");
    if (!region) { return null; }
    var box = doc.getElementById("pg-mini");
    if (box) { return box; }
    box = el(doc, "div", "pg-mini");
    box.id = "pg-mini";
    box.hidden = true;
    var head = el(doc, "p", "pg-mini-head");
    head.appendChild(el(doc, "span", "pg-mini-word row-title", WORDS.miniHead));
    var sub = el(doc, "span", "pg-mini-sub row-meta one-line muted");
    sub.id = "pg-mini-sub";
    head.appendChild(sub);
    box.appendChild(head);
    var list = el(doc, "ul", "pg-mini-next");
    list.id = "pg-mini-next";
    box.appendChild(list);
    var about = el(doc, "p", "row-meta pg-wrap pg-mini-about");
    about.id = "pg-mini-about";
    box.appendChild(about);
    var label = el(doc, "p", "row-meta pg-wrap pg-mini-label");
    label.id = "pg-mini-label";
    box.appendChild(label);
    box.appendChild(svg(doc, "pg-mini-tree", "pg-svg pg-mini-tree", WORDS.treeLabel));
    var foot = el(doc, "p", "pg-mini-foot");
    var legend = el(doc, "span", "row-meta one-line muted pg-mini-legend", WORDS.legend);
    legend.id = "pg-mini-legend";
    foot.appendChild(legend);
    var back = el(doc, "button", "secondary btn-24 pg-mini-back", WORDS.itemCheck);
    back.type = "button";
    back.id = "pg-mini-item";
    back.addEventListener("click", function () {
      S.mode = "item";
      S.pending = false;
      flip(doc);
      paintRegion(doc, S.ctx && S.ctx.getSnap ? S.ctx.getSnap() : null);
      var o = doc.getElementById("pg-offer");
      if (o && !o.hidden && o.focus) { o.focus(); }
    });
    foot.appendChild(back);
    box.appendChild(foot);
    region.appendChild(box);
    return box;
  }

  function fillSteps(doc, list, steps, empty, cap, cls, none) {
    var want = steps.slice(0, cap);
    if (!want.length) { want = [{ kind: none || "none", text: empty || "" }]; }
    while (list.children.length > want.length) { list.removeChild(list.lastChild); }
    while (list.children.length < want.length) { list.appendChild(el(doc, "li", cls)); }
    want.forEach(function (st, i) {
      var li = list.children[i];
      setText(li, st.text);
      li.setAttribute("title", st.text);
      li.setAttribute("data-kind", st.kind || "");
      /* the honest empty words are the quietest line, not the loudest */
      li.className = st.kind === "none" ? "row-meta pg-wrap pg-step muted" : cls;
    });
  }

  /* the steps Play has room for: the first always, then each that keeps
     the strip and the notables line within STRIP_CHARS; the full card
     shows them all */
  function playSteps(sum) {
    var room = STRIP_CHARS - (sum.notables || "").length, out = [];
    (sum.next || []).some(function (s) {
      room -= s.text.length;
      if (out.length && room < 0) { return true; }
      out.push(s);
      return false;
    });
    return out;
  }

  /* one server-composed line, away while it has nothing to say */
  function line(doc, id, text) {
    var n = doc.getElementById(id);
    setText(n, text || "");
    show(n, !!text);
  }

  function size(node, w, h) {
    var r = node && node.getBoundingClientRect ? node.getBoundingClientRect() : null;
    if (r && r.width > 1 && r.height > 1) { return [r.width, r.height]; }
    return [w, h];
  }

  /* A drawn svg follows its own box: a resize (window, scale step, the
     Build tab showing) re-draws it at its new size. Event-driven, no
     timer; a hidden page draws nothing. */
  function follow(doc, node, fn) {
    if (node.__alSized || typeof root.ResizeObserver !== "function") { return; }
    node.__alSized = new root.ResizeObserver(function () { if (!doc.hidden) { fn(); } });
    node.__alSized.observe(node);
  }

  function draw(doc, node, view, mode, defW, defH) {
    var T = tree();
    if (!T || !node) { return null; }
    S.args[node.id] = [view, mode, defW, defH];
    follow(doc, node, function () {
      var a = S.args[node.id];
      if (a) { draw(doc, node, a[0], a[1], a[2], a[3]); }
    });
    var wh = size(node, defW, defH);
    var newIds = S.model && Array.isArray(S.model["new"]) ? S.model["new"] : [];
    var sig = [S.key, mode, Math.round(wh[0]), Math.round(wh[1])].join(" ");
    if (S.drawn[node.id] === sig) { return S.boxes[node.id]; }
    S.drawn[node.id] = sig;
    S.boxes[node.id] = T.render(doc, node, view, { mode: mode, width: wh[0], height: wh[1],
      box: mode === "mini" && flat(S.model) ? tight(view) : undefined, fresh: newIds });
    return S.boxes[node.id];
  }

  /* PROGRESSION-OFFER: the item card's way to the view, so Play shows
     the tree is there before any level-up moves it. One button, made
     once, absolute at the region's top right (the region's track never
     changes); the item card's head keeps room for it while it shows. */
  function paintOffer(doc, region, want) {
    var b = doc.getElementById("pg-offer");
    if (want && !b) {
      b = el(doc, "button", "secondary btn-24 pg-offer", WORDS.offer);
      b.type = "button";
      b.id = "pg-offer";
      b.setAttribute("aria-label", WORDS.offerLabel);
      b.setAttribute("title", WORDS.offerLabel);
      b.addEventListener("click", function () {
        S.mode = "progress";
        S.pending = false;
        flip(doc);
        paintRegion(doc, S.ctx && S.ctx.getSnap ? S.ctx.getSnap() : null);
        var m = doc.getElementById("pg-mini-item");
        if (m && m.focus) { m.focus(); }
      });
      /* first in the region: read and reached where it is seen, at the
         top, before the item card (design review F2) */
      region.insertBefore(b, region.firstChild);
    }
    show(b, want);
    if (region.getAttribute("data-pg-offer") !== (want ? "on" : "off")) {
      region.setAttribute("data-pg-offer", want ? "on" : "off");
    }
  }

  function paintRegion(doc, snap) {
    var region = doc.getElementById("play-i");
    if (!region) { return; }
    var sum = playOf(snap);
    var on = S.mode === "progress" && hasContent(sum);
    var box = on ? buildMini(doc) : doc.getElementById("pg-mini");
    show(box, on);
    paintOffer(doc, region, !on && hasContent(sum));
    if (!on || !box) { return; }
    setText(doc.getElementById("pg-mini-sub"), levelWord(sum.level));
    fillSteps(doc, doc.getElementById("pg-mini-next"), playSteps(sum), sum.empty, STEPS,
      "row-title pg-wrap pg-step");
    line(doc, "pg-mini-about", sum.notables);
    line(doc, "pg-mini-label", sum.tree_label);
    setText(doc.getElementById("pg-mini-legend"), flat(sum) ? WORDS.legendAll : WORDS.legend);
    show(doc.getElementById("pg-mini-item"), true);
    var t = doc.getElementById("pg-mini-tree");
    /* the last model's tree stays drawn while a new key loads (PG-2) */
    var view = S.model && S.model.tree ? S.model.tree : null;
    show(t, !!view);
    if (view) { draw(doc, t, view, "mini", MINI_W, MINI_H); }
  }

  /* -- Build and items card ----------------------------------------- */

  function h3(doc, text, id) {
    var n = el(doc, "h3", "card-h3 pg-h3", text);
    if (id) { n.id = id; }
    return n;
  }

  function buildCard(doc) {
    var panel = doc.getElementById("panel-build");
    if (!panel) { return null; }
    var card = doc.getElementById("pgbox");
    if (card) { return card; }
    card = el(doc, "section", "card pg-card");
    card.id = "pgbox";
    card.setAttribute("aria-labelledby", "pg-title");
    card.hidden = true;
    var head = el(doc, "div", "pg-head");
    var title = el(doc, "h2", "pg-title one-line", WORDS.title);
    title.id = "pg-title";
    title.setAttribute("tabindex", "-1");
    head.appendChild(title);
    var src = el(doc, "span", "row-meta one-line muted pg-source");
    src.id = "pg-source";
    head.appendChild(src);
    var back = el(doc, "button", "secondary btn-24 pg-back", WORDS.back);
    back.type = "button";
    back.id = "pg-back";
    back.addEventListener("click", function () { setOpen(doc, false, true); });
    head.appendChild(back);
    card.appendChild(head);
    var note = el(doc, "p", "row-meta pg-note");
    note.id = "pg-note";
    note.hidden = true;
    card.appendChild(note);
    var body = el(doc, "div", "pg-body");
    body.id = "pg-body";
    var c1 = el(doc, "div", "pg-col pg-col-tree");
    var label = el(doc, "p", "row-meta pg-wrap");
    label.id = "pg-tree-label";
    c1.appendChild(label);
    var about = el(doc, "p", "row-meta pg-wrap");
    about.id = "pg-notables";
    c1.appendChild(about);
    var big = svg(doc, "pg-tree", "pg-svg pg-tree", WORDS.treeLabel);
    c1.appendChild(big);
    var tip = el(doc, "p", "row-meta one-line pg-tip", WORDS.tip);
    tip.id = "pg-tip";
    c1.appendChild(tip);
    var planRow = el(doc, "div", "pg-plan-row");
    planRow.id = "pg-plan-row";
    planRow.hidden = true;
    var plan = el(doc, "p", "row-meta pg-plan");
    plan.id = "pg-plan";
    plan.hidden = true;
    planRow.appendChild(plan);
    var undo = el(doc, "button", "secondary btn-24 pg-plan-reset", WORDS.planReset);
    undo.type = "button";
    undo.id = "pg-plan-reset";
    undo.hidden = true;
    undo.addEventListener("click", function () {
      S.over = {};
      S.overN += 1;
      drawBig(doc);
      if (big.focus) { big.focus(); }
    });
    planRow.appendChild(undo);
    c1.appendChild(planRow);
    var legend = el(doc, "p", "row-meta muted pg-legend", WORDS.fullLegend);
    legend.id = "pg-legend";
    c1.appendChild(legend);
    var c2 = el(doc, "div", "pg-col pg-col-side");
    c2.id = "pg-side";
    c2.appendChild(h3(doc, WORDS.next, "pg-next-h"));
    var next = el(doc, "ul", "pg-list");
    next.id = "pg-next";
    c2.appendChild(next);
    c2.appendChild(h3(doc, WORDS.skills, "pg-skills-h"));
    var skills = el(doc, "ul", "pg-list");
    skills.id = "pg-skills";
    c2.appendChild(skills);
    c2.appendChild(h3(doc, WORDS.asc, "pg-asc-h"));
    var asc = svg(doc, "pg-asc", "pg-svg pg-asc", WORDS.ascLabel);
    c2.appendChild(asc);
    var ascNone = el(doc, "p", "row-meta muted pg-asc-none");
    ascNone.id = "pg-asc-none";
    show(ascNone, false);
    c2.appendChild(ascNone);
    c2.appendChild(h3(doc, WORDS.points));
    var pts = el(doc, "ul", "pg-list");
    pts.id = "pg-points";
    c2.appendChild(pts);
    body.appendChild(c1);
    body.appendChild(c2);
    card.appendChild(body);
    panel.appendChild(card);
    interact(doc, big, tip);
    follow(doc, big, function () { drawBig(doc); });
    hover(asc, tip, "asc");
    follow(doc, c2, function () { S.filled = null; fitSide(doc); });
    var info = itemInfo();
    if (info && typeof info.attach === "function") { info.attach(card, {}); }
    return card;
  }

  function hover(node, tip, part) {
    var T = tree();
    if (!T || !node.addEventListener) { return; }
    node.addEventListener("pointermove", function (e) {
      var view = S.model && S.model[part];
      var box = S.boxes[node.id];
      if (!view || !box) { return; }
      var r = node.getBoundingClientRect();
      var i = T.hit(view, box, r.width, r.height, e.clientX - r.left, e.clientY - r.top);
      setText(tip, i >= 0 ? nodeLabel(T, view, i) : WORDS.tip);
      if (i < 0) { tip.removeAttribute("title"); }
      if (i >= 0) { tip.setAttribute("title", nodeLabel(T, view, i)); }
    });
    node.addEventListener("pointerleave", function () {
      setText(tip, WORDS.tip);
      tip.removeAttribute("title");
    });
  }

  /* -- the interactive tree (TREE-INTERACTIVE, decision 0114 part B) --

     The full card's tree is the whole main tree once GET
     /api/progression?view=tree answered for the shown model's key (read
     only while the card is open, at most MAX_FAILS tries a key); until
     then the model's own framed tree is drawn. It opens framed where the
     model framed it. Direct manipulation only, each step painted at once
     in the same event (no timer, no animation frame, no easing): a drag
     pans, the wheel or a two-finger pinch zooms at the pointer, arrow
     keys pan, plus and minus zoom, 0 fits it back. A click (a press that
     moved under DRAG_PX) plans a passive not in the plan, with the
     fewest-node route that joins it to the plan (TREE-PATH-TO-NODE,
     tree.js route()), or takes a
     planned one out, in the page's plan copy S.over only: never sent,
     never saved, never in game (decision 0114 point 10). One line under
     the tree counts the changes, with one button to undo them. */

  function currentView() {
    var m = S.model;
    if (S.full && m && S.full.key === m.key) { return S.full; }
    return m && m.tree ? m.tree : null;
  }

  function wholeBox() {
    var v = S.full && S.model && S.full.key === S.model.key ? S.full : (S.model && S.model.tree);
    return v ? v.box : null;
  }

  function loadFull(doc) {
    var m = S.model;
    if (!S.open || !m || !m.tree || !S.ctx || typeof S.ctx.api !== "function") { return; }
    if ((S.full && S.full.key === m.key) || S.fullLoading === m.key) { return; }
    if ((S.fullFails[m.key] || 0) >= MAX_FAILS) { return; }
    var key = m.key;
    S.fullLoading = key;
    S.ctx.api("GET", FULL_PATH).then(function (f) {
      S.fullLoading = null;
      if (!f || f.key !== key || !Array.isArray(f.n) || !Array.isArray(f.box)) {
        S.fullFails[key] = (S.fullFails[key] || 0) + 1;
        return;
      }
      S.full = f;
      prune(f);
      if (!doc.hidden) { drawBig(doc); }
    }, function () {
      S.fullLoading = null;
      S.fullFails[key] = (S.fullFails[key] || 0) + 1;
    });
  }

  /* A new model may already hold what the player planned here: those
     entries are no change any more. */
  function prune(view) {
    var keep = {}, base = {};
    view.n.forEach(function (r) { base[r[0]] = r[4]; });
    Object.keys(S.over).forEach(function (k) {
      if (base[k] !== undefined && base[k] !== S.over[k]) { keep[k] = S.over[k]; }
    });
    if (Object.keys(keep).length !== Object.keys(S.over).length) { S.over = keep; S.overN += 1; }
  }

  /* the over-the-points sentence (TREE-PATH-TO-NODE), "" within them;
     planCounts gives over 0 with no cap */
  function overWords(view, c) {
    return c.over > 0 ? WORDS.planOver.replace("{n}", String(c.over))
      .replace("{cap}", String(view.cap)) : "";
  }

  function paintPlan(doc) {
    var T = tree(), line = doc.getElementById("pg-plan"), undo = doc.getElementById("pg-plan-reset");
    if (!T || !line) { return; }
    var c = T.planCounts(currentView(), S.over), any = c.added + c.removed > 0;
    setText(line, any ? WORDS.plan.replace("{a}", String(c.added)).replace("{r}", String(c.removed))
      + overWords(currentView(), c) : "");
    show(line, any);
    show(undo, any);
    show(doc.getElementById("pg-plan-row"), any);
  }

  function drawBig(doc) {
    var T = tree(), node = doc.getElementById("pg-tree"), view = currentView();
    if (!T || !node || !view) { return; }
    if (!S.vbox) { S.vbox = S.model.tree.box.slice(); }
    var wh = size(node, FULL_W, FULL_H);
    var sig = [S.key, view === S.full ? "f" : "m", S.vbox.join(","), S.overN,
               Math.round(wh[0]), Math.round(wh[1])].join(" ");
    if (S.drawn[node.id] !== sig) {
      S.drawn[node.id] = sig;
      var newIds = S.model && Array.isArray(S.model["new"]) ? S.model["new"] : [];
      S.boxes[node.id] = T.render(doc, node, view, { mode: "full", width: wh[0], height: wh[1],
                                                    box: S.vbox, fresh: newIds, over: S.over });
    }
    paintPlan(doc);
  }

  function interact(doc, node, tip) {
    var T = tree();
    if (!T || !node.addEventListener) { return; }
    node.setAttribute("tabindex", "0");
    /* it takes its own keys, so screen readers pass them through */
    node.setAttribute("role", "application");
    node.setAttribute("aria-label", WORDS.treeLabel);
    node.setAttribute("aria-description", WORDS.treeKeys);
    /* the wheel zooms only an engaged tree (focused, or pressed): over a
       page that scrolls, a passing wheel still scrolls the page */
    node.addEventListener("focus", function () { S.engaged = true; });
    node.addEventListener("blur", function () { S.engaged = false; });
    function rect() {
      var r = node.getBoundingClientRect();
      return r && r.width > 1 && r.height > 1 ? r : { left: 0, top: 0, width: FULL_W, height: FULL_H };
    }
    function move(b) { S.vbox = b; drawBig(doc); }
    function hoverAt(e) {
      var view = currentView(), box = S.boxes[node.id];
      if (!view || !box) { return; }
      var r = rect();
      var i = T.hit(view, box, r.width, r.height, e.clientX - r.left, e.clientY - r.top);
      var text = i >= 0 ? nodeLabel(T, view, i, S.over) : WORDS.tip;
      setText(tip, text);
      if (i >= 0) { tip.setAttribute("title", text); } else { tip.removeAttribute("title"); }
    }
    function centre() {
      var view = currentView(), box = S.boxes[node.id], r = rect();
      return view && box ? T.nearest(view, box, r.width, r.height, r.width / 2, r.height / 2) : -1;
    }
    function click(e) {
      var view = currentView(), box = S.boxes[node.id];
      if (!view || !box) { return; }
      var r = rect();
      plan(view, T.hit(view, box, r.width, r.height, e.clientX - r.left, e.clientY - r.top));
    }
    function plan(view, i) {
      var next = i >= 0 ? T.toggle(view, S.over, i) : S.over;
      if (next === S.over) { return; }
      var before = T.planCounts(view, S.over);
      S.over = next;
      S.overN += 1;
      drawBig(doc);
      var said = nodeLabel(T, view, i, S.over);
      setText(tip, said);
      // a far click plans a whole route: say how many more, and the points
      var c = T.planCounts(view, S.over), k = c.added - before.added - c.removed + before.removed - 1;
      announce(doc, said + (k > 0 ? " " + WORDS.planRoute.replace("{k}", String(k)) : "") +
        overWords(view, c));
    }
    node.addEventListener("pointerdown", function (e) {
      if (!S.vbox || (typeof e.button === "number" && e.button !== 0)) { return; }
      S.ptrs[e.pointerId] = [e.clientX, e.clientY];
      S.engaged = true;
      if (Object.keys(S.ptrs).length === 1) {
        S.drag = { x: e.clientX, y: e.clientY, moved: false };
      } else if (S.drag) {
        S.drag.moved = true;  // a second finger: a pinch, never a click
      }
      if (node.setPointerCapture) { try { node.setPointerCapture(e.pointerId); } catch (x) { /* gone */ } }
    });
    node.addEventListener("pointermove", function (e) {
      var p = S.ptrs[e.pointerId];
      if (!p) { hoverAt(e); return; }
      var r = rect(), ids = Object.keys(S.ptrs);
      if (ids.length >= 2) {
        /* a pinch: the midpoint's move pans, the fingers' spread zooms
           about the new midpoint */
        var q = S.ptrs[ids[0] === String(e.pointerId) ? ids[1] : ids[0]];
        var d0 = Math.hypot(p[0] - q[0], p[1] - q[1]);
        var d1 = Math.hypot(e.clientX - q[0], e.clientY - q[1]);
        var mx = (e.clientX + q[0]) / 2 - r.left, my = (e.clientY + q[1]) / 2 - r.top;
        var b = T.pan(S.vbox, r.width, r.height, (e.clientX - p[0]) / 2, (e.clientY - p[1]) / 2);
        if (d0 > 0 && d1 > 0) { b = T.zoom(b, r.width, r.height, mx, my, d1 / d0, wholeBox()); }
        S.ptrs[e.pointerId] = [e.clientX, e.clientY];
        move(b);
        return;
      }
      var dx = e.clientX - p[0], dy = e.clientY - p[1];
      S.ptrs[e.pointerId] = [e.clientX, e.clientY];
      var d = S.drag;
      if (d && !d.moved) {
        if (Math.abs(e.clientX - d.x) + Math.abs(e.clientY - d.y) < DRAG_PX) { return; }
        dx = e.clientX - d.x;
        dy = e.clientY - d.y;
        d.moved = true;
        node.setAttribute("data-drag", "on");
      }
      move(T.pan(S.vbox, r.width, r.height, dx, dy));
    });
    function end(e, cancel) {
      var had = S.ptrs[e.pointerId], d = S.drag;
      delete S.ptrs[e.pointerId];
      if (node.releasePointerCapture) { try { node.releasePointerCapture(e.pointerId); } catch (x) { /* gone */ } }
      if (!Object.keys(S.ptrs).length) {
        S.drag = null;
        node.removeAttribute("data-drag");
      }
      if (had && d && !d.moved && !cancel) { click(e); }
    }
    node.addEventListener("pointerup", function (e) { end(e, false); });
    node.addEventListener("pointercancel", function (e) { end(e, true); });
    node.addEventListener("pointerleave", function () {
      if (!Object.keys(S.ptrs).length) { setText(tip, WORDS.tip); tip.removeAttribute("title"); }
    });
    node.addEventListener("wheel", function (e) {
      if (!S.vbox || !e.deltaY || !S.engaged || e.ctrlKey || e.metaKey) { return; }
      if (e.preventDefault) { e.preventDefault(); }
      var r = rect();
      move(T.zoom(S.vbox, r.width, r.height, e.clientX - r.left, e.clientY - r.top,
                  e.deltaY < 0 ? WHEEL : 1 / WHEEL, wholeBox()));
    }, { passive: false });
    node.addEventListener("keydown", function (e) {
      /* the page's own keys (browser zoom and its reset) pass by */
      if (!S.vbox || e.ctrlKey || e.metaKey || e.altKey) { return; }
      if (e.key === "Enter" || e.key === " ") {
        if (e.preventDefault) { e.preventDefault(); }
        plan(currentView(), centre());
        return;
      }
      var r = rect(), w = r.width, h = r.height, b = null;
      var steps = { ArrowLeft: [KEY_PX, 0], ArrowRight: [-KEY_PX, 0],
                    ArrowUp: [0, KEY_PX], ArrowDown: [0, -KEY_PX] };
      if (steps[e.key]) { b = T.pan(S.vbox, w, h, steps[e.key][0], steps[e.key][1]); }
      else if (e.key === "+" || e.key === "=") { b = T.zoom(S.vbox, w, h, w / 2, h / 2, WHEEL, wholeBox()); }
      else if (e.key === "-" || e.key === "_") { b = T.zoom(S.vbox, w, h, w / 2, h / 2, 1 / WHEEL, wholeBox()); }
      else if ((e.key === "0" || e.key === "Home") && S.model && S.model.tree) { b = S.model.tree.box.slice(); }
      if (!b) { return; }
      if (e.preventDefault) { e.preventDefault(); }
      move(b);
      /* the tip names the passive Enter would plan */
      var i = centre();
      if (i >= 0) { setText(tip, nodeLabel(T, currentView(), i, S.over)); }
    });
  }

  function moreRow(doc, n) {
    return el(doc, "li", "row-meta muted pg-wrap", WORDS.more.replace("{n}", String(n)));
  }

  /* The gem level of a skill row for the popover: the pasted PoB build's
     socket level ("level"), or a Kindler row's authored gem level
     (KINDLER-GEM-LEVELS); a row without one sends none and the popover
     shows level 1. */
  function gemLevel(r) {
    return typeof r.level === "number" && r.level >= 1 ? r.level : undefined;
  }

  function fillSkills(doc, list, rows, count) {
    var info = itemInfo();
    list.replaceChildren();
    var shown = rows.slice(0, count);
    shown.forEach(function (r) {
      var li = el(doc, "li", "row-meta pg-wrap pg-skill");
      var G = root && root.ALGemSocket;
      if (G) {
        var marks = [{ role: "skill", kind: r.kind }];
        (r.supports || []).forEach(function (s) { marks.push({ role: "support", kind: s.applies === false ? "nofit" : s.kind }); });
        li.appendChild(G.chain(doc, marks));
      }
      li.appendChild(info && typeof info.button === "function" ? info.button(doc, r.name, gemLevel(r))
        : el(doc, "span", "", r.name));
      var rest = " " + r.meta + "; " + r["with"];
      li.appendChild(el(doc, "span", "muted", rest));
      li.setAttribute("title", r.name + rest);
      list.appendChild(li);
    });
    if (rows.length > shown.length) { list.appendChild(moreRow(doc, rows.length - shown.length)); }
  }

  function fillLines(doc, list, lines, count) {
    list.replaceChildren();
    lines.slice(0, count).forEach(function (t) {
      var li = el(doc, "li", "row-meta pg-wrap", t);
      li.setAttribute("title", t);
      list.appendChild(li);
    });
    if (lines.length > count) { list.appendChild(moreRow(doc, lines.length - count)); }
  }

  function over(node) { return node.scrollHeight > node.clientHeight + 1; }

  /* The card's steps: all of them, or the first S.steps and a count. */
  function fillNext(doc, sum) {
    var all = (sum && sum.next) || [], rows = all.slice(0, S.steps);
    if (all.length > rows.length) {
      rows = rows.concat({ kind: "more", text: WORDS.more.replace("{n}", String(all.length - rows.length)) });
    }
    fillSteps(doc, doc.getElementById("pg-next"), rows, (sum && sum.empty) || "", STEPS + 1,
      "row-body pg-wrap pg-step", sum && sum.in_use === false ? "use" : "none");
  }

  /* Fill the skill and point rows, then give rows back (skills first,
     down to one, then points, then steps) while the side column would
     overflow. */
  function fitSide(doc) {
    var sum = summaryOf(S.ctx && S.ctx.getSnap ? S.ctx.getSnap() : null);
    var m = S.model;
    var side = doc.getElementById("pg-side");
    if (!m || !side || S.filled === m.key) { return; }
    S.filled = m.key;
    S.steps = STEPS;
    fillNext(doc, sum);
    var skills = m.skills || [], points = m.points || [];
    var ns = skills.length, np = points.length;
    var sl = doc.getElementById("pg-skills"), pl = doc.getElementById("pg-points");
    fillSkills(doc, sl, skills, ns);
    fillLines(doc, pl, points, np);
    while (over(side) && (ns > 1 || np > 1)) {
      if (ns > 1) { ns -= 1; fillSkills(doc, sl, skills, ns); } else { np -= 1; fillLines(doc, pl, points, np); }
    }
    var most = Math.min(STEPS, ((sum && sum.next) || []).length);
    while (over(side) && most > 1) { most -= 1; S.steps = most; fillNext(doc, sum); }
    /* one skill with six long support names can fill the column by itself */
    if (over(side) && ns) { fillSkills(doc, sl, skills, 0); }
  }

  function paintCard(doc, snap) {
    var card = doc.getElementById("pgbox");
    if (!card || card.hidden) { return; }
    var sum = summaryOf(snap);
    var m = S.model;
    setText(doc.getElementById("pg-source"),
      sum ? sum.source_line + (sum.in_use === false ? "" : " - " + levelWord(sum.level)) : "");
    /* a plan not in use has no next step, and shows its first stage's skills */
    var unused = !!(sum && sum.in_use === false);
    setText(doc.getElementById("pg-next-h"), unused ? WORDS.notInUse : WORDS.next);
    setText(doc.getElementById("pg-skills-h"), unused ? WORDS.firstSkills : WORDS.skills);
    /* the moment after a relog: the last character's plan is not drawn */
    show(doc.getElementById("pg-body"), !!sum || !(snap && snap.progression));
    var note = doc.getElementById("pg-note");
    setText(note, (sum && sum.note) || (m && m.note) || "");
    show(note, !!note.textContent);
    fillNext(doc, sum);
    line(doc, "pg-tree-label", sum && sum.tree_label);
    line(doc, "pg-notables", sum && sum.notables);
    setText(doc.getElementById("pg-legend"), flat(sum) ? WORDS.fullLegendAll : WORDS.fullLegend);
    if (!m) { return; }
    fitSide(doc);
    var big = doc.getElementById("pg-tree");
    show(big, !!m.tree);
    if (m.tree) {
      loadFull(doc);
      drawBig(doc);
    }
    setText(doc.getElementById("pg-tip"), m.tree ? WORDS.tip : WORDS.noTree);
    var asc = doc.getElementById("pg-asc");
    show(asc, !!m.asc);
    setText(doc.getElementById("pg-asc-h"), m.asc ? WORDS.asc + ": " + m.asc.name : WORDS.asc);
    if (m.asc) { draw(doc, asc, m.asc, "full", ASC_W, ASC_H); }
    /* nothing to draw: the server's one line says why (PROGRESSION-ASC-EMPTY) */
    var ascNone = doc.getElementById("pg-asc-none");
    setText(ascNone, m.asc ? "" : (m.asc_note || ""));
    show(ascNone, !!(ascNone && ascNone.textContent));
  }

  function setOpen(doc, on, focus) {
    var panel = doc.getElementById("panel-build");
    var btn = doc.getElementById("pg-open");
    /* a picked Kindler tab hides this card: step back to Pasted build
       first, by its own button, so the two never fight over the panel */
    if (on && panel && panel.getAttribute("data-sub")) {
      var pasted = doc.getElementById("kindler-pasted");
      if (pasted && pasted.click) { pasted.click(); }
    }
    var card = on ? buildCard(doc) : doc.getElementById("pgbox");
    S.open = on;
    if (panel) {
      if (on) { panel.setAttribute("data-view", "progress"); } else { panel.removeAttribute("data-view"); }
    }
    show(card, on);
    if (btn) { btn.setAttribute("aria-pressed", on ? "true" : "false"); }
    if (on) {
      S.drawn = {};
      S.filled = null;
      paintCard(doc, S.ctx && S.ctx.getSnap ? S.ctx.getSnap() : null);
      var t = doc.getElementById("pg-title");
      if (focus && t && t.focus) { t.focus(); }
    } else if (focus && btn && btn.focus) { btn.focus(); }
  }

  function wire(doc, ctx) {
    S.doc = doc;
    S.ctx = ctx || {};
    /* decide region I before the regions paint (PG-8): the page's push hook */
    var host = root && root.ALApp && root.ALApp.host;
    if (host && typeof host.onPush === "function") {
      host.onPush(function (s) { step(doc, s); });
    }
    if (doc.addEventListener) {
      doc.addEventListener("visibilitychange", function () { if (doc.hidden) { S.resync = true; } });
    }
    var bar = doc.getElementById("kindler-bar");
    if (!bar || doc.getElementById("pg-open")) { return; }
    var b = el(doc, "button", "secondary btn-24 pg-open", WORDS.open);
    b.type = "button";
    b.id = "pg-open";
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", function () { setOpen(doc, !S.open, true); });
    bar.appendChild(b);
    /* picking a build sub-tab (Pasted build or a Kindler tab) closes it */
    bar.addEventListener("click", function (e) {
      var t = e.target && e.target.closest ? e.target.closest("button.subtab") : null;
      if (t && S.open) { setOpen(doc, false, false); }
    });
  }

  function paint(doc, snap) {
    if (!S.doc) { S.doc = doc; }
    step(doc, snap);
    var sum = summaryOf(snap);
    if (!sum) { S.model = null; S.key = null; }
    else if (sum.key !== S.key) { load(sum); }
    paintRegion(doc, snap);
    paintCard(doc, snap);
  }

  /* Another holder of region I (web/panels/rotation.js, PLAY-ROT-VIEW)
     takes or gives back the region: Next up steps back to the item card
     mode, with no pending move, and the heading follows. */
  function give(doc) {
    S.mode = "item";
    S.pending = false;
    flip(doc || S.doc);
  }

  function reset() { S = fresh(); }
  function state() { return S; }

  return {
    NAME: NAME, WORDS: WORDS, flat: flat, tight: tight, playSteps: playSteps, HOLD_S: HOLD_S, MAX_FAILS: MAX_FAILS, decide: decide,
    hasContent: hasContent, levelWord: levelWord, gemLevel: gemLevel, paint: paint, wire: wire, step: step,
    reset: reset, state: state, setOpen: setOpen, give: give,
    spec: { name: NAME, region: REGION, paint: paint, wire: wire }
  };
}));
