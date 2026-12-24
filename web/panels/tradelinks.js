/* AshLight dashboard panel: the "Show trade links" switch
   (TRADE-LINKS-OPT-IN, decision 0017 amendment 2026-12-24), a row of
   Settings, Appearance and tools, under the Theme choice.

   Off by default: the core then sends no trade-site link and no trade
   price words, so nothing here hides anything. A change is stored by the
   core ("trade_links" in its config, GET / POST /api/trade-links, behind
   the token) and applies at once to the cards on show; it travels with the
   settings backup and never changes web data. AshLight never opens or asks
   the trade site either way.

   The row is built here, in the Theme row's block (web/rail.js pages the
   section again when that block grows). It is read on every connect and
   again after a settings import (#settings-said changes to words). No live
   region of its own: the box points at its answer line, and a failed save
   is also said in the header's polite #tab-news (ALTabs.say, design 0001
   N6). No timer, no clipboard.

   UMD like web/panels/version.js: CommonJS for node --test
   (app/test/tradelinks.test.js); in the page it registers with window.ALApp
   as "tradelinks", order 265, after "settingsio" (260). The core links this
   file at the panels marker of index.html (TEST-WEB-ASSEMBLE). */
(function (root, factory) {
  "use strict";
  var common = typeof module === "object" && module.exports;
  var api = factory(function () { return common ? require("../tabs.js") : root.ALTabs; });
  if (common) {
    module.exports = api;
  } else {
    root.ALApp.register(api.panel(function () { return root.ALApp.host; }, root));
  }
}(typeof self !== "undefined" ? self : this, function (tabs) {
  "use strict";

  var NAME = "tradelinks";
  var ORDER = 265;
  var PATH = "/api/trade-links";
  var HOME = "theme-row"; // the block the row joins
  var T = {
    label: "Show trade links",
    help: "Adds Trade site links to item checks, price checks and Look for next. They open " +
      "in your browser. AshLight never contacts the trade site.",
    on: "Trade links are on.",
    off: "Trade links are off.",
    notLoaded: "Not loaded yet.",
    notSaved: "Not saved. Try again."  /* SAVE-FAIL-WORDS: design 0001 section 9 */
  };

  /* true / false from a core answer, or null when it is not one */
  function choiceOf(doc) {
    return doc && typeof doc.trade_links === "boolean" ? doc.trade_links : null;
  }

  function say(doc, text) {
    var t = tabs();
    if (t && typeof t.say === "function") { t.say(doc, text); }
  }

  /* The two lines of the row, made once; null without the Theme row. */
  function build(doc) {
    var box = doc.getElementById("trade-links-on");
    if (box) { return { box: box, said: doc.getElementById("trade-links-said") }; }
    var home = doc.getElementById(HOME);
    var block = home ? home.parentNode : null;
    if (!block) { return null; }
    var row = doc.createElement("p");
    row.id = "trade-links-row";
    row.className = "set-row";
    var label = doc.createElement("label");
    label.className = "check";
    label.setAttribute("for", "trade-links-on");
    box = doc.createElement("input");
    box.id = "trade-links-on";
    box.type = "checkbox";
    box.disabled = true; // until the core has said the choice
    box.setAttribute("aria-describedby", "trade-links-help trade-links-said");
    label.appendChild(box);
    label.appendChild(doc.createTextNode(" " + T.label));
    var said = doc.createElement("span");
    said.id = "trade-links-said";
    said.className = "muted";
    row.appendChild(label);
    row.appendChild(said);
    var help = doc.createElement("p");
    help.id = "trade-links-help";
    help.className = "muted small";
    help.textContent = T.help;
    block.appendChild(row);
    block.appendChild(help);
    return { box: box, said: said };
  }

  function wire(doc, host, view) {
    var ui = build(doc);
    if (!ui) { return; }
    var saved = false; // the last choice the core confirmed
    var turn = 0;      // the newest read or change; an older answer is dropped

    function show(on) {
      saved = on;
      ui.box.checked = on;
      ui.box.disabled = false;
      if (ui.said.textContent === T.notLoaded) { ui.said.textContent = ""; }
    }

    function read() {
      var mine = turn += 1;
      return Promise.resolve().then(function () { return host.api("GET", PATH); })
        .then(function (answer) {
          var on = choiceOf(answer);
          if (mine === turn && on !== null) { show(on); }
        }, function () { // the next connect asks again
          if (mine === turn && ui.box.disabled) { ui.said.textContent = T.notLoaded; }
        });
    }

    ui.box.addEventListener("change", function () {
      var want = ui.box.checked === true;
      var mine = turn += 1;
      ui.said.textContent = "";
      Promise.resolve().then(function () {
        return host.api("POST", PATH, { trade_links: want });
      }).then(function (answer) {
        if (choiceOf(answer) !== want) { throw new Error("not applied"); }
        saved = want;
        if (mine === turn) { ui.said.textContent = want ? T.on : T.off; }
      }).then(null, function () {
        if (mine !== turn) { return; }
        ui.box.checked = saved;
        ui.said.textContent = T.notSaved;
        say(doc, T.notSaved);
      });
    });
    host.onConnect(read);
    var imported = doc.getElementById("settings-said");
    if (imported && view && typeof view.MutationObserver === "function") {
      new view.MutationObserver(function () {
        if (imported.textContent) { ui.said.textContent = ""; read(); }
      }).observe(imported, { childList: true, characterData: true, subtree: true });
    }
  }

  /* The registry entry; getHost is read on the first wire, when web/app.js
     has run (it is the last script). */
  function panel(getHost, view) {
    return { name: NAME, order: ORDER,
      wire: function () { wire(view.document, getHost(), view); } };
  }

  return { name: NAME, order: ORDER, panel: panel, wire: wire, choiceOf: choiceOf,
    PATH: PATH, T: T };
}));
