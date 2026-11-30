/* AshLight dashboard: the Rotation holder of Play region I (PLAY-ROT-VIEW,
   decision 0100 item 7; the region I swap of decision 0092 item 8; copy
   sheet docs/design/copy/rotation.md).

   The third holder of region I, beside the item card (web/itemcard.js)
   and Next up (web/panels/progression.js). It shows the snapshot's small
   "rotation" view (server/al/plug/rotation.py): at most 3 rows of at most
   52 characters, composed by the core (server/al/text/rotation.py), a
   short situation word, the waystone note when the core sends one, and
   one "Item check" button that gives the region back.

   Zero-click: the holder takes region I by itself on a zone entry (the
   published zone_entered_at moves on) into a map or a campaign zone with
   a guided boss (the view's kind "map" or "boss", with rows to show). An
   item check under HOLD_S old holds the swap until the first push after
   the hold (no timer). A new item check gives the region back to the item
   card, and so does a move of Next up made after the holder took the
   region (the newer move wins). A view that stops being a map or boss
   view (a town, a hideout, a plain zone) gives the region back by itself.
   The first paint never swaps; neither does the return of a hidden page.
   The swap is decided in the page's push hook, before the regions paint,
   right after Next up decides its own (ALProgression.step runs first;
   it is idempotent per snapshot). The region keeps its fixed track: the
   holder sits inside it like the Next up view (no scroll, nothing grows;
   design 0001 N7, decision 0075).

   Words: the rows and the note come from the core; this file holds only
   the heading, the situation words and the button label. Text through
   textContent only; no request, no clipboard, no storage, no live region,
   no motion, no timer. Advice text only: nothing is sent to the game and
   nothing is timed to the player's casts (decision 0100 item 8).

   Registers {name: rotation, region: i} with web/regions.js. UMD:
   CommonJS for node and pytest, window.ALRotation in the page. */
