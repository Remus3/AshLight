/* AshLight dashboard: gem sockets drawn as own shapes (GEM-SOCKET-SHAPES,
   decision 0116). A skill gem socket is a circle, a support gem socket a
   diamond; the colour of the gem's type (active, support, spirit, from the
   cached gem_details "kind" when the core sends it, else the role) only
   reinforces the shape (design 0001 C4). A link between two sockets is a
   short line. Gems show by name with no icon (decision 0083). Colours
   live in web/panels/gemsocket.css, from the kit tokens only.

   UMD: CommonJS for node tests, window.ALGemSocket in the page. No
   timer, no storage, no network; the marks are decorative (aria-hidden),
   the gem name carries the meaning. */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALGemSocket = api;
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var KINDS = ["active", "support", "spirit"];

  /* role: "skill" or "support" -> the shape name */
  function shapeOf(role) { return role === "support" ? "diamond" : "circle"; }

  var MAX_MARKS = 4; /* element budget: a row draws at most this many sockets */
  var TYPE_WORD = { active: "skill gem, active", support: "support gem",
                    spirit: "spirit gem", unknown: "gem, type not known",
                    nofit: "support gem, no fit" };

  /* the gem type word of a socket: the cache's kind only; a kind the cache
     does not give is "unknown", drawn neutral, never guessed (design 0001
     principle 7); "nofit" marks a support that does not fit its skill */
  function kindOf(role, kind) {
    if (kind === "nofit" && role === "support") { return kind; }
    if (KINDS.indexOf(kind) >= 0) { return kind; }
    return "unknown";
  }

  function classOf(role, kind) {
    return "gem-socket gem-socket-" + shapeOf(role) + " gem-kind-" + kindOf(role, kind);
  }

  /* One socket mark: a decorative span (the shape is drawn by CSS). */
  function socket(doc, role, kind) {
    var n = doc.createElement("span");
    n.className = classOf(role, kind);
    n.setAttribute("aria-hidden", "true");
    n.setAttribute("data-shape", shapeOf(role));
    n.setAttribute("title", TYPE_WORD[kindOf(role, kind)]);
    return n;
  }

  function link(doc) {
    var n = doc.createElement("span");
    n.className = "gem-link";
    n.setAttribute("aria-hidden", "true");
    return n;
  }

  /* A row of sockets joined by link lines: items [{role, kind}]. */
  function chain(doc, items) {
    var box = doc.createElement("span");
    box.className = "gem-chain";
    box.setAttribute("aria-hidden", "true");
    items.slice(0, MAX_MARKS).forEach(function (it, i) {
      if (i) { box.appendChild(link(doc)); }
      box.appendChild(socket(doc, it && it.role, it && it.kind));
    });
    return box;
  }

  /* a same-width blank where a gem's role is not known (rows stay aligned) */
  function blank(doc) {
    var n = doc.createElement("span");
    n.className = "gem-chain gem-chain-blank";
    n.setAttribute("aria-hidden", "true");
    return n;
  }

  return { KINDS: KINDS, MAX_MARKS: MAX_MARKS, blank: blank, shapeOf: shapeOf, kindOf: kindOf, classOf: classOf,
           socket: socket, link: link, chain: chain };
}));
