/* AshLight dashboard: the player's saved searches (UTIL-SAVED-SEARCHES,
   decision 0036 amendment 2026-12-02). UMD: CommonJS for node --test
   (app/test/savedsearch.test.js), window.ALSavedSearch for the page.

   Settings > Appearance and tools keeps up to 20 search strings and trade
   links the player typed or pasted (GET / POST /api/saved-searches, token
   header; server/al/plug/savedsearches.py checks every entry and keeps
   links only to the hosts of config/link_hosts.json). A string is written
   to the clipboard only inside its Copy button's click (decision 0014); a
   link opens in the player's browser only on its own click (decision 0041,
   the client's link rule checks the host again). The build-made strings of
   the Search strings card stay where they are, first and automatic; this
   list never changes them. The list reads once when wired and after each
   change; no timer, no live region (the answer line sits beside the
   controls, which point at it), text only through textContent. Nothing is
   sent to the game. */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALSavedSearch = api;
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var URL_PATH = "/api/saved-searches";
  var PAGE = 5;            // rows a page, so the block keeps its rail height
  var MAX = 20;            // server/al/savedsearches.py MAX_ENTRIES
  var MAX_LABEL = 40;      // MAX_LABEL
  var MAX_SEARCH = 250;    // MAX_SEARCH (GGG's search box limit)
  var MAX_LINK = 2000;     // MAX_LINK

  var EMPTY = "Nothing saved yet.";
  var SAVED = "Saved.";
  var REMOVED = "Removed.";
  var NOT_YET = "Saved for now. AshLight keeps trying to write it to disk.";
  var FAILED = "Not saved. Try again.";
  var OFFLINE = "Can't reach AshLight - is it running?";
  var COPIED = "Copied - paste it into the search box in game.";
  var NO_COPY = "Can't copy here. The text is selected: press Ctrl+C.";
  var NEED_LABEL = "Give it a name first.";
  var NEED_TEXT = "Paste the search string or link first.";

  function str(v) { return typeof v === "string" ? v : ""; }

  function el(doc, tag, cls, text) {
    var n = doc.createElement(tag);
    if (cls) { n.className = cls; }
    if (text) { n.textContent = text; }
    return n;
  }

  /* The checked rows of a GET / POST answer: [{id, kind, label, text}]. */
  function view(doc) {
    var rows = doc && Array.isArray(doc.entries) ? doc.entries : [];
    return rows.filter(function (r) {
      return r && str(r.id) && (r.kind === "search" || r.kind === "link") &&
        str(r.label) && str(r.text);
    }).map(function (r) {
      return { id: r.id, kind: r.kind, label: r.label, text: r.text };
    });
  }

  /* A link the page shows as a link: https only (the core checked the
     host; the client checks it again on the click). */
  function linkOk(text) {
    return /^https:\/\/[^\s\\]+$/.test(str(text)) && text.length <= MAX_LINK;
  }

  /* The add body from the form's values, or {error} with the sentence. */
  function addBody(kind, label, text) {
    label = str(label).trim();
    text = str(text).trim();
    if (!label) { return { error: NEED_LABEL }; }
    if (!text) { return { error: NEED_TEXT }; }
    /* never cut: a value over its bound goes to the core, which refuses
       it with the player's sentence */
    return { op: "add", kind: kind === "link" ? "link" : "search", label: label, text: text };
  }

  /* The page count line: "Page 2 of 4". */
  function pages(n) { return Math.max(1, Math.ceil(n / PAGE)); }

  /* An end button keeps its focus: aria-disabled, never disabled (as the
     pagers of web/pager.js), and its click is ignored while set. */
  function off(btn, yes) {
    if (!btn) { return; }
    if (yes) { btn.setAttribute("aria-disabled", "true"); } else { btn.removeAttribute("aria-disabled"); }
  }

  function isOff(btn) { return !!btn && btn.getAttribute("aria-disabled") === "true"; }

  /* Write text to the clipboard; called only from a click handler. */
  function copy(text, nav, done, fail) {
    var p = null;
    if (nav && nav.clipboard && typeof nav.clipboard.writeText === "function") {
      try { p = nav.clipboard.writeText(text); } catch (e) { p = null; }
    }
    if (p && typeof p.then === "function") { p.then(done, fail); } else { fail(); }
  }

  function selectText(doc, node) {
    var sel = doc.getSelection ? doc.getSelection() : null;
    if (!sel || !doc.createRange) { return; }
    var range = doc.createRange();
    range.selectNodeContents(node);
    sel.removeAllRanges();
    sel.addRange(range);
  }

  /* Wire the block. env: {fetch, token, nav (navigator, for the clipboard)}.
     Returns the state object (tests). */
  function wire(doc, env) {
    var list = doc.getElementById("saved-list");
    var said = doc.getElementById("saved-said");
    var addBtn = doc.getElementById("saved-add");
    var kindEl = doc.getElementById("saved-kind");
    var labelEl = doc.getElementById("saved-label");
    var textEl = doc.getElementById("saved-text");
    var prev = doc.getElementById("saved-prev");
    var next = doc.getElementById("saved-next");
    var count = doc.getElementById("saved-count");
    var bar = doc.getElementById("saved-pager");
    if (!list || !said || !addBtn) { return null; }
    var st = { rows: [], page: 0 };

    /* The answer line; a failure or an unsaved write is also said in the
       header's polite #tab-news line (ALTabs.say, design 0001 N6), so a
       screen reader hears it while the focus stays on the button. */
    var BAD = [FAILED, OFFLINE, NOT_YET, NO_COPY, NEED_LABEL, NEED_TEXT];
    function tell(text, bad) {
      said.textContent = text;
      if (!text || !(bad || BAD.indexOf(text) >= 0)) { return; }
      var tabs = env.tabs || (typeof self !== "undefined" && self.ALTabs ? self.ALTabs : null);
      if (tabs && typeof tabs.say === "function") { tabs.say(doc, text); }
    }

    function request(body) {
      var opts = { headers: { "X-AL-Token": env.token }, cache: "no-store" };
      if (body) {
        opts.method = "POST";
        opts.headers["Content-Type"] = "application/json";
        opts.body = JSON.stringify(body);
      }
      return env.fetch(URL_PATH, opts).then(function (r) {
        return r.json().then(function (b) { return { ok: r.ok, body: b }; },
          function () { return { ok: r.ok, body: null }; });
      });
    }

    function row(r) {
      var li = el(doc, "li", "al-row-ctl saved-row");
      var lbl = el(doc, "span", "al-row-lbl", r.label + ": ");
      lbl.setAttribute("title", r.label);
      li.appendChild(lbl);
      var txt = el(doc, "span", "al-row-txt", r.text);
      txt.setAttribute("title", r.text);
      li.appendChild(txt);
      if (r.kind === "link" && linkOk(r.text)) {
        var a = el(doc, "a", "out", "Open");
        a.href = r.text;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.setAttribute("aria-label", "Open " + r.label + " in your browser");
        li.appendChild(a);
      } else if (r.kind === "search") {
        var c = el(doc, "button", "secondary btn-24", "Copy");
        c.type = "button";
        c.setAttribute("aria-label", "Copy " + r.label);
        c.setAttribute("aria-describedby", "saved-said");
        c.addEventListener("click", function () {
          copy(r.text, env.nav, function () { tell(COPIED); }, function () {
            selectText(doc, txt);
            tell(NO_COPY);
          });
        });
        li.appendChild(c);
      }
      var x = el(doc, "button", "secondary btn-24", "Remove");
      x.type = "button";
      x.setAttribute("aria-label", "Remove " + r.label);
      x.setAttribute("aria-describedby", "saved-said");
      x.setAttribute("data-remove", "1");
      x.addEventListener("click", function () {
        var at = list.children ? Array.prototype.indexOf.call(list.children, li) : 0;
        return change({ op: "remove", id: r.id }, REMOVED).then(function (ok) {
          if (ok) { refocus(at); }
          return ok;
        });
      });
      li.appendChild(x);
      return li;
    }

    /* After a Remove the list is painted again: keep the keyboard place on
       the Remove button of the row now at the same spot, else the last
       row's, else the Text or link field. */
    function refocus(at) {
      var rows = Array.prototype.filter.call(list.children || [], function (c) {
        return c.children && c.children.length;
      });
      var li = rows[Math.min(at, rows.length - 1)];
      var btn = null;
      if (li) {
        btn = Array.prototype.filter.call(li.children, function (c) {
          return c.getAttribute && c.getAttribute("data-remove") === "1";
        })[0] || null;
      }
      var target = btn || textEl;
      if (target && typeof target.focus === "function") { target.focus(); }
    }

    function paint() {
      while (list.firstChild) { list.removeChild(list.firstChild); }
      var n = st.rows.length;
      var last = pages(n) - 1;
      if (st.page > last) { st.page = last; }
      if (!n) { list.appendChild(el(doc, "li", "muted", EMPTY)); }
      st.rows.slice(st.page * PAGE, st.page * PAGE + PAGE).forEach(function (r) {
        list.appendChild(row(r));
      });
      if (bar) { bar.hidden = n <= PAGE; }
      if (count) { count.textContent = "Page " + (st.page + 1) + " of " + (last + 1); }
      off(prev, st.page <= 0);
      off(next, st.page >= last);
      off(addBtn, n >= MAX);
      addBtn.textContent = n >= MAX ? "Full (" + MAX + ")" : "Save";
    }

    function take(b) {
      st.rows = view(b);
      paint();
    }

    function change(body, word) {
      tell("");
      return request(body).then(function (res) {
        if (!res.ok) {
          tell(res.body && str(res.body.error) ? res.body.error : FAILED, true);
          return false;
        }
        take(res.body);
        tell(res.body && res.body.saved === false ? NOT_YET : word);
        return true;
      }, function () { tell(OFFLINE); return false; });
    }

    addBtn.addEventListener("click", function () {
      if (isOff(addBtn)) { return Promise.resolve(false); }
      var body = addBody(kindEl ? kindEl.value : "search", labelEl ? labelEl.value : "",
        textEl ? textEl.value : "");
      if (body.error) { tell(body.error); return Promise.resolve(false); }
      return change(body, SAVED).then(function (ok) {
        if (ok) {
          if (labelEl) { labelEl.value = ""; }
          if (textEl) { textEl.value = ""; }
          st.page = pages(st.rows.length) - 1;
          paint();
        }
        return ok;
      });
    });
    if (prev) {
      prev.addEventListener("click", function () { if (!isOff(prev)) { st.page -= 1; paint(); } });
    }
    if (next) {
      next.addEventListener("click", function () { if (!isOff(next)) { st.page += 1; paint(); } });
    }

    st.ready = request(null).then(function (res) {
      if (res.ok) { take(res.body); } else { tell(FAILED); }
    }, function () { tell(OFFLINE); });
    paint();
    return st;
  }

  return { wire: wire, view: view, addBody: addBody, linkOk: linkOk, pages: pages,
    PAGE: PAGE, MAX: MAX, MAX_LABEL: MAX_LABEL, MAX_SEARCH: MAX_SEARCH, MAX_LINK: MAX_LINK,
    EMPTY: EMPTY, SAVED: SAVED, REMOVED: REMOVED, NOT_YET: NOT_YET, FAILED: FAILED,
    OFFLINE: OFFLINE, COPIED: COPIED, NO_COPY: NO_COPY, NEED_LABEL: NEED_LABEL,
    NEED_TEXT: NEED_TEXT };
}));