(function (root, factory) {
  "use strict";
  var api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALRotation = api;
    if (root.ALRegions && typeof root.ALRegions.register === "function") {
      root.ALRegions.register(api.spec);
    }
  }
}(typeof self !== "undefined" ? self : this, function (root) {
  "use strict";

  var NAME = "rotation";
  var REGION = "i";
  var HOLD_S = 20;          // an item check this fresh holds the swap (decision 0092)
  var ROWS = 3;             // decision 0100 item 7
  var TAKE_KINDS = { map: true, boss: true };

  var WORDS = {
    head: "Rotation",
    kinds: { map: "In a map", boss: "Boss zone" },
    itemCheck: "Item check"
  };

  function fresh() {
    return { doc: null, ctx: null, on: false, armed: false, pending: false,
             lastEval: null, evalAt: null, lastEntry: null, pgMode: null,
             stepped: null, resync: false };
  }
  var S = fresh();

  function el(doc, tag, cls, text) {
    var n = doc.createElement(tag);
    if (cls) { n.className = cls; }
    if (text !== undefined && text !== null) { n.textContent = text; }
    return n;
  }
  function setText(n, text) { if (n && n.textContent !== text) { n.textContent = text; } }
  function show(n, on) { if (n && n.hidden === !!on) { n.hidden = !on; } }
  function known(v) { return v !== null && v !== undefined; }

  function progression() {
    if (root && root.ALProgression) { return root.ALProgression; }
    if (typeof module === "object" && module.exports && typeof require === "function") {
      try { return require("./progression.js"); } catch (e) { return null; }
    }
    return null;
  }

  function viewOf(snap) {
    var v = snap && snap.rotation;
    return v && typeof v === "object" && typeof v.kind === "string" ? v : null;
  }
  function evalOf(snap) {
    var ev = snap && snap.eval;
    var id = ev && typeof ev === "object" ? ev.id : null;
    return typeof id === "string" || typeof id === "number" ? String(id) : "";
  }
  function nowOf(snap) {
    return snap && typeof snap.now === "number" ? snap.now : Date.now() / 1000;
  }
  function entryOf(snap) {
    var e = snap && snap.zone_entered_at;
    return typeof e === "number" ? e : null;
  }
  /* rows to show, at most ROWS strings */
  function rowsOf(view) {
    var r = view && Array.isArray(view.rows) ? view.rows : [];
    return r.filter(function (t) { return typeof t === "string" && t; }).slice(0, ROWS);
  }
  /* A view the holder may stand on: a map or guided boss zone with rows,
     and not a town or hideout by the snapshot's own flags (the plug's
     tick may publish its new view one push after the zone entry). */
  function takeable(view, snap) {
    if (!view || !TAKE_KINDS[view.kind] || view.show !== true || !rowsOf(view).length) {
      return false;
    }
    return !(snap && (snap.in_hideout === true || snap.in_town === true));
  }

  /* Region I's holder for this push (pure, for tests). st: the holder's
     state; pgMode: Next up's mode after its own step ("progress" or not).
     Returns {on, armed, pending}. */
  function decide(st, snap, pgMode) {
    var view = viewOf(snap), evalId = evalOf(snap), now = nowOf(snap), entry = entryOf(snap);
    var armed = st.armed;
    if (known(st.lastEntry) && known(entry) && entry !== st.lastEntry) { armed = true; }
    if (evalId && evalId !== st.lastEval) { return { on: false, armed: false, pending: false }; }
    var can = takeable(view, snap);
    if (st.on) {
      var pgMoved = pgMode === "progress" && st.pgMode !== "progress";
      if (!can || pgMoved) { return { on: false, armed: false, pending: false }; }
      return { on: true, armed: false, pending: false };
    }
    if (!armed) { return { on: false, armed: false, pending: false }; }
    if (view && (view.kind === "town" || view.kind === "none")) {
      return { on: false, armed: false, pending: false };
    }
    if (!can) { return { on: false, armed: true, pending: false }; }
    if (evalId && known(st.evalAt) && now - st.evalAt < HOLD_S) {
      return { on: false, armed: true, pending: true };
    }
    return { on: true, armed: false, pending: false };
  }

  /* One push: decide the holder before the regions paint. Idempotent for
     the same snapshot. */
  function step(doc, snap) {
    if (!snap || S.stepped === snap) { return; }
    S.stepped = snap;
    doc = doc || S.doc;
    var P = progression();
    if (P && typeof P.step === "function") { P.step(doc, snap); }
    var pgMode = P && typeof P.state === "function" ? P.state().mode : null;
    var entry = entryOf(snap);
    if (S.resync) {
      /* back from a hidden page: a zone entry made meanwhile is not news */
      S.resync = false;
      if (known(entry)) { S.lastEntry = entry; }
    }
    var was = S.on;
    var d = decide(S, snap, pgMode);
    var evalId = evalOf(snap);
    if (evalId && evalId !== S.lastEval) { S.evalAt = nowOf(snap); }
    S.lastEval = evalId;
    if (known(entry)) { S.lastEntry = entry; }
    S.on = d.on;
    S.armed = d.armed;
    S.pending = d.pending;
    if (d.on && !was && P && typeof P.give === "function") {
      /* the holder takes the region from Next up as well */
      P.give(doc);
      pgMode = P.state().mode;
    }
    S.pgMode = pgMode;
    flip(doc);
  }

  function flip(doc) {
    var region = doc && doc.getElementById ? doc.getElementById("play-i") : null;
    if (!region) { return; }
    var want = S.on ? "on" : "off";
    if (region.getAttribute("data-rot") !== want) { region.setAttribute("data-rot", want); }
    if (S.on) { setText(doc.getElementById("play-i-h"), WORDS.head); }
  }

  function giveBack(doc) {
    S.on = false;
    S.armed = false;
    S.pending = false;
    flip(doc);
    var P = progression();
    /* the region goes to the item card; its heading reads "Item check" */
    if (P && typeof P.give === "function") { P.give(doc); }
    else { setText(doc.getElementById("play-i-h"), WORDS.itemCheck); }
    paintBox(doc, null);
  }

  /* -- the holder's box ---------------------------------------------- */

  function build(doc) {
    var region = doc.getElementById("play-i");
    if (!region) { return null; }
    var box = doc.getElementById("rot-mini");
    if (box) { return box; }
    box = el(doc, "div", "rot-mini");
    box.id = "rot-mini";
    box.hidden = true;
    var head = el(doc, "p", "rot-head");
    head.appendChild(el(doc, "span", "rot-word row-title", WORDS.head));
    var sub = el(doc, "span", "rot-sub row-meta one-line muted");
    sub.id = "rot-sub";
    head.appendChild(sub);
    box.appendChild(head);
    var list = el(doc, "ul", "rot-rows");
    list.id = "rot-rows";
    box.appendChild(list);
    var foot = el(doc, "p", "rot-foot");
    var note = el(doc, "span", "rot-note row-meta one-line muted");
    note.id = "rot-note";
    foot.appendChild(note);
    var back = el(doc, "button", "secondary btn-24 rot-back", WORDS.itemCheck);
    back.type = "button";
    back.id = "rot-item";
    back.addEventListener("click", function () {
      giveBack(doc);
      /* the focused button hides: focus goes to Next up's button when it
         shows, else to the region heading (design 0001 S4) */
      var o = doc.getElementById("pg-offer");
      if (o && !o.hidden && o.focus) { o.focus(); return; }
      var h = doc.getElementById("play-i-h");
      if (h && h.focus) {
        if (h.getAttribute("tabindex") === null) { h.setAttribute("tabindex", "-1"); }
        h.focus();
      }
    });
    foot.appendChild(back);
    box.appendChild(foot);
    region.appendChild(box);
    return box;
  }

  function fillRows(doc, list, rows) {
    while (list.children.length > rows.length) { list.removeChild(list.lastChild); }
    while (list.children.length < rows.length) {
      /* body size and wrapping: a row is never cut, so the recast number
         at its end always shows (design 0001 rule 6) */
      list.appendChild(el(doc, "li", "row-body rot-row"));
    }
    rows.forEach(function (t, i) {
      var li = list.children[i];
      setText(li, t);
      if (li.getAttribute("title") !== t) { li.setAttribute("title", t); }
    });
  }

  function paintBox(doc, snap) {
    var view = viewOf(snap);
    var on = S.on && !!view;
    var box = on ? build(doc) : doc.getElementById("rot-mini");
    show(box, on);
    if (!on || !box) { return; }
    setText(doc.getElementById("rot-sub"), WORDS.kinds[view.kind] || "");
    fillRows(doc, doc.getElementById("rot-rows"), rowsOf(view));
    var note = doc.getElementById("rot-note");
    var text = typeof view.note === "string" ? view.note : "";
    setText(note, text);
    if (text) { note.setAttribute("title", text); } else { note.removeAttribute("title"); }
  }

  function wire(doc, ctx) {
    S.doc = doc;
    S.ctx = ctx || {};
    /* decide region I before the regions paint: the page's push hook */
    var host = root && root.ALApp && root.ALApp.host;
    if (host && typeof host.onPush === "function") {
      host.onPush(function (s) { step(doc, s); });
    }
    if (doc.addEventListener) {
      doc.addEventListener("visibilitychange", function () { if (doc.hidden) { S.resync = true; } });
    }
  }

  function paint(doc, snap) {
    if (!S.doc) { S.doc = doc; }
    step(doc, snap);
    paintBox(doc, snap);
  }

  function reset() { S = fresh(); }
  function state() { return S; }

  return {
    NAME: NAME, WORDS: WORDS, HOLD_S: HOLD_S, ROWS: ROWS, decide: decide, takeable: takeable,
    rowsOf: rowsOf, paint: paint, wire: wire, step: step, giveBack: giveBack,
    reset: reset, state: state,
    spec: { name: NAME, region: REGION, paint: paint, wire: wire }
  };
}));
