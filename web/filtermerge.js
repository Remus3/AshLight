/* AshLight dashboard: add AshLight's blocks to the player's own loot filter
   (UTIL-FILTER-MERGE, decision 0033). UMD: CommonJS for node --test
   (app/test/filtermerge.test.js), window.ALFilterMerge for the page.
   The player picks their .filter file with the browser's file input; the
   browser reads it and sends the bytes to the core (POST /api/filter-merge,
   token header), which prepends AshLight's Show blocks and answers with the
   combined copy. The browser then saves it as a download. Nothing is
   written into a game folder, the player's own file is never changed, and
   nothing runs without the player picking a file. No timers.
   TC-FILTER-ONE-CONTROL (F-158): this file pick is the card's one primary
   filter control; the plain ashlight.filter download is a small link beside
   it, and the core dates AshLight's section and names its prices' league.
   UTIL-FILTER-CHECK (decision 0033 amendment 2026-12-02): the same answer carries the core's
   report on the picked file (header X-AL-Filter-Check, JSON with one plain
   "said" sentence); its sentence follows the saved line. Report only. */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALFilterMerge = api;
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var MAX_BYTES = 2 * 1024 * 1024;  /* lootfilter.MAX_MERGE_BYTES */
  var FALLBACK_NAME = "filter-ashlight.filter";
  var TOO_BIG = "That file is over 2 MB, so it is not a loot filter. Pick your own .filter file.";
  var FAILED = "Nothing was saved and your filter was not changed. Try picking it again.";
  var OFFLINE = "Can't reach AshLight - is it running?";

  /* The download name from the core's Content-Disposition header; the core
     already reduced it to letters, digits, space . _ ( ) -. */
  function fileName(disposition) {
    var m = /filename="([A-Za-z0-9 ._()-]+)"/.exec(String(disposition || ""));
    return m ? m[1] : FALLBACK_NAME;
  }

  /* The sentence for a refused merge: the core's own plain words when it
     sent them (it never echoes the file), else a generic retry line. */
  function refusedText(status, body) {
    if (status === 413) { return TOO_BIG; }
    if ((status === 400) && body && typeof body.error === "string" && body.error) {
      return body.error;
    }
    return FAILED;
  }

  var CHECK_HEADER = "X-AL-Filter-Check";
  var MAX_SAID = 1500;

  /* The report sentence from the header, or "" when there is none or it is
     not one plain printable ASCII line (shown as text, never markup). */
  function checkText(raw) {
    var doc;
    try { doc = JSON.parse(String(raw || "")); } catch (e) { return ""; }
    var said = doc && typeof doc.said === "string" ? doc.said : "";
    if (!said || said.length > MAX_SAID || !/^[\x20-\x7e]+$/.test(said)) { return ""; }
    return said;
  }

  function savedText(name) {
    return "Sent " + name + " to your downloads. Your own filter is unchanged. Move the " +
      "new file to the folder named below.";
  }

  /* FILTER-MERGE-PAGE-FIT: the answer in pages the filter page has room for
     (tests/test_play_fit.py measures them), so a long report never pushes
     the download link out of the card. One page while the whole answer fits
     `whole` lines, else pages of PAGE_LINES lines above the pager row. cols
     is a line's width in average characters; capitals, m and w count 1.5.
     Pages break between words; joined by a space they are the answer. */
  var SHAPE = { full: { cols: 52, whole: 7 }, compact: { cols: 40, whole: 6 } };
  var PAGE_LINES = 4;

  function cost(word) { return word.length + (word.match(/[A-Zmw]/g) || []).length / 2; }

  function split(words, cols, lines) {
    var out = [], cur = [], line = 1, used = 0;
    words.forEach(function (w) {
      var c = cost(w);
      if (used && used + 1 + c <= cols) {
        used += 1 + c;
      } else {
        // a word wider than a line breaks inside itself (overflow-wrap)
        var rows = Math.max(1, Math.ceil(c / cols));
        line += used ? rows : rows - 1;
        if (line > lines && cur.length) {
          out.push(cur.join(" "));
          cur = [];
          line = rows;
        }
        used = c - (rows - 1) * cols;
      }
      cur.push(w);
    });
    if (cur.length) { out.push(cur.join(" ")); }
    return out;
  }

  function pages(text, sizeClass) {
    var shape = SHAPE[sizeClass === "compact" ? "compact" : "full"];
    var words = String(text || "").split(" ").filter(Boolean);
    var one = split(words, shape.cols, shape.whole);
    return one.length < 2 ? one : split(words, shape.cols, PAGE_LINES);
  }

  /* One merge for the picked file. env: {fetch, token, save(blob, name),
     tell(text)}. Returns a promise; never throws. */
  function run(file, env) {
    if (!file) { return Promise.resolve(); }
    env.tell("");
    if (typeof file.size === "number" && file.size > MAX_BYTES) {
      env.tell(TOO_BIG);
      return Promise.resolve();
    }
    var sent = false;
    return file.arrayBuffer().then(function (buf) {
      sent = true;
      return env.fetch("/api/filter-merge?name=" + encodeURIComponent(file.name || ""), {
        method: "POST",
        headers: { "X-AL-Token": env.token, "Content-Type": "application/octet-stream" },
        body: buf,
        cache: "no-store"
      });
    }).then(function (r) {
      if (!r.ok) {
        return r.json().then(function (b) { return b; }, function () { return null; })
          .then(function (b) { env.tell(refusedText(r.status, b)); });
      }
      var name = fileName(r.headers.get("Content-Disposition"));
      return r.blob().then(function (blob) {
        env.save(blob, name);
        var report = checkText(r.headers.get(CHECK_HEADER));
        env.tell(savedText(name) + (report ? " " + report : ""));
      });
    }).catch(function () {
      env.tell(sent ? OFFLINE : FAILED);
    });
  }

  return { run: run, fileName: fileName, refusedText: refusedText, savedText: savedText,
           checkText: checkText, pages: pages, CHECK_HEADER: CHECK_HEADER,
           MAX_BYTES: MAX_BYTES, TOO_BIG: TOO_BIG, FAILED: FAILED, OFFLINE: OFFLINE };
}));
